# Contributing to Forkgloss

For a behavioral change, include the original statement, two competing interpretations and the smallest input that separates them. Give the expected outcome for each. A real issue or redistributable synthetic case works well. Remove private transcripts and credentials before sharing examples.

To change the language, update docs/spec.md, both interpreters and the shared conformance cases. A draft-only change can be tested in the draft workflow suite. Run `python verify.py` before submitting a pull request. The runner requires Python 3.11+, Node 18+ and Git.

When reporting experiment results, state the input data, model and direction when relevant, sample count, failures and accounting method. Use the ordinary-text and workspace-only baselines where appropriate. Keep observations from replayed public records separate from newly executed trials.

To contribute a decision from your own project while keeping its continuation hidden from receivers, [seal a case, run a no-note control and reveal it for replay](docs/community.md#bring-a-held-out-case). Python's standard library is sufficient.
