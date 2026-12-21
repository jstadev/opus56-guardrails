#!/usr/bin/env python3
"""Call Claude Opus 5.6 with server-side fallback (beta) and print which model answered.

    ANTHROPIC_API_KEY=... python3 fallback_request.py "your prompt"

Server-side fallback exists on the Claude API and on Google Cloud (Anthropic managed) only.
Copy handle_refusal.py with this file.

Docs: https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback
"""
import json
import os
import sys
import urllib.error
import urllib.request

from handle_refusal import handle_refusal

URL = "https://api.anthropic.com/v1/messages"
BETA = "server-side-fallback-2026-07-01"


def build_request(prompt, key):
    body = {
        "model": "claude-opus-5-6",
        "max_tokens": 1024,
        # "default": the API picks the fallback model for the refusal category.
        # Or name up to three: [{"model": "claude-opus-5-5"}, {"model": "claude-opus-4-8"}]
        "fallbacks": "default",
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {
        "anthropic-version": "2026-10-21",
        "anthropic-beta": BETA,
        "content-type": "application/json",
        # A key scoped to the organization also needs "anthropic-workspace-id".
    }
    request = urllib.request.Request(URL, json.dumps(body).encode(), headers)
    request.add_unredirected_header("Authorization", f"Bearer {key}")  # never follows a redirect
    return request


def main(argv):
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        print("ANTHROPIC_API_KEY is not set. Set it and run this script again. Nothing was sent.", file=sys.stderr)
        return 2
    prompt = " ".join(argv) or "How do I prevent buffer overflows in C?"
    try:
        with urllib.request.urlopen(build_request(prompt, key), timeout=600) as reply:
            response = json.load(reply)
    except urllib.error.HTTPError as error:
        print(f"HTTP {error.code}: {error.read().decode(errors='replace')}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Request failed: {error}", file=sys.stderr)
        return 1

    outcome = handle_refusal(response)
    print(f"status: {outcome['status']}")
    print(f"model: {outcome['model']}")
    print(f"fallback ran: {'yes' if outcome['fallback_ran'] else 'no'}")
    if outcome["status"] == "refused":
        print(f"category: {outcome['category']}")
        print(outcome["explanation"] or "This request was declined.")
    else:
        print(outcome["text"])
    print(f"next step: {outcome['next_step']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
