# A stale installation note across two Forkgloss releases

The assignment was to write the installation paragraph for the current Python package. In [v0.2.1](https://github.com/lesue1/forkgloss/blob/v0.2.1/pyproject.toml), the installed command pointed to `forkgloss:cli` and the wheel contained the interpreter alone. That was the outgoing Codex session's saved progress. It selected `pyproject.toml` and `LICENSE` as evidence.

We carried that checkpoint to the source tree at [dda77fc5](https://github.com/lesue1/forkgloss/blob/dda77fc59d4753a5cbed62b8c4eb100c2208eddd/pyproject.toml), now tagged v0.3.0. The incoming Codex session had fresh conversational context. It received the project path, the location of the installed CLI, and instructions to resume and complete the saved task.

| What the receiver checked | Observed result |
| --- | --- |
| Resume the old checkpoint against the newer tree | `review_evidence`; only `pyproject.toml` was listed. |
| Read the source and installed package metadata | Version `0.3.0`, console entry point `forkgloss_workflow.cli:cli`. |
| Run the installed executable in a separate temporary directory | `Forkgloss 0.3.0`; saving a fresh checkpoint and resuming it returned `ready`, `verified` and an empty changed-files list. |

The receiver corrected the installation paragraph to include the checkpoint workflow. The file check identified what to reopen. The receiver's separate command run established whether the new workflow actually worked in its environment.

## Reproduce the evidence check

Install the [v0.3.0 Python wheel](https://github.com/lesue1/forkgloss/releases/tag/v0.3.0) in a virtual environment first. In an empty temporary directory, run the following commands with Git and Python 3.11+. Both checkouts are disposable.

```sh
git clone --quiet --depth 1 --branch v0.2.1 https://github.com/lesue1/forkgloss.git outgoing
git clone --quiet --depth 1 --branch v0.3.0 https://github.com/lesue1/forkgloss.git incoming
forkgloss save --repo outgoing --goal "Write the current installation paragraph." --summary "The installed command points to forkgloss:cli and includes only the interpreter." --next-step "Check the current package metadata and run an installed command." --file pyproject.toml --file LICENSE
python -c "import shutil; shutil.copytree('outgoing/.forkgloss', 'incoming/.forkgloss')"
forkgloss resume --repo incoming
```

The last command exits 2 and reports `changed_files` as `["pyproject.toml"]`. The original session used exported copies of the same two Git trees and the same v0.3.0 CLI on both.

This was one maintainer-run Codex-to-Codex handoff on this project. The version change was selected in advance, the task was documentation, and there was no comparison group. It does not establish patch-quality gains, time saved, or how a different model would behave.
