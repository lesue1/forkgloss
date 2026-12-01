# Receiver trial

Compare how an assistant interprets the same handoff when its representation or accompanying observations change. This is an offline generator and scorer. An organizer supplies the receivers and records their verbatim responses.

## Prepare a blind packet

From the repository root:

```sh
python bench/receiver.py prepare trial-out
```

Keep `organizer.json` with the evaluator. Give each receiver one of the six `receiver-N.jsonl` files in a separate workspace, with no source tree, seed, previous answer, or answer key. Send the **complete** `prompt` from each row. Route its response back using `ticket`. A fresh context per ticket avoids learning across cases. The six files rotate each case across six conditions. Each file contains 18 distinct continuations across batch headers, cache expiry, and the numbered-row question derived from a [more-itertools issue](../study/extraction.md). Inputs are constructed. The protocol assumes repository evidence has already been checked.

The formats are precise prose, descriptive JSON, and the same descriptive JSON with executable expressions and an operator guide. Cross each format with the presence or absence of the same two earlier observations. Every condition for a given case shares its excerpt, alternatives, selection, new input, and reference answer. The executable arm tests the extra notation in context. Actual tool execution by a receiver would require a separate condition. None of the historical observations for a given packet is its new input.

Each family has two open agreements (all true and all false), two open disagreements, and two explicit selections (one true and one false). Random seeds change the values, selections where possible, assignment, ticket order and identifiers. All generators and old seeds are public. Private cases and genuinely independent receivers are necessary for an efficacy study.

## Score responses

Put one object per line in `responses.jsonl`. An example of the record shape is:

```json
{"ticket":"<ID from the receiver packet>","attempts":["{\"status\":\"selected\",\"outcomes\":{\"per_batch\":true}}"],"metrics":[{"input_tokens":null,"output_tokens":null,"latency_ms":null,"cost_usd_micros":null}]}
```

List attempts in order, including invalid raw responses. An omitted ticket or empty attempt list scores as missing. Optional metrics have one entry per recorded attempt. Supply observed values only. A metric total is null if an executed attempt has no measurement for that metric. A timeout with a measured provider call can be recorded as an empty response string and its measured usage. Score one session, or omit `--session` to include every assigned case.

```sh
python bench/receiver.py score trial-out/organizer.json responses.jsonl --session 1
python bench/reproduce.py
```

Reports include first and final exact matches, assignments, missing responses, invalid first attempts, retries, raw output bytes and full prompt bytes. `prompt_bytes_if_resent` counts one identical original prompt per observed attempt. Extra chat history, feedback added on retry, hidden system prompts and cached tokens require provider telemetry. The byte fields measure the benchmark strings, not the transport envelopes.

## What happened in the two pilots

One Codex session designed the instrument and answered one packet per version. The organizer and packet hashes were recorded before answering; responses were frozen before opening the key. The receiver saw the per-ticket handoff and continuation together and already knew the shared instructions, generator and source tasks. These are instrument checks with a familiar receiver. Five of the six packets for each design were left unadministered. See the [original answers](pilot-responses.jsonl), [balanced answers](balanced-responses.jsonl), [replay script and receipts](reproduce.py), and [results](results.json).

| Version | First-attempt exact | Selected answers true / false | Retries |
| --- | ---: | ---: | ---: |
| Initial | 12/12 | 0 / 6 | 0 |
| Balanced | 18/18 | 3 / 3 | 0 |

In the balanced pilot each condition answered three different questions. All six scored 3/3. Comparing the **same 18 prompts per condition** across the full prepared design gives the following UTF-8 input totals, including instructions. These are artifact sizes for a counterbalanced design; only one session was administered.

| Representation | Without prior observations | With prior observations |
| --- | ---: | ---: |
| Precise prose | 17,839 | 22,585 |
| Descriptive JSON | 18,037 | 22,783 |
| JSON plus executable rules and guide | 24,973 | 29,719 |

On these short tasks, adding the executable rules increased prompt size and the pilot hit a ceiling in every condition. Token usage and independent per-ticket latency were unavailable. No external model API was called. A stronger next test is a held-out maintenance task with misleading old evidence, separate writers and receivers, and a receiver that can choose when to execute a rule.

## How much does executable notation cost?

Take one candidate rule from the header case. Its prefix tree is `["le",["add",["sum","sizes"],["var","header"]],["var","cap"]]`. The experimental rendering is `sum(sizes) + header <= cap`. Parsing the rendering reconstructs the same tree, including grouping where it can affect intermediate overflow. The Python experiment lives in [infix.py](infix.py). The released handoff file continues to store the tree.

The [notation comparison](notation.py) reuses the frozen balanced prompts. For each executable prompt, change only the expression representation and its reading guide. Keep the original quotation, natural-language descriptions, decision state, input, output instructions and any observations. Decode the resulting prompt and reconstruct the original UTF-8 string. All 36 executable prompts round-tripped. Each cell below sums 18 complete, independently tokenized strings. Every prompt pays for its own instructions.

| Representation | cl100k_base | o200k_base | cl100k_base with observations | o200k_base with observations |
| --- | ---: | ---: | ---: | ---: |
| Precise prose | 3,794 | 3,812 | 5,154 | 5,172 |
| Descriptive JSON | 3,879 | 3,897 | 5,239 | 5,257 |
| JSON with prefix rules | 5,697 | 5,763 | 7,057 | 7,123 |
| JSON with infix rules | 5,217 | 5,253 | 6,577 | 6,613 |

These are text-token counts from [OpenAI tiktoken](https://github.com/openai/tiktoken). The measurements exclude provider message framing and output. The two initial pilot answer files cover the original arms. The later local study below also evaluates infix. One limitation of the frozen tasks is that generated cache inputs vary the TTL while the saved historical quote names ten seconds. The notation comparison preserves both. Training or testing a receiver on a new task requires reviewing the source evidence first.

Verify every prompt-set checksum and byte total offline. To verify token counts too, install the pinned tokenizer in a separate environment. Its first run downloads the public encoding tables. Subsequent runs can reuse the local cache.

```sh
python bench/notation.py --check
python -m pip install tiktoken==0.12.0
python bench/notation.py --tokens --check
```

The [machine-readable results](notation-results.json) include the corpus seed, case counts and per-condition hashes.

## Matched TOON baseline

Serialize the same descriptive handoff, prior observations and continuation input with the [upstream TOON SDK](https://github.com/toon-format/toon) at version 4.4.0. All 45 distinct structured values decoded to the original JSON values. The surrounding task and response instructions stay in English. Each condition covers the same 18 cases as the descriptive JSON baseline. One TOON condition supplies only the encoded data. A second includes a 254-byte reading guide on every ticket so the receiver can start in a fresh context.

| Representation | UTF-8 bytes | o200k_base | UTF-8 bytes with observations | o200k_base with observations |
| --- | ---: | ---: | ---: | ---: |
| Compact JSON | 18,037 | 3,897 | 22,783 | 5,257 |
| TOON | 17,653 | 3,920 | 21,481 | 5,136 |
| TOON plus per-ticket guide | 22,225 | 4,892 | 26,053 | 6,108 |

TOON without a guide used fewer bytes in both settings. Its token count on this vocabulary increased by 23 without observations and decreased by 121 with observations. These cases contain short nested objects and only two prior observations. This size comparison covers short handoffs. The later local study below records receiver answers on the same descriptive TOON prompts. The [complete results](toon-results.json) also include cl100k_base.

```sh
python bench/toon.py --check
npm install --prefix .toon-sdk --no-save --ignore-scripts --no-audit --no-fund @toon-format/toon@4.4.0
python -m pip install tiktoken==0.12.0
python bench/toon.py --sdk .toon-sdk --tokens --check
```

The first command rebuilds the complete prompts from the [archived upstream encodings](toon-segments.json) and checks their hashes without downloading a dependency. The last command reruns the upstream encoder and decoder on every unique value and verifies both tokenizers.

## Two independent local receivers

We gave each local model all 18 prepared cases in each of six formats. These were 216 fresh conversations, all without prior observations. Qwen2.5-0.5B-Instruct Q4_K_M and SmolLM2-360M-Instruct Q8_0 ran on CPU with llama.cpp build 12898. Each received only its prompt. The [registered protocol](local-protocol.md) defines decoding and scoring; the [interactive archive](https://lesue1.github.io/forkgloss/receiver-lab.html) shows each complete prompt, raw response and reference answer.

| Receiver | Strict matches | Responses outside the required schema | Hit output cap | Input / output model tokens |
| --- | ---: | ---: | ---: | ---: |
| Qwen | 0 / 108 | 108 | 2 | 30,819 / 7,839 |
| SmolLM2 | 0 / 108 | 108 | 11 | 32,979 / 4,268 |

Removing a single enclosing Markdown fence recovered zero exact matches in either model. The raw Qwen response to `cache-0` in prose, for instance, used a list of entries for `outcomes`; the contract requires a mapping from candidate IDs to booleans. A response outside the schema gives the consumer no usable typed judgment. Some replies contained relevant words or calculations. This floor prevents ranking the six input forms by reasoning ability. [Qwen responses](qwen-responses.jsonl) · [SmolLM2 responses](smollm2-responses.jsonl) · [Results by family and paired case](local-results.json).

### Same prose, constrained decoding

A [follow-up registered before its first request](response-shape-protocol.md) compares the same 18 prose prompts, holding the task and input text fixed and supplying the same generic response schema to each decoder. The schema exposes the allowed shape and status vocabulary. It never supplies a candidate ID, truth value, or correct status for a specific case.

| Receiver | Valid, free | Valid, constrained | Exact candidate IDs, constrained | Fully correct, constrained | Hit cap, constrained |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen | 0/18 | 18/18 | 8/18 | 0/18 | 0 |
| SmolLM2 | 0/18 | 15/18 | 0/18 | 0/18 | 3 |

The three truncated SmolLM2 replies remained invalid. On the first cache case, Qwen produced both false and true predictions and still reported `agree`. An executable receiver can check that inconsistency. A recorded schema-valid response alone therefore cannot stand in for an exact semantic match. This experiment did not give the models access to the interpreter. [Paired scores](shape-results.json) · [Qwen raw answers](qwen-schema.jsonl) · [SmolLM2 raw answers](smollm2-schema.jsonl).

### Reproduce locally

```sh
python bench/local_score.py
python bench/shape_score.py
python bench/local_receiver.py --receiver qwen --server /path/to/llama-server --model /path/to/qwen.gguf --output trial.jsonl
python bench/local_score.py --receiver qwen trial.jsonl
```

Use [llama.cpp build 12898](https://github.com/ggml-org/llama.cpp/releases/tag/b12898) and the official [Qwen GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) or [SmolLM2 GGUF](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/tree/593b5a2e04c8f3e4ee880263f93e0bd2901ad47f). The runner checks the model checksum, starts a loopback-only subprocess and writes one receipt per response. Add `--constrain-prose` to reproduce the registered decoding follow-up. Use `--resume-from partial.jsonl` with a new output path to resume an interrupted trial. Offline rescoring needs no model or third-party dependency. Generated answers and timing can vary by runtime build and hardware; the committed raw logs are the source for reported numbers.

A [separate native tool-choice replay](tool-study.md) records whether each local receiver called the MCP interpreter on a new preview-width task.
