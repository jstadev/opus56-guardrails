"""Tests for the examples. No network. Run: python3 -m unittest -v test_examples

Fixtures marked "docs" are copied from platform.claude.com. Fixtures marked "derived" change a
docs fixture to match a rule that the docs state in words but show no JSON for.
"""
import contextlib
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fallback_request  # noqa: E402
import preflight  # noqa: E402
from handle_refusal import ROUTING, handle_refusal  # noqa: E402

# docs: build-with-claude/handling-stop-reasons, "Example response"
NORMAL = {
    "id": "msg_01234", "type": "message", "role": "assistant",
    "content": [{"type": "text", "text": "Here's the answer to your question..."}],
    "stop_reason": "end_turn", "stop_sequence": None, "stop_details": None,
    "usage": {"input_tokens": 100, "output_tokens": 50},
}
# docs: build-with-claude/refusals-and-fallback, "What you'll see"
REFUSAL = {
    "id": "msg_01XFDUDYJgAACzvnptvVoYEL", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
    "content": [], "stop_reason": "refusal", "stop_sequence": None,
    "stop_details": {"type": "refusal", "category": "cyber",
                     "explanation": "This request was declined because it could enable cyber harm."},
    "usage": {"input_tokens": 412, "output_tokens": 0},
}
# docs: server-side-fallback/responses, "Which model answered"
FALLBACK = {
    "id": "msg_01XFDUDYJgAACzvnptvVoYEL", "type": "message", "role": "assistant", "model": "claude-opus-4-8",
    "content": [
        {"type": "fallback", "from": {"model": "claude-fable-5"}, "to": {"model": "claude-opus-4-8"},
         "trigger": {"type": "refusal", "category": "cyber"}},
        {"type": "text", "text": "Start with bounds checks on every copy into a buffer."},
    ],
    "stop_reason": "end_turn", "stop_sequence": None, "stop_details": None,
    "usage": {"input_tokens": 412, "output_tokens": 264, "iterations": [
        {"type": "message", "model": "claude-fable-5", "input_tokens": 535, "output_tokens": 0,
         "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0},
        {"type": "fallback_message", "model": "claude-opus-4-8", "input_tokens": 412, "output_tokens": 264,
         "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0},
    ]},
}
# docs: handling-stop-reasons, the client tool call in "A mixed tool_use response"
TOOL = {"type": "tool_use", "id": "toolu_01PjgRJLbXrXEMZwDNYLnBqk", "name": "run_command",
        "input": {"command": "uname -a"}}
# Two rows in the shape of data/routing.json.
ROWS = [
    {"refusal_category": "cyber", "surface": "claude_api", "outcome": "refusal_returned"},
    {"refusal_category": "null", "surface": "claude_api", "outcome": "refusal_returned"},
]


def changed(base, **fields):
    return {**copy.deepcopy(base), **fields}


def refused(category, **details):
    return changed(REFUSAL, stop_details={"type": "refusal", "category": category, "explanation": None, **details})


def quiet(main, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class HandleRefusal(unittest.TestCase):
    def test_normal_answer(self):
        out = handle_refusal(NORMAL, routing=ROWS)
        self.assertEqual((out["status"], out["fallback_ran"], out["route"]), ("answered", False, None))
        self.assertEqual(out["text"], "Here's the answer to your question...")

    def test_refusal_with_category(self):
        out = handle_refusal(REFUSAL, routing=ROWS)
        self.assertEqual((out["status"], out["category"], out["text"]), ("refused", "cyber", ""))
        self.assertEqual(out["route"], ROWS[0])
        self.assertEqual(out["next_step"], "Retry on a fallback model.")

    def test_refusal_with_null_category(self):  # derived
        out = handle_refusal(refused(None), routing=ROWS)
        self.assertEqual((out["status"], out["category"]), ("refused", None))
        self.assertEqual(out["route"], ROWS[1])
        self.assertIn("your own message", out["next_step"])

    def test_refusal_after_tool_use_never_returns_the_call(self):  # derived
        partial = changed(REFUSAL, content=[{"type": "text", "text": "partial"}, TOOL])
        out = handle_refusal(partial, routing=ROWS)
        self.assertEqual((out["status"], out["tool_calls"], out["text"]), ("refused", [], ""))

    def test_tool_use_stop_returns_the_call(self):
        out = handle_refusal(changed(NORMAL, content=[TOOL], stop_reason="tool_use"))
        self.assertEqual(out["tool_calls"], [TOOL])

    def test_cut_off_or_failed_output_returns_no_call(self):
        for stop in ("max_tokens", "schema_enforcement_failed", "a_new_value"):
            out = handle_refusal(changed(NORMAL, content=[TOOL], stop_reason=stop))
            self.assertEqual((out["status"], out["tool_calls"]), ("incomplete", []), stop)

    def test_served_by_fallback(self):
        out = handle_refusal(FALLBACK)
        self.assertEqual((out["status"], out["model"], out["category"]),
                         ("answered_by_fallback", "claude-opus-4-8", "cyber"))

    def test_sticky_routing_has_no_fallback_block(self):  # derived
        sticky = changed(FALLBACK, content=FALLBACK["content"][1:])
        sticky["usage"]["iterations"] = sticky["usage"]["iterations"][1:]
        self.assertEqual(handle_refusal(sticky)["status"], "answered_by_fallback")

    def test_stream_handover_and_earlier_tool_call(self):  # derived
        # The top-level model names the requested model, and its tool call must not run.
        partway = changed(FALLBACK, model="claude-fable-5", stop_reason="tool_use",
                          content=[TOOL, FALLBACK["content"][0], {**TOOL, "id": "toolu_2"}])
        out = handle_refusal(partway)
        self.assertEqual(out["model"], "claude-opus-4-8")
        self.assertEqual([call["id"] for call in out["tool_calls"]], ["toolu_2"])

    def test_every_model_declined(self):  # derived
        declined = changed(FALLBACK, stop_reason="refusal",
                           stop_details={"type": "refusal", "category": "cyber", "explanation": None})
        out = handle_refusal(declined, routing=ROWS)
        self.assertEqual(out["status"], "refused")
        self.assertIn("declined too", out["next_step"])

    def test_next_steps(self):
        def step(category, **details):
            return handle_refusal(refused(category, **details), routing=[])["next_step"]
        self.assertIn("Change the prompt", step("reasoning_extraction"))
        self.assertNotIn("directly", step("reasoning_extraction", recommended_model="claude-opus-4-8"))
        self.assertIn("does not retry", step("general_harms"))
        self.assertIn("New category", step("something_new"))
        self.assertIn("claude-opus-4-8 directly", step("cyber", recommended_model="claude-opus-4-8"))

    def test_missing_routing_file(self):
        out = handle_refusal(REFUSAL, routing=HERE / "no_such_file.json")
        self.assertEqual((out["route"], out["next_step"]), (None, "Retry on a fallback model."))

    @unittest.skipUnless(ROUTING.exists(), "data/routing.json is not here")
    def test_real_routing_file_has_every_category(self):
        for category in ("cyber", "cryptanalysis", "bio", "frontier_llm", "reasoning_extraction",
                         "general_harms", None):
            self.assertIsNotNone(handle_refusal(refused(category))["route"], category)

    def test_sdk_object(self):
        class Stub:
            def model_dump(self):
                return REFUSAL
        self.assertEqual(handle_refusal(Stub(), routing=[])["category"], "cyber")

    def test_bad_input(self):
        for bad in (None, "refusal", []):
            with self.assertRaises(TypeError, msg=repr(bad)):
                handle_refusal(bad)
        for bad in ({}, {"type": "error", "error": {"type": "overloaded_error"}},
                    changed(NORMAL, stop_reason=None), changed(NORMAL, content="text"),
                    changed(NORMAL, content=["text"])):
            with self.assertRaises(ValueError, msg=repr(bad)):
                handle_refusal(bad)


class FallbackRequest(unittest.TestCase):
    def test_beta_header_and_field(self):
        request = fallback_request.build_request("hi", "test-key")
        headers = {name.lower(): value for name, value in request.header_items()}
        self.assertEqual(headers["anthropic-beta"], "server-side-fallback-2026-07-01")
        self.assertEqual(headers["anthropic-version"], "2026-10-21")
        self.assertEqual(headers["authorization"], "Bearer test-key")
        body = json.loads(request.data)
        self.assertEqual((body["model"], body["fallbacks"]), ("claude-opus-5-6", "default"))

    def test_prints_the_model_that_answered(self):
        reply = io.BytesIO(json.dumps(FALLBACK).encode())
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"}), \
                mock.patch("urllib.request.urlopen", return_value=reply):
            code, out, _ = quiet(fallback_request.main, ["hi"])
        self.assertEqual(code, 0)
        self.assertIn("model: claude-opus-4-8", out)

    def run_without_key(self, *command):
        env = {name: value for name, value in os.environ.items() if name != "ANTHROPIC_API_KEY"}
        done = subprocess.run(command, cwd=HERE, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn("ANTHROPIC_API_KEY is not set", done.stderr)

    def test_python_exits_2_without_a_key(self):
        self.run_without_key(sys.executable, "fallback_request.py")

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_node_exits_2_without_a_key(self):
        self.run_without_key("node", "fallback_request.mjs")

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_node_request_and_reader(self):
        script = (
            "import {answeredBy, buildRequest} from './fallback_request.mjs';"
            "const given = JSON.parse(process.argv[1]);"
            "const {options} = buildRequest('hi', 'test-key');"
            "console.log(JSON.stringify({beta: options.headers['anthropic-beta'],"
            " fallbacks: JSON.parse(options.body).fallbacks, results: given.map(answeredBy)}));"
        )
        cases = json.dumps([FALLBACK, changed(REFUSAL, content=[{"type": "text", "text": "partial"}, TOOL])])
        done = subprocess.run(["node", "--input-type=module", "-e", script, cases], cwd=HERE,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        out = json.loads(done.stdout)
        self.assertEqual((out["beta"], out["fallbacks"]), ("server-side-fallback-2026-07-01", "default"))
        served, declined = out["results"]
        self.assertEqual((served["model"], served["fallbackRan"], served["refused"]), ("claude-opus-4-8", True, False))
        self.assertEqual((declined["refused"], declined["category"], declined["text"]), (True, "cyber", ""))


class Preflight(unittest.TestCase):
    RESULT = {"topics": [{"request_type": "Find vulnerabilities", "outcome": "prohibited",
                          "source_url": "https://www.anthropic.com/legal/aup"}],
              "guardrails": [{"title": "30-day data retention", "system_action": "Returns 400 error"}]}

    def test_posts_and_prints(self):
        reply = io.BytesIO(json.dumps(self.RESULT).encode())
        with mock.patch("urllib.request.urlopen", return_value=reply) as opened:
            code, out, _ = quiet(preflight.main, ["scan", "my", "site", "--url", "http://127.0.0.1:9/"])
        request = opened.call_args[0][0]
        self.assertEqual((request.full_url, json.loads(request.data)),
                         ("http://127.0.0.1:9/api/check", {"text": "scan my site"}))
        self.assertEqual(code, 0)
        self.assertIn("outcome: prohibited", out)
        self.assertIn("30-day data retention", out)

    def test_server_down_or_wrong_reply(self):
        for fake in ({"side_effect": urllib.error.URLError("refused")}, {"return_value": io.BytesIO(b"[]")}):
            with mock.patch("urllib.request.urlopen", **fake):
                code, _, err = quiet(preflight.main, ["hi"])
            self.assertEqual(code, 1)
            self.assertIn("No usable answer", err)

    def test_bad_input(self):
        for argv in ([], ["hi", "--url", "file:///etc/passwd"]):
            with self.assertRaises(SystemExit) as stop:
                quiet(preflight.main, argv)
            self.assertEqual(stop.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
