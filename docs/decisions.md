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
