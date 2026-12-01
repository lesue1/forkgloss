# What did one model's handoff add for another?

Each local model wrote a handoff for the other using three frozen public more-itertools issue threads. The writer never saw the continuation or options. The receiver saw the verbatim handoff and a forced-choice question, with no original thread. A paired control presented the same question and options to the same receiver with no note. Each request started fresh. [Registered protocol](local-protocol.md) · [Questions and keys](cases.json) · [Upstream source identities](../study/source-manifest.json)

| Writer → receiver | No note | Prose requested | Four-field JSON requested | Gained / lost vs no note, prose | Gained / lost vs no note, JSON |
| --- | ---: | ---: | ---: | ---: | ---: |
| SmolLM2 → Qwen | 2/3 | 1/3 | 2/3 | 0 / 1 | 0 / 0 |
| Qwen → SmolLM2 | 0/3 | 0/3 | 0/3 | 0 / 0 | 0 / 0 |

There were 12 writer completions, 12 receiver completions with notes and 6 no-note controls. All 18 receivers returned a valid option using the same decoding constraint. No transferred note converted an incorrect control answer into a correct one. Qwen lost one previously correct answer on the empty-input replacement issue after reading SmolLM2's prose. These three issues give little power to rank formats; the question wording and prior domain knowledge can also make a no-note answer correct.

Only five of the 12 notes met the 55-word limit. None of the six requests for a JSON object yielded all four required string fields. Every note still reached the other model verbatim. “JSON requested” describes the writer instruction. It does not assert a successful encoding.

| Recipient condition | Writer input / output tokens | Receiver input / output tokens |
| --- | ---: | ---: |
| SmolLM2 prose → Qwen | 1,366 / 349 | 649 / 24 |
| SmolLM2 JSON requested → Qwen | 1,429 / 150 | 462 / 23 |
| Qwen prose → SmolLM2 | 1,254 / 311 | 686 / 17 |
| Qwen JSON requested → SmolLM2 | 1,305 / 370 | 759 / 12 |
| Qwen, no note | — | 341 / 23 |
| SmolLM2, no note | — | 382 / 12 |

Token counts come from each model's own runtime. [Full report](local-results.json) includes elapsed local request time, capped completions, format compliance and correctness by issue. All models ran on CPU, without provider API calls.

## Replay and inspect

```sh
python next-trial/local_score.py
python next-trial/local_transfer.py fetch thread-snapshots
python next-trial/local_score.py --sources thread-snapshots
python next-trial/local_transfer.py run --sources thread-snapshots --server /path/to/llama-server --qwen /path/to/qwen.gguf --smol /path/to/smol.gguf --output private-run.jsonl
python next-trial/local_score.py private-run.jsonl --sources thread-snapshots
python next-trial/publish_transfer.py private-run.jsonl thread-snapshots public-run.jsonl
```

The [published log](local-responses.jsonl) contains every receiver answer, the exact transfer hashes and eight of the twelve writer notes. The other four notes repeat portions of upstream issue text. Their note hashes and writer metrics are published. The local run validated all 12 handoff texts against their sender and receiver prompt receipts before applying the [publication filter](publish_transfer.py). With the public log alone, those four writer metrics and receiver prompts cannot be independently reconstructed in full. The original unfiltered log SHA-256 was `153efdc1a5dcea90acbe91aac9906eca15847e285c755b8a15430b57e763f5e2`.

The fetch command uses the public GitHub API and checks each original body and comment against its frozen SHA-256. The two model snapshots and llama.cpp build are documented in the [receiver benchmark](../bench/README.md#reproduce-locally).
