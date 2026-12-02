"""Reference interpreter and offline CLI for Forkgloss handoffs."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

VERSIONS = ("handoff/0.1", "handoff/0.2")
MAX = 2**31 - 1
NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
PART = re.compile(r"[A-Za-z0-9_.-]+")
# Exact wire profile shared with the JavaScript SDK.
NONBLANK = re.compile(r"[^\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680"
                      r"\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]")
SURROGATE = re.compile(r"[\ud800-\udfff]")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shape(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), "invalid object fields")


def text(value):
    require(type(value) is str and NONBLANK.search(value), "expected nonblank text")
    require(not SURROGATE.search(value), "expected Unicode scalar text")


def nat(value):
    require(type(value) in (int, float) and 0 <= value <= MAX and math.floor(value) == value,
            "value outside unsigned 31-bit integer range")
    return int(value)


def named(value):
    require(type(value) is str and NAME.fullmatch(value), "invalid identifier")


def expression(node, types, values=None, depth=0, version="handoff/0.1"):
    require(depth <= 24 and type(node) is list and 2 <= len(node) <= 3, "invalid expression")
    op, *args = node
    if op == "lit" and len(args) == 1:
        return "nat", nat(args[0])
    if op in ("var", "sum", "count") and len(args) == 1:
        name = args[0]
        named(name)
        expected = ("nat", "pos") if op == "var" else ("nats", "nats1")
        require(types.get(name) in expected, "field has wrong or missing type")
        if values is None:
            return "nat", 0
        value = values[name]
        if op == "sum":
            value = sum(value)
        elif op == "count":
            value = len(value)
        return "nat", nat(value)
    binary = op in ("add", "mul", "le") or (op == "lt" and version == "handoff/0.2")
    require(binary and len(args) == 2, "invalid operation")
    left, right = [expression(arg, types, values, depth + 1, version) for arg in args]
    require(left[0] == right[0] == "nat", "numeric operands required")
    if op == "le":
        return "bool", left[1] <= right[1]
    if op == "lt":
        return "bool", left[1] < right[1]
    if values is None:
        return "nat", 0
    return "nat", nat(left[1] + right[1] if op == "add" else left[1] * right[1])


def validate(pack):
    shape(pack, "version goal quote inputs candidates question selection files")
    require(pack["version"] in VERSIONS, "unsupported version")
    for field in ("goal", "quote", "question"):
        text(pack[field])
    types = pack["inputs"]
    require(type(types) is dict and 0 < len(types) <= 32, "invalid input schema")
    for name, dtype in types.items():
        named(name)
        require(dtype in ("nat", "pos", "nats", "nats1"), "unknown input type")
    ids = set()
    candidates = pack["candidates"]
    require(type(candidates) is list and 1 <= len(candidates) <= 16, "invalid candidate list")
    for item in candidates:
        shape(item, "id label expr")
        named(item["id"])
        require(item["id"] not in ids, "repeated candidate")
        ids.add(item["id"])
        text(item["label"])
        require(expression(item["expr"], types, version=pack["version"])[0] == "bool", "predicate required")
    choice = pack["selection"]
    if choice is None:
        require(len(ids) >= 2, "open decision needs alternatives")
    else:
        shape(choice, "id statement")
        named(choice["id"])
        require(choice["id"] in ids, "unknown selected candidate")
        text(choice["statement"])
    files = pack["files"]
    require(type(files) is dict and len(files) <= 32, "invalid file manifest")
    for name, digest in files.items():
        require(type(name) is str and all(PART.fullmatch(p) and p not in (".", "..") for p in name.split("/")),
                "invalid relative path")
        require(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest), "invalid sha256")
    return pack


def audit(files, repo):
    root = Path(repo).resolve(strict=True)
    require(root.is_dir(), "repository must be a directory")
    stale = []
    for name, digest in files.items():
        try:
            path = (root / name).resolve(strict=True)
            matches = False
            if path.is_relative_to(root) and path.is_file():
                with path.open("rb") as stream:
                    matches = hashlib.file_digest(stream, "sha256").hexdigest() == digest
        except (OSError, RuntimeError):
            matches = False
        if not matches:
            stale.append(name)
    return sorted(stale)


def evaluate(pack, inputs, repo):
    validate(pack)
    stale = audit(pack["files"], repo)
    if stale:
        return {"status": "review_evidence", "files": stale}
    return _evaluate_inputs(pack, inputs)


def validate_inputs(schema, inputs):
    """Check supplied values against a validated schema and return the missing names."""
    require(type(inputs) is dict and not (inputs.keys() - schema.keys()), "unknown input field")
    for name, value in inputs.items():
        if schema[name] in ("nat", "pos"):
            nat(value)
            require(schema[name] != "pos" or value > 0, "expected positive integer")
        else:
            require(type(value) is list, "expected integer array")
            require(schema[name] != "nats1" or value, "expected nonempty array")
            for element in value:
                nat(element)
    return sorted(schema.keys() - inputs.keys())


def _evaluate_inputs(pack, inputs):
    schema = pack["inputs"]
    missing = validate_inputs(schema, inputs)
    if missing:
        return {"status": "need_input", "fields": missing}
    selected = pack["selection"]
    outcomes = {}
    for candidate in pack["candidates"]:
        cid = candidate["id"]
        if selected is None or cid == selected["id"]:
            outcomes[cid] = expression(candidate["expr"], schema, inputs, version=pack["version"])[1]
    if len(set(outcomes.values())) == 1:
        return {"status": "selected" if selected else "agree", "value": next(iter(outcomes.values())),
                "outcomes": outcomes}
    return {"status": "ask", "question": pack["question"], "outcomes": outcomes}


def witness(pack, scenarios, repo):
    """Find the first supplied scenario for which candidate decisions differ."""
    validate(pack)
    require(pack["selection"] is None, "witness search requires an open decision")
    require(type(scenarios) is list and len(scenarios) > 0, "expected nonempty scenario list")
    stale = audit(pack["files"], repo)
    if stale:
        return {"index": 0, "inputs": scenarios[0], "status": "review_evidence", "files": stale}
    for index, inputs in enumerate(scenarios):
        result = _evaluate_inputs(pack, inputs)
        if result["status"] != "agree":
            return {"index": index, "inputs": inputs, **result}
    return {"status": "no_witness_in_sample", "checked": len(scenarios)}


def distinguish(pack, scenarios, repo):
    """Select scenarios that separate every distinguishable candidate pair in the sample."""
    validate(pack)
    require(pack["selection"] is None, "distinguish requires an open decision")
    require(type(scenarios) is list and 1 <= len(scenarios) <= 4096, "expected 1–4096 scenarios")
    stale = audit(pack["files"], repo)
    if stale:
        return {"status": "review_evidence", "files": stale}
    ids = [item["id"] for item in pack["candidates"]]
    predictions = []
    for index, inputs in enumerate(scenarios):
        result = _evaluate_inputs(pack, inputs)
        if result["status"] == "need_input":
            return {"index": index, **result}
        predictions.append(result["outcomes"])

    groups = [ids]
    witnesses = []
    total = len(ids) * (len(ids) - 1) // 2
    separated = 0
    while separated < total:
        best_gain = 0
        best_index = None
        for index, outcomes in enumerate(predictions):
            gain = 0
            for group in groups:
                positives = sum(outcomes[cid] for cid in group)
                gain += positives * (len(group) - positives)
            if gain > best_gain:
                best_gain, best_index = gain, index
        if best_index is None:
            break
        outcomes = predictions[best_index]
        witnesses.append({"index": best_index, "inputs": scenarios[best_index], "outcomes": outcomes})
        separated += best_gain
        refined = []
        for group in groups:
            for value in (False, True):
                part = [cid for cid in group if outcomes[cid] == value]
                if len(part) > 1:
                    refined.append(part)
        groups = refined
    groups.sort(key=lambda group: ids.index(group[0]))
    return {"status": "sample_coverage", "checked": len(scenarios), "total_pairs": total,
            "separated_pairs": separated, "witnesses": witnesses, "unresolved_groups": groups}


def select(pack, candidate_id, statement):
    validate(pack)
    require(pack["selection"] is None, "decision already selected")
    updated = {**pack, "selection": {"id": candidate_id, "statement": statement}}
    return validate(updated)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("validate")
    check.add_argument("pack")
    run = sub.add_parser("run")
    run.add_argument("pack")
    run.add_argument("inputs", help="input JSON file")
    run.add_argument("--repo", required=True)
    for name, help_text in [("witness", "find the first disagreement"),
                            ("distinguish", "cover the candidate pairs that differ in a sample")]:
        probe = sub.add_parser(name, help=help_text)
        probe.add_argument("pack")
        probe.add_argument("scenarios", help="ordered JSON array of input objects")
        probe.add_argument("--repo", required=True)
    choose = sub.add_parser("select")
    choose.add_argument("pack")
    choose.add_argument("candidate")
    choose.add_argument("--statement", required=True, help="the user's clarification")
    args = parser.parse_args(argv)
    def read(name):
        return json.loads(Path(name).read_text(encoding="utf-8-sig"))
    pack = validate(read(args.pack))
    if args.cmd == "run":
        result = evaluate(pack, read(args.inputs), args.repo)
    elif args.cmd == "witness":
        result = witness(pack, read(args.scenarios), args.repo)
    elif args.cmd == "distinguish":
        result = distinguish(pack, read(args.scenarios), args.repo)
    elif args.cmd == "select":
        result = select(pack, args.candidate, args.statement)
    else:
        result = {"status": "valid"}
    # ASCII escape sequences preserve portable redirected JSON, including on Windows.
    print(json.dumps(result, ensure_ascii=True, indent=2))


def cli():
    try:
        main()
    except (ValueError, OSError, TypeError, OverflowError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    cli()
