# Connect a coding assistant over MCP

A host that launches local MCP servers can give its assistant three Forkgloss tools. The host chooses one handoff file and one repository checkout at startup. A tool call can supply inputs and sample scenarios. Repository paths and the choice of handoff stay in the host configuration. The server uses stdin and stdout and makes no model calls.

| Tool | What it returns |
| --- | --- |
| `read_handoff()` | The saved quote, question, input types, candidate rules, evidence manifest and recorded choice. |
| `evaluate_handoff(inputs)` | The interpreter result for this input, including `ask` when the listed interpretations disagree. |
| `distinguish_cases(scenarios)` | A replayable set of witnesses and any candidates that agree throughout the sample. Accepts an open handoff. |

Install the pinned official SDK in a virtual environment. The core CLI remains usable with the standard library.

```sh
python -m venv .venv-mcp
# macOS or Linux
.venv-mcp/bin/python -m pip install mcp==2.3.0
.venv-mcp/bin/python tests/mcp_stdio.py
```

On Windows, use `.venv-mcp\Scripts\python.exe` for both commands. The smoke test launches the actual server, discovers its tools, exercises a divergent input, and changes a disposable evidence file while the server is running.

In a client that accepts an `mcpServers` map, substitute absolute paths from your checkout. Clients with another configuration format use the same executable and argument list.

```json
{
  "mcpServers": {
    "forkgloss": {
      "command": "/absolute/path/to/.venv-mcp/bin/python",
      "args": [
        "/absolute/path/to/forkgloss/mcp_server.py",
        "--handoff", "/absolute/path/to/forkgloss/examples/headers.handoff.json",
        "--repo", "/absolute/path/to/forkgloss/examples/repo"
      ]
    }
  }
}
```

Ask the assistant to call `read_handoff`, then `evaluate_handoff` with `{"inputs":{"sizes":[4,4],"header":2,"cap":10}}`. The expected result is `ask`: `per_batch` is true and `per_item` is false. Replacing the pinned file makes the next evaluation return `review_evidence` with the affected relative path. Restart the server to bind a different handoff.

The transport smoke test uses the [official Python client and server SDK](https://github.com/modelcontextprotocol/python-sdk). A particular assistant's choice to call a tool is a separate behavior to measure.

A compatibility check with the official 1.29.0 client negotiated protocol version `2025-11-25`, discovered all three tools and received the same `ask` result from the 2.3.0 server. The current CI job runs the pinned 2.3.0 client and server over stdio.
