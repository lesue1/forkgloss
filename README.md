# Forkgloss

Leave your next AI coding assistant a handoff note with the next step and the files it needs to recheck.

For example, your note says the client retries **3** times. Someone changes the default to **1** in `settings.toml`. When the next assistant reads the note, it sees `settings.toml` under **Files to review** and can check the new default before writing the docs.

**[Try it in your browser](https://lesue1.github.io/forkgloss/checkpoint.html)** · [中文入门](docs/zh.md)

## Use it in your project

Install once in a Python 3.11+ virtual environment. Open your coding assistant in the project with that environment active so it can run `forkgloss` in the terminal.

```sh
python -m pip install https://github.com/lesue1/forkgloss/releases/download/v0.3.1/forkgloss-0.3.1-py3-none-any.whl
```

**Before you close the current chat**, paste this message.

```text
Use the Forkgloss CLI to save where we left off, what to do next, and the files you checked to reach that conclusion.
```

**In a fresh chat in the same project**, paste this one.

```text
Read the handoff with the Forkgloss CLI, check any files that changed, then take the next step.
```

The note stays in `.forkgloss/checkpoint.json`. Only the files chosen at save time are checked. A file can still match even if a conclusion about it is wrong. This works with a terminal-capable assistant such as Codex or Claude Code and needs no MCP setup.

<details>
<summary>Prefer to run the commands yourself?</summary>

From your project directory, describe your actual task and pick a file you used. This example assumes your project has a `settings.toml` file.

```sh
forkgloss save --repo . --goal "Document retries" --summary "The default is 3 retries." --next-step "Update the retry guide." --file settings.toml
forkgloss resume --repo . --format markdown
```

`ready` means the declared files still match, if any were selected. After an edit, `review_evidence` names the files to reopen. To update an existing note, [use its current revision](docs/workspaces.md#update-without-overwriting-another-assistants-progress).

</details>

## Go further

- [Set up the optional MCP tools](docs/workspaces.md#connect-claude-code-or-codex) for an assistant that can call local tools.
- [See a real handoff between two Codex sessions](docs/checkpoint-takeover.md), including the stale installation advice the receiver caught.
- [Carry an unresolved requirement](docs/advanced.md) with an example that shows when its two interpretations give different answers. The guide also covers the Python and JavaScript SDKs and [what the experiments found](docs/advanced.md#evidence).
- [Report a handoff](https://github.com/lesue1/forkgloss/issues/new?title=Checkpoint%20field%20report) if a warning changed your next step or if it missed something. Leave out private code, paths and chat transcripts.

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [MIT license](LICENSE) · [Third-party license](examples/repo/LICENSE) · [Data license](evidence/opencheckpoint/LICENSE) and [attribution](evidence/opencheckpoint/NOTICE)
