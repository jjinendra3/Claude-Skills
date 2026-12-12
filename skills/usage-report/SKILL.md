---
name: usage-report
description: Turn logged Claude API usage objects into a cost-per-task report split into fresh input, cache writes, cache reads and output. Use when asked what an agent costs per run, where the tokens go, or whether caching is working.
---

# Usage report

Measure before changing anything. This skill reads the `usage` object that every Claude API response returns and turns it into cost per task.

## Input

A JSON Lines file, one response per line, with at least:

```json
{"task_id": "run-42", "model": "claude-sonnet-5-5", "usage": {"input_tokens": 1200, "output_tokens": 800, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 15000}}
```

`task_id` groups the requests that make up one finished job (one agent run, one ticket, one document). If the app does not log a task id, ask the user how to group requests; per-request cost is misleading for agents, because a cheap request that needs three more turns is not cheap.

If the app does not log usage yet, show the user where to add one line that writes `response.usage` with a task id, and stop there.

## Run

```bash
python3 scripts/usage_report.py usage.jsonl --prices prices.json
```

`prices.json` maps each model to prices per million tokens. Copy the current numbers from the Claude pricing page; the script ships with an example file and warns that it may be out of date.

## Read the result

The report shows, per model and overall:

- cost per task (median and 90th percentile)
- share of spend on fresh input, cache writes, cache reads and output
- cache hit rate: cache reads divided by all input tokens

How to read it:

- **Fresh input is the biggest share and hit rate is low:** caching is off or broken. Run the `cache-check` skill.
- **Cache writes are large compared with reads:** the prefix changes too often, or requests are too far apart for the cache lifetime.
- **Output is the biggest share:** look at reply length and thinking effort before anything else.
- **A few tasks cost far more than the median:** read those runs; they are usually loops that retried, or tools that returned huge results.

Report the three biggest findings in plain words, with the numbers.
