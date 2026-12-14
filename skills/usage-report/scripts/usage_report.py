#!/usr/bin/env python3
"""Cost per task from logged Claude API usage objects.

Usage: python3 usage_report.py usage.jsonl --prices prices.json
Each input line: {"task_id": ..., "model": ..., "usage": {...}}
`usage` is the object the Claude Messages API returns. Standard library only.
"""
import argparse
import json
import re
import statistics
import sys
from collections import defaultdict

PER_MTOK = 1_000_000
TOKEN_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
# Field names other providers use. These are never priced: their meaning differs
# (for example, prompt_tokens usually already includes cached tokens).
FOREIGN_KEYS = ("prompt_tokens", "completion_tokens", "total_tokens", "promptTokenCount", "inputTokens")
PARTS = ("fresh_input", "cache_write", "cache_read", "output")


def load_prices(path):
    with open(path) as f:
        data = json.load(f)
    return (
        data["models"],
        data.get("cache_write_multiplier_5m", 1.25),
        data.get("cache_write_multiplier_1h", 2.0),
    )


def normalize_model(model, prices):
    """Match dated, Bedrock and Vertex style IDs to a price entry.

    claude-haiku-4-5-20251001 -> claude-haiku-4-5
    anthropic.claude-sonnet-5-5 or us.anthropic.claude-sonnet-5-5-v1:0 -> claude-sonnet-5-5
    claude-opus-4-6@20260101 -> claude-opus-4-6
    """
    if model in prices:
        return model
    m = model.split("@")[0]
    m = re.sub(r"^(?:[a-z]{2,4}\.)?anthropic\.", "", m)
    m = re.sub(r"-v\d+(?::\d+)?$", "", m)
    m = re.sub(r"-\d{8}$", "", m)
    return m if m in prices else None


def rate_card(price, prompt_tokens):
    """Pick the price card for this request. Some models (Claude Haiku 5.5) charge
    more for every token of a request whose prompt is longer than a threshold."""
    long = price.get("long_prompt")
    if long and prompt_tokens > long["threshold_tokens"]:
        return long
    return price


def cost_parts(usage, price, mult_5m, mult_1h):
    fresh_t = usage.get("input_tokens", 0) or 0
    write_t = usage.get("cache_creation_input_tokens", 0) or 0
    read_t = usage.get("cache_read_input_tokens", 0) or 0
    out_t = usage.get("output_tokens", 0) or 0

    card = rate_card(price, fresh_t + write_t + read_t)
    inp = card["input"]

    # Split cache writes by lifetime when the API reported it; 1-hour writes cost more.
    breakdown = usage.get("cache_creation") or {}
    w1h = breakdown.get("ephemeral_1h_input_tokens", 0) or 0
    w5m = breakdown.get("ephemeral_5m_input_tokens")
    has_split = w5m is not None or "ephemeral_1h_input_tokens" in breakdown
    if w5m is None:
        w5m = max(write_t - w1h, 0)

    return {
        "fresh_input": fresh_t * inp / PER_MTOK,
        "cache_write": (w5m * inp * mult_5m + w1h * inp * mult_1h) / PER_MTOK,
        "cache_read": read_t * card.get("cache_read", inp * 0.1) / PER_MTOK,
        "output": out_t * card["output"] / PER_MTOK,
    }, (write_t > 0 and not has_split), card is not price


def pct(values, q):
    if not values:
        return 0.0
    values = sorted(values)
    k = max(0, min(len(values) - 1, round(q * (len(values) - 1))))
    return values[k]


def hit_rate(tok):
    all_input = tok["input_tokens"] + tok["cache_creation_input_tokens"] + tok["cache_read_input_tokens"]
    return tok["cache_read_input_tokens"] / all_input if all_input else 0.0


def print_block(title, task_cost, parts, tok, requests):
    costs = list(task_cost.values())
    total = sum(parts.values())
    print(f"== {title} ==")
    print(f"Requests: {requests}   Tasks: {len(costs)}   Total: ${total:,.4f}")
    if costs:
        print(f"Cost per task: median ${statistics.median(costs):.4f}   p90 ${pct(costs, 0.9):.4f}   max ${max(costs):.4f}")
    print(f"Cache hit rate (reads / all input tokens): {hit_rate(tok):.0%}")
    print("Share of spend:")
    for k in PARTS:
        share = parts[k] / total if total else 0
        print(f"  {k:12s} {share:6.1%}  ${parts[k]:,.4f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("usage_file")
    ap.add_argument("--prices", required=True)
    args = ap.parse_args()

    prices, mult_5m, mult_1h = load_prices(args.prices)

    task_cost = defaultdict(float)
    parts_total = defaultdict(float)
    tokens = defaultdict(int)
    by_model = defaultdict(lambda: {"tasks": defaultdict(float), "parts": defaultdict(float),
                                    "tok": defaultdict(int), "requests": 0})
    unknown_models = defaultdict(int)
    foreign = 0
    no_usage = 0
    bad_json = 0
    no_ttl_split = 0
    long_prompt = 0
    lines = 0
    priced = 0

    with open(args.usage_file) as f:
        for raw in f:
            raw = raw.strip()
            if not raw:
                continue
            lines += 1
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                bad_json += 1
                continue
            usage = rec.get("usage") or {}
            if not any(k in usage for k in TOKEN_KEYS):
                if any(k in usage for k in FOREIGN_KEYS):
                    foreign += 1
                else:
                    no_usage += 1
                continue
            raw_model = rec.get("model", "")
            model = normalize_model(raw_model, prices)
            if model is None:
                unknown_models[raw_model or "(no model)"] += 1
                continue

            parts, missing_split, used_long = cost_parts(usage, prices[model], mult_5m, mult_1h)
            no_ttl_split += missing_split
            long_prompt += used_long
            priced += 1
            tid = rec.get("task_id", "unknown")
            cost = sum(parts.values())
            task_cost[tid] += cost
            m = by_model[model]
            m["tasks"][tid] += cost
            m["requests"] += 1
            for k, v in parts.items():
                parts_total[k] += v
                m["parts"][k] += v
            for k in TOKEN_KEYS:
                tokens[k] += usage.get(k, 0) or 0
                m["tok"][k] += usage.get(k, 0) or 0

    skipped = lines - priced
    print(f"Read {lines} lines, priced {priced}, skipped {skipped}.")
    warnings = []
    if unknown_models:
        names = ", ".join(f"{k} ({v})" for k, v in sorted(unknown_models.items()))
        warnings.append(f"No price for these models, so their requests are left out of every total: {names}. Add them to the prices file.")
    if foreign:
        warnings.append(f"{foreign} lines use another provider's token fields (such as prompt_tokens). They are not priced. Log the Claude API usage object instead.")
    if no_usage:
        warnings.append(f"{no_usage} lines have no usage token counts.")
    if bad_json:
        warnings.append(f"{bad_json} lines are not valid JSON.")
    if no_ttl_split:
        warnings.append(f"{no_ttl_split} requests wrote to the cache without a 5-minute / 1-hour breakdown (usage.cache_creation); those writes were priced as 5-minute writes, so 1-hour writes would be undercounted.")
    if long_prompt:
        warnings.append(f"{long_prompt} requests had prompts over a model's long-prompt threshold and were priced at its higher rate.")
    for w in warnings:
        print(f"WARNING: {w}")
    if skipped and lines:
        print(f"WARNING: {skipped / lines:.0%} of lines are not in the totals below.")

    if not task_cost:
        print("No priced requests found.")
        sys.exit(1)

    print()
    print_block("Overall", task_cost, parts_total, tokens, priced)
    print("Most expensive tasks:")
    for tid, c in sorted(task_cost.items(), key=lambda x: -x[1])[:5]:
        print(f"  {tid}: ${c:.4f}")

    total = sum(parts_total.values())
    for model, m in sorted(by_model.items(), key=lambda x: -sum(x[1]["parts"].values())):
        spend = sum(m["parts"].values())
        print()
        print_block(f"{model} ({spend / total:.0%} of spend; cost per task counts only this model's requests)",
                    m["tasks"], m["parts"], m["tok"], m["requests"])


if __name__ == "__main__":
    main()
