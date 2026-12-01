"""Expose one host-selected Forkgloss handoff through a local MCP stdio server."""
import argparse
import json
from pathlib import Path
from typing import Any

from handoff import distinguish, evaluate, validate


def load_handoff(path):
    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError('duplicate field in configured handoff')
        return fields
    return validate(json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique))


def build_server(pack, repo):
    from mcp.server import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp import types
    service = MCPServer('Forkgloss')
    readonly = types.ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

    @service.tool(annotations=readonly)
    def read_handoff() -> dict[str, Any]:
        """Read the configured goal, quote, inputs, candidates, selection and evidence manifest."""
        return pack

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
    args = parser.parse_args()
    repo = args.repo.resolve(strict=True)
    if not repo.is_dir():
        parser.error('--repo must identify a directory')
    pack = load_handoff(args.handoff)
    service = build_server(pack, repo)
    service.run(transport='stdio')


if __name__ == '__main__':
    main()
