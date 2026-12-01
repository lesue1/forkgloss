# Can the receiver route a real handoff to its interpreter?

“Pad the preview to the requested width” can mean keep extra cells or trim them. Both implementations produce five cells for three input cells at width five. At length six for width five, the minimum-width implementation produces six cells and the exact-width implementation produces five. This is an authored requirement over real code in the bundled more-itertools 11.2.1 checkout.

The host discovered `evaluate_handoff` through the [Forkgloss MCP server](../docs/mcp.md) and offered that function definition to each model's local chat runtime. Each model received the same six user messages twice, once with the function available and once without it. The host forwarded generated arguments unchanged. The endpoint was the judgment the host could relay. There was no final model paraphrase. [Registered design](tool-protocol.md) · [Handoff](../examples/padded.handoff.json)

| Receiver and condition | Cases | Generated calls | Successful MCP results | Exact input and judgment, or exact direct answer | Model input / output tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen, text only | 6 | 0 | 0 | 0 | 1,026 / 374 |
| Qwen, tool offered | 6 | 6 | 4 | 3 | 2,016 / 213 |
| SmolLM2, text only | 6 | 0 | 0 | 0 | 1,092 / 150 |
| SmolLM2, tool offered | 6 | 0 | 0 | 0 | 1,092 / 150 |

Qwen submitted the exact target inputs on three cases, including length six at width five. In a fourth call it changed width one to five. Both inputs happened to produce the same judgment, so scoring only the returned judgment would have overstated reliable handoffs. Two requests added unknown fields and the interpreter rejected them. SmolLM2's local runtime returned text with the same recorded input-token counts in both conditions. The evidence supports a tool offer by the host. It does not establish that this particular chat template exposed the tool effectively to the model.

The host also called MCP directly with each original input. All six controls matched the result obtained by consuming the real `padded` iterator and its `islice`-capped counterpart. Those controls are separate from the 24 model completions. The two small quantized models and six cases support a routing demonstration, not a provider ranking or a general estimate of correctness.

```sh
python bench/tool_score.py
# To collect a new log, run with the environment containing mcp==2.3.0.
python bench/tool_replay.py --server /path/to/llama-server --qwen /path/to/qwen.gguf --smol /path/to/smol.gguf --output new-tool-run.jsonl
python bench/tool_score.py new-tool-run.jsonl
```

The [raw log](tool-responses.jsonl) contains the actual tool descriptor, model outputs, generated arguments, input and output token counts, MCP results and host controls. The [checked report](tool-results.json) replays tool results against the bundled checkout. Model versions and checksums are listed in the [local setup](README.md#reproduce-locally).
