#!/usr/bin/env python3
"""Query the Opus 5.6 guardrails dataset. No dependencies.

  guardrails.py stats
  guardrails.py find [words ...] [--layer L] [--category C] [--lane N] [--scope S]
                     [--confidence documented|reported] [--opus-only] [--verified] [--json]
  guardrails.py show ID

As a library:  from guardrails import load, find
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "guardrails.jsonl"
TEXT_KEYS = ("title", "guardrail", "category", "trigger", "system_action", "source_quote")


def load(path=DATA):
    """Return every row as a dict."""
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def find(rows, words=(), layer=None, category=None, lane=None, scope=None, confidence=None,
         opus_only=False, verified=False):
    """Filter rows. Every word must occur in the row text. Best match first."""
    words = [w.lower() for w in words]
    hits = []
    for row in rows:
        if layer and row["layer"] != layer or lane and row["lane"] != lane:
            continue
        if scope and row["scope"] != scope or confidence and row["confidence"] != confidence:
            continue
        if category and category.lower() not in row["category"]:
            continue
        if opus_only and not row["opus_5_6_specific"] or verified and row["quote_verified"] is not True:
            continue
        text = " ".join(str(row.get(key) or "") for key in TEXT_KEYS).lower()
        if all(word in text for word in words):
            hits.append((sum(text.count(word) for word in words), row))
    hits.sort(key=lambda hit: -hit[0])
    return [row for _, row in hits]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("stats")
    show = sub.add_parser("show")
    show.add_argument("id")
    search = sub.add_parser("find")
    search.add_argument("words", nargs="*")
    for name in ("layer", "category", "lane", "scope", "confidence"):
        search.add_argument(f"--{name}")
    search.add_argument("--opus-only", action="store_true")
    search.add_argument("--verified", action="store_true")
    search.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    rows = load()

    if args.command == "stats":
        print(f"rows: {len(rows)}   sources: {len({r['source_url'] for r in rows})}")
        for key in ("layer", "lane", "scope", "confidence", "opus_5_6_specific", "quote_verified"):
            print(f"\n{key}")
            for value, count in Counter(str(r[key]) for r in rows).most_common():
                print(f"  {count:5d}  {value}")
        return 0
    if args.command == "show":
        match = [r for r in rows if r["id"] == args.id]
        if not match:
            print(f"no row with id {args.id}", file=sys.stderr)
            return 1
        print(json.dumps(match[0], indent=2, ensure_ascii=False))
        return 0
    hits = find(rows, args.words, args.layer, args.category, args.lane, args.scope,
                args.confidence, args.opus_only, args.verified)
    if args.json:
        print(json.dumps(hits, indent=1, ensure_ascii=False))
    else:
        for row in hits:
            print(f"{row['id']:18} {row['layer']:15} {row['category'][:24]:24} {row['title']}")
        print(f"\n{len(hits)} of {len(rows)} rows", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
