<p align="left"><img src="docs/assets/forkgloss.png" width="332" alt="Forkgloss"></p>

# Forkgloss

Hand a coding task from one assistant to another with a record of what changed. Forkgloss saves the goal, the next step and the files a conclusion depends on. When a requirement still has two plausible meanings, both can travel with a runnable example that tells the next assistant when to ask.

**[Try a handoff in your browser](https://lesue1.github.io/forkgloss/checkpoint.html)** · [Install for Claude Code or Codex](docs/workspaces.md#connect-claude-code-or-codex) · [中文指南](docs/zh.md)

Suppose the outgoing assistant leaves this note: “The client retries three times. Update the example in the user guide.” What should the next assistant write?

| When the next assistant resumes | Forkgloss reports | What to do |
| --- | --- | --- |
| The saved `settings.toml` still matches | `ready` | Continue with the guide. |
| Someone changed `max_retries` from 3 to 1 | `review_evidence`, naming `settings.toml` | Reopen the file before documenting the default. |

Reproduce both results with Python 3.11+ in a temporary sample project. This runs the real CLI locally and needs no installation or API key.

```sh
git clone https://github.com/lesue1/forkgloss.git
cd forkgloss
python examples/checkpoint_walkthrough.py
```

We also tried it on Forkgloss's own release. A fresh Codex session inherited an accurate note about v0.2.1, caught that the Python package had changed, and ran the new installed command before writing the instructions. [Read the handoff and reproduce the file check](docs/checkpoint-takeover.md).

Tried this in your project? [Report what happened](https://github.com/lesue1/forkgloss/issues/new?title=Checkpoint%20field%20report). Tell us what changed, what Forkgloss flagged or missed, and whether that affected what you did next. Please omit private code, paths and chat transcripts.

## Pass an open question to the next assistant

Suppose a user says to include a two-byte header in a ten-byte limit. One four-byte record fits either way. Send **two** four-byte records and the meaning of “header” matters.

| Input | One header per batch | One header per record | What the receiver sees |
| --- | --- | --- | --- |
| One 4-byte record | 6 bytes, fits | 6 bytes, fits | `agree` for this input |
| Two 4-byte records | 10 bytes, fits | 12 bytes, too large | `ask`, with the question and both results |

[Try a cache boundary](https://lesue1.github.io/forkgloss/witness-lab.html) · [Replay a real code patch](https://lesue1.github.io/forkgloss/draft-review.html) · [Compare actual model replies](https://lesue1.github.io/forkgloss/receiver-lab.html) · [Budget handoff](https://lesue1.github.io/forkgloss/offline-handoff.html)

## Save work and switch assistants

Install the [v0.3.1 Python wheel](https://github.com/lesue1/forkgloss/releases/tag/v0.3.1) in a virtual environment. The core CLI runs offline after installation.

```sh
python -m pip install https://github.com/lesue1/forkgloss/releases/download/v0.3.1/forkgloss-0.3.1-py3-none-any.whl
```

In your own project, choose the files your progress note relies on. For a project with a `README.md`, try these commands:

```sh
forkgloss save --repo . --goal "Finish the project setup" --summary "The instructions are drafted; the fresh-install check is pending." --next-step "Test the documented installation." --file README.md
forkgloss resume --repo . --format markdown
```

The checkpoint is saved in `.forkgloss/checkpoint.json`. A changed file produces `review_evidence`; an intact snapshot produces `ready`, while an attached unresolved decision stays unresolved. Each update must include the `revision` returned by `resume` as `--expected-revision`, so another assistant's progress cannot be silently overwritten.

For Claude Code or Codex, install the optional local MCP adapter with `python -m pip install ".[mcp]"` from the Forkgloss checkout. `forkgloss setup --repo /path/to/project --client claude` or `--client codex` prints the matching configuration. Once connected, ask the assistant to call `resume_checkpoint` when taking over and `save_checkpoint` before handing off. [Full setup, Windows commands and result meanings](docs/workspaces.md)

This saves authored task context and checks declared file hashes. It does not transfer a whole conversation, find all ambiguities automatically, or establish that the next assistant will produce a better patch. The evaluation evidence below remains separate from this workflow.

## Run it in a minute

To find an input that distinguishes the header rules above, run the Python reference implementation from the Forkgloss checkout.

```sh
python handoff.py witness examples/headers.handoff.json examples/scenarios.json --repo examples/repo
```

The command selects the second input and returns `"status": "ask"`. Run the independent JavaScript implementation with Node 18 or later:

```sh
node cli.mjs examples/headers.handoff.json examples/changed.json examples/repo
```

To try the browser demo, open [offline-handoff.html](offline-handoff.html) from your checkout. Switch from one passenger to two to see the interpretations diverge. A second [interactive replay](draft-review.html) shows an actual code patch and the input that distinguishes four output rows from five.

To give a coding assistant the same interpreter, configure the [local MCP server](docs/mcp.md). Bind a project for save/resume, or bind one handoff and checkout for read-only evaluation and distinguishing examples.

## Use Forkgloss in another project

Released interpreter wheels and npm archives are available from [GitHub Releases](https://github.com/lesue1/forkgloss/releases). Both core SDKs have zero runtime dependencies. The checkpoint workflow above requires Python package 0.3.0 or newer; a 0.2.1 archive provides the interpreter only. To install the current Python package from a local checkout, run this in your application's virtual environment.

```sh
python -m pip install /path/to/forkgloss
```

```python
from forkgloss import evaluate

result = evaluate(handoff, {"sizes": [4, 4], "header": 2, "cap": 10}, repo_path)
```

Here `handoff` is the parsed [header example](examples/headers.handoff.json) and `repo_path` points to its [evidence checkout](examples/repo). The result is `ask` with one true and one false prediction. Use `forkgloss run HANDOFF.json INPUT.json --repo REPO` from a shell.

For Node 18+, run `npm pack` in the Forkgloss checkout. In your own JavaScript project, run `npm install /path/to/forkgloss-0.3.1.tgz`. Both SDKs install from source without a package registry release. The project checkpoint and MCP workflow is included in the Python package; the JavaScript package remains the decision interpreter.

```js
import { evaluateRepository } from 'forkgloss/repository';

const result = evaluateRepository(handoff, {sizes: [4, 4], header: 2, cap: 10}, repoPath);
```

The `forkgloss` JavaScript export also runs in a browser or bundler. It accepts observed file digests from the caller. The `forkgloss/repository` export reads the files in Node. The [package smoke test](tests/sdk_install.py) builds and installs both archives into a fresh consumer and exercises both programmatic and CLI entry points before and after an evidence file changes.

## Which examples should travel with a handoff?

A ten-second cache can expire at the boundary, just after it, or ten seconds after the last read. One yes/no test can separate at most two groups. Forkgloss can inspect a supplied sample, choose examples that expose its distinct behaviors and list candidates that still look identical.

```sh
python handoff.py distinguish examples/cache.handoff.json examples/cache.scenarios.json --repo .
node cli.mjs distinguish examples/cache.handoff.json examples/cache.scenarios.json .
```

| What the receiver gets in this authored example | Inputs sent | Candidate pairs separated | Handoff + inputs, UTF-8 bytes |
| --- | ---: | ---: | ---: |
| All supplied observations | 4 | 3/3 | 871 |
| First disagreement | 1 | 2/3 | 784 |
| Selected witnesses | 2 | 3/3 | 813 |

The 0.2 cache fixture uses a native strict comparison and can evaluate the maximum allowed age, 2,147,483,647. The receiver can replay the two inputs on the same handoff. Both files use compact JSON for this measurement. The byte counts exclude the optional diagnostic report. [Reproduce the comparison](study/witness_coverage.py) or [try removing an observation](https://lesue1.github.io/forkgloss/witness-lab.html).

## Hand off real work

- **Share a note.** Paste [the sample handoff](examples/stagger/handoff-note.md) into your coding assistant with the matching checkout. Generate your own note with the command below. Add `--portable` to embed a recoverable JSON record.
- **Check the evidence.** The receiver verifies the content hashes of the declared repository files. A changed file yields `review_evidence` with the paths to inspect.
- **Draft under an assumption.** Attach the hypothesis, a discriminating test input and the patch to a local draft. A later user decision can send it to code review or back for revision. [Draft workflow](docs/drafts.md)

```sh
python export_note.py write examples/stagger/local-draft.json --repo examples/repo -o handoff.md
```

### Verify a portable note before resuming

```sh
python export_note.py write examples/stagger/local-draft.json --portable --repo examples/repo -o portable.md
python export_note.py inspect portable.md --repo examples/repo
python export_note.py recover portable.md --require-body --repo examples/repo -o recovered.json
```

New notes bind the readable Markdown and embedded JSON with a checksum. If only the readable quote changes, inspection reports `body: changed` and recovery stops. The report separately lists changed repository files. Old portable notes remain readable; their Markdown is reported as `unverified_legacy`. [Portable note format and exit codes](docs/spec.md#portable-markdown)

## What is implemented

The experimental format represents a binary decision over bounded integer inputs. Authors supply the alternatives and their executable predicates. If an important interpretation is missing, evaluation can report agreement too readily.

```mermaid
flowchart TD
    A["Handoff + checkout"] --> B{Evidence matches?}
    B -->|No| C[Review changed files]
    B -->|Yes| D{Inputs complete?}
    D -->|No| E[Request missing fields]
    D -->|Yes| F{Explicit choice?}
    F -->|Yes| G[Evaluate chosen rule]
    F -->|No| H{Predictions agree?}
    H -->|Yes| I[Report shared result]
    H -->|No| J[Ask with counterexample]
```

The [spec](docs/spec.md) defines the operations and outcomes. [Python](forkgloss.py) and [JavaScript](handoff.mjs) implement the same semantics. [中文指南](docs/zh.md) includes a quick start.

## Evidence

Run all offline checks from a fresh checkout with Python, Node and Git installed.

```sh
python verify.py
```

- The two interpreters match the expected results on [786 deterministic cases](results.json). A separate suite checks [308 Unicode field cases](tests/text_interop.py), including preservation of Chinese text, emoji sequences and combining marks.
- [An upstream issue replay](study/patch-results.json) compares the original code and a local draft on 57 cases each. The differing fifth row is visible in both the returned arrays and the demo.
- [A three-thread extraction study](study/extraction.md) documents where one writer lost details. [A separate analysis](evidence/opencheckpoint/report.md) recomputes results from previously published OpenCheckpoint data. A prospective cross-provider study is [specified but unrun](next-trial/protocol.md).

The [offline receiver trial](bench/README.md) lets an organizer compare six conditions with separate receiver packets and scoring keys. The balanced pilot reached 18/18 across all formats. The executable format used more prompt bytes on these short tasks. Both pilot answer logs can be rescored with `python bench/reproduce.py`.

A [notation experiment](bench/README.md#how-much-does-executable-notation-cost) rewrites the same rules as ordinary arithmetic. Across 18 matched prompts without observations, the prefix form used 5,763 text tokens with o200k_base, infix used 5,253, and precise prose used 3,812. All 36 conversions, including prompts with observations, reconstructed the original prompts exactly. The later local receiver trial below includes all three forms. The test suite runs locally.

The [official TOON codec comparison](bench/README.md#matched-toon-baseline) uses the same descriptive handoffs as compact JSON. With o200k_base, TOON used 23 more tokens across 18 prompts without observations and 121 fewer with observations. The report includes the extra cost of introducing the format in every prompt.

Two small local models each answered the same 18 cases in six formats. All 216 raw responses fell outside the required output schema. The [receiver lab](https://lesue1.github.io/forkgloss/receiver-lab.html) lets you compare the replies, prompts and expected answers and inspect the effect of constraining the decoder. [Study protocol, logs and offline scorer](bench/README.md#two-independent-local-receivers)

In a [separate tool-choice replay](bench/tool-study.md), Qwen generated six MCP evaluations and delivered three correct judgments on the exact requested inputs. One more call returned the expected judgment for the wrong width. When the host [bound the input file](docs/mcp.md#bind-a-particular-request), Qwen obtained six correct, verifiable receipts in six cases. SmolLM2 generated no calls in either configuration. Direct host evaluation matched both actual more-itertools implementations on all six inputs.

A [reciprocal writer–receiver pilot](next-trial/local-study.md) sent 12 actual model-written notes to the other model on three frozen issue threads. Compared with the same receiver answering without a note, none improved the answer and one changed a correct answer to a wrong one.

## Contributing and license

A good first contribution is a small pair of plausible requirements that agree on the old input and disagree on a new one. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md).

Original code and documentation are available under the [MIT license](LICENSE). The more-itertools fixture retains its [own MIT notice](examples/repo/LICENSE). The OpenCheckpoint data retain their [upstream license](evidence/opencheckpoint/LICENSE) and [attribution](evidence/opencheckpoint/NOTICE).
