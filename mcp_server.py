"""Expose one host-selected Forkgloss handoff through a local MCP stdio server."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from handoff import distinguish, evaluate, validate, validate_inputs


def snapshot(path):
    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError('duplicate field in configured JSON')
        return fields
    data = path.read_bytes()
    return json.loads(data.decode('utf-8-sig'), object_pairs_hook=unique), hashlib.sha256(data).hexdigest()


def same_value(left, right):
    """Compare JSON data, preserving the distinction between booleans and numbers."""
    if type(left) in (int, float) and type(right) in (int, float):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same_value(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(same_value(a,b) for a,b in zip(left,right))
    return left == right


def verify_receipt(pack, repo, bound, receipt):
    if type(receipt) is not dict or set(receipt) != set(bound) | {'result'}:
        raise ValueError('invalid receipt fields')
    changed = [key for key in bound if not same_value(bound[key],receipt[key])]
    if changed:
        return {'status':'binding_mismatch','fields':sorted(changed)}
    result = evaluate(pack,bound['inputs'],repo)
    if result['status'] == 'review_evidence':
        return result
    if not same_value(result,receipt['result']):
        return {'status':'result_mismatch','expected':result}
    return {'status':'verified','result':result}


def build_server(pack, repo, bound=None):
    from mcp.server import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp import types
    service = MCPServer('Forkgloss')
    readonly = types.ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

    @service.tool(annotations=readonly)
    def read_handoff() -> dict[str, Any]:
        """Read the configured goal, quote, inputs, candidates, selection and evidence manifest."""
        return pack

    if bound is not None:
        @service.tool(annotations=readonly)
        def evaluate_current_input() -> dict[str, Any]:
            """Evaluate the host's saved input and return its values, file hashes, and current judgment."""
            try:
                result = evaluate(pack, bound['inputs'], repo)
            except ValueError as exc:
                raise ToolError(str(exc)) from exc
            return {**bound, 'result': result}
        return service

    @service.tool(annotations=readonly)
    def evaluate_handoff(inputs: dict[str, Any]) -> dict[str, Any]:
        """Evaluate the configured handoff on new inputs. Changed repository evidence requires review."""
        try:
            return evaluate(pack, inputs, repo)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    @service.tool(annotations=readonly)
    def distinguish_cases(scenarios: list[dict[str, Any]]) -> dict[str, Any]:
        """Compare supplied scenarios on an open handoff and return witnesses and unresolved candidate groups."""
        try:
            return distinguish(pack, scenarios, repo)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    return service


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handoff', type=Path, required=True)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--input', type=Path, help='bind a saved input and expose a zero-argument evaluation')
    parser.add_argument('--verify-receipt', type=Path, help='replay a bound receipt locally and print the verification result')
    args = parser.parse_args()
    if args.verify_receipt and not args.input:
        parser.error('--verify-receipt requires --input')
    repo = args.repo.resolve(strict=True)
    if not repo.is_dir():
        parser.error('--repo must identify a directory')
    pack, pack_hash = snapshot(args.handoff)
    validate(pack)
    bound = None
    if args.input is not None:
        values, input_hash = snapshot(args.input)
        validate_inputs(pack['inputs'], values)
        bound = {'handoff_sha256':pack_hash, 'input_sha256':input_hash, 'inputs':values}
    if args.verify_receipt is not None:
        record, _ = snapshot(args.verify_receipt)
        report = verify_receipt(pack, repo, bound, record)
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return 0 if report['status'] == 'verified' else 2
    service = build_server(pack, repo, bound)
    service.run(transport='stdio')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, TypeError) as exc:
        sys.exit(str(exc))
