---
name: cache-check
description: Review code that calls the Claude API for prompt-caching mistakes that silently re-bill the same tokens on every request. Use when asked why a Claude bill is high, why cache_read_input_tokens is zero, or to "check caching" in a repo.
---

# Cache check

Find the places where a Claude API integration pays full price for tokens it has already sent. Report what you find; change code only if the user asks.

## 1. Find the calls

Search the repo for Claude API requests:

- Python: `messages.create`, `messages.stream`, `beta.messages`
- TypeScript: `messages.create(`, `messages.stream(`
- Raw HTTP: `/v1/messages`

List each call site with its file and line, and what it is for.

## 2. Check each call against this list

For every call, answer each question with the evidence (file:line).

1. **Is caching on at all?** Look for a top-level `cache_control` or `cache_control` on a content block. No marker means every request pays full input price for the whole prompt.
2. **Is anything that changes per request above the cache point?** Caching matches the prefix byte for byte, in the order tools, then system, then messages. These break it if they sit in the system prompt or tool list:
   - timestamps or dates (`datetime.now()`, `new Date()`)
   - request ids, user names, session ids
   - retrieved documents that differ per request
   - tool lists built from a dict or set whose order can change
   - JSON serialised without sorted keys
   Move the changing part into the latest user message, after the cached prefix.
3. **Is the cached prefix long enough?** Each model has a minimum cacheable length (from 512 to 4,096 tokens depending on the model; check the prompt caching docs). Shorter prefixes are not cached and no error is raised.
4. **Does the tool list or system prompt change mid-conversation?** Adding or removing a tool, or editing the system prompt, invalidates everything after it. Prefer a fixed tool list and add instructions as a new message.
5. **Do requests that share a prefix arrive within the cache lifetime?** The default lifetime is 5 minutes from the start of the last request that read or wrote it. If the same prompt is used less often than that, either it rarely hits, or a longer lifetime (1 hour) may pay off. The longer lifetime costs more to write, so it only helps when the gaps are between 5 and 60 minutes.
6. **Is the result checked?** Look for code that logs `usage.cache_read_input_tokens` and `usage.cache_creation_input_tokens`. Without it nobody can tell whether caching works.

## 3. Report

Write a short table: call site, problem, fix, and how sure you are (sure / likely / check with logs). Put the problem that re-bills the most tokens first. If there are usage logs, offer to run the `usage-report` skill to measure the hit rate.

Prices and limits change. Before quoting a number, check the current pricing and prompt caching pages on platform.claude.com.
