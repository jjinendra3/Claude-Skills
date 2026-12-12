#!/usr/bin/env python3
"""Cost per task from logged Claude API usage objects.

Usage: python3 usage_report.py usage.jsonl --prices prices.json
Each input line: {"task_id": ..., "model": ..., "usage": {...}}
Standard library only.
"""
import argparse
import json
import statistics
import sys
from collections import defaultdict


def load_prices(path):
    with open(path) as f:
        data = json.load(f)
    return data["models"], data.get("cache_write_multiplier_5m", 1.25)


def cost_parts(usage, price, write_mult):
    per = 1_000_000
    fresh = usage.get("input_tokens", 0) * price["input"] / per
    write = usage.get("cache_creation_input_tokens", 0) * price["input"] * write_mult / per
    read = usage.get("cache_read_input_tokens", 0) * price.get("cache_read", price["input"] * 0.1) / per
    out = usage.get("output_tokens", 0) * price["output"] / per
    return {"fresh_input": fresh, "cache_write": write, "cache_read": read, "output": out}


def pct(values, q):
    if not values:
        return 0.0
    values = sorted(values)
    k = max(0, min(len(values) - 1, round(q * (len(values) - 1))))
    return values[k]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("usage_file")
    ap.add_argument("--prices", required=True)
    args = ap.parse_args()

    prices, write_mult = load_prices(args.prices)
    task_cost = defaultdict(float)
    parts_total = defaultdict(float)
    tokens = defaultdict(int)
    unknown = set()
    lines = 0

    with open(args.usage_file) as f:
        for raw in f:
            raw = raw.strip()
            if not raw:
                continue
            rec = json.loads(raw)
            lines += 1
            model = rec.get("model", "")
            usage = rec.get("usage", {})
            if model not in prices:
                unknown.add(model)
                continue
            parts = cost_parts(usage, prices[model], write_mult)
            task_cost[rec.get("task_id", "unknown")] += sum(parts.values())
            for k, v in parts.items():
                parts_total[k] += v
            for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
                tokens[k] += usage.get(k, 0)

    if unknown:
        print(f"Skipped models with no price: {', '.join(sorted(unknown))}", file=sys.stderr)
    if not task_cost:
        print("No priced requests found.")
        return

    costs = list(task_cost.values())
    total = sum(parts_total.values())
    all_input = tokens["input_tokens"] + tokens["cache_creation_input_tokens"] + tokens["cache_read_input_tokens"]
    hit = tokens["cache_read_input_tokens"] / all_input if all_input else 0.0

    print(f"Requests: {lines}   Tasks: {len(costs)}   Total: ${total:,.2f}")
    print(f"Cost per task: median ${statistics.median(costs):.4f}   p90 ${pct(costs, 0.9):.4f}   max ${max(costs):.4f}")
    print(f"Cache hit rate (reads / all input tokens): {hit:.0%}")
    print("Share of spend:")
    for k in ("fresh_input", "cache_write", "cache_read", "output"):
        share = parts_total[k] / total if total else 0
        print(f"  {k:12s} {share:6.1%}  ${parts_total[k]:,.2f}")
    print("Most expensive tasks:")
    for tid, c in sorted(task_cost.items(), key=lambda x: -x[1])[:5]:
        print(f"  {tid}: ${c:.4f}")


if __name__ == "__main__":
    main()
