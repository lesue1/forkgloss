# Outgoing assistant's handoffs

**#1357** — With `stagger(range(4), offsets=(0, -1, 1), longest=True)`, iteration continues past `(3, 2, None)` and yields `(None, 3, None)`. The documentation implies it should stop when the first column reaches 3. The default offset order hides the discrepancy. The thread leaves open whether to change the stopping rule or clarify the docs.

**#1268** — With `seekable(maxlen=0)`, `elements()` should stay empty while `peek()` and `bool()` preserve the next item for iteration. Both previously lost that item. Merged PR #1294 fixed both cases. The reporter confirmed all 931 local tests and six CI jobs passed. PR #1298 tracks a separate performance cleanup.

**#1336** — On empty input with `window_size > 1`, `replace()` passes a padding `None` to the predicate and emits either `None` or a replacement. Size 1 correctly yields nothing. Reproduced on 11.1.0 and master. `locate()` passes `fillvalue=_marker` to `windowed()`. Two earlier proposals for that fix, #1186 and #1189, were closed. No resolution was reported.
