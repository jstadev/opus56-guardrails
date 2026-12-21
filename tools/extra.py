#!/usr/bin/env python3
"""Build and verify the companion tables: downgrades, routing, requests, switches, messages,
models, prompts, timeline, programs.

  extra.py build    validate raw/extra/*.jsonl and write data/<table>.json and .csv
  extra.py verify   fetch each source URL, check that each quote is on the page, build again
"""
import csv
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import build as core

RAW = core.RAW / "extra"
CACHE = RAW / "_verify.json"
SOURCE = ["source_url", "source_title", "source_quote", "quote_verified", "retrieved"]
TABLES = {
    "downgrades": ["id", "refusal_category", "topic", "verdict", "example_prompt", "example_origin", "target_model",
                   "applies_to", "what_to_do", "confidence"] + SOURCE,
    "switches": ["id", "cause", "kind", "surface", "from_model", "to_model", "automatic", "how_to_control",
                 "how_to_see_it"] + SOURCE,
    "messages": ["id", "message", "surface", "kind", "refusal_category", "meaning", "model_changes",
                 "what_to_do"] + SOURCE,
    "requests": ["id", "topic", "request_type", "example", "example_origin", "outcome", "who_decides",
                 "fallback_model", "legitimate_path", "opus_5_6_specific"] + SOURCE,
    "routing": ["id", "refusal_category", "surface", "triggers", "outcome", "fallback_model",
                "fallback_default", "billed_before_output", "how_to_control", "access_program",
                "notes"] + SOURCE,
    "models": ["id", "model_id", "model_name", "fact", "value", "unit", "notes"] + SOURCE,
    "prompts": ["id", "prompt", "refusal_category", "topic", "expected", "target_model", "why", "language",
                "origin"] + SOURCE,
    "timeline": ["id", "date", "change", "detail", "area", "models", "effect"] + SOURCE,
    "programs": ["id", "program", "tier", "topic", "kind", "rule", "models", "surfaces", "link"] + SOURCE,
}
PREFIX = {"downgrades": "downgrade", "switches": "switch", "messages": "message", "requests": "request",
          "routing": "route", "models": "model", "prompts": "prompt", "timeline": "change", "programs": "program"}
# A table can come from more than one raw file.
FILES = {"downgrades": "downgrades_*.jsonl", "models": "models*.jsonl", "prompts": "prompts_*.jsonl"}
AREAS = ["cyber", "bio", "cryptanalysis", "frontier_llm", "reasoning_extraction", "visual_content",
         "general_harms", "other"]
VERDICTS = ["switches", "may_switch", "blocked", "prohibited", "refused", "needs_verification", "stays"]
REQUIRED = {
    "downgrades": ["refusal_category", "topic", "verdict", "confidence"],
    "switches": ["cause", "kind", "surface"],
    "messages": ["message", "surface", "kind", "meaning"],
    "requests": ["topic", "request_type", "outcome", "who_decides"],
    "routing": ["refusal_category", "surface", "outcome"],
    "models": ["model_id", "model_name", "fact"],
    "prompts": ["prompt", "refusal_category", "topic", "expected", "why", "origin"],
    "timeline": ["date", "change", "area", "effect"],
    "programs": ["program", "topic", "kind", "rule"],
}
ENUMS = {
    ("downgrades", "refusal_category"): set(AREAS),
    ("downgrades", "verdict"): set(VERDICTS),
    ("downgrades", "confidence"): {"documented", "reported"},
    ("requests", "outcome"): {"prohibited", "blocked", "fallback", "refused", "limited", "conditions", "allowed"},
    ("requests", "who_decides"): {"usage_policy", "classifier", "model", "operator", "verification_program"},
    ("prompts", "refusal_category"): set(AREAS) - {"other"} | {"none"},
    ("prompts", "expected"): set(VERDICTS),
    ("prompts", "origin"): {"source", "written"},
    ("timeline", "effect"): {"stricter", "looser", "new", "removed", "clarified"},
    ("routing", "outcome"): {"fallback", "blocked", "paused", "refusal_returned", "not_stated"},
}
# Topics where the dataset never ships an example sentence.
NO_EXAMPLE = {"child_safety", "sexual_content"}


def clean(table, row):
    """Return (row, error)."""
    if not isinstance(row, dict):
        return None, "not an object"
    for key in REQUIRED[table] + ["source_url", "source_quote"]:
        if not isinstance(row.get(key), str) or not row[key].strip():
            return None, f"missing {key}"
    for (name, key), allowed in ENUMS.items():
        if name == table and row[key] not in allowed:
            return None, f"bad {key} {row[key]!r}"
    if not row["source_url"].startswith("https://"):
        return None, "bad source_url"
    if len(row["source_quote"].split()) > core.MAX_QUOTE_WORDS:
        return None, f"quote over {core.MAX_QUOTE_WORDS} words"
    if table == "requests" and row["topic"] in NO_EXAMPLE:
        row["example"] = row["example_origin"] = None
    if table == "downgrades" and row["refusal_category"] == "visual_content":
        row["example_prompt"] = row["example_origin"] = None
    if table == "timeline" and not re.fullmatch(r"20\d\d-\d\d(-\d\d)?", row["date"]):
        return None, f"bad date {row['date']!r}"
    if table == "programs" and not str(row.get("link") or "https://").startswith(("https://", "mailto:")):
        return None, "bad link"
    if table == "models" and row.get("value") in (None, "", []):
        return None, "missing value"
    return row, None


def build(quiet=False):
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    tables, stats = {}, {}
    for table, keys in TABLES.items():
        rows, rejected, seen = [], [], set()
        lines = [(path.name, number, line) for path in sorted(RAW.glob(FILES.get(table, f"{table}.jsonl")))
                 for number, line in enumerate(path.read_text().splitlines(), 1) if line.strip()]
        for name, number, line in lines:
            try:
                row, error = clean(table, json.loads(line))
            except ValueError as exc:
                row, error = None, f"invalid JSON: {exc}"
            if not error:
                same = json.dumps([row.get(k) for k in keys if k not in ("id", "quote_verified")], sort_keys=True)
                error = "duplicate" if same in seen else None
                seen.add(same)
            if error:
                rejected.append({"file": name, "line": number, "reason": error})
                continue
            row["id"] = f"{PREFIX[table]}-{len(rows) + 1:03d}"
            row["quote_verified"] = cache.get(core.qkey(row))
            rows.append({key: row.get(key) for key in keys})
        if table == "downgrades":
            rows.sort(key=lambda r: (r["confidence"] != "documented", AREAS.index(r["refusal_category"]),
                                     VERDICTS.index(r["verdict"])))
            for number, row in enumerate(rows, 1):
                row["id"] = f"{PREFIX[table]}-{number:03d}"
        if table == "timeline":
            rows.sort(key=lambda r: r["date"], reverse=True)
        tables[table] = rows
        (core.OUT / f"{table}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
        with (core.OUT / f"{table}.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: "; ".join(map(str, v)) if isinstance(v, list) else v for k, v in row.items()})
        stats[table] = {"rows": len(rows), "rejected": rejected,
                        "quote_verified": dict(Counter(str(r["quote_verified"]).lower() for r in rows))}
    if not quiet:
        print(json.dumps(stats, indent=1))
    return tables


def verify():
    rows = [row for table in build(quiet=True).values() for row in table]
    urls = sorted({r["source_url"] for r in rows})
    with ThreadPoolExecutor(16) as pool:
        pages = dict(zip(urls, pool.map(core.page_text, urls)))
    cache = {}
    for row in rows:
        page = pages[row["source_url"]]
        cache[core.qkey(row)] = core.quote_on_page(row["source_quote"], page) if len(page) > 400 else None
    CACHE.write_text(json.dumps(cache))
    for row in rows:
        if cache[core.qkey(row)] is not True:
            print("not found:" if cache[core.qkey(row)] is False else "page did not load:", row["id"], row["source_url"])
    build()


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "build"
    {"build": build, "verify": verify}.get(command, lambda: sys.exit(__doc__))()
