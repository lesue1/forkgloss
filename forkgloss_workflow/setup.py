"""Print a client configuration for one project without changing client settings."""
import json
from pathlib import Path
import sys


def client_config(repo, client: str) -> str:
    """Bind a local MCP server to ``repo`` using this Python environment."""
    if client not in {"claude", "codex"}:
        raise ValueError("client must be 'claude' or 'codex'")
    project = Path(repo).resolve(strict=True)
    if not project.is_dir():
        raise ValueError("--repo must identify a directory")
    # Resolving a virtualenv's python symlink would select the base interpreter
    # and lose the environment containing Forkgloss and its optional MCP SDK.
    command = str(Path(sys.executable).absolute())
    args = ["-m", "forkgloss_workflow.mcp", "--workspace", str(project)]
    if client == "claude":
        return json.dumps({"mcpServers": {"forkgloss": {
            "command": command, "args": args,
        }}}, ensure_ascii=False, indent=2) + "\n"
    # JSON string/array escapes form valid TOML basic strings for these values.
    return ("[mcp_servers.forkgloss]\n"
            f"command = {json.dumps(command, ensure_ascii=False)}\n"
            f"args = {json.dumps(args, ensure_ascii=False)}\n")
