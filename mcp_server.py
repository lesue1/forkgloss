"""Compatibility entry point for installed Forkgloss MCP tools."""
from forkgloss_workflow.mcp import (
    build_server, build_workspace_server, cli, main, same_value, snapshot,
    verify_receipt,
)


if __name__ == '__main__':
    cli()
