# Local drafts under unresolved assumptions

Use a local patch to explore an unresolved interpretation before the user replies. A distinguishing acceptance case must travel with that draft. The earlier handoff/0.1 remains open until a separate human decision arrives.

## Run the real example

```sh
python draft.py check examples/stagger/local-draft.json --repo examples/repo
python tests/patch_replay.py
```

The first command returns `awaiting_user` and exits 2. The second requires Git and Python, runs the bundled patch only in a disposable checkout, measures the actual output of the baseline and the draft, and removes the temporary copy. In each arm, 56 finite combinations and one streaming case are checked against that arm's stated semantics. The released source and this draft disagree on whether a fifth row exists for input 0,1,2,3 with offsets 0,-1,1. The original repository's full suite also passes on the patch (929 tests, see study/upstream-suite.txt). Those existing tests did not settle the user's choice.

The public issue leaves open whether to correct docs or change behavior. For this experiment the author chose a downstream draft that changes behavior to follow the first shifted column. The choice belongs to the study; the upstream maintainers have not selected it in this thread. An explanation and patch are preserved in examples/stagger/local-draft.json. The candidate named all_columns represents the behavior of the unmodified release.

## Create and check a draft

```sh
python draft.py create examples/stagger/handoff.json --assume first_column --reason "Explore first-column termination" --input examples/stagger/witness.json --patch examples/stagger/first-column.patch --repo examples/repo > new-draft.json
node draft-check.mjs new-draft.json examples/repo
```

The envelope embeds a still-open handoff, a candidate ID and reason, one input with each candidate's expected Boolean output, and the UTF-8 unified patch with a byte checksum. The create command rejects examples that do not separate any alternatives. It records a patch as text. It does not automatically test or apply arbitrary supplied patches; the bundled example has its own independent executable replay. Its checking digest detects changes to recorded bytes, not authorship.

After obtaining an actual clarification, create a separate decision file using the earlier `handoff.py select` command. To **simulate** both possibilities with the fixture, use tests/draft_workflow.py. A trusted host should accept human selections from its own interaction surface. A local file has no authentication by itself.

```sh
python draft.py check new-draft.json --repo examples/repo --decision selected.json
node draft-check.mjs new-draft.json examples/repo selected.json
```

| Status | Meaning | Exit |
| --- | --- | --- |
| awaiting_user | No matching decision has been supplied, or it is still open. | 2 |
| revise_draft | The recorded human choice differs from the draft hypothesis. | 2 |
| review_evidence | A pinned file in the base checkout changed or is missing. | 2 |
| ready_for_review | The supplied choice matches the hypothesis, the local replay of the predicate agrees with the stored witness, and the base files match. Normal code review and tests still apply. | 0 |
| invalid input | Malformed, corrupt or unrelated input. | 1 |

Run the check against the **base checkout** named in the handoff, then run candidate code in a separate checkout. The CLI is a local preflight; enforcement by a hosting or CI system requires that system to invoke it. It makes no Git merge, push or publication.

## Review the evidence

The [source issue](https://github.com/more-itertools/more-itertools/issues/1357) motivates the ambiguity, and the fixture uses upstream commit 4aeb4338ae1407d8da9723e86da99efeb446f719. The included Python package subset allows an offline replay. Its MIT license is in examples/repo/LICENSE. Other tested issue threads and manual scoring are documented in [the extraction study](../study/extraction.md).

```sh
python tests/conformance.py
python tests/workflow.py
python tests/draft_workflow.py
python tests/patch_replay.py
node tests/demo-smoke.mjs
```
