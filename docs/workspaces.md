# Save a project and continue with another assistant

The Python package can save a goal, progress summary, next steps and the hashes of selected project files. A second assistant can read that checkpoint and check whether those files still match. An optional Forkgloss decision or local draft travels with it, with its original evidence and assumptions intact.

This works with an installed package. The project does not need a copy of Forkgloss's source scripts. Saving, resuming and evaluating run locally and make no model calls.

## Install once

Use Python 3.11 or later and Forkgloss 0.3.0 or newer. The 0.2.1 release wheel does not include the checkpoint commands or installed MCP adapter. In the current Forkgloss source checkout, install into the Python environment you want to keep using:

```sh
python -m pip install .
```

For an assistant that launches local MCP servers, install the optional MCP dependency in that same environment:

```sh
python -m pip install ".[mcp]"
```

For the core CLI without a source checkout, install the [v0.3.1 release wheel](https://github.com/lesue1/forkgloss/releases/download/v0.3.1/forkgloss-0.3.1-py3-none-any.whl) with `python -m pip install` followed by its URL or downloaded path. The core SDK, command-line checkpoint workflow and note tools have no runtime dependencies. The optional MCP extra accepts official Python SDK versions from 1.29 up to, but excluding, 3.0.

On Windows, `py -3.11` can replace `python` when selecting your interpreter. In an activated virtual environment, use `python`. The examples below are single-line commands that also work in PowerShell. Quote project paths containing spaces.

## Save and resume from the command line

Change to the project you are working on. For a project that has a `README.md`:

```sh
forkgloss save --repo . --goal "Finish the project setup" --summary "The setup instructions are drafted; the fresh-install check is still pending." --next-step "Run the documented install in a clean environment." --file README.md
forkgloss resume --repo .
```

The checkpoint lives at `.forkgloss/checkpoint.json` inside that project. It contains the supplied text and file hashes, not the contents of every project file. Use `--file` repeatedly to capture each file the next assistant should check. No files are selected automatically.

Snapshot paths are relative to `--repo` and use forward slashes, including on Windows: for example `src/main.py` or `notes/设计记录.md`. Absolute paths, `.` or `..` components, backslashes, colons, trailing dots or spaces in a component, and `.git`/`.forkgloss` components are rejected. Use regular files directly inside the project rather than symlinked paths. A checkpoint can name up to 64 files; at most 64 next-step strings and a 2 MiB serialized record are accepted.

`resume` returns a JSON report with a `revision`, the saved `checkpoint`, `changed_files`, `evidence` and `decision_status`. To get a readable report instead:

```sh
forkgloss resume --repo . --format markdown
```

In v0.3.1 and later, **Files checked** lists the paths declared by the task and any attached decision or draft. **Files to review** lists the subset that needs inspection. A `ready` report can cover as little as one file. The original v0.3.0 wheel omits the **Files checked** list from Markdown.

For a recoverable portable note, use the [portable-note format](spec.md#portable-markdown).

### Update without overwriting another assistant's progress

Read the latest checkpoint first. Copy its `revision` into `--expected-revision` when saving the replacement:

```sh
forkgloss save --repo . --expected-revision REVISION_FROM_RESUME --goal "Finish the project setup" --summary "The install check passed in the tested environment; documentation review remains." --next-step "Review the documented configuration paths." --file README.md
```

Pass the complete replacement checkpoint, including its file list and optional decision. The command does not merge omitted fields from the previous checkpoint. If another assistant saved a different revision meanwhile, the write is rejected. Resume again and reconcile the two pieces of work before retrying. Omitting `--expected-revision` is only valid when creating the first checkpoint.

The summary above is an example of authored progress text. Forkgloss does not run the mentioned install check or verify the truth of that statement.

## Connect Claude Code or Codex

From the Python environment with `.[mcp]` installed, generate a configuration for your project:

```sh
forkgloss setup --repo . --client claude
forkgloss setup --repo . --client codex
```

The command prints configuration and does not edit client settings. It uses the actual Python executable and the absolute project path, including any spaces or Chinese characters. Generate the configuration on the machine where the client will run. Recreate it if that Python environment or project moves.

| Client | Where to add the generated entry |
| --- | --- |
| Claude Code | Merge the `forkgloss` entry under `mcpServers` in the project's `.mcp.json`. |
| Codex | Add the `[mcp_servers.forkgloss]` table to the trusted project's `.codex/config.toml`. |

Keep other server entries and settings when adding this entry. The configuration follows the documented [Claude Code project scope](https://code.claude.com/docs/en/mcp#project-scope) and [Codex MCP configuration](https://developers.openai.com/codex/mcp/). The client may require its normal project trust or server approval before exposing tools. These are local coding-client configurations; pasting them into an ordinary web chat does not connect the server.

Both clients should point to the same project directory and checkpoint. On another machine, copy the checkpoint and the matching project files first. Forkgloss does not synchronize folders or transfer conversation history through a cloud service.

### What to ask your assistant

At the start of work:

> Call Forkgloss `resume_checkpoint`. Read the saved goal, summary and next steps. If the report says `review_evidence`, inspect the changed files before relying on the affected assumptions. Preserve any unresolved decision.

Before switching assistants:

> Call `resume_checkpoint` to obtain the current revision, then `save_checkpoint` with the goal, work completed, next steps and explicit files to check. Include the existing decision or draft unchanged if it still applies. Use the revision you read as `expected_revision`.

If no checkpoint exists, `resume_checkpoint` returns `no_checkpoint`; omit `expected_revision` for the first save. The server makes these tools available, but a client or assistant must actually call them. Installing it does not add an automatic session-start or session-end hook.

| Workspace MCP tool | Behavior |
| --- | --- |
| `save_checkpoint(goal, summary, next_steps, files, document?, expected_revision?)` | Stores the supplied task context and snapshots the explicit files in the configured project. It mutates the checkpoint. |
| `resume_checkpoint()` | Reloads the latest checkpoint and checks it against the current files, without restarting the server. |
| `evaluate_saved_decision(inputs)` | Checks both sets of evidence and evaluates the optional saved decision on the supplied input. |

The project path is chosen in the server configuration. Tool arguments cannot select a different project.

## Include an executable requirement

Task context is useful on its own. If you already have an authored `handoff/0.1`, `handoff/0.2` or `local-draft/0.1` document, attach it with `--document`. For example, run this from the Forkgloss checkout against its sample evidence repository:

```sh
forkgloss save --repo examples/repo --goal "Check record-size accounting" --summary "Two interpretations remain open: one header per batch or per record." --next-step "Evaluate two records before choosing a rule." --file more_itertools/more.py --document examples/headers.handoff.json
forkgloss evaluate-saved examples/changed.json --repo examples/repo
```

The evaluation returns `ask`, with different predictions for `per_batch` and `per_item`. If this sample project already has a checkpoint, resume it and provide its revision on the save command.

The optional document keeps its original quote, alternatives, selected rule or draft assumption, witness and evidence hashes. Saving a fresh task snapshot does not refresh the decision's evidence hashes. If those original files have changed, the saved decision remains flagged for review even though the new task snapshot matches.

The task snapshot may use relative file names with spaces or Unicode. The attached decision still follows its existing [wire-format path rules](spec.md). Creating candidate predicates remains an authoring task; this workflow does not automatically find every interpretation of a natural-language request.

## Read the result correctly

| Result | Meaning and action |
| --- | --- |
| `ready` | The saved checkpoint is intact and the declared evidence currently matches. Read `decision_status`; an open question or draft can still await a decision. |
| `review_evidence` | A task snapshot or an attached decision depends on changed, missing or unsafe paths. Inspect `changed_files` before relying on it. |
| `no_checkpoint` | The configured project has no saved checkpoint. Start a new one if appropriate. |
| `no_decision` | A checkpoint exists without an executable decision; its task context can still be read. |

When no task or decision files were declared, `evidence` is `no_files_declared`; `ready` then describes the checkpoint record only. No repository evidence was checked. With drift, `evidence` is `review_evidence` as well as the top-level status.

Save/resume exit 0 for `ready` and 2 for `review_evidence` or `no_checkpoint`. `evaluate-saved` also exits 2 for `ask`, `need_input` or `no_decision`; agreement or a recorded selection exits 0. Invalid input, corruption or a conflicting write exits 1. A saved summary is authored text; `ready` does not prove that its claims are true, that code passed tests, or that a patch has been approved. A checksum detects an inconsistent record but does not authenticate its author. Reading a checkpoint never runs saved instructions or applies a stored patch.

A save can persist the new task context and then return exit 2 because an attached decision's older evidence still needs review. Read the returned revision and report before retrying; exit 2 does not mean that nothing was written.

The checkpoint contains one current task context and at most one decision or draft. Use the existing [portable notes](../README.md#verify-a-portable-note-before-resuming) when you need a self-contained readable decision document. The [research roadmap](../ROADMAP.md) still calls for independent tests of whether these handoffs improve actual patches.
