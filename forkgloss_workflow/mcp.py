"""Expose a host-selected handoff or project workspace over local MCP stdio."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from forkgloss import distinguish, evaluate, validate, validate_inputs


def _mcp_api():
    try:
        from mcp import types
        try:
            # SDK 2 uses MCPServer; SDK 1.29 supplies the same tool contract
            # through the official FastMCP implementation.
            from mcp.server import MCPServer
        except ImportError:
            from mcp.server.fastmcp import FastMCP as MCPServer
            from mcp.server.fastmcp.exceptions import ToolError
        else:
            from mcp.server.mcpserver.exceptions import ToolError
    except ModuleNotFoundError as exc:
        if exc.name == 'mcp' or (exc.name and exc.name.startswith('mcp.')):
            raise ValueError(
                'MCP support is not installed. Install the [mcp] extra from the same '
                'Forkgloss source or wheel, or install mcp>=1.29,<3 in this Python environment.'
            ) from exc
        raise
    except ImportError as exc:
        raise ValueError(
            'Incompatible MCP SDK. This adapter supports mcp>=1.29,<3; '
            'install a supported version in this Python environment.'
        ) from exc
    return MCPServer, ToolError, types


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
    MCPServer, ToolError, types = _mcp_api()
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


def build_workspace_server(repo):
    """Bind persistence and live evidence checks to one host-selected project."""
    MCPServer, ToolError, types = _mcp_api()
    from .workspace import (
        evaluate_checkpoint,
        resume_checkpoint as read_checkpoint,
        save_checkpoint as write_checkpoint,
    )

    repo = Path(repo).resolve(strict=True)
    if not repo.is_dir():
        raise ValueError('workspace must identify a directory')
    service = MCPServer('Forkgloss workspace')
    readonly = types.ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True,
        openWorldHint=False,
    )
    writes = types.ToolAnnotations(
        readOnlyHint=False, destructiveHint=False, idempotentHint=False,
        openWorldHint=False,
    )

    @service.tool(annotations=readonly)
    def resume_checkpoint() -> dict[str, Any]:
        """Read the latest saved project checkpoint and verify its declared files now.

        The summary and next steps are authored context, not proof of completed work.
        Review changed evidence before relying on a saved decision. A recorded
        selection does not itself authenticate user approval or authorize actions.
        Returns no_checkpoint when nothing has been saved. Read revision before
        calling save_checkpoint to update the record.
        """
        try:
            return read_checkpoint(repo)
        except (ValueError, OSError, TypeError, OverflowError) as exc:
            raise ToolError(str(exc)) from exc

    @service.tool(annotations=writes)
    def save_checkpoint(
        goal: str,
        summary: str,
        next_steps: list[str],
        files: list[str],
        document: dict[str, Any] | None = None,
        expected_revision: str | None = None,
    ) -> dict[str, Any]:
        """Save authored task context and optional executable decision in this project.

        files lists project-relative evidence files to hash. document can be an
        existing Forkgloss handoff or local draft; its rules are supplied by the
        author, not extracted automatically. The summary is not verified proof.
        First call resume_checkpoint; updating an existing record requires its
        revision as expected_revision. A conflict needs rereading and reconciling
        the latest checkpoint. This writes only Forkgloss checkpoint storage;
        it does not apply patches, execute next steps or grant user authorization.
        """
        try:
            return write_checkpoint(
                repo, goal=goal, summary=summary, next_steps=next_steps,
                files=files, document=document, expected_revision=expected_revision,
            )
        except (ValueError, OSError, TypeError, OverflowError) as exc:
            raise ToolError(str(exc)) from exc

    @service.tool(annotations=readonly)
    def evaluate_saved_decision(inputs: dict[str, Any]) -> dict[str, Any]:
        """Evaluate the latest saved decision and recheck project evidence.

        Reloads the checkpoint on every call. The result applies to the declared
        candidate rules and this input only; it does not prove the summary,
        automatically execute work or authenticate a recorded selection.
        """
        try:
            return evaluate_checkpoint(repo, inputs)
        except (ValueError, OSError, TypeError, OverflowError) as exc:
            raise ToolError(str(exc)) from exc

    return service


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--handoff', type=Path, help='bind one handoff snapshot')
    mode.add_argument('--workspace', type=Path, help='bind persistent checkpoints to one project')
    parser.add_argument('--repo', type=Path, help='evidence checkout for --handoff')
    parser.add_argument('--input', type=Path, help='bind a saved input and expose a zero-argument evaluation')
    parser.add_argument('--verify-receipt', type=Path, help='replay a bound receipt locally and print the verification result')
    args = parser.parse_args(argv)
    if args.workspace is not None:
        if args.repo is not None or args.input is not None or args.verify_receipt is not None:
            parser.error('--workspace cannot be combined with --repo, --input or --verify-receipt')
        repo = args.workspace.resolve(strict=True)
        if not repo.is_dir():
            parser.error('--workspace must identify a directory')
        service = build_workspace_server(repo)
        service.run(transport='stdio')
        return 0
    if args.repo is None:
        parser.error('--handoff requires --repo')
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
    return 0


def cli():
    try:
        sys.exit(main())
    except ModuleNotFoundError as exc:
        if exc.name == 'mcp' or (exc.name and exc.name.startswith('mcp.')):
            sys.exit('MCP support is not installed. Install forkgloss with its [mcp] extra in this Python environment.')
        raise
    except (ValueError, OSError, TypeError) as exc:
        sys.exit(str(exc))


if __name__ == '__main__':
    cli()
