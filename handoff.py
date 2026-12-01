"""Reference interpreter and offline CLI for handoff/0.1."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

MAX = 2**31 - 1
NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
PART = re.compile(r"[A-Za-z0-9_.-]+")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shape(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), "invalid object fields")


def text(value):
    require(type(value) is str and value.strip(), "expected nonblank text")


def nat(value):
    require(type(value) in (int, float) and 0 <= value <= MAX and math.floor(value) == value,
            "value outside unsigned 31-bit integer range")
    return int(value)


def named(value):
    require(type(value) is str and NAME.fullmatch(value), "invalid identifier")


def expression(node, types, values=None, depth=0):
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
    require(op in ("add", "mul", "le") and len(args) == 2, "invalid operation")
    left, right = [expression(arg, types, values, depth + 1) for arg in args]
    require(left[0] == right[0] == "nat", "numeric operands required")
    if op == "le":
        return "bool", left[1] <= right[1]
    if values is None:
        return "nat", 0
    return "nat", nat(left[1] + right[1] if op == "add" else left[1] * right[1])


def validate(pack):
    shape(pack, "version goal quote inputs candidates question selection files")
    require(pack["version"] == "handoff/0.1", "unsupported version")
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
        require(expression(item["expr"], types)[0] == "bool", "predicate required")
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
            matches = (path.is_relative_to(root) and path.is_file() and
                       hashlib.sha256(path.read_bytes()).hexdigest() == digest)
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
    schema = pack["inputs"]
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
    missing = sorted(schema.keys() - inputs.keys())
    if missing:
        return {"status": "need_input", "fields": missing}
    selected = pack["selection"]
    outcomes = {}
    for candidate in pack["candidates"]:
        cid = candidate["id"]
        if selected is None or cid == selected["id"]:
            outcomes[cid] = expression(candidate["expr"], schema, inputs)[1]
    if len(set(outcomes.values())) == 1:
        return {"status": "selected" if selected else "agree", "value": next(iter(outcomes.values())),
                "outcomes": outcomes}
    return {"status": "ask", "question": pack["question"], "outcomes": outcomes}


def witness(pack, scenarios, repo):
    """Find the first supplied scenario for which candidate decisions differ."""
    validate(pack)
    require(pack["selection"] is None, "witness search requires an open decision")
    require(type(scenarios) is list and len(scenarios) > 0, "expected nonempty scenario list")
    for index, inputs in enumerate(scenarios):
        result = evaluate(pack, inputs, repo)
        if result["status"] != "agree":
            return {"index": index, "inputs": inputs, **result}
    return {"status": "no_witness_in_sample", "checked": len(scenarios)}


def select(pack, candidate_id, statement):
    validate(pack)
    require(pack["selection"] is None, "decision already selected")
    updated = {**pack, "selection": {"id": candidate_id, "statement": statement}}
    return validate(updated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("validate")
    check.add_argument("pack")
    run = sub.add_parser("run")
    run.add_argument("pack")
    run.add_argument("inputs", help="input JSON file")
    run.add_argument("--repo", required=True)
    probe = sub.add_parser("witness")
    probe.add_argument("pack")
    probe.add_argument("scenarios", help="ordered JSON array of input objects")
    probe.add_argument("--repo", required=True)
    choose = sub.add_parser("select")
    choose.add_argument("pack")
    choose.add_argument("candidate")
    choose.add_argument("--statement", required=True, help="the user's clarification")
    args = parser.parse_args()
    def read(name):
        return json.loads(Path(name).read_text(encoding="utf-8-sig"))
    pack = validate(read(args.pack))
    if args.cmd == "run":
        result = evaluate(pack, read(args.inputs), args.repo)
    elif args.cmd == "witness":
        result = witness(pack, read(args.scenarios), args.repo)
    elif args.cmd == "select":
        result = select(pack, args.candidate, args.statement)
    else:
        result = {"status": "valid"}
    # ASCII escape sequences preserve portable redirected JSON, including on Windows.
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError, OverflowError) as exc:
        sys.exit(str(exc))
