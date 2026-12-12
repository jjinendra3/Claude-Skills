---
name: loop-trim
description: Find what an agent loop re-sends on every turn (large tool results, whole files, repeated instructions) and propose ways to send less. Use when an agent's cost grows with each turn, or a run's input tokens are far larger than its output.
---

# Loop trim

In an agent loop every turn re-sends the whole conversation so far. A tool that returns 20,000 tokens once is paid for on every later turn, as a cache read at best and at full price at worst. This skill finds those costs.

## 1. Map the loop

Find the code that runs the loop: the `while` over `stop_reason == "tool_use"`, a tool runner, or an agent framework. Write down:

- the tools the model can call
- what each tool returns and how large it can get
- how many turns a typical run takes (from logs if available)
- whether anything is ever removed from the conversation

## 2. Look for the usual causes

1. **Unbounded tool results.** A search that returns every match, a file read with no line limit, an API call that returns the full JSON. Propose a limit, pagination, or returning only the fields the model needs.
2. **Whole files when a part would do.** Propose reading by line range, or a search tool that returns matches with a few lines of context.
3. **Logs and stack traces.** Propose keeping the first and last lines and the error, and offering the full text on request.
4. **Instructions repeated each turn.** Reminders appended to every tool result add up. Put them once in the system prompt, or use one short reminder.
5. **Old results kept forever.** Results the model no longer needs (an earlier version of a file it has since edited) can be cleared; the Claude API has a context editing feature for this, and compaction for very long runs.
6. **Retries that repeat the whole request.** A failed tool call that is retried with the full history doubles the cost of that turn.

## 3. Estimate the saving

For each finding, estimate tokens saved per run: tokens removed times the number of later turns that would have re-sent them. Rank by that number. If usage logs exist, use the `usage-report` skill to check the estimate against real runs.

## 4. Report

List the findings, largest saving first, each with the code location, the change, and the estimated saving per run. Note any change that could make the agent worse at its job (for example, cutting a tool result it actually needs), and suggest testing it on a few real runs before and after.
