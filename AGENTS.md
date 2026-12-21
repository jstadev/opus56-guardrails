# Opus 5.6 Guardrails

An open dataset of the documented guardrails of Claude Opus 5.6, a web app and a JSON API. Sources go in; a table row with a link and a quote comes out. Developers use it.

## Read first

- `README.md`: the tables, the API and the check process.
- `PLAN.md`: the current version and the next release.

## Run and test

- Run: `python3 server.py`, then open http://127.0.0.1:8056.
- Test: `python3 -m unittest discover -s tests && python3 -m unittest discover -s examples`.
- Build the data: `python3 tools/build.py build && python3 tools/extra.py build`.
- Check each quote on its page: replace `build` with `verify`. It needs network access and `pdftotext`.

## Release

The owner releases to https://opus56.xyz. Staging gets the build first.

## Secrets

The project has no secrets and reads no key. `PORT` and `HOST` are the only variables.

## Rules

- Write facts only from a page you opened. Each row has a source link and a verbatim quote.
- Never add a method that passes a safeguard, or operational detail of a harmful act.
- Never add an example sentence for sexual or child-safety topics. The build removes it.
- Edit `raw/`, never `data/`. The build writes `data/`.
- Keep the server free of dependencies. It stores no prompt and writes no access log.

## Where things are

- `raw/`: source rows. `data/`: built tables. `schema/`: row format.
- `tools/`: build and quote check. `guardrails.py`: Python library and CLI.
- `server.py`: web app and API. `web/`: the page. `examples/`: code to copy. `tests/`: tests.
