# Connect a coding assistant over MCP

Forkgloss 0.3.0 and newer include a local MCP server in the installed Python package. Use the current source checkout if a matching wheel has not been published; the 0.2.1 release wheel omits this adapter. The server uses stdin and stdout and makes no model calls. Choose a project workspace for save/resume, or keep a handoff and optional input fixed for read-only evaluation.

## Save and resume a project

Install the package and its optional MCP dependency from the Forkgloss checkout:

```sh
python -m pip install ".[mcp]"
```

Then generate the configuration for the project you want to work on:

```sh
forkgloss setup --repo /absolute/path/to/project --client claude
forkgloss setup --repo /absolute/path/to/project --client codex
```

The command prints the client-specific configuration without editing existing settings. It launches the installed `forkgloss_workflow.mcp` module using the current Python environment. Paths are passed as separate arguments, so a Windows project such as `C:\Users\新神\My Project` does not need shell quoting inside the configuration. [Where to add the generated entry and what to ask the assistant](workspaces.md#connect-claude-code-or-codex)

The equivalent server command is:

```sh
forkgloss-mcp --workspace /absolute/path/to/project
```

| Workspace tool | What it does |
| --- | --- |
| `resume_checkpoint()` | Reads the latest task context and verifies its checkpoint and declared project files. |
| `save_checkpoint(goal, summary, next_steps, files, document?, expected_revision?)` | Writes task context and hashes the named files. Replacing an existing checkpoint requires its observed revision. |
| `evaluate_saved_decision(inputs)` | Evaluates an optional saved requirement or draft after checking both task and decision evidence. |

Workspace tools always use the project chosen at startup. Read and evaluate calls reload the latest checkpoint, so the next assistant can observe a save without restarting the server. Save is annotated as a write; the other two tools are read-only. `review_evidence` requires inspection before relying on affected assumptions. `ready` reports consistency, not proof that a progress summary is correct or authorization to apply a patch. [Checkpoint contract and CLI exit codes](workspaces.md#read-the-result-correctly)

The server does not attach itself to client lifecycle events. The assistant must call resume/save, and both clients must use the same project files. Existing handoff-bound and input-bound sessions below retain their startup snapshots.

## Bind one decision for read-only evaluation

A host that launches local MCP servers can give its assistant three decision tools. The host chooses one handoff file and one repository checkout at startup. A tool call can supply inputs and sample scenarios. Repository paths and the choice of handoff stay in the host configuration.

| Tool | What it returns |
| --- | --- |
| `read_handoff()` | The saved quote, question, input types, candidate rules, evidence manifest and recorded choice. |
| `evaluate_handoff(inputs)` | The interpreter result for this input, including `ask` when the listed interpretations disagree. |
| `distinguish_cases(scenarios)` | A replayable set of witnesses and any candidates that agree throughout the sample. Accepts an open handoff. |

For the source-checkout transport test, install the pinned official SDK in a virtual environment. The core and checkpoint CLIs remain usable with the standard library.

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

From an installed package, replace the source script invocation with `forkgloss-mcp --handoff HANDOFF.json --repo PROJECT`, or use `python -m forkgloss_workflow.mcp` with those same arguments. The original `mcp_server.py` entry point remains available in a source checkout.

The transport smoke test uses the [official Python client and server SDK](https://github.com/modelcontextprotocol/python-sdk). A particular assistant's choice to call a tool is a separate behavior to measure.

A previous compatibility check with the official 1.29.0 client negotiated protocol version `2025-11-25`, discovered all three decision tools and received the same `ask` result from the 2.3.0 server. The adapter now supports official SDK versions `>=1.29,<3`. CI is configured to run the installed workspace transport check with both 1.29.0 and 2.3.0; the original fixed-decision transport suite also runs with 2.3.0.

`python tests/workspace_mcp.py` builds and installs the wheel, launches two MCP clients against the same temporary project, saves with one and resumes with the other. It checks file drift, conflicting updates and fixed-input receipt compatibility. The installed workspace check has passed locally with SDK 1.29.0; consult the commit's CI results for the matrix results. Installing only the core package still supports save/resume and receipt verification; launching an MCP server without its optional SDK reports how to install the extra.

## Bind a particular request

In the [tool-choice study](../bench/tool-study.md), a receiver copied width 1 as width 5. Both widths happened to return the same judgment on that input. A host with the original input can make that class of mistake detectable and avoid copying values through the model.

Add `--input /absolute/path/to/forkgloss/examples/changed.json` to the example server arguments. The bound session offers `read_handoff()` and `evaluate_current_input()`. The latter takes no arguments. Its receipt contains `handoff_sha256`, `input_sha256`, the parsed `inputs` and the interpreter `result`. Each digest covers the exact file bytes loaded at startup, including line endings. The server keeps both snapshots for its lifetime and rechecks the pinned repository evidence on each call. Missing fields in an otherwise valid input produce `need_input`. A new input or handoff needs a new bound session.

A consumer can compare both hashes to its original files, then replay the input if it needs to verify the result. The receipt has no signature. Dynamic scenario exploration remains available when the host launches without `--input`.

To verify a saved structured result, run the command below using the files the host originally intended. `receipt.json` contains the structured result from `evaluate_current_input`. This command uses the standard library.

```sh
python mcp_server.py --handoff examples/headers.handoff.json --repo examples/repo --input examples/changed.json --verify-receipt receipt.json
```

Exit 0 reports `verified` and the replayed result. Exit 2 reports `binding_mismatch` with the differing binding fields, `review_evidence` with the changed repository paths, or `result_mismatch` with the replayed judgment. An invalid receipt or unreadable file exits 1. A verified `need_input` receipt still requires the missing inputs.
