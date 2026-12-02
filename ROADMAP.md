# Roadmap

| Stage | Deliverable | Evidence or decision criterion |
| --- | --- | --- |
| Available | Open decisions, explicit selection, repository pins, distinguishing examples, local patch drafts and portable Markdown | [Specification](docs/spec.md), [786 cross-runtime cases](results.json), [upstream patch replay](study/patch-results.json) |
| Available | Dynamic and bound-input MCP tools with an offline receipt verifier | [Native tool calls on a real iterator](bench/tool-study.md), including a wrong-width call with a coincidentally correct verdict |
| Available | Installed project checkpoints and project-bound MCP save/resume | [Workspace workflow](docs/workspaces.md): authored progress, explicit file snapshots, preserved decision evidence and revision-checked updates. Installation and replay checks are separate from model efficacy. |
| Measured | Matched prose, compact JSON, executable notation and TOON, including per-prompt reading instructions | [Reproducible sizes by tokenizer](bench/README.md), [252 archived local responses](https://lesue1.github.io/forkgloss/receiver-lab.html) |
| Measured | [Reciprocal local handoffs](next-trial/local-study.md) on three frozen public issues | Twelve model-written notes, six no-note controls, zero gains and one regression |
| Next | Independently collected maintenance decisions with a previously unseen continuation and patch | Test which interpretations writers omit, whether receivers actually invoke tools and whether a correct receipt changes the resulting patch |
| Research | Cross-provider comparison with separately authorized model access | [Prospective protocol](next-trial/protocol.md). Include full writer, receiver, retry and tool costs and report misses alongside successes |
| Broader language | Predicates or domains required by real decisions | Add a construct when an existing rule fails on a supported input and both interpreters can agree on its semantics |
