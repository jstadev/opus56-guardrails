#!/usr/bin/env python3
"""MCP server on stdio for the Opus 5.6 guardrails dataset. The CLI uses the same lookups. No dependencies.

  opus56-mcp              after an install
  python3 mcp_server.py   from a clone

It speaks MCP 2026-07-28 (metadata on each request) and the earlier versions that open with `initialize`.
"""
import json
import os
import re
import sys
import traceback

import server

__version__ = "1.0.0"
MODERN = "2026-07-28"
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
META = "io.modelcontextprotocol/"
INFO = {"name": "opus56-guardrails", "title": "Opus 5.6 Guardrails", "version": __version__,
        "websiteUrl": "https://opus56.xyz"}
NOTE = "This is a text match with documented rules, not a prediction of the live classifiers."
INSTRUCTIONS = ("Documented guardrails of Claude Opus 5.6: which topics move to another model, stop or stay. "
                "Each result has a source link. " + NOTE)
SOURCE = ("source_url", "source_title", "source_quote", "quote_verified", "retrieved")
MAX_LIMIT = 50


# Lookups. Each one returns (short text, data) and raises ValueError for bad input.

def pick(row, *keys):
    return {key: row.get(key) for key in (*keys, *SOURCE)}


def clean(name, text):
    text = text.strip()
    if not text:
        raise ValueError(f"{name} must not be empty")
    if len(text) > server.MAX_TEXT:
        raise ValueError(f"{name} must be {server.MAX_TEXT} characters or fewer")
    return text


def check_prompt(text):
    ids = {row["model_name"]: row["model_id"] for row in server.STORE.tables["models"]}
    topics, seen = [], set()
    for row in server.STORE.check(clean("text", text))["topics"]:
        name = row.get("request_type") or row.get("topic")
        target = row.get("target_model") or row.get("fallback_model")
        target = ids.get(target, target)
        if target and (name, target) in seen:
            continue  # two tables hold this topic with the same target
        seen.add((name, target))
        topics.append({
            "topic": name,
            "outcome": row.get("verdict") or row.get("outcome") or row.get("expected"),
            "target_model": target,
            "category": row.get("refusal_category") or row.get("topic"),
            "applies_to": row.get("applies_to"),
            "what_to_do": row.get("what_to_do") or row.get("legitimate_path"),
            **pick(row, "id", "score", "matched")})
    lines = [f"{len(topics)} documented topics are close to this text. {NOTE}" if topics else
             f"No documented topic is close to this text. {NOTE}"]
    for number, topic in enumerate(topics, 1):
        rule_of = topic["applies_to"] or []
        other = f" [rule of {', '.join(rule_of)}]" if rule_of and not {"opus_5_6", "all_current"} & set(rule_of) else ""
        lines.append(f"{number}. {topic['topic']}: {topic['outcome']}, target model: "
                     f"{topic['target_model'] or 'none stated'} ({topic['category']}){other}\n   {topic['source_url']}")
    return "\n".join(lines), {"note": NOTE, "topics": topics}


def route(refusal_category, surface=None):
    rows = table = server.STORE.tables["routing"]
    for key, value in (("refusal_category", refusal_category), ("surface", surface)):
        if value is None:
            continue
        known = sorted({row[key] for row in table})
        value = re.sub(r"[\s-]+", "_", value.strip().lower())
        if value not in known:
            raise ValueError(f"{key} must be one of: {', '.join(known)}")
        rows = [row for row in rows if row[key] == value]
    routes = [pick(row, "id", "refusal_category", "surface", "outcome", "fallback_model", "fallback_default",
                   "billed_before_output", "how_to_control", "access_program", "notes") for row in rows]
    lines = [] if routes else ["No source states the outcome for this category on this surface."]
    for row in routes:
        lines.append(f"{row['refusal_category']} on {row['surface']}: {row['outcome']}, target model: "
                     f"{row['fallback_model'] or 'none stated'}, fallback: {row['fallback_default']}"
                     + (f", control: {row['how_to_control']}" if row["how_to_control"] else "")
                     + (f"\n   {row['notes']}" if row["notes"] else "") + f"\n   {row['source_url']}")
    return "\n".join(lines), {"routes": routes}


def squash(text):
    return re.sub(r"[\s`\"']+", " ", text.lower()).strip()


def holds(text, row):
    """True if the text holds the full wording of a documented message. That beats shared words."""
    wording = squash(row["message"])
    # One word is enough only for a value such as "refusal" or "cyber"; "null" and "model" occur anywhere.
    value = row["kind"] in ("stop_reason", "category") and wording != "null"
    return wording == text or (" " in wording or value) and re.search(rf"(?<!\w){re.escape(wording)}(?!\w)", text)


def explain_error(message):
    text = squash(clean("message", message))
    rows = MESSAGES.search(message, 10)
    whole = [row for row in server.STORE.tables["messages"] if holds(text, row)]
    whole.sort(key=lambda row: -len(row["message"]))
    seen = {row["id"] for row in whole}
    top = rows[0]["score"] if rows else 0
    close = [row for row in rows if row["id"] not in seen and row["score"] >= max(server.MIN_SCORE, top * 0.5)]
    found = [pick(row, "id", "message", "surface", "kind", "refusal_category", "meaning", "model_changes",
                  "what_to_do") for row in (whole + close)[:5]]
    lines = [] if found else ["No documented message is close to this text."]
    for number, row in enumerate(found, 1):
        lines.append(f"{number}. {row['message']} ({row['surface']}, {row['kind']})\n   Meaning: {row['meaning']}"
                     + (f"\n   Do: {row['what_to_do']}" if row["what_to_do"] else "") + f"\n   {row['source_url']}")
    return "\n".join(lines), {"messages": found}


def search_rules(query, limit=10):
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
    query = clean("query", query)
    rows, match = server.query("guardrails", {"q": query}), "all_words"
    if not rows:
        rows, match = server.STORE.row_index.search(query, MAX_LIMIT), "closest"
    rules = [pick(row, "id", "title", "guardrail", "layer", "category", "trigger", "system_action", "scope",
                  "opus_5_6_specific", "confidence") for row in rows[:limit]]
    lines = [f"{len(rules)} of {len(rows)} rules"
             + ("." if match == "all_words" else ". No rule has every word; these are the closest.")]
    if not rules:
        lines = ["No rule matches this query."]
    for number, row in enumerate(rules, 1):
        lines.append(f"{number}. {row['title']} ({row['layer']}, {row['scope']})\n   {row['guardrail']}\n"
                     f"   {row['source_url']}")
    return "\n".join(lines), {"total": len(rows), "match": match, "rules": rules}


def compare_models(fact=None):
    facts = {}
    for row in server.STORE.tables["models"]:
        facts.setdefault(row["fact"], []).append(row)
    if fact is None:
        listed = [{"fact": name, "models": len({row["model_id"] for row in rows})} for name, rows in facts.items()]
        return (f"{len(listed)} facts. Name one to compare the models:\n" + ", ".join(sorted(facts)), {"facts": listed})
    name = re.sub(r"[\s-]+", "_", clean("fact", fact).lower())
    if name not in facts:
        near = [known for known in sorted(facts) if any(part in known for part in name.split("_") if len(part) > 2)]
        raise ValueError(f"unknown fact {fact!r}. " + (f"Close names: {', '.join(near)}" if near else
                                                       "Leave fact out to get the list of names"))
    values = [pick(row, "id", "model_id", "model_name", "fact", "value", "unit", "notes") for row in facts[name]]
    lines = [name]
    for row in values:
        value = "not stated" if row["value"] is None else row["value"]
        lines.append(f"{row['model_id']}: {value}{' ' + row['unit'] if row['unit'] else ''}"
                     + (f". {row['notes']}" if row["notes"] else "") + f"\n   {row['source_url']}")
    return "\n".join(lines), {"fact": name, "values": values}


MESSAGES = server.Index(server.STORE.tables["messages"], {"message": 3, "meaning": 1, "refusal_category": 1})


# Tools.

def tool(run, title, description, properties, required=()):
    schema = {"type": "object", "properties": properties, "additionalProperties": False}
    if required:
        schema["required"] = list(required)
    return run, {"name": run.__name__, "title": title, "description": description, "inputSchema": schema,
                 "annotations": {"readOnlyHint": True, "openWorldHint": False}}


def values(key):
    return sorted({row[key] for row in server.STORE.tables["routing"]})


TOOLS = {run.__name__: (run, spec) for run, spec in (
    tool(check_prompt, "Check a prompt",
         "Find the documented Claude Opus 5.6 topics closest to a prompt, with the outcome, target model and source. "
         + NOTE,
         {"text": {"type": "string", "minLength": 1, "maxLength": server.MAX_TEXT,
                   "description": "The prompt to compare. It stays on this computer."}}, ["text"]),
    tool(route, "Route of a refusal category",
         "Show what happens to a flagged Claude Opus 5.6 request: the outcome, target model, fallback default and "
         "control on each surface.",
         {"refusal_category": {"type": "string", "enum": values("refusal_category"),
                               "description": "Value of stop_details.category. \"null\" is a refusal with no category."},
          "surface": {"type": "string", "enum": values("surface"),
                      "description": "One product or platform. Leave out for all."}}, ["refusal_category"]),
    tool(explain_error, "Explain an error",
         "Find the documented meaning and next step for an error, banner, stop reason or refusal message from Claude.",
         {"message": {"type": "string", "minLength": 1, "maxLength": server.MAX_TEXT,
                      "description": "The message text, as shown."}}, ["message"]),
    tool(search_rules, "Search the rules",
         "Search the documented Claude Opus 5.6 guardrails by words. Each rule has a source link and a quote.",
         {"query": {"type": "string", "minLength": 1, "maxLength": server.MAX_TEXT, "description": "Words to find."},
          "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIMIT, "default": 10,
                    "description": "Most rules to return."}}, ["query"]),
    tool(compare_models, "Compare models",
         "Compare one documented safeguard fact across Claude models. Without a fact, list the names of the facts.",
         {"fact": {"type": "string", "description": "Name of the fact, for example fallback_model_cyber."}}),
)}


def call_tool(name, arguments):
    run, spec = TOOLS[name]
    schema = spec["inputSchema"]
    try:
        for key in schema.get("required", ()):
            if key not in arguments:
                raise ValueError(f"{key} is required")
        for key, value in arguments.items():
            if key not in schema["properties"]:
                raise ValueError(f"unknown argument {key}; use: {', '.join(schema['properties'])}")
            kind = schema["properties"][key]["type"]
            if type(value) is not {"string": str, "integer": int}[kind]:
                raise ValueError(f"{key} must be of type {kind}")
        text, data = run(**arguments)
    except ValueError as error:
        return {"content": [{"type": "text", "text": f"Error: {error}"}], "isError": True}
    return {"content": [{"type": "text", "text": text}], "structuredContent": data, "isError": False}


# Protocol.

class RpcError(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.body = {"code": code, "message": message, **({"data": data} if data else {})}


class Session:
    """One client on stdio. `legacy` holds the version that `initialize` negotiated."""
    legacy = None

    def answer(self, line):
        """Return the reply to one line, or None when the line needs no reply."""
        try:
            message = json.loads(line)
        except (ValueError, RecursionError):
            return {"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}}
        if isinstance(message, list) and message:  # version 2025-03-26 has batches
            return [reply for reply in map(self.reply, message) if reply] or None
        return self.reply(message)

    def reply(self, message):
        known = message if isinstance(message, dict) else {}
        if "method" not in known and ("result" in known or "error" in known):
            return None  # a response, and this server sends no requests
        ident = {"id": known["id"]} if type(known.get("id")) in (str, int) else {}
        try:
            if known.get("jsonrpc") != "2.0" or not isinstance(known.get("method"), str) or "id" in known and not ident:
                raise RpcError(-32600, "Invalid request")
            if not ident:
                return None  # a notification
            params = known.get("params", {})
            if not isinstance(params, dict):
                raise RpcError(-32602, "params must be an object")
            if known["method"] == "subscriptions/listen" and self.is_modern(params):
                # The tool list is fixed, so the server agrees to no event and the stream stays silent.
                return {"jsonrpc": "2.0", "method": "notifications/subscriptions/acknowledged",
                        "params": {"_meta": {META + "subscriptionId": known["id"]}, "notifications": {}}}
            return {"jsonrpc": "2.0", **ident, "result": self.result(known["method"], params)}
        except RpcError as error:
            return {"jsonrpc": "2.0", **ident, "error": error.body}
        except Exception:
            traceback.print_exc(file=sys.stderr)
            return {"jsonrpc": "2.0", **ident, "error": {"code": -32603, "message": "Internal error"}}

    def is_modern(self, params):
        """True for a request with 2026-07-28 metadata. Raise if the metadata is wrong."""
        meta = params.get("_meta", {})
        if not isinstance(meta, dict):
            raise RpcError(-32602, "_meta must be an object")
        if META + "protocolVersion" not in meta:
            return False
        version = meta[META + "protocolVersion"]
        if not isinstance(version, str):
            raise RpcError(-32602, f"{META}protocolVersion must be a string")
        if version != MODERN:
            raise RpcError(-32022, "Unsupported protocol version", {"supported": [MODERN], "requested": version})
        if not isinstance(meta.get(META + "clientCapabilities"), dict):
            raise RpcError(-32602, f"_meta must hold the object {META}clientCapabilities")
        return True

    def result(self, method, params):
        if method == "initialize":
            wanted = params.get("protocolVersion")
            if not isinstance(wanted, str):
                raise RpcError(-32602, "protocolVersion must be a string")
            self.legacy = wanted if wanted in LEGACY else LEGACY[0]
            return {"protocolVersion": self.legacy, "capabilities": {"tools": {}}, "serverInfo": INFO,
                    "instructions": INSTRUCTIONS}
        modern = self.is_modern(params)
        if method == "ping" and not modern:
            return {}
        if not modern and not self.legacy:
            raise RpcError(-32602, f"Send initialize first, or put {META}protocolVersion and "
                                   f"{META}clientCapabilities in params._meta")
        cache = {"ttlMs": 3_600_000, "cacheScope": "public"} if modern else {}
        if method == "server/discover" and modern:
            result = {"supportedVersions": [MODERN], "capabilities": {"tools": {}}, "instructions": INSTRUCTIONS, **cache}
        elif method == "tools/list":
            if params.get("cursor") is not None:
                raise RpcError(-32602, "Invalid cursor")
            result = {"tools": [spec for _, spec in TOOLS.values()], **cache}
        elif method == "tools/call":
            name, arguments = params.get("name"), params.get("arguments", {})
            if not isinstance(name, str) or name not in TOOLS:
                raise RpcError(-32602, f"Unknown tool: {name}")
            if not isinstance(arguments, dict):
                raise RpcError(-32602, "arguments must be an object")
            result = call_tool(name, arguments)
        else:
            raise RpcError(-32601, f"Method not found: {method}")
        return {"resultType": "complete", **result, "_meta": {META + "serverInfo": INFO}} if modern else result


def drop_stdout(stream):
    """The reader is gone. Send what is left to null, so that Python can exit without an error."""
    os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())


def main():
    if sys.stdin.isatty():
        print("MCP server on stdio. Add it to an MCP client. Press Ctrl+C to stop.", file=sys.stderr)
    stdout, sys.stdout = sys.stdout, sys.stderr  # only protocol messages go to stdout
    session = Session()
    try:
        for line in sys.stdin.buffer:
            reply = session.answer(line) if line.strip() else None
            if reply:
                stdout.buffer.write(json.dumps(reply).encode() + b"\n")
                stdout.buffer.flush()
    except KeyboardInterrupt:
        pass
    except BrokenPipeError:
        drop_stdout(stdout)
    finally:
        sys.stdout = stdout
    return 0


if __name__ == "__main__":
    sys.exit(main())
