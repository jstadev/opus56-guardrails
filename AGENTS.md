# Opus 5.6 Guardrails

An open dataset of the documented guardrails of Claude Opus 5.6, a web app and a JSON API. Sources go in; a table row with a link and a quote comes out. Developers use it.

## Read first

- `README.md`: the tables, the API and the check process.
- `PLAN.md`: the current version and the next release.

## Run and test

- Run: `python3 server.py`, then open http://127.0.0.1:8056.
- Test: `python3 -m unittest discover -s tests && python3 -m unittest discover -s examples && node --test js/test.mjs`.
- Build the data: `python3 tools/build.py build && python3 tools/extra.py build`.
- Check each quote on its page: replace `build` with `verify`. It needs network access and `pdftotext`.

## Release

The owner releases to https://opus56.xyz. Staging gets the build first.

## Secrets

The server, the CLI and the MCP server read no key. Only `examples/fallback_request.*` reads `ANTHROPIC_API_KEY`.

## Rules

- Write facts only from a page you opened. Each row has a source link and a verbatim quote.
- Never add a method that passes a safeguard, or operational detail of a harmful act.
- Never add an example sentence for sexual or child-safety topics. The build removes it.
- Edit `raw/`, never `data/`. The build writes `data/`.
- `js/index.mjs` ranks exactly like `server.py`. Change both together; the parity test compares them.
- Keep the server free of dependencies. It stores no prompt and writes no access log.

## Where things are

- `raw/`: source rows. `data/`: built tables. `schema/`: row format.
- `tools/`: build and quote check. `guardrails.py`: Python library and CLI.
- `opus56.py`: command line. `mcp_server.py`: MCP server. `js/`: JavaScript package. `plugin/` and `.claude-plugin/`: Claude Code plugin.
- `server.py`: web app and API. `web/`: the page. `examples/`: code to copy. `tests/`: tests.
