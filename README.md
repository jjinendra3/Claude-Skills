# Agent Cost Kit (free skills)

Three Claude Code skills that find out where your Claude API agent spends its tokens, and why.

| Skill | What it does |
| --- | --- |
| `cache-check` | Reviews your code for prompt-caching mistakes that re-bill the same tokens on every request |
| `usage-report` | Turns logged `usage` objects into cost per task, cache hit rate and where the money goes |
| `loop-trim` | Finds what your agent loop re-sends every turn and how much trimming it would save |

## Install

Copy the folders under `skills/` into your project's `.claude/skills/` directory (or `~/.claude/skills/` to use them everywhere). Then ask Claude Code something like "check this repo's caching" or "what does a run of this agent cost?".

## What they don't do

They report and propose; they change code only when you ask. Prices and limits change, so the skills tell Claude to check the current Claude pricing and prompt caching docs before quoting numbers.

## The full kit

The paid Agent Cost Kit adds a step-by-step cost audit, an effort and model test that checks quality before you switch, a finder for work that can move to the 50%-off Batch API, tool-result and context slimming, cost guards with budget alerts, a cache lifetime simulator and a playbook with a worked example. It is not on sale yet.

## License

MIT. See LICENSE.
