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

## Bind a particular request

In the [tool-choice study](../bench/tool-study.md), a receiver copied width 1 as width 5. Both widths happened to return the same judgment on that input. A host with the original input can make that class of mistake detectable and avoid copying values through the model.

Add `--input /absolute/path/to/forkgloss/examples/changed.json` to the example server arguments. The bound session offers `read_handoff()` and `evaluate_current_input()`. The latter takes no arguments. Its receipt contains `handoff_sha256`, `input_sha256`, the parsed `inputs` and the interpreter `result`. Each digest covers the exact file bytes loaded at startup, including line endings. The server keeps both snapshots for its lifetime and rechecks the pinned repository evidence on each call. Missing fields in an otherwise valid input produce `need_input`. A new input or handoff needs a new bound session.

A consumer can compare both hashes to its original files, then replay the input if it needs to verify the result. The receipt has no signature. Dynamic scenario exploration remains available when the host launches without `--input`.

To verify a saved structured result, run the command below using the files the host originally intended. `receipt.json` contains the structured result from `evaluate_current_input`. This command uses the standard library.

```sh
python mcp_server.py --handoff examples/headers.handoff.json --repo examples/repo --input examples/changed.json --verify-receipt receipt.json
```

Exit 0 reports `verified` and the replayed result. Exit 2 reports `binding_mismatch` with the differing binding fields, `review_evidence` with the changed repository paths, or `result_mismatch` with the replayed judgment. An invalid receipt or unreadable file exits 1. A verified `need_input` receipt still requires the missing inputs.
