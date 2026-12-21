#!/usr/bin/env node
import { parseArgs } from "node:util";
import { TABLES, check, explainError, find, load, route } from "./index.mjs";

const HELP = `Documented guardrails of Claude Opus 5.6. It reads local tables and sends nothing.

  opus56-guardrails check "<prompt>"               the documented topics closest to a prompt
  opus56-guardrails route <category> [surface]     what happens to a flagged request (default surface: claude_api)
  opus56-guardrails error "<text>"                 the meaning of an error, banner or stop reason
  opus56-guardrails find <words> [--table T]       rows that hold every word (default table: guardrails)

  --json      print JSON
  --limit N   rows that find prints (default 20, or all rows with --json)
  --help, --version

Exit status: 0 found, 1 nothing found or a failure, 2 bad input. "check" also ends with 0 when no topic is close.
Put -- before a text that starts with a dash.
`;

class BadInput extends Error {}

const LABELS = {
  downgrades: (r) => [r.refusal_category, r.verdict, r.topic],
  routing: (r) => [r.refusal_category, r.surface, r.outcome],
  requests: (r) => [r.topic, r.outcome, r.request_type],
  guardrails: (r) => [r.category, r.scope, r.title],
  switches: (r) => [r.kind, r.surface, r.cause],
  messages: (r) => [r.kind, r.surface, r.message],
  models: (r) => [r.model_id, r.fact, `${r.value} ${r.unit ?? ""}`.trim()],
  prompts: (r) => [r.refusal_category, r.expected, r.prompt],
  programs: (r) => [r.program, r.kind, r.rule],
  timeline: (r) => [r.date, r.effect, r.change],
};
const label = (table, row) => [row.id, ...(LABELS[table]?.(row) ?? [row.source_title])].join("  ");
const fields = (pairs) => pairs.filter(([, value]) => value !== null && value !== undefined)
  .map(([name, value]) => `${`${name}:`.padEnd(14)}${value === true ? "yes" : value === false ? "no" : value}`).join("\n");

/** Each command returns the JSON value, the text and whether it found something. */
const COMMANDS = {
  async check(text) {
    const value = await check(text);
    const topics = value.topics.map((t) => {
      const [area, topic, verdict, model] = t.table === "requests"
        ? [t.topic, t.request_type, t.outcome, t.fallback_model]
        : [t.refusal_category, t.topic, t.verdict, t.target_model];
      return `${t.score.toFixed(2).padStart(6)}  ${area}: ${topic}\n        ${verdict}${model ? ` -> ${model}` : ""}\n        ${t.source_url}`;
    });
    return {
      value, found: true,
      text: `${topics.join("\n") || "No documented topic is close to this text."}\n\n`
        + "This compares words. It does not predict the live classifiers.",
    };
  },

  async route(text, { positionals }) {
    const [category, surface = "claude_api", ...rest] = positionals;
    if (rest.length) throw new BadInput("route takes a category and a surface");
    const rows = await load("routing");
    for (const [name, value, key] of [["category", category, "refusal_category"], ["surface", surface, "surface"]]) {
      const known = [...new Set(rows.map((r) => r[key]))];
      if (!known.includes(value)) throw new BadInput(`unknown ${name} "${value}". Use one of: ${known.join(", ")}`);
    }
    const value = await route(category, surface);
    return {
      value, found: value !== null,
      text: value === null ? `No row for ${category} on ${surface}.` : fields([
        ["category", value.refusal_category], ["surface", value.surface], ["outcome", value.outcome],
        ["model", value.fallback_model], ["fallback", value.fallback_default], ["billed", value.billed_before_output],
        ["control", value.how_to_control], ["access", value.access_program], ["notes", value.notes || null],
        ["source", value.source_url],
      ]),
    };
  },

  async error(text) {
    const value = await explainError(text);
    return {
      value, found: value !== null,
      text: value === null ? "No documented message is close to this text." : fields([
        ["message", value.message], ["match", value.match], ["surface", value.surface], ["kind", value.kind],
        ["meaning", value.meaning], ["what to do", value.what_to_do], ["model changes", value.model_changes],
        ["source", value.source_url],
      ]),
    };
  },

  async find(text, { table, limit }) {
    const rows = await find(text, { table });
    const shown = rows.slice(0, limit ?? 20).map((row) => label(table, row));
    return {
      value: rows.slice(0, limit), found: rows.length > 0,
      text: [...shown, `${shown.length} of ${rows.length} rows`].join("\n"),
    };
  },
};

function parse(argv) {
  let parsed;
  try {
    parsed = parseArgs({
      args: argv, allowPositionals: true, options: {
        json: { type: "boolean" }, help: { type: "boolean", short: "h" }, version: { type: "boolean" },
        table: { type: "string" }, limit: { type: "string" },
      },
    });
  } catch (error) {
    throw new BadInput(error.message);
  }
  const { values, positionals: [name, ...positionals] } = parsed;
  if (values.help || values.version) return { values };
  if (!name) throw new BadInput("name a command: check, route, error or find");
  if (!Object.hasOwn(COMMANDS, name)) throw new BadInput(`unknown command "${name}". Use check, route, error or find`);
  if (name !== "find" && (values.table ?? values.limit) !== undefined) throw new BadInput("--table and --limit work with find only");
  const { table = "guardrails", limit } = values;
  if (!TABLES.includes(table)) throw new BadInput(`unknown table "${table}". Use one of: ${TABLES.join(", ")}`);
  if (limit !== undefined && !/^[1-9]\d{0,5}$/.test(limit)) throw new BadInput("--limit must be a whole number above 0");
  const text = positionals.join(" ");
  if (!text.trim()) throw new BadInput(`${name} needs a text`);
  return { values, name, text, options: { positionals, table, limit: limit && Number(limit) } };
}

async function main(argv) {
  const { values, name, text, options } = parse(argv);
  if (values.help) return console.log(HELP.trimEnd());
  if (values.version) {
    const { readFile } = await import("node:fs/promises");
    return console.log(JSON.parse(await readFile(new URL("../package.json", import.meta.url), "utf8")).version);
  }
  const result = await COMMANDS[name](text, options);
  console.log(values.json ? JSON.stringify(result.value, null, 2) : result.text);
  if (!result.found) process.exitCode = 1;
}

// "| head" closes the pipe early. That is not an error.
process.stdout.on("error", (error) => {
  if (error.code !== "EPIPE") throw error;
  process.exit();
});

main(process.argv.slice(2)).catch((error) => {
  // The library throws RangeError for a text that it does not accept.
  const bad = error instanceof BadInput || error instanceof RangeError;
  console.error(`opus56-guardrails: ${error.message}${bad ? "\nRun opus56-guardrails --help for the commands." : ""}`);
  process.exitCode = bad ? 2 : 1;
});
