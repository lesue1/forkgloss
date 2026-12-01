# Follow-up: distinguish response shape from task understanding

After the first Qwen run produced 108 answers outside the strict response contract, freeze a follow-up before sending any constrained trial. The new intervention changes decoding. Keep the 18 original precise-prose prompts exactly as received by each model. Supply no demonstrations, repairs, reference answers or candidate IDs in the decoding constraint. Test the same two local models, hardware setup, chat templates, context size, temperature, seed, generation cap and one-attempt policy as the original study. For each model take the prose tickets in the same relative order as in its original run. Compare each new answer with that model's original answer on the same case.

Use the following llama.cpp `response_format` with JSON Schema. The schema constrains the status vocabulary, the top-level fields, and the Boolean type of the outcome values. The model supplies the candidate names, number of outcomes, status and truth values. The contract permits an empty outcome map syntactically. The scorer requires the exact applicable names and values on every case.

```json
{"type":"json_schema","json_schema":{"name":"handoff_judgment","schema":{"type":"object","properties":{"status":{"type":"string","enum":["agree","ask","selected"]},"outcomes":{"type":"object","additionalProperties":{"type":"boolean"}}},"required":["status","outcomes"],"additionalProperties":false}}}
```

Report validity, exact correctness, length stops, newly correct cases, regressions, cases with the exact candidate ID set and token totals. Preserve every raw answer with its stop reason. This constrained condition tests a response interface and applies only to the prose baseline. A valid output can still give the wrong decision.
