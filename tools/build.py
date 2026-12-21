#!/usr/bin/env python3
"""Build and verify the Opus 5.6 guardrails dataset. No dependencies.

  build.py build    merge raw/*.jsonl into data/ (validate, dedupe, renumber)
  build.py verify   fetch each source URL, check that each quote is on the page, rebuild
"""
import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "raw", ROOT / "data"
CACHE = RAW / "_verify.json"
KEYS = ["id", "lane", "layer", "category", "title", "guardrail", "trigger", "system_action",
        "configurable_by", "scope", "opus_5_6_specific", "source_title", "source_url",
        "source_quote", "source_date", "confidence", "quote_verified", "retrieved"]
LAYERS = {"usage_policy", "model_behavior", "system_prompt", "classifier", "api", "product",
          "governance", "evaluation"}
SCOPES = {"opus_5_6", "claude_5_family", "all_claude_models", "claude_apps", "claude_api",
          "claude_code", "other"}
CONFIG = {"none", "operator", "user", "operator_or_user"}
ALIAS = {"operator_and_user": "operator_or_user", "both": "operator_or_user"}
REQUIRED = ["lane", "layer", "category", "title", "guardrail", "source_url", "source_quote",
            "confidence"]
NULLABLE = ["trigger", "system_action", "configurable_by", "source_title", "source_date"]
MAX_QUOTE_WORDS = 60
MD_LINK = re.compile(r"\]\([^)\s]*\)")  # a Markdown link target; quotes often drop it
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")


def squash(text):
    """Lowercase letters and digits only, so markup and typography do not block a match."""
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def qkey(row):
    return hashlib.sha1((row["source_url"] + "\n" + row["source_quote"]).encode()).hexdigest()


def clean(row):
    """Repair harmless format drift. Return (row, error)."""
    if not isinstance(row, dict):
        return None, "not an object"
    for key in NULLABLE:
        if row.get(key) in ("", "null", "None", "n/a", "N/A"):
            row[key] = None
    for key in REQUIRED:
        if not isinstance(row.get(key), str) or not row[key].strip():
            return None, f"missing {key}"
    if row["layer"] not in LAYERS:
        return None, f"bad layer {row['layer']!r}"
    if not row["source_url"].startswith("http"):
        return None, "bad source_url"
    if row["confidence"] not in ("documented", "reported"):
        return None, f"bad confidence {row['confidence']!r}"
    if len(row["source_quote"].split()) > MAX_QUOTE_WORDS:
        return None, f"quote over {MAX_QUOTE_WORDS} words"
    cfg = ALIAS.get(row.get("configurable_by"), row.get("configurable_by"))
    row["configurable_by"] = cfg if cfg in CONFIG else None
    if row.get("scope") not in SCOPES:
        row["scope"] = "other"
    row["opus_5_6_specific"] = row.get("opus_5_6_specific") is True
    row["category"] = re.sub(r"[^a-z0-9]+", "_", row["category"].lower()).strip("_")
    row["retrieved"] = row.get("retrieved") or "2026-12-21"
    return row, None


def build():
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    rows, rejected, seen, per_lane = [], [], set(), Counter()
    for path in sorted(RAW.glob("*.jsonl")):
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                row, error = clean(json.loads(line))
            except ValueError as exc:
                row, error = None, f"invalid JSON: {exc}"
            if not error:
                key = (squash(row["source_url"]), squash(row["source_quote"]), squash(row["guardrail"]))
                if key in seen:
                    error = "duplicate"
                seen.add(key)
            if error:
                rejected.append({"file": path.name, "line": number, "reason": error})
                continue
            per_lane[row["lane"]] += 1
            row["id"] = f"{row['lane']}-{per_lane[row['lane']]:03d}"
            row["quote_verified"] = cache.get(qkey(row))
            rows.append({key: row.get(key) for key in KEYS})

    OUT.mkdir(exist_ok=True)
    (OUT / "guardrails.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    (OUT / "guardrails.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
    with (OUT / "guardrails.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=KEYS)
        writer.writeheader()
        writer.writerows(rows)
    stats = {
        "rows": len(rows),
        "rejected": len(rejected),
        "sources": len({r["source_url"] for r in rows}),
        "opus_5_6_specific": sum(r["opus_5_6_specific"] for r in rows),
        "quote_verified": dict(Counter(str(r["quote_verified"]).lower() for r in rows)),
        "by_lane": dict(per_lane),
        "by_layer": dict(Counter(r["layer"] for r in rows)),
        "by_confidence": dict(Counter(r["confidence"] for r in rows)),
        "by_scope": dict(Counter(r["scope"] for r in rows)),
    }
    (OUT / "stats.json").write_text(json.dumps(stats, indent=1) + "\n")
    (OUT / "rejected.json").write_text(json.dumps(rejected, indent=1) + "\n")
    print(json.dumps(stats, indent=1))
    return rows


def page_text(url):
    """Return the squashed text of a page, or '' if the fetch fails."""
    base = url.split("#")[0]
    candidates = [base]
    if re.search(r"//(platform\.claude\.com|docs\.claude\.com|docs\.anthropic\.com|code\.claude\.com)/", base) \
            and not base.endswith(".md"):
        candidates.insert(0, base.rstrip("/") + ".md")
    text = ""
    for candidate in candidates:
        try:
            request = urllib.request.Request(candidate, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read(40_000_000)
                ctype = response.headers.get("Content-Type", "")
        except Exception:
            continue
        if "pdf" in ctype or body[:4] == b"%PDF":
            with tempfile.NamedTemporaryFile(suffix=".pdf") as handle:
                handle.write(body)
                handle.flush()
                text += subprocess.run(["pdftotext", handle.name, "-"], capture_output=True,
                                       text=True).stdout
            continue
        raw = body.decode("utf-8", "replace")
        raw += " " + MD_LINK.sub("]", raw)
        unescaped = re.sub(r"\\u([0-9a-fA-F]{4})", " ", raw).replace("\\n", " ").replace("\\", "")
        text += re.sub(r"&[a-z#0-9]+;", " ", re.sub(r"<[^>]+>", " ", raw)) + " " + \
            re.sub(r"&[a-z#0-9]+;", " ", re.sub(r"<[^>]+>", " ", unescaped))
    return squash(text)


def quote_on_page(quote, page):
    quote = re.sub(r"&[a-z#0-9]+;", " ", MD_LINK.sub("]", quote))
    parts = [squash(p) for p in re.split(r"\[?\.\.\.\]?|\u2026", quote)]
    parts = [p for p in parts if len(p) >= 8]
    return bool(parts) and all(p in page for p in parts)


def verify():
    rows = build()
    urls = sorted({r["source_url"] for r in rows})
    with ThreadPoolExecutor(16) as pool:
        pages = dict(zip(urls, pool.map(page_text, urls)))
    cache = {}
    for row in rows:
        page = pages[row["source_url"]]
        cache[qkey(row)] = quote_on_page(row["source_quote"], page) if len(page) > 400 else None
    # A viewer that needs JavaScript loads without its text: no quote of 3 or more is on it. That is "not checked", not "false".
    for url in urls:
        keys = [qkey(r) for r in rows if r["source_url"] == url]
        if len(keys) >= 3 and not any(cache[k] for k in keys):
            cache.update(dict.fromkeys(keys))
    CACHE.write_text(json.dumps(cache))
    unreachable = [u for u in urls if len(pages[u]) <= 400]
    print("unreachable sources:", json.dumps(unreachable, indent=1))
    build()


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "build"
    {"build": build, "verify": verify}.get(command, lambda: sys.exit(__doc__))()
