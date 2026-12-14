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

Log the whole `usage` object the Claude API returns, not a summary of it. Its `cache_creation` field splits cache writes into 5-minute and 1-hour writes, and 1-hour writes cost more; without it the script prices every write as a 5-minute write and says so.

The script prices only the Claude API's own field names. Lines that use another provider's names (such as `prompt_tokens` from an OpenAI-style gateway) are skipped with a warning, never counted as zero. If the app calls Claude through a gateway or proxy, check what it logs first, and if it rewrites the usage object, log the original from the response instead.

Model IDs with a date suffix (`claude-haiku-4-5-20251001`) or a Bedrock or Vertex form (`anthropic.claude-sonnet-5-5`, `claude-opus-4-6@20260101`) are matched to the base model's price. Models missing from the prices file are skipped and listed.

`task_id` groups the requests that make up one finished job (one agent run, one ticket, one document). If the app does not log a task id, ask the user how to group requests; per-request cost is misleading for agents, because a cheap request that needs three more turns is not cheap.

If the app does not log usage yet, show the user where to add one line that writes `response.usage` with a task id, and stop there.

## Run

```bash
python3 scripts/usage_report.py usage.jsonl --prices prices.json
```

`prices.json` maps each model to prices per million tokens. Copy the current numbers from the Claude pricing page; the script ships with an example file and warns that it may be out of date. The file also holds the cache-write multipliers (1.25x for 5-minute writes, 2x for 1-hour writes) and, for models that charge more for long prompts (Claude Haiku 5.5 above 100K tokens), a `long_prompt` rate card.

Read the warnings at the top of the output first. If a large share of lines was skipped, fix the log or the prices file before drawing conclusions.

## Read the result

The report shows overall, then for each model:

- cost per task (median and 90th percentile)
- share of spend on fresh input, cache writes, cache reads and output
- cache hit rate: cache reads divided by all input tokens

How to read it:

- **Fresh input is the biggest share and hit rate is low:** caching is off or broken. Run the `cache-check` skill.
- **Cache writes are large compared with reads:** the prefix changes too often, or requests are too far apart for the cache lifetime.
- **Output is the biggest share:** look at reply length and thinking effort before anything else.
- **A few tasks cost far more than the median:** read those runs; they are usually loops that retried, or tools that returned huge results.

Report the three biggest findings in plain words, with the numbers.
