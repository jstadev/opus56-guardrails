#!/usr/bin/env python3
"""Look up the documented guardrails of Claude Opus 5.6 from the command line. No dependencies."""
import argparse
import json
import os
import sys
from pathlib import Path

# In an installed copy the modules, data/ and web/ share one package folder. Put it first, as in a clone.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mcp_server  # noqa: E402
import server  # noqa: E402


def port(text):
    value = int(text)
    if not 1 <= value <= 65535:
        raise argparse.ArgumentTypeError("must be between 1 and 65535")
    return value


def parse(argv):
    parser = argparse.ArgumentParser(prog="opus56", description=__doc__)
    parser.add_argument("--version", action="version", version=f"opus56 {mcp_server.__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    def add(name, text):
        command = sub.add_parser(name, help=text, description=text)
        if name not in ("serve", "mcp"):
            command.add_argument("--json", action="store_true", help="print JSON")
        return command

    add("check", "find the documented topics closest to a prompt").add_argument("text", nargs="+")
    route = add("route", "show what happens to a flagged request")
    route.add_argument("refusal_category", help="for example cyber, bio or frontier_llm")
    route.add_argument("--surface", help="for example claude_api, claude_apps or claude_code")
    find = add("find", "search the rules by words")
    find.add_argument("words", nargs="+")
    find.add_argument("--limit", type=int, default=10, help=f"most rules to show, 1 to {mcp_server.MAX_LIMIT}")
    add("error", "explain an error, banner or stop reason").add_argument("message", nargs="+")
    serve = add("serve", "start the web app and the JSON API on this computer")
    serve.add_argument("--port", type=port, default=os.environ.get("PORT", "8056"))
    add("mcp", "start the MCP server on stdio")
    return parser.parse_args(argv)


def serve(number):
    os.environ["PORT"] = str(number)
    try:
        server.main()
    except KeyboardInterrupt:
        return 0
    except OSError as error:
        print(f"opus56: cannot use port {number}: {error.strerror}", file=sys.stderr)
        return 1


def main(argv=None):
    args = parse(argv)
    if args.command == "mcp":
        return mcp()
    if args.command == "serve":
        return serve(args.port)
    try:
        if args.command == "check":
            text, data = mcp_server.check_prompt(" ".join(args.text))
        elif args.command == "route":
            text, data = mcp_server.route(args.refusal_category, args.surface)
        elif args.command == "find":
            text, data = mcp_server.search_rules(" ".join(args.words), args.limit)
        else:
            text, data = mcp_server.explain_error(" ".join(args.message))
    except ValueError as error:
        print(f"opus56: {error}", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(errors="replace")  # a Windows pipe cannot write every character
    try:
        print(json.dumps(data, indent=1) if args.json else text, flush=True)
    except BrokenPipeError:
        mcp_server.drop_stdout(sys.stdout)
    return 0


def mcp():
    return mcp_server.main()


if __name__ == "__main__":
    sys.exit(main())
