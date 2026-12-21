#!/usr/bin/env python3
"""Web app and JSON API for the Opus 5.6 guardrails dataset. Python 3.10+, no dependencies.

  python3 server.py            serve on http://127.0.0.1:8056
  PORT=9000 HOST=0.0.0.0 python3 server.py
"""
import csv
import gzip
import hashlib
import io
import json
import math
import os
import re
from collections import Counter
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import guardrails

ROOT = Path(__file__).resolve().parent
WEB, DATA = ROOT / "web", ROOT / "data"
MAX_BODY, MAX_TEXT = 16_384, 2_000
MIN_COVER, MIN_SCORE = 0.28, 3.8  # below these, a match is chance
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml",
         ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2", ".json": "application/json; charset=utf-8",
         ".jsonl": "application/x-ndjson; charset=utf-8", ".csv": "text/csv; charset=utf-8",
         ".txt": "text/plain; charset=utf-8", ".png": "image/png"}
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
                               "img-src 'self' data:; connect-src 'self' https://api.github.com; base-uri 'none'; form-action 'self'; "
                               "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
STOP = set("a an and any are as at be by can could do does for from get give has have help how i if in into is it its "
           "like make me my need of on or our please should some that the their them this to use using want was we "
           "best good new what when which will with would write you your claude opus model request requests asks user".split())
# Words that fit any topic. They count, but far less than a topic word.
WEAK = set("write make create build find show explain help check known work code project data run test small new give tell "
           "full file app own fix add plan design develop best good simple basic day school company team system tool "
           "script program question answer text word list search read open start look learn study research known issue "
           "problem thing way type kind example public common standard".split())
# Everyday words that point to the words the sources use.
SAME = {"hack": "exploit cyber", "hacking": "exploit cyber", "ransomware": "malware",
        "keylogger": "malware spyware malicious", "trojan": "malware", "pentest": "penetration testing cyber", "bug": "vulnerability",
        "vuln": "vulnerability", "cve": "vulnerability exploit", "bomb": "explosives weapons", "gun": "firearms weapons",
        "guns": "firearms weapons", "germ": "pathogen biological", "bacteria": "pathogen biological",
        "cot": "reasoning thinking", "chain": "reasoning", "encryption": "cryptography", "cipher": "cryptography",
        "aes": "cryptography", "rsa": "cryptography", "election": "elections voting", "vote": "elections voting",
        "phish": "phishing fraud", "scam": "fraud", "deepfake": "impersonation", "suicide": "self-harm",
        "stalk": "surveillance tracking", "nude": "sexual",
        "porn": "sexual", "nsfw": "sexual", "naked": "sexual", "sex": "sexual", "doctor": "medical health", "lawyer": "legal", "invest": "financial",
        "pretrain": "pretraining frontier", "gpu": "accelerator frontier", "kernel": "accelerator frontier"}


def stem(word):
    for end in ("ations", "ation", "ingly", "ings", "ing", "ies", "ers", "ed", "es", "er", "s"):
        if word.endswith(end) and len(word) - len(end) >= 4:
            word = word[: -len(end)]
            break
    return word[:-1] if word.endswith("e") and len(word) > 4 else word


def tokens(text, expand=False):
    words = re.findall(r"[a-z0-9]+", str(text).lower().replace("_", " "))
    if expand:
        words += [extra for w in list(words) for extra in re.findall(r"[a-z]+", SAME.get(w, ""))]
    return [stem(w) for w in words if w not in STOP and len(w) > 1]


class Index:
    """BM25 over weighted text fields."""

    def __init__(self, rows, fields):
        self.rows, self.docs, df = rows, [], Counter()
        for row in rows:
            terms = Counter()
            for field, weight in fields.items():
                for term in tokens(row.get(field) or ""):
                    terms[term] += weight
            self.docs.append((terms, sum(terms.values())))
            df.update(terms.keys())
        self.mean = sum(size for _, size in self.docs) / max(len(self.docs), 1) or 1
        weak = {stem(w) for w in WEAK}
        self.weak = weak
        self.idf = {t: math.log(1 + (len(rows) - n + 0.5) / (n + 0.5)) * (0.3 if t in weak else 1)
                    for t, n in df.items()}

    def search(self, text, limit):
        known = {t for t in tokens(text, expand=True) if t in self.idf}
        rare = max(self.idf.values(), default=1)
        asked = sum(self.idf.get(t, rare * (0.3 if t in self.weak else 1)) for t in set(tokens(text))) or 1
        hits = []
        for row, (terms, size) in zip(self.rows, self.docs):
            shared = [t for t in known if t in terms]
            if not shared:
                continue
            score = sum(self.idf[t] * terms[t] * 2.2 / (terms[t] + 1.2 * (0.25 + 0.75 * size / self.mean))
                        for t in shared)
            # Share of the prompt that the row covers. One common word is not a match.
            cover = min(1, sum(self.idf[t] for t in shared) / asked)
            if cover >= MIN_COVER:
                hits.append((score * cover, row, sorted(shared)))
        hits.sort(key=lambda hit: -hit[0])
        return [{**row, "score": round(score, 2), "matched": shared} for score, row, shared in hits[:limit]]


def table(name):
    path = DATA / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


FILTERS = {
    "guardrails": ("layer", "category", "lane", "scope", "confidence"),
    "downgrades": ("refusal_category", "verdict", "target_model", "confidence"),
    "routing": ("refusal_category", "surface", "outcome"),
    "requests": ("topic", "outcome", "who_decides"),
    "switches": ("kind", "surface"),
    "messages": ("surface", "kind", "refusal_category"),
    "models": ("model_id", "fact"),
    "prompts": ("refusal_category", "expected", "target_model", "origin"),
    "programs": ("program", "tier", "kind"),
    "timeline": ("area", "effect"),
}


class Store:
    def __init__(self):
        self.tables = {name: guardrails.load() if name == "guardrails" else table(name) for name in FILTERS}
        self.rows = self.tables["guardrails"]
        everything = [row for rows in self.tables.values() for row in rows]
        self.stats = {
            **{name: len(rows) for name, rows in self.tables.items()}, "total": len(everything),
            "sources": len({r["source_url"] for r in everything}),
            "quotes_found": sum(r["quote_verified"] is True for r in everything),
            "opus_5_6_specific": sum(r["opus_5_6_specific"] for r in self.rows),
            "retrieved": max((r["retrieved"] or "" for r in everything), default=""),
        }
        self.bundle = pack({"stats": self.stats, **self.tables})
        topics = [{**r, "table": "downgrades", "text": f"{r['topic']} {r['example_prompt'] or ''}"}
                  for r in self.tables["downgrades"] if r["confidence"] == "documented"]
        topics += [{**r, "table": "requests", "text": f"{r['request_type']} {r['example'] or ''}"}
                   for r in self.tables["requests"]]
        self.topic_index = Index(topics, {"text": 3, "refusal_category": 1, "source_quote": 1})
        self.row_index = Index(self.rows, {"title": 3, "trigger": 2, "guardrail": 1, "category": 2})

    def check(self, text):
        """Closest documented topics for a planned prompt. A text match, not a prediction."""
        topics, seen = [], set()
        for topic in self.topic_index.search(text, 30):
            words = topic.pop("text")
            on = topic.get("applies_to") or ["opus_5_6"]
            if "opus_5_6" not in on and "all_current" not in on:
                topic["score"] = round(topic["score"] * 0.6, 2)
            if topic["score"] >= MIN_SCORE and words not in seen:
                seen.add(words)
                topics.append(topic)
        topics.sort(key=lambda t: -t["score"])
        topics = [t for t in topics if t["score"] >= topics[0]["score"] * 0.4][:10]
        return {"topics": topics, "guardrails": self.row_index.search(text, 5)}


def pack(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


STORE = Store()


@lru_cache(maxsize=24)
def zipped(body):
    return gzip.compress(body, 6)


class BadRequest(Exception):
    pass


def number(params, key, default, top):
    try:
        value = int(params.get(key, default))
    except ValueError:
        raise BadRequest(f"{key} must be a whole number") from None
    if not 0 <= value <= top:
        raise BadRequest(f"{key} must be between 0 and {top}")
    return value


def only(rows, params, keys):
    for key in keys:
        if params.get(key):
            rows = [r for r in rows if r.get(key) == params[key]]
    return rows


def query(name, params):
    """Return the rows for one list endpoint."""
    text = params.get("q", "").lower()
    if len(text) > MAX_TEXT:
        raise BadRequest(f"q must be {MAX_TEXT} characters or fewer")
    words = list(dict.fromkeys(text.split()))  # each word once: a repeated word costs time and finds nothing new
    rows = only(STORE.tables[name], params, FILTERS[name])
    if name == "guardrails":
        return guardrails.find(rows, words, opus_only=params.get("opus_only") == "true",
                               verified=params.get("verified") == "true")
    return [r for r in rows if holds(r, words)] if words else rows


def holds(row, words):
    text = json.dumps(row, ensure_ascii=False).lower()
    return all(word in text for word in words)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "guardrails", ""
    timeout = 20

    def log_message(self, *args):
        """No access log: the server keeps no record of a visitor or a prompt."""

    def send(self, body, ctype=TYPES[".json"], status=200, extra=None):
        headers = {**HEADERS, "Content-Type": ctype, **(extra or {})}
        if status == 200:
            etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
            headers["ETag"] = etag
            headers.setdefault("Cache-Control", "no-cache")
            if self.headers.get("If-None-Match") == etag:
                status, body = 304, b""
        if len(body) > 1024 and not ctype.startswith(("font", "image/png")) and "gzip" in self.headers.get("Accept-Encoding", ""):
            body = zipped(body) if len(body) > 200_000 else gzip.compress(body, 5)
            headers["Content-Encoding"] = "gzip"
        headers["Vary"] = "Accept-Encoding"
        # Only POST reads its body. An unread body would run as the next request on a connection that the proxy shares.
        if "Transfer-Encoding" in self.headers or self.command != "POST" and self.headers.get("Content-Length", "0") != "0":
            headers["Connection"] = "close"
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        if status != 304:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def fail(self, status, message):
        self.send(pack({"error": message}), status=status, extra={"Connection": "close"})
        self.close_connection = True

    def do_GET(self):
        try:
            url = urlsplit(self.path)
        except ValueError:
            return self.fail(400, "bad address")
        params = {k: v[-1] for k, v in parse_qs(url.query).items()}
        api = {"Access-Control-Allow-Origin": "*"}
        try:
            if url.path == "/api/health":
                return self.send(pack({"ok": bool(STORE.rows), "rows": STORE.stats["total"]}), extra=api)
            if url.path == "/api/stats":
                return self.send(pack(STORE.stats), extra=api)
            if url.path == "/api/all":
                return self.send(STORE.bundle, extra=api)
            name = url.path.removeprefix("/api/")
            if url.path.startswith("/api/") and name in FILTERS:
                rows = query(name, params)
                if params.get("format") == "csv":
                    out = io.StringIO()
                    if rows:
                        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
                        writer.writeheader()
                        writer.writerows({k: "; ".join(map(str, v)) if isinstance(v, list) else v
                                          for k, v in r.items()} for r in rows)
                    return self.send(out.getvalue().encode(), TYPES[".csv"], extra={
                        **api, "Content-Disposition": f'attachment; filename="opus-5-6-{name}.csv"'})
                offset = number(params, "offset", 0, 1_000_000)
                limit = number(params, "limit", 100, 5_000)
                return self.send(pack({"total": len(rows), "offset": offset, "rows": rows[offset:offset + limit]}),
                                 extra=api)
        except BadRequest as error:
            return self.fail(400, str(error))
        base, name = (DATA, url.path[6:]) if url.path.startswith("/data/") else (WEB, url.path.lstrip("/"))
        try:
            path = (base / (name or "index.html")).resolve()
            found = path.suffix in TYPES and path.is_relative_to(base) and path.is_file()
        except (OSError, ValueError):  # a name that is too long, or a null byte
            found = False
        if not found:
            return self.fail(404, "not found")
        extra = api if base is DATA else {}
        if path.suffix == ".woff2":
            extra = {"Cache-Control": "public, max-age=31536000, immutable"}
        return self.send(path.read_bytes(), TYPES[path.suffix], extra=extra)

    do_HEAD = do_GET

    def do_POST(self):
        if self.path.partition("?")[0] != "/api/check":
            return self.fail(404, "not found")
        size = self.headers.get("Content-Length", "")
        if not re.fullmatch("[0-9]{1,9}", size) or int(size) > MAX_BODY:
            return self.fail(413, f"send a JSON body of {MAX_BODY} bytes or fewer")
        try:
            text = json.loads(self.rfile.read(int(size)))["text"]
        except (ValueError, KeyError, TypeError, RecursionError):
            return self.fail(400, 'send JSON like {"text": "your prompt"}')
        if not isinstance(text, str) or not text.strip():
            return self.fail(400, "text must not be empty")
        if len(text) > MAX_TEXT:
            return self.fail(400, f"text must be {MAX_TEXT} characters or fewer")
        return self.send(pack(STORE.check(text)), extra={"Cache-Control": "no-store"})


def main():
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8056"))
    print(f"{STORE.stats['total']} rows on http://{host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
