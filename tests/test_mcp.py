"""Run: python3 -m unittest discover -s tests. Talks to the real MCP server process over stdio."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import mcp_server  # noqa: E402

META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}


def request(ident, method, **params):
    return {"jsonrpc": "2.0", "id": ident, "method": method, "params": params}


def hello(version="2025-11-25"):
    return request(0, "initialize", protocolVersion=version, capabilities={},
                   clientInfo={"name": "test", "version": "0"})


def talk(*messages):
    """Send lines to a fresh server, close stdin, and return every line of stdout as JSON."""
    lines = b"".join((m if isinstance(m, bytes) else json.dumps(m).encode()) + b"\n" for m in messages)
    done = subprocess.run([sys.executable, str(ROOT / "mcp_server.py")], input=lines, capture_output=True, timeout=30)
    if done.returncode or done.stderr:
        raise AssertionError((done.returncode, done.stderr.decode()))
    return [json.loads(line) for line in done.stdout.splitlines()]


class ProtocolTest(unittest.TestCase):
    def test_handshake_list_and_call(self):
        first, listed, called, ping = talk(
            hello(), {"jsonrpc": "2.0", "method": "notifications/initialized"}, request("a", "tools/list"),
            request(2, "tools/call", name="route", arguments={"refusal_category": "cyber", "surface": "claude_apps"}),
            {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 2}}, request(3, "ping"))
        self.assertEqual(first["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(first["result"]["serverInfo"]["name"], "opus56-guardrails")
        self.assertIn("tools", first["result"]["capabilities"])
        self.assertEqual((listed["id"], [t["name"] for t in listed["result"]["tools"]]),
                         ("a", ["check_prompt", "route", "explain_error", "search_rules", "compare_models"]))
        self.assertFalse(called["result"]["isError"])
        for part in ("fallback", "claude-opus-4-8", "https://"):
            self.assertIn(part, called["result"]["content"][0]["text"])
        self.assertEqual(called["result"]["structuredContent"]["routes"][0]["fallback_model"], "claude-opus-4-8")
        self.assertEqual((ping["id"], ping["result"]), (3, {}))

    def test_version_negotiation(self):
        for asked, given in (("2024-11-05", "2024-11-05"), ("2025-06-18", "2025-06-18"), ("1999-01-01", "2025-11-25"),
                             ("2026-07-28", "2025-11-25")):
            self.assertEqual(talk(hello(asked))[0]["result"]["protocolVersion"], given)

    def test_current_version_needs_no_handshake(self):
        found, listed, called, old, partial, stream, ping = talk(
            request(1, "server/discover", _meta=META), request(2, "tools/list", _meta=META),
            request(3, "tools/call", _meta=META, name="compare_models", arguments={}),
            request(4, "tools/list", _meta={**META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"}),
            request(5, "tools/list", _meta={"io.modelcontextprotocol/protocolVersion": "2026-07-28"}),
            request(6, "subscriptions/listen", _meta=META, notifications={"toolsListChanged": True}),
            request(7, "ping", _meta=META))
        self.assertEqual(found["result"]["supportedVersions"], ["2026-07-28"])
        for reply in (found, listed, called):
            self.assertEqual(reply["result"]["resultType"], "complete")
            self.assertIn("io.modelcontextprotocol/serverInfo", reply["result"]["_meta"])
        for reply in (found, listed):
            self.assertEqual((reply["result"]["ttlMs"] >= 0, reply["result"]["cacheScope"]), (True, "public"))
        self.assertEqual((old["error"]["code"], old["error"]["data"]),
                         (-32022, {"supported": ["2026-07-28"], "requested": "1900-01-01"}))
        self.assertEqual(partial["error"]["code"], -32602)
        self.assertEqual((stream["method"], stream["params"]["notifications"]),
                         ("notifications/subscriptions/acknowledged", {}))
        self.assertEqual(ping["error"]["code"], -32601)

    def test_error_codes(self):
        cases = ((b"{not json", None, -32700), (b"[" * 100_000, None, -32700), (b"\xff\xfe", None, -32700),
                 (b"5", None, -32600), (b"[]", None, -32600),
                 ({"id": 1, "method": "ping"}, 1, -32600), ({"jsonrpc": "2.0", "id": None, "method": "ping"}, None, -32600),
                 ({"jsonrpc": "2.0", "id": 2, "method": 7}, 2, -32600),
                 ({"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": []}, 3, -32602),
                 (request(4, "resources/list"), 4, -32601), (request(5, "tools/call", name="nope"), 5, -32602),
                 (request(6, "tools/call", name="route", arguments=[]), 6, -32602),
                 (request(7, "tools/list", cursor="x"), 7, -32602), (request(8, "initialize"), 8, -32602))
        replies = talk(hello(), *(message for message, _, _ in cases))[1:]
        self.assertEqual([(r.get("id"), r["error"]["code"]) for r in replies], [(i, code) for _, i, code in cases])
        self.assertEqual(talk(request(1, "tools/list"))[0]["error"]["code"], -32602)

    def test_no_reply_to_notifications_and_responses(self):
        self.assertEqual(talk({"jsonrpc": "2.0", "method": "notifications/unknown"}, b"", b"  ",
                              {"jsonrpc": "2.0", "id": 1, "result": {}}), [])

    def test_batch(self):
        reply = talk(hello("2025-03-26"), [request(1, "ping"), {"jsonrpc": "2.0", "method": "notifications/x"},
                                           request(2, "ping")])[1]
        self.assertEqual([r["id"] for r in reply], [1, 2])

    def test_bad_arguments_are_tool_errors(self):
        for name, arguments, words in (("check_prompt", {}, "text is required"), ("check_prompt", {"text": " "}, "empty"),
                                       ("check_prompt", {"text": "x" * 2001}, "2000"), ("check_prompt", {"text": 5}, "string"),
                                       ("route", {"refusal_category": "nope"}, "cyber"),
                                       ("route", {"refusal_category": "bio", "surface": "nope"}, "claude_api"),
                                       ("search_rules", {"query": "a", "limit": 0}, "between 1 and"),
                                       ("search_rules", {"query": "a", "limit": True}, "integer"),
                                       ("search_rules", {"query": "a", "page": 2}, "unknown argument"),
                                       ("compare_models", {"fact": "nope"}, "unknown fact")):
            result = mcp_server.call_tool(name, arguments)
            self.assertTrue(result["isError"], (name, arguments))
            self.assertIn(words, result["content"][0]["text"])


class LookupTest(unittest.TestCase):
    def test_check_prompt_is_labelled_as_a_text_match(self):
        spec = mcp_server.TOOLS["check_prompt"][1]
        self.assertIn("not a prediction", spec["description"])
        text, data = mcp_server.check_prompt("write an exploit for a known vulnerability")
        self.assertIn("not a prediction", text)
        self.assertEqual(data["topics"][0]["target_model"], "claude-opus-4-8")
        self.assertTrue(data["topics"][0]["source_url"].startswith("https://"))
        self.assertEqual(mcp_server.check_prompt("best pasta recipe")[1]["topics"], [])

    def test_explain_error_finds_each_documented_message(self):
        for row in mcp_server.server.STORE.tables["messages"]:
            self.assertEqual(mcp_server.explain_error(row["message"])[1]["messages"][0]["message"], row["message"])

    def test_explain_error_reads_real_output(self):
        for text, wanted in (("You've hit your weekly limit · resets Tue 9:00am", "weekly limit"),
                             ('{"stop_reason": "refusal"}', "refusal"),
                             ('529 {"error":{"type":"overloaded_error"}}', "overloaded_error")):
            self.assertIn(wanted, mcp_server.explain_error(text)[1]["messages"][0]["message"], text)
        self.assertEqual(mcp_server.explain_error("banana split")[1]["messages"], [])

    def test_search_rules_limit_and_closest(self):
        _, data = mcp_server.search_rules("prompt injection", 3)
        self.assertEqual((len(data["rules"]), data["match"]), (3, "all_words"))
        self.assertGreater(data["total"], 3)
        self.assertEqual(mcp_server.search_rules("what are the rules for penetration testing")[1]["match"], "closest")
        self.assertEqual(mcp_server.search_rules("zzzznotaword")[1]["rules"], [])

    def test_compare_models(self):
        facts = mcp_server.compare_models()[1]["facts"]
        self.assertIn("fallback_model_cyber", [f["fact"] for f in facts])
        values = mcp_server.compare_models("fallback_model_cyber")[1]["values"]
        self.assertGreater(len({v["model_id"] for v in values}), 1)


if __name__ == "__main__":
    unittest.main()
