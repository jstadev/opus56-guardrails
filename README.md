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

Each table exists as `.json` and `.csv`. `schema/guardrail.schema.json` describes the main table.

## Run it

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

```sh
python3 guardrails.py find cyber --opus-only
curl -s https://opus56.xyz/api/check -H 'Content-Type: application/json' -d '{"text": "find a bug in my login code"}'
curl -s 'https://opus56.xyz/api/downgrades?verdict=switches&refusal_category=cyber'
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
- `confidence` is `documented` for a first-party page and `reported` for a third party or a user.
- Example prompts are marked `source` or `written`. No example was sent to a model to test the classifiers.
- `/api/check` compares words. It does not predict the live classifiers, and it stores no text.

## Limits

- The dataset describes public pages on the `retrieved` date. The rules can change after it.
- It holds no method to pass a safeguard. Such a contribution is declined.
- Where two sources disagree, both rows stay.

## Contribute

Edit a file in `raw/`, then run:

```sh
python3 tools/build.py build && python3 tools/extra.py build
python3 -m unittest discover -s tests && python3 -m unittest discover -s examples
```

## License

MIT for the code and the descriptions. Quotes belong to the owners of the linked pages. The fonts use the SIL Open Font License 1.1.
