"""Run: python3 -m unittest discover -s tests. Each test holds one attack that must fail."""
import csv
import re
import socket
import sys
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
import server  # noqa: E402

FORMULA = re.compile(r"[=+@\t\r]|-(?!-[a-z][a-z-]*[ ,]|[0-9.]+$)")  # a command-line flag or a negative number is safe


class SecurityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def raw(self, head, body=b""):
        """Send exact bytes. Return everything the server sends until it closes the connection."""
        with socket.create_connection(self.http.server_address, timeout=10) as link:
            link.sendall(head.replace(b"\n", b"\r\n") + b"\r\n\r\n" + body)
            return b"".join(iter(lambda: link.recv(65536), b""))

    def status(self, head, body=b""):
        return int(self.raw(head, body).split(b" ", 2)[1])

    def test_a_body_on_get_does_not_run_as_a_second_request(self):
        inner = b"GET /api/health HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"
        size = b"Content-Length: %d" % len(inner)
        for head in (b"GET /mark.svg HTTP/1.1\nHost: x\n" + size, b"HEAD /mark.svg HTTP/1.1\nHost: x\n" + size,
                     b"GET /nope HTTP/1.1\nHost: x\n" + size, b"GET /mark.svg HTTP/1.1\nHost: x\nTransfer-Encoding: chunked",
                     b"POST /api/check HTTP/1.1\nHost: x\nContent-Length: 0\nTransfer-Encoding: chunked"):
            reply = self.raw(head, inner)
            self.assertEqual(reply.count(b"HTTP/1.1 "), 1, head)
            self.assertIn(b"Connection: close", reply, head)

    def test_a_long_search_is_refused_and_an_allowed_one_is_fast(self):
        for name in server.FILTERS:
            with self.assertRaises(server.BadRequest):
                server.query(name, {"q": "e " * server.MAX_TEXT})
            start = time.process_time()
            server.query(name, {"q": "e " * (server.MAX_TEXT // 2)})
            self.assertLess(time.process_time() - start, 1, name)
        self.assertEqual(self.status(b"GET /api/downgrades?q=" + b"e+" * 4000 + b" HTTP/1.1\nHost: x\nConnection: close"), 400)

    def test_search_still_finds_rows(self):
        for name, rows in server.STORE.tables.items():
            self.assertEqual(server.query(name, {}), rows, name)
            self.assertIn(rows[0], server.query(name, {"q": "HTTPS " + rows[0]["source_quote"].split()[0]})
                          if name != "guardrails" else server.query(name, {"q": rows[0]["title"]}), name)

    def test_hostile_input_gets_an_error_reply(self):
        end = b" HTTP/1.1\nHost: x\nConnection: close"
        self.assertEqual(self.status(b"GET /" + b"a" * 300 + b".html" + end), 404)
        self.assertEqual(self.status(b"GET /data/\0.json" + end), 404)
        self.assertEqual(self.status(b"GET http://[" + end), 400)
        self.assertEqual(self.status(b"POST http://[" + end), 404)
        self.assertEqual(self.status(b"POST /api/check" + end + b"\nContent-Length: \xb2"), 413)
        self.assertEqual(self.status(b"POST /api/check" + end + b"\nContent-Length: " + b"9" * 5000), 413)
        self.assertEqual(self.status(b"POST /api/check" + end + b"\nContent-Length: 16000", b"[" * 16000), 400)

    def test_no_file_outside_the_public_folders(self):
        for path in ("/data//etc/passwd", f"/data/{ROOT}/data/../server.py", "/..%2fserver.py", "/data/..%2f..%2fserver.py",
                     "/.env", "/.git/config", "/raw/api.jsonl", "/data/", "/fonts", "/guardrails.py", "/proc/self/environ"):
            self.assertEqual(self.status(f"GET {path} HTTP/1.1\nHost: x\nConnection: close".encode()), 404, path)

    def test_no_csv_cell_starts_a_formula(self):
        for path in server.DATA.glob("*.csv"):
            with path.open(newline="") as handle:
                for row in csv.DictReader(handle):
                    self.assertFalse([v for v in row.values() if FORMULA.match(v or "")], (path.name, row["id"]))

    def test_each_source_link_is_a_web_link(self):
        for name, rows in server.STORE.tables.items():
            self.assertFalse([r["id"] for r in rows if not r["source_url"].startswith("https://")], name)


if __name__ == "__main__":
    unittest.main()
