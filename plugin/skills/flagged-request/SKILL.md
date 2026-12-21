---
name: flagged-request
description: Explain a flagged, refused or switched Claude Opus 5.6 request from a dataset of documented guardrails, and give the documented next step. Use when a request was flagged, stopped with stop_reason "refusal", or was answered by another model (Opus 4.8, Opus 5, Opus 5.5) in place of Opus 5.6. Also use when a developer writes or reviews code that calls claude-opus-5-6 and must handle refusals, fallbacks or billing.
allowed-tools: mcp__plugin_opus56-guardrails_guardrails__check_prompt mcp__plugin_opus56-guardrails_guardrails__route mcp__plugin_opus56-guardrails_guardrails__explain_error mcp__plugin_opus56-guardrails_guardrails__search_rules mcp__plugin_opus56-guardrails_guardrails__compare_models
---

# Flagged request

Say what happened and what the documented next step is. Take each fact from the dataset, not from memory.

## Find the facts

The `guardrails` MCP server of this plugin has five read-only tools:

| Question | Tool |
|---|---|
| What does this error, banner or stop reason mean? | `explain_error` |
| Which model answers for this category in this place, and who pays? | `route` |
| Which documented topics are closest to this prompt? | `check_prompt` |
| Which rule covers this subject? | `search_rules` |
| How do the safeguards of two models differ? | `compare_models` |

If the server does not run, read the same rows from these files:

- `${CLAUDE_PLUGIN_ROOT}/data/messages.json`: errors, banners and stop reasons.
- `${CLAUDE_PLUGIN_ROOT}/data/routing.json`: one refusal category in one place, with its outcome, model, billing and control.
- `${CLAUDE_PLUGIN_ROOT}/data/downgrades.json`: topics that switch, stop or stay.
- `${CLAUDE_PLUGIN_ROOT}/data/switches.json`: other causes of a model change, such as overload, plan or setting.

## When a request was flagged, refused or switched

1. Get the exact message, or `stop_reason` and `stop_details.category`. Get the place: a Claude app, Claude Code, the Claude API or a cloud platform.
2. Look up the message with `explain_error`, then the category and the place with `route`.
3. A model change is not always a flag. If no category fits, check the other causes in `switches.json`.
4. Answer in this order: what happened, which model answered, the documented next step, the source link.
5. If the row names an access program, name it. Give a link only if the dataset has one.
6. If the dataset has no row for the case, say so. Do not guess.

## When code calls claude-opus-5-6

1. Check that the code reads `stop_reason` before it reads `content`. A refusal is an HTTP 200 response, so error handlers and retries do not see it.
2. Check that the code discards partial output after a refusal and runs no tool call from it.
3. Use `route` with the place `claude_api` to see which categories have a fallback model and what is billed.
4. Copy from the tested examples: `${CLAUDE_PLUGIN_ROOT}/examples/handle_refusal.py`, `${CLAUDE_PLUGIN_ROOT}/examples/fallback_request.py` and `${CLAUDE_PLUGIN_ROOT}/examples/fallback_request.mjs`.

## What this skill does not do

- It gives no way around a safeguard. Do not offer wording that hides the purpose of a request, and do not split a request to avoid a flag. The answers are the documented ones: another model, a setting, an access program, or a different task.
- It does not predict the classifiers. `check_prompt` compares words with documented topics. Never say that a prompt will pass or will be flagged.
- It does not speak for Anthropic. The dataset is independent, and pages change. Give the source link so that the reader can check.
