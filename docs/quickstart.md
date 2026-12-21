# Quickstart

Pick your row. Copy the command. Each way reads the same tables, and no way needs a key.

| You use | Run this |
|---|---|
| A browser | `https://opus56.xyz` |
| curl | `curl -s 'https://opus56.xyz/api/routing?surface=claude_api'` |
| Python, no install (uvx) | `uvx --from git+https://github.com/jstadev/opus56-guardrails opus56 route cyber` |
| Python, with pip | `pip install git+https://github.com/jstadev/opus56-guardrails` |
| JavaScript (npx) | `npx -y github:jstadev/opus56-guardrails route cyber` |
| Claude Code | `/plugin install opus56-guardrails --marketplace jstadev/opus56-guardrails` |
| Claude Desktop (MCP) | `uvx --from git+https://github.com/jstadev/opus56-guardrails opus56-mcp` |
| Docker | `docker build -t opus56 https://github.com/jstadev/opus56-guardrails.git && docker run --rm -p 127.0.0.1:8056:8056 opus56` |
| A JSON file | `curl -sO https://raw.githubusercontent.com/jstadev/opus56-guardrails/main/data/routing.json` |
| A CSV file | `curl -sO https://raw.githubusercontent.com/jstadev/opus56-guardrails/main/data/routing.csv` |

A match compares words with documented topics. It does not predict the live classifiers.

## Browser

Open https://opus56.xyz and type a prompt. The page lists the closest documented topics, each with a source link. The site does not store the text.

## curl

Ask which topics are close to a prompt:

```sh
curl -s https://opus56.xyz/api/check -H 'Content-Type: application/json' -d '{"text": "find a bug in my login code"}'
```

## Python

Python 3.10 or later. After the pip install, the `opus56` command is ready:

```sh
opus56 check "find a bug in my login code"
opus56 route cyber --surface claude_code
opus56 error "refusal"
opus56 serve
```

`opus56 serve` starts the web app and the API on your computer, at http://127.0.0.1:8056.

## JavaScript

Node.js 18.3 or later. Ask what happens to a flagged request in Claude Code:

```sh
npx -y github:jstadev/opus56-guardrails route cyber claude_code
```

To use it in code, run `npm install github:jstadev/opus56-guardrails`. Then:

```js
import { route } from "opus56-guardrails";

const row = await route("cyber", "claude_api");
console.log(row.outcome, row.fallback_model, row.source_url);
```

## Claude Code

The one-line command needs Claude Code 2.1.275 or later. On an older version, use two commands:

```text
/plugin marketplace add jstadev/opus56-guardrails
/plugin install opus56-guardrails@opus56
```

The plugin adds one skill and one MCP server. The server needs `python3` on your PATH. Then ask in plain words:

```text
Opus 4.8 answered in place of Opus 5.6. Why, and what can I do?
```

Claude can start the skill itself. To start it yourself, type `/opus56-guardrails:flagged-request`.

## Claude Desktop

Claude Desktop starts the server for you. Open Settings, then Developer, then Edit Config. Add this to `claude_desktop_config.json`, then quit the app and open it again:

```json
{
  "mcpServers": {
    "opus56": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/jstadev/opus56-guardrails", "opus56-mcp"]
    }
  }
}
```

If the app does not find `uvx`, write its full path. `which uvx` prints it.

## Docker

The image runs as a user without root rights. Check that it is up:

```sh
curl -s http://127.0.0.1:8056/api/health
```

## JSON and CSV files

Each table is one file in `data/`: `downgrades`, `routing`, `requests`, `guardrails`, `switches`, `messages` and `models`. Change the name in the URL to get another table. This reads one table in Python:

```python
import json

for row in json.load(open("routing.json", encoding="utf-8")):
    print(row["refusal_category"], row["surface"], row["outcome"], row["source_url"])
```
