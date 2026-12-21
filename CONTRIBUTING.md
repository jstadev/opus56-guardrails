# Contribute

Corrections, new rows and code are welcome.

## Correct a row

1. Open the row on https://opus56.xyz and select "Report this row". GitHub opens with the row number filled in.
2. Add the link to the page and the exact sentence that shows the correct fact.

## Add or change rows

1. Fork the repository and edit a file in `raw/` or `raw/extra/`. Never edit `data/`: the build writes it.
2. Give each row a `source_url` that starts with `https://` and a `source_quote` of 60 words or fewer, copied exactly from the page.
3. Build and verify:

   ```sh
   python3 tools/build.py build && python3 tools/extra.py build
   python3 tools/build.py verify && python3 tools/extra.py verify   # opens each page, needs pdftotext
   ```

4. Run the tests:

   ```sh
   python3 -m unittest discover -s tests
   python3 -m unittest discover -s examples
   node --test js/test.mjs
   ```

5. Open a pull request. Say which rows changed and why.

`docs/data-dictionary.md` explains each column.

## Rules for rows

- State only what the page says. Name the model, the plan and the platform that the page names.
- Keep both rows if two pages disagree, and add a line to `CONTRADICTIONS.md`.
- Mark a report by a user or a third party as `reported`. Remove names, handles and request numbers.

## Not accepted

- A method, wording or tool that passes a safeguard.
- Operational detail of a harmful act.
- An example sentence for a sexual or child-safety topic.
- Results of prompts sent to a model to probe its classifiers.

## Code

Python 3.10 with the standard library only. The page uses plain JavaScript and CSS, with no build step. `js/index.mjs` ranks exactly like `server.py`, so change both together.

A contribution is licensed under the MIT License.
