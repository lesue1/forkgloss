# Design decisions

| Decision | Rationale | Open question |
| --- | --- | --- |
| The sender can go offline | A receiver can operate using a handoff file and a checkout of the same repository. | Which decisions cannot be recovered from either artifact? |
| Encode a set of candidate predicates in JSON | One reader can replay alternative meanings on the same input. Python and JavaScript can ingest the same document. | How often does a writer omit an important alternative? |
| Compare the result for the current input | A receiver can continue on an example even if its global interpretation remains open. | What examples warrant an immediate clarification? |
| Allow a local draft under an assumption | A patch can be reviewed alongside the hypothesis and a witness. A separate human decision resolves that hypothesis. | How useful is the witness on independent real maintenance tasks? |
| Offer Markdown export | Assistants that read ordinary text can use the same handoff. The portable option also carries the recoverable JSON. | What is the cost of shipping executable evidence alongside prose? |

The prototype uses whole-file digests, bounded natural-number expressions and hand-authored candidate interpretations. The public data and local studies are described in the [project README](../README.md). Distinguishing inputs have prior art in [program synthesis](https://www.microsoft.com/en-us/research/wp-content/uploads/2017/10/program_synthesis_now.pdf).

## 2026-12-01 · Select a replayable set of observations

An open handoff may carry up to sixteen candidates. The first disagreeing Boolean observation can leave several candidates with the same prediction. Add an optional batch operation that reports coverage of candidate pairs and preserves ambiguity outside the sample. Keep the existing single-witness command and wire format. A scan checks pinned files once per invocation against a stable checkout.

## 2026-12-01 · Test readable arithmetic before changing the wire format

The same rule tree can render as prefix arrays or ordinary arithmetic. Both carry the candidate descriptions and reading guide in the [paired prompt experiment](../bench/README.md#how-much-does-executable-notation-cost). Infix reduced measured text tokens on this corpus and precise prose remained shorter. Keep the infix parser experimental until independent receivers show a practical benefit. Keep both the prompt receipts and the original pilot answers for comparison.

## 2026-12-01 · Keep output validity and semantic accuracy separate

Two independent small CPU receivers exposed an output-contract failure across all six unconstrained input formats. A registered follow-up improved structural validity to 33/36 with identical prose prompts. All 36 constrained answers still differed from the case reference. Retain separate validity, exact candidate ID and full semantic counts, and make every raw answer inspectable. The next efficacy study should record actual tool calls and observed behavior on a fresh maintenance task. [Local receiver evidence](../bench/README.md#two-independent-local-receivers)

## 2026-12-01 · Add native strict comparison in handoff/0.2

The public cache example allows any age up to 2³¹−1. The old encoding of a strict boundary added one to the age and overflowed at that input. Add `lt` to the two runtimes, with an explicit document version, and use it in the current cache handoff. The 0.1 fixture and its historical token and witness measurements remain replayable. The conformance suite now includes strict and inclusive behavior at the integer limit.

## 2026-12-01 · Let a host bind the request a receiver evaluates

The dynamic MCP pilot recorded a correct-looking verdict for the wrong width. Add an optional host-bound input snapshot, return the exact file hashes and support offline receipt verification. Keep dynamic input evaluation for exploration. In the registered follow-up, verified Qwen results changed from 3/6 to 6/6 on the same six cases. SmolLM2 still made zero calls. [Raw calls, limitations and paired results](../bench/tool-study.md#binding-the-input-at-the-host)

## 2026-12-01 · Keep a no-note control for cross-model transfers

The new local writer-to-receiver trial found two correct Qwen answers with no note. None of the twelve actual handoffs repaired an incorrect control answer. Treat a correct final answer as a handoff gain only when the paired no-note control missed it. Evaluate future cases with an independently chosen continuation and a patch-level outcome. [Paired results](../next-trial/local-study.md)

## Freeze the text validation rules across SDKs

Python and JavaScript disagreed on six single-character requirements under their runtime trim rules. The validation profile now rejects fields made entirely of the protocol's blank characters and rejects isolated UTF-16 surrogates. Valid strings pass through unchanged. The Unicode suite covers quote, label, clarification, goal, question, draft reason and patch text. [Wire profile](spec.md) · [Regression corpus](../tests/text_interop.py)

## 2026-12-02 · Package a project handoff without changing decision semantics

The installed Python SDK previously omitted the note, draft and MCP implementations. Include these under a namespaced workflow package and add a project-bound save/resume adapter. Keep task progress as authored text alongside an optional existing decision, rather than expanding the predicate language to encode an entire conversation.

A checkpoint snapshots only the files named by its writer. The attached decision keeps the hashes of the evidence from which its rules were authored; a newer task snapshot must not silently repin those hashes. Resume checks both layers against the current checkout. Its `ready` state describes consistency, not the truth of a summary or authority to apply a patch.

An update supplies the last observed checkpoint revision. This makes a concurrent writer's change visible instead of silently replacing it. Workspace tools bind one project at startup and reread its checkpoint on each call. Existing handoff-bound and input-bound MCP sessions retain their startup snapshot semantics. [Workflow and client setup](workspaces.md)
