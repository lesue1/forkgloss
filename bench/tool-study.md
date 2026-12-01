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

## Binding the input at the host

Use the same 12 model–case combinations, prompts and decoding settings. This time the host binds the input JSON at launch. It offers a zero-argument `evaluate_current_input` tool, so the receiver can ask for a judgment without copying any numbers. Each receipt includes both source file hashes and the input itself. The [follow-up protocol](tool-protocol.md#bound-input-follow-up) was published before collection.

| Receiver | Verified decisions with dynamic inputs | Verified decisions with bound inputs | Empty-argument calls in bound condition | Bound input / output model tokens |
| --- | ---: | ---: | ---: | ---: |
| Qwen | 3/6 | 6/6 | 6 | 1,872 / 102 |
| SmolLM2 | 0/6 | 0/6 | 0 | 1,092 / 150 |

Every Qwen bound receipt matched the original input and handoff file hashes, the input values and the real-iterator judgment. All six separate host controls also matched. SmolLM2 again returned text on every case. This improvement requires a host that already possesses the intended input. Automatic tool use remains model- and runtime-dependent; the six cases do not establish an efficacy rate on other tasks.

```sh
python bench/bound_score.py
python bench/bound_replay.py --server /path/to/llama-server --qwen /path/to/qwen.gguf --smol /path/to/smol.gguf --output new-bound-run.jsonl
python bench/bound_score.py new-bound-run.jsonl
```

[Actual bound calls and receipts](bound-responses.jsonl) · [Paired report](bound-results.json) · [Configure a bound session and verify a receipt](../docs/mcp.md#bind-a-particular-request)
