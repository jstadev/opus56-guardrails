"""Run: python3 -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import build  # noqa: E402
import guardrails  # noqa: E402

GOOD = {"lane": "x", "layer": "api", "category": "Refusal Handling", "title": "t", "guardrail": "g",
        "source_url": "https://example.com/a", "source_quote": "the model \u201crefuses\u201d the request",
        "confidence": "documented", "configurable_by": "both", "scope": "nope"}


class BuildTest(unittest.TestCase):
    def test_clean_repairs_drift(self):
        row, error = build.clean(dict(GOOD))
        self.assertIsNone(error)
        self.assertEqual((row["category"], row["configurable_by"], row["scope"], row["opus_5_6_specific"]),
                         ("refusal_handling", "operator_or_user", "other", False))

    def test_clean_rejects_bad_input(self):
        for patch in ({"layer": "magic"}, {"source_url": "ftp://x"}, {"source_quote": ""},
                      {"confidence": "guess"}, {"source_quote": "w " * 61}):
            self.assertIsNotNone(build.clean({**GOOD, **patch})[1], patch)
        self.assertEqual(build.clean("text")[1], "not an object")

    def test_quote_match_ignores_markup_and_ellipsis(self):
        page = build.squash("The model **refuses** the [request](https://example.com/a), and then it stops the stream.")
        self.assertTrue(build.quote_on_page("The model \u201crefuses\u201d the [request](/a) ... it stops the stream", page))
        self.assertFalse(build.quote_on_page("The model accepts the request every time", page))


class DatasetTest(unittest.TestCase):
    def test_shipped_rows_pass_the_schema_rules(self):
        rows = guardrails.load()
        self.assertGreater(len(rows), 0)
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        for row in rows:
            self.assertEqual(list(row), build.KEYS)
            self.assertIsNone(build.clean(dict(row))[1], row["id"])

    def test_find_filters(self):
        rows = guardrails.load()
        layer = rows[0]["layer"]
        self.assertTrue(all(r["layer"] == layer for r in guardrails.find(rows, layer=layer)))
        self.assertEqual(guardrails.find(rows, ["zzzznotaword"]), [])


if __name__ == "__main__":
    unittest.main()
