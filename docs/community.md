# Try Forkgloss on a decision from your own project

Can a second coding assistant tell when two plausible readings of a requirement will produce different software? In the [witness lab](https://lesue1.github.io/forkgloss/witness-lab.html), try a cache entry whose age equals its time to live. Removing a single observation can leave two interpretations indistinguishable. The strongest contribution would be a case from another codebase where the choice affects a real patch.

## Bring a held-out case

1. Choose a maintenance decision you can share. Record the original context that the writer would have seen. Separately record the later question, the input, the expected observable result and why it matters to a patch. Mark the boundary between the writer's context, the receiver's question and the scoring key. Keep a runnable regression test if one exists.
2. Put these materials in one private file outside the checkout. Markdown, JSON or an archive works. Seal the exact file before running a model. From the Forkgloss checkout, run the command below. Keep the original file and the binary opening. The command creates a fresh opening and prints a single public receipt.

   ```sh
   python next-trial/case_commit.py seal ../my-case.md ../my-case.opening
   ```

3. [Open a case issue](https://github.com/lesue1/forkgloss/issues/new?title=Held-out%20handoff%20case). Include the receipt, a short public description of the domain and the comparison you intend to run. Leave the held-out material and opening on your machine. The issue records when the public commitment appeared.
4. For a paired run, give the writer only the original context. Give a fresh receiver the saved handoff and later question. Give a second fresh session of the same receiver the same question without the handoff. Record both answers before revealing the key. For an executable handoff, also record the tool arguments, returned result and whether the patch actually passed the regression test.
5. Once both answers are recorded, share the redistributable case and its opening. A reviewer copies the public receipt from the original issue into the last argument below. A matching file prints `verified` and exits 0. A mismatch exits 2. Malformed material exits 1.

   ```sh
   python next-trial/case_commit.py verify ../my-case.md ../my-case.opening fgcase1:REPLACE_WITH_PUBLISHED_DIGEST
   ```

The receipt is `fgcase1:` followed by the lowercase HMAC-SHA-256 of the domain tag `forkgloss/held-out-case/v1`, one zero byte, and the original file bytes, using the random 32-byte opening as the key. A change of line endings changes the result. Keep the same archive bytes if you use an archive. Anyone holding the revealed file and opening can check the match. Assess who saw the answer key and whether the expected answer is correct separately. [Source and standard-library implementation](../next-trial/case_commit.py)

## Community launch plan

| Venue | First thing to try | What to ask a developer to inspect |
| --- | --- | --- |
| Show HN | Submit the [witness lab](https://lesue1.github.io/forkgloss/witness-lab.html) when a maintainer is available for the discussion. | Write the title, post and replies personally. Describe the cache boundary that exposed a disagreement and link the commands used to reproduce it. [Show HN guidelines](https://news.ycombinator.com/showhn.html) · [HN posting guidelines](https://news.ycombinator.com/newsguidelines.html) |
| Reddit | Select one local-model or developer-tools community whose current rules permit project reports. Use its project thread if it designates one. | Disclose the project affiliation and show one real model mistake with the input that exposes it. Invite an independent reproduction. [Reddit guidelines](https://support.reddithelp.com/hc/en-us/articles/360043504051-Spam) |
| X | Link directly to an original experiment or runnable demo. | Give readers one concrete failure they can check. Ask for a similar case from a different project. |
| GitHub | Keep the public receipt in the [case issue](https://github.com/lesue1/forkgloss/issues/new?title=Held-out%20handoff%20case). | Record the first independently supplied case, then a replay by a second contributor. Link the original prediction, revealed test and patch outcome in the issue. |

**Reddit draft for a community that permits project reports**

> I help maintain Forkgloss. We tested a coding-assistant handoff on six inputs to the same preview-width decision. In one tool call Qwen2.5-0.5B copied width 1 as 5. Both widths happened to produce the same verdict. When the host supplied the input file directly, Qwen got six verifiable judgments, up from three. SmolLM2 called the tool zero times in either configuration. Has anyone seen a tool benchmark count a correct answer when the arguments were wrong? The [raw calls and scoring logic](https://github.com/lesue1/forkgloss/blob/main/bench/tool-study.md) are public.

**X draft**

> A coding assistant copied width 1 as 5 and still got the right verdict. We caught it by checking the tool arguments. Have a similar handoff bug from your own repo? Here are all six inputs and the actual calls. https://github.com/lesue1/forkgloss/blob/main/bench/tool-study.md

If readers ask whether a structured note generally helps, the closest direct test so far is the [reciprocal three-issue pilot](../next-trial/local-study.md). Twelve notes produced zero gains and one regression relative to no-note controls. Trials of other models, languages or codebases need their own evidence.
