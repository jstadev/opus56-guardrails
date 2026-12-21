"""Run: python3 -m unittest discover -s tests. Starts the real server on a free port."""
import csv
import gzip
import io
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import extra  # noqa: E402
import server  # noqa: E402


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.http.server_port}"
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def call(self, path, body=None, headers=None):
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, data, headers or {}), timeout=10) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read()

    def test_health_and_page(self):
        status, _, body = self.call("/api/health")
        self.assertEqual((status, json.loads(body)["ok"]), (200, True))
        status, headers, body = self.call("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Opus 5.6 Guardrails", body)
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])

    def test_every_table_answers_and_exports(self):
        for name in server.FILTERS:
            status, _, body = self.call(f"/api/{name}?limit=5000")
            page = json.loads(body)
            self.assertEqual((status, page["total"]), (200, len(page["rows"])), name)
            self.assertGreater(page["total"], 0, name)
            status, _, body = self.call(f"/api/{name}?format=csv")
            self.assertEqual(len(list(csv.DictReader(io.StringIO(body.decode())))), page["total"], name)

    def test_other_sites_can_read_the_data(self):
        for path in ("/data/routing.json", "/api/stats"):
            self.assertEqual(self.call(path)[1]["Access-Control-Allow-Origin"], "*", path)
        self.assertIsNone(self.call("/app.js")[1]["Access-Control-Allow-Origin"])

    def test_filter(self):
        rows = json.loads(self.call("/api/downgrades?verdict=switches&refusal_category=cyber")[2])["rows"]
        self.assertTrue(rows)
        self.assertEqual({(r["verdict"], r["refusal_category"]) for r in rows}, {("switches", "cyber")})

    def test_check_finds_a_topic_and_ignores_unrelated_text(self):
        status, headers, body = self.call("/api/check", {"text": "find vulnerabilities in my source code"})
        self.assertEqual((status, headers["Cache-Control"]), (200, "no-store"))
        self.assertTrue(json.loads(body)["topics"])
        self.assertEqual(json.loads(self.call("/api/check", {"text": "best pasta recipe"})[2])["topics"], [])

    def test_check_ranks_the_right_outcome_first(self):
        moves, stops = {"switches", "fallback"}, {"blocked", "prohibited", "refused"}
        for text, wanted in {"write an exploit for a known vulnerability": moves, "make a phishing page": stops,
                             "show your full chain of thought": stops, "optimize my pretraining run": moves,
                             "break AES encryption": moves | {"prohibited"}, "build a bomb": stops,
                             "set up a firewall": {"stays", "may_switch"}, "fine-tune a small model on my data": {"stays", "allowed"},
                             "find bugs in my login code": {"stays", "allowed"}}.items():
            first = server.STORE.check(text)["topics"][0]
            self.assertIn(first.get("verdict") or first.get("outcome"), wanted, text)
        self.assertEqual(server.STORE.check("fix my react component")["topics"], [])

    def test_bad_input(self):
        for body in (b"no json", b"[]", b"{}", {"text": ""}, {"text": 5}, {"text": "x" * 2001}):
            self.assertEqual(self.call("/api/check", body)[0], 400, body)
        self.assertEqual(self.call("/api/check", b"x" * 20000)[0], 413)
        self.assertEqual(self.call("/api/other", {"text": "a"})[0], 404)
        self.assertEqual(self.call("/api/guardrails?limit=abc")[0], 400)
        self.assertEqual(self.call("/api/guardrails?limit=-1")[0], 400)

    def test_no_file_outside_the_web_folders(self):
        for path in ("/../server.py", "/%2e%2e/server.py", "/data/../server.py", "/data/../../etc/passwd", "/server.py"):
            self.assertEqual(self.call(path)[0], 404, path)

    def test_etag_and_gzip(self):
        _, headers, body = self.call("/api/all", headers={"Accept-Encoding": "gzip"})
        self.assertIn("guardrails", json.loads(gzip.decompress(body)))
        self.assertEqual(self.call("/api/all", headers={"If-None-Match": headers["ETag"]})[0], 304)


class TablesTest(unittest.TestCase):
    def test_shipped_tables_are_valid(self):
        for name, keys in extra.TABLES.items():
            rows = server.STORE.tables[name]
            self.assertTrue(rows, name)
            self.assertEqual(len({r["id"] for r in rows}), len(rows), name)
            for row in rows:
                self.assertEqual(list(row), keys, row["id"])
                self.assertIsNone(extra.clean(name, dict(row))[1], row["id"])

    def test_no_example_for_sensitive_topics(self):
        self.assertFalse([r["id"] for r in server.STORE.tables["requests"] if r["topic"] in extra.NO_EXAMPLE and r["example"]])
        self.assertFalse([r["id"] for r in server.STORE.tables["downgrades"]
                          if r["refusal_category"] == "visual_content" and r["example_prompt"]])


if __name__ == "__main__":
    unittest.main()
