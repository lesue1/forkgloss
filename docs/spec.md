# Experimental semantics · handoff/0.1

A document represents **one binary decision on a particular input**. Its wire form is a UTF-8 JSON object. The textual syntax currently reuses compact or formatted JSON. The semantic unit is a set of executable candidate predicates, the user's recorded statement, optional repository references and an optional explicit selection. A host can compose multiple documents externally. The format currently does not encode arbitrary natural language, overwrite decisions, or infer a complete set of candidates.

| Field | Contract |
| --- | --- |
| version | Exact string `handoff/0.1`. |
| goal, quote, question | Nonblank text carrying the decision being evaluated, the saved source excerpt and the clarification question. Preserve the original quote. An excerpt is the writer's record; the format does not authenticate an utterance. |
| inputs | Map of 1–32 named inputs. A name or candidate ID matches `[a-z][a-z0-9_]{0,39}`. |
| files | Up to 32 repository-relative paths and their lowercase SHA-256 hashes over exact bytes. Paths use forward-slash components of ASCII letters, digits, dots, underscores or hyphens, excluding empty components, dot and dot-dot. Every listed file is required for this decision. Identical checked bytes establish file identity; they do not establish that a proposed interpretation is complete or correct. |
| candidates | Ordered list of 1–16 objects carrying unique id, human label and Boolean expr. An open decision requires at least two candidates. |
| selection | null for an open question, or a candidate id and nonblank statement in an object. The select command creates a new value from an open decision. Authorization to supply a human clarification belongs to the host. |

Objects use exactly the declared fields. Emit unique JSON member names. Callers loading data from untrusted producers should use a duplicate-detecting wire parser if that distinction matters. The prototype CLIs use their standard runtime parsers; duplicate JSON fields are outside the conformance corpus. Literals and supplied numeric values must be integers from 0 to 2³¹−1. Intermediate arithmetic has the same bound. Exceeding it raises an error. A scalar type can be `nat` or positive `pos`; arrays of natural numbers can be `nats` or nonempty `nats1`. Constraints on the domain must be expressed explicitly by the author.

| Node | Result |
| --- | --- |
| ["lit", n] | Natural number constant |
| ["var", name] | Read scalar input |
| ["sum", name], ["count", name] | Sum or length of a declared array |
| ["add", a, b], ["mul", a, b] | Integer sum or product |
| ["le", a, b] | Boolean result of a ≤ b |

A root expression must be Boolean. Internal nodes may nest to depth 24, counting the root at depth zero. All branches are validated for well-formedness before a decision, including unselected branches. Values of selected branches are evaluated for the given input. Malformed documents or inputs raise errors through the SDKs and cause a nonzero CLI exit.

**Evaluation order.** Validate the document. Verify every declared file and return `review_evidence` if required bytes are missing or changed. Reject invalid supplied fields, then return `need_input` for any missing arguments. With an explicit selection, evaluate its predicate and return `selected`. Otherwise evaluate every listed interpretation. Identical Boolean results yield `agree` and the common value, leaving the decision open. Different results yield `ask`, the supplied question and the complete outcome map. These results describe one specific predicate, not permission to perform a real-world action.

A file is self-contained for its declared task when the receiver also has the pinned repository bytes. The document embeds the source excerpt and all executable rules. The runtime never fetches the previous chat session. A host must authenticate repository state and any clarification separately if required. Entire-file hashes detect every byte change, including harmless edits or line-ending changes. This conservative check may trigger unnecessary reviews.

The `witness` command accepts an ordered list of candidate inputs. It reports the first disagreement, evidence review, or missing argument with its scenario index. If every sample agrees, the result is `no_witness_in_sample`. This is a bounded scan.
