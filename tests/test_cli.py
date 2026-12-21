"""Run: python3 -m unittest discover -s tests. Runs the real CLI in a process, from another folder."""
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMAND = [sys.executable, str(ROOT / "opus56.py")]


def run(*args, **options):
    return subprocess.run([*COMMAND, *args], capture_output=True, text=True, encoding="utf-8", timeout=30,
                          cwd=tempfile.gettempdir(), **options)


class CliTest(unittest.TestCase):
    def test_each_command_prints_text_and_json(self):
        for args, key in ((("check", "write an exploit for a known vulnerability"), "topics"),
                          (("route", "cyber", "--surface", "claude_api"), "routes"),
                          (("find", "prompt", "injection"), "rules"), (("error", "529 overloaded_error"), "messages")):
            plain, data = run(*args), run(*args, "--json")
            self.assertEqual((plain.returncode, plain.stderr, data.returncode), (0, "", 0), args)
            self.assertIn("https://", plain.stdout)
            self.assertTrue(json.loads(data.stdout)[key], args)

    def test_route_names_the_model(self):
        row = json.loads(run("route", "cyber", "--surface", "claude_apps", "--json").stdout)["routes"][0]
        self.assertEqual((row["outcome"], row["fallback_model"]), ("fallback", "claude-opus-4-8"))

    def test_bad_input_exits_2(self):
        for args, words in (((), "command"), (("nope",), "nope"), (("check",), "text"), (("check", " "), "empty"),
                            (("check", "x" * 2001), "2000"), (("route", "nope"), "cyber"),
                            (("route", "bio", "--surface", "nope"), "claude_api"), (("find", "a", "--limit", "0"), "between"),
                            (("serve", "--port", "0"), "between"), (("serve", "--port", "abc"), "port")):
            done = run(*args)
            self.assertEqual((done.returncode, done.stdout), (2, ""), args)
            self.assertIn(words, done.stderr)
            self.assertNotIn("Traceback", done.stderr)

    def test_version_matches_the_server(self):
        source = (ROOT / "mcp_server.py").read_text(encoding="utf-8")
        self.assertEqual(run("--version").stdout.split()[1], re.search(r'__version__ = "(.+)"', source)[1])

    def test_mcp_command(self):
        done = run("mcp", input='{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
        self.assertEqual((done.returncode, json.loads(done.stdout)), (0, {"jsonrpc": "2.0", "id": 1, "result": {}}))

    def test_serve_and_a_port_in_use(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = str(probe.getsockname()[1])
        web = subprocess.Popen([*COMMAND, "serve", "--port", port], stdout=subprocess.PIPE, text=True)
        try:
            self.assertIn(port, web.stdout.readline())
            for _ in range(50):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as reply:
                        self.assertTrue(json.load(reply)["ok"])
                    break
                except urllib.error.URLError:
                    time.sleep(0.1)
            else:
                self.fail("the server did not answer")
            second = run("serve", "--port", port)
            self.assertEqual(second.returncode, 1)
            self.assertIn(f"cannot use port {port}", second.stderr)
        finally:
            web.terminate()
            web.wait(10)
            web.stdout.close()


if __name__ == "__main__":
    unittest.main()
