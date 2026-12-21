#!/usr/bin/env python3
"""Ask the dataset server which documented rules are closest to a planned prompt.

    python3 preflight.py "your prompt" [--url http://127.0.0.1:8056]

The answer is a text match against the dataset, not a prediction of what Claude does.
The prompt goes to the server at --url only.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

FACTS = ("outcome", "verdict", "refusal_category", "who_decides", "fallback_model", "target_model")


def check(prompt, url):
    request = urllib.request.Request(url.rstrip("/") + "/api/check", json.dumps({"text": prompt}).encode(),
                                     {"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as reply:
        result = json.load(reply)
    if not isinstance(result, dict) or not {"topics", "guardrails"} <= result.keys():
        raise ValueError("the reply has no topics and guardrails lists")
    return result


def report(result):
    lines = ["Closest documented rules. A text match, not a prediction."]
    if not result["topics"] and not result["guardrails"]:
        lines.append("No match. That does not mean the request is allowed.")
    for heading, rows in (("Topics", result["topics"]), ("Guardrails", result["guardrails"])):
        if not rows:
            continue
        lines += ["", f"{heading}:"]
        for row in rows:
            name = row.get("title") or row.get("request_type") or row.get("topic") or row.get("id")
            lines.append(f"- {name}")
            facts = "; ".join(f"{key}: {row[key]}" for key in FACTS if row.get(key))
            for extra in (facts, row.get("system_action"), row.get("legitimate_path"), row.get("source_url")):
                if extra:
                    lines.append(f"  {extra}")
    return "\n".join(lines)


def main(argv):
    parser = argparse.ArgumentParser(description="Show the documented rules closest to a prompt.")
    parser.add_argument("prompt", nargs="+")
    parser.add_argument("--url", default="http://127.0.0.1:8056")
    args = parser.parse_args(argv)
    if not args.url.startswith(("http://", "https://")):
        parser.error("--url must start with http:// or https://")
    try:
        print(report(check(" ".join(args.prompt), args.url)))
    except urllib.error.HTTPError as error:
        print(f"Server error {error.code}: {error.read().decode(errors='replace')}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"No usable answer from {args.url}: {error}. Start the server with: python3 server.py", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
