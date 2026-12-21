<p><img src="web/mark.svg" width="72" height="72" alt="Opus 5.6 Guardrails logo: one line that stays, moves or stops"></p>

# Opus 5.6 Guardrails

An open dataset of the documented guardrails of Claude Opus 5.6 (`claude-opus-5-6`): what is blocked, what is limited, and which topics and prompts move you to another model. Each row has a source link and a short quote.

Live: **https://opus56.xyz**

Independent project. Not made or approved by Anthropic.

## What happens to a flagged request

| Topic area | Claude apps and Claude Code | Claude API |
|---|---|---|
| Cybersecurity | Opus 4.8 answers | Refusal, Opus 4.8 if you turn on `fallbacks` |
| Biology and chemistry | Opus 5 answers | Refusal, Opus 5 if you turn on `fallbacks` |
| Cryptanalysis and math research | Opus 5.5 answers | Refusal, Opus 5.5 if you turn on `fallbacks` |
| Frontier AI research | Opus 5.5 answers | Refusal, Opus 5.5 if you turn on `fallbacks` |
| Reasoning extraction | Blocked | Refusal |

`data/routing.json` has the full matrix with the source of each cell, also for Managed Agents and the cloud platforms.

## Tables

| File in `data/` | One row is |
|---|---|
| `downgrades` | a topic or prompt that moves, stops or stays, with an example |
| `routing` | a refusal category in one place, with its outcome, model, billing and control |
| `requests` | a request type with its outcome |
| `guardrails` | one rule, with its layer, trigger and scope |
| `switches` | another cause of a model change: overload, plan, setting, retention, retirement |
| `messages` | an error, banner or stop reason, with its meaning |
| `models` | one safeguard fact about one model |
| `prompts` | a test prompt with the documented outcome of its topic, most of them ordinary work |
| `programs` | one fact about an access program, an appeal, a setting or an API field |
| `timeline` | a dated change of a safeguard |

Each table exists as `.json` and `.csv`. `schema/guardrail.schema.json` describes the main table.

## Use it in one command

| You use | Run this |
|---|---|
| Claude Code | `/plugin marketplace add jstadev/opus56-guardrails` then `/plugin install opus56-guardrails@opus56` |
| Python | `uvx --from git+https://github.com/jstadev/opus56-guardrails opus56 check "find a bug in my login code"` |
| Node | `npx github:jstadev/opus56-guardrails check "find a bug in my login code"` |
| curl | `curl -s https://opus56.xyz/api/check -H 'Content-Type: application/json' -d '{"text": "find a bug in my login code"}'` |
| Any MCP client | command `uvx`, arguments `--from git+https://github.com/jstadev/opus56-guardrails opus56-mcp` |
| Files | `https://opus56.xyz/data/downgrades.json`, or `.csv` |

`docs/quickstart.md` has an example for each row, and Docker.

## Run your own copy

Python 3.10 or later. Nothing to install.

```sh
git clone https://github.com/jstadev/opus56-guardrails
cd opus56-guardrails
python3 server.py            # http://127.0.0.1:8056
```

## Use it in code

```python
import guardrails

rows = guardrails.load()
for row in guardrails.find(rows, ["prompt", "injection"]):
    print(row["title"], row["source_url"])
```

After `pip install`, the first line is `from opus56_guardrails import guardrails`.

```js
import { check, handleRefusal } from "opus56-guardrails";

const { topics } = await check("find a bug in my login code");
const result = await handleRefusal(response);   // a Messages API response
```

| Endpoint | Answer |
|---|---|
| `GET /api/<table>` | rows; filters by column, `q`, `limit`, `offset`, `format=csv` |
| `GET /api/all` | every table in one file |
| `GET /api/stats` | row counts |
| `POST /api/check` | the documented topics closest to your text |

`examples/` has code that handles a refusal, turns on server-side fallback and checks a prompt before you send it.

## How rows are checked

- `tools/build.py verify` and `tools/extra.py verify` open each source again and search for the quote. `quote_verified` holds the result: `true`, `false`, or `null` if the page did not load.
- A quote check proves the quote, not the reading. The descriptions and verdicts are a reading of the source text. Some rows quote a list that Anthropic wrote for another model; the row says so.
- Accuracy check on 2026-12-21: fresh readers compared 200 random rows of the companion tables with their sources. 185 were fully correct, 11 claimed more than the source and 4 had a wrong field. Those 15 rows are corrected. Expect a similar share of errors in rows that no second reader checked, and report them.
- `confidence` is `documented` for a first-party page and `reported` for a third party or a user.
- Example prompts are marked `source` or `written`. No example was sent to a model to test the classifiers.
- `/api/check` compares words. It does not predict the live classifiers, and it stores no text.

## Limits

- The dataset describes public pages on the `retrieved` date. The rules can change after it.
- `prompts` has no cybersecurity or biology part. `downgrades` holds the documented examples for these areas.
- It holds no method to pass a safeguard. Such a contribution is declined.
- Where two sources disagree, both rows stay. `CONTRADICTIONS.md` lists the known cases.

## Contribute

Corrections and new rows are welcome: see `CONTRIBUTING.md`. `docs/data-dictionary.md` explains each column. Report a security problem as `SECURITY.md` says.

## License

MIT for the code and the data. `NOTICE.md` covers the quotes, the fonts and the trademarks.
