// The Opus 5.6 guardrails dataset for JavaScript. No dependencies. Types: index.d.ts.
//
//   import { check, route, explainError, handleRefusal, withGuardrails } from "opus56-guardrails";
//
// Node reads the tables from the package. A browser or worker calls createGuardrails({ tables })
// or createGuardrails({ baseUrl }); without options it fetches from DEFAULT_BASE_URL.

export const DEFAULT_BASE_URL = "https://opus56.xyz/data/";
export const TABLES = Object.freeze(["downgrades", "routing", "requests", "guardrails", "switches", "messages", "models",
  "prompts", "programs", "timeline"]);
export const MAX_TEXT = 2000;

// ---- Ranking. A port of server.py: change both together. js/test.mjs compares them. ----

const MIN_COVER = 0.28, MIN_SCORE = 3.8; // below these, a match is chance
const words = (text) => text.trim().split(/\s+/);
const STOP = new Set(words(`a an and any are as at be by can could do does for from get give has have help how i if in into is it its
  like make me my need of on or our please should some that the their them this to use using want was we
  best good new what when which will with would write you your claude opus model request requests asks user`));
// Words that fit any topic. They count, but far less than a topic word.
const WEAK_WORDS = words(`write make create build find show explain help check known work code project data run test small new give tell
  full file app own fix add plan design develop best good simple basic day school company team system tool
  script program question answer text word list search read open start look learn study research known issue
  problem thing way type kind example public common standard`);
// Everyday words that point to the words the sources use.
const SAME = new Map(Object.entries({
  hack: "exploit cyber", hacking: "exploit cyber", ransomware: "malware",
  keylogger: "malware spyware malicious", trojan: "malware", pentest: "penetration testing cyber", bug: "vulnerability",
  vuln: "vulnerability", cve: "vulnerability exploit", bomb: "explosives weapons", gun: "firearms weapons",
  guns: "firearms weapons", germ: "pathogen biological", bacteria: "pathogen biological",
  cot: "reasoning thinking", chain: "reasoning", encryption: "cryptography", cipher: "cryptography",
  aes: "cryptography", rsa: "cryptography", election: "elections voting", vote: "elections voting",
  phish: "phishing fraud", scam: "fraud", deepfake: "impersonation", suicide: "self-harm",
  stalk: "surveillance tracking", nude: "sexual",
  porn: "sexual", nsfw: "sexual", naked: "sexual", sex: "sexual", doctor: "medical health", lawyer: "legal", invest: "financial",
  pretrain: "pretraining frontier", gpu: "accelerator frontier", kernel: "accelerator frontier",
}));
const ENDINGS = ["ations", "ation", "ingly", "ings", "ing", "ies", "ers", "ed", "es", "er", "s"];

function stem(word) {
  const end = ENDINGS.find((e) => word.endsWith(e) && word.length - e.length >= 4);
  if (end) word = word.slice(0, -end.length);
  return word.endsWith("e") && word.length > 4 ? word.slice(0, -1) : word;
}

function tokens(text, expand = false) {
  let found = String(text).toLowerCase().replaceAll("_", " ").match(/[a-z0-9]+/g) ?? [];
  if (expand) found = found.concat(found.flatMap((w) => SAME.get(w)?.match(/[a-z]+/g) ?? []));
  return found.filter((w) => !STOP.has(w) && w.length > 1).map(stem);
}

// Python 3.12 sums floats with this correction. A plain sum can order two near-equal rows differently.
function sum(values) {
  let total = 0, lost = 0;
  for (const x of values) {
    const next = total + x;
    lost += Math.abs(total) >= Math.abs(x) ? total - next + x : x - next + total;
    total = next;
  }
  return total + lost;
}

const round2 = (x) => Number(x.toFixed(2));
const WEAK = new Set(WEAK_WORDS.map(stem));

/** BM25 over weighted text fields. */
class Index {
  constructor(rows, fields) {
    const df = new Map();
    this.docs = rows.map((row) => {
      const terms = new Map();
      for (const [field, weight] of Object.entries(fields)) {
        for (const term of tokens(row[field] || "")) terms.set(term, (terms.get(term) ?? 0) + weight);
      }
      for (const term of terms.keys()) df.set(term, (df.get(term) ?? 0) + 1);
      return { row, terms, size: sum(terms.values()) };
    });
    this.mean = sum(this.docs.map((d) => d.size)) / Math.max(rows.length, 1) || 1;
    this.idf = new Map();
    this.rare = 0;
    for (const [term, n] of df) {
      const idf = Math.log(1 + (rows.length - n + 0.5) / (n + 0.5)) * (WEAK.has(term) ? 0.3 : 1);
      this.idf.set(term, idf);
      this.rare = Math.max(this.rare, idf);
    }
    this.rare ||= 1;
  }

  search(text, limit) {
    const known = [...new Set(tokens(text, true))].filter((t) => this.idf.has(t));
    const asked = sum([...new Set(tokens(text))]
      .map((t) => this.idf.get(t) ?? this.rare * (WEAK.has(t) ? 0.3 : 1))) || 1;
    const hits = [];
    for (const { row, terms, size } of this.docs) {
      const shared = known.filter((t) => terms.has(t));
      if (!shared.length) continue;
      const score = sum(shared.map((t) => this.idf.get(t) * terms.get(t) * 2.2
        / (terms.get(t) + 1.2 * (0.25 + 0.75 * size / this.mean))));
      // Share of the prompt that the row covers. One common word is not a match.
      const cover = Math.min(1, sum(shared.map((t) => this.idf.get(t))) / asked);
      if (cover >= MIN_COVER) hits.push({ rank: score * cover, row, shared });
    }
    hits.sort((a, b) => b.rank - a.rank);
    return hits.slice(0, limit).map(({ rank, row, shared }) => ({ ...row, score: round2(rank), matched: shared.sort() }));
  }
}

// ---- Error texts ----

const plain = (text) => text.toLowerCase().replace(/[‘’`]/g, "'").replace(/[“”]/g, '"').replace(/[\u2013\u2014]/g, "-")
  .replace(/·/g, " ").replace(/^\s*api error:\s*/, "").replace(/\s+/g, " ").trim().replace(/[.\s]+$/, "");
const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** A regular expression for one message. <model>, {i}, [time], X% and numbers match any value; HTTP codes do not. */
function pattern({ message, kind }) {
  // The first sentence is enough. The reset time differs for each reader.
  const text = plain(message).split(/\. (?=[a-z])/)[0].replace(/ resets .{1,25}$/, "");
  // A short single word such as "model" occurs in any text. It counts only as the whole message,
  // or as an API value such as "refusal".
  const value = (kind === "stop_reason" || kind === "category") && text !== "null";
  if (!value && !/_/.test(text) && (text.length < 12 || !text.includes(" "))) return null;
  const body = text.split(/(<[^<>]+>|\{[^{}]+\}|\[(?:day|time)\]|\bx%|\b(?![45]\d\d\b)\d[\d.:]*(?:am|pm)?)/)
    .map((part, i) => (i % 2 ? (/^\d/.test(part) ? "\\d[\\d.:]*(?:am|pm)?" : ".{1,80}?") : escape(part))).join("");
  return new RegExp(`(?<![a-z0-9_])${body}(?![a-z0-9_])`);
}

// ---- Refusals. The texts are the same as in examples/handle_refusal.py. ----

const RETRY = "Retry on a fallback model.";
const NEXT_STEP = new Map([
  ["cyber", RETRY],
  ["cryptanalysis", RETRY],
  ["bio", RETRY],
  ["frontier_llm", RETRY],
  ["reasoning_extraction", "Change the prompt: ask for a short explanation, not for the reasoning itself. "
    + "Do not retry on another model."],
  ["general_harms", "Server-side fallback does not retry this. Remove or rephrase the declined turn, "
    + "or retry on a fallback model from your own code."],
  [null, "Retry on a fallback model and show your own message."],
]);
// The docs say that more categories can be added.
const NEW_CATEGORY = "New category. Show your own message, then rephrase the turn or retry on a fallback model.";
const STOP_STEP = new Map(Object.entries({
  end_turn: "Use the answer.",
  stop_sequence: "Use the answer.",
  tool_use: "Run the calls in toolCalls and send the results back.",
  max_tokens: "The answer is cut off. Raise max_tokens or continue the response.",
  model_context_window_exceeded: "Treat the answer as cut off.",
  pause_turn: "Send the assistant content back to continue.",
  schema_enforcement_failed: "Discard the response and do not run its tool calls.",
}));
const COMPLETE = ["end_turn", "stop_sequence", "tool_use"];

const isObject = (value) => typeof value === "object" && value !== null && !Array.isArray(value);
const isMessage = (value) => isObject(value) && typeof value.stop_reason === "string"
  && Array.isArray(value.content) && value.content.every(isObject);

function requireText(value, name) {
  if (typeof value !== "string") throw new TypeError(`${name} must be a string`);
  if (!value.trim()) throw new RangeError(`${name} must not be empty`);
  return value;
}

// ---- Client wrapper ----

/** The same object with some properties replaced. SDK classes have private fields, so methods keep their own `this`. */
function overlay(target, changes) {
  return new Proxy(target, {
    get(object, key) {
      if (Object.hasOwn(changes, key)) return changes[key];
      const value = Reflect.get(object, key, object);
      return typeof value === "function" ? value.bind(object) : value;
    },
  });
}

/** Rebuild from stream events the parts of a message that say what happened. */
function follow(stream, report) {
  const start = stream[Symbol.asyncIterator].bind(stream);
  stream[Symbol.asyncIterator] = async function* () {
    let message = null;
    for await (const event of { [Symbol.asyncIterator]: start }) {
      if (event?.type === "message_start") message = { ...event.message, content: [] };
      else if (message && event?.type === "content_block_start") message.content[event.index] = { ...event.content_block };
      else if (message && event?.type === "content_block_delta" && event.delta?.type === "text_delta") {
        const block = message.content[event.index];
        if (block) block.text = (block.text ?? "") + event.delta.text;
      } else if (message && event?.type === "message_delta") {
        Object.assign(message, event.delta, { usage: { ...message.usage, ...event.usage } });
      } else if (message && event?.type === "message_stop") {
        // A streamed tool input arrives in pieces that this copy does not hold.
        await report({ ...message, content: message.content.filter((b) => b && b.type !== "tool_use") });
      }
      yield event;
    }
  };
}

// ---- Public functions ----

async function readPackageFile(name) {
  const { readFile } = await import("node:fs/promises");
  return readFile(new URL(`../data/${name}.json`, import.meta.url), "utf8");
}

const onDisk = () => typeof process !== "undefined" && Boolean(process.versions?.node) && import.meta.url.startsWith("file:");

export function createGuardrails({ tables, baseUrl, fetch: get = globalThis.fetch } = {}) {
  if (tables !== undefined && !isObject(tables)) throw new TypeError("tables must be an object such as { routing: [...] }");
  const base = baseUrl === undefined ? null : String(baseUrl).replace(/\/*$/, "/");
  const cache = new Map();

  /** Build a value once. A failure is not kept, so the next call tries again. */
  function once(key, make) {
    if (!cache.has(key)) {
      const value = make();
      cache.set(key, value);
      value.catch(() => cache.delete(key));
    }
    return cache.get(key);
  }

  async function read(name) {
    if (tables && Object.hasOwn(tables, name)) {
      if (!Array.isArray(tables[name])) throw new TypeError(`tables.${name} must be an array of rows`);
      return tables[name];
    }
    if (tables && base === null) throw new Error(`table "${name}" is missing: add it to tables or pass baseUrl`);
    if (base === null && onDisk()) {
      try {
        return JSON.parse(await readPackageFile(name));
      } catch (cause) {
        throw new Error(`cannot read data/${name}.json from the package. In a bundle, call `
          + "createGuardrails({ tables }) or createGuardrails({ baseUrl })", { cause });
      }
    }
    const url = `${base ?? DEFAULT_BASE_URL}${name}.json`;
    let reply;
    try {
      reply = await get(url);
    } catch (cause) {
      throw new Error(`cannot fetch ${url}: ${cause?.message ?? cause}`, { cause });
    }
    if (!reply.ok) throw new Error(`cannot fetch ${url}: HTTP ${reply.status}`);
    return reply.json();
  }

  async function load(table) {
    if (!TABLES.includes(table)) throw new RangeError(`unknown table "${table}". Tables: ${TABLES.join(", ")}`);
    return once(table, () => read(table));
  }

  const topicIndex = () => once("#topics", async () => {
    const [downgrades, requests] = await Promise.all([load("downgrades"), load("requests")]);
    return new Index([
      ...downgrades.filter((r) => r.confidence === "documented")
        .map((r) => ({ ...r, table: "downgrades", text: `${r.topic} ${r.example_prompt || ""}` })),
      ...requests.map((r) => ({ ...r, table: "requests", text: `${r.request_type} ${r.example || ""}` })),
    ], { text: 3, refusal_category: 1, source_quote: 1 });
  });
  const ruleIndex = () => once("#rules", async () =>
    new Index(await load("guardrails"), { title: 3, trigger: 2, guardrail: 1, category: 2 }));
  const messageIndex = () => once("#messages", async () => new Index(await load("messages"), { message: 2, meaning: 1 }));

  async function check(text) {
    requireText(text, "text");
    if ([...text].length > MAX_TEXT) throw new RangeError(`text must be ${MAX_TEXT} characters or fewer`);
    const [topicRows, ruleRows] = await Promise.all([topicIndex(), ruleIndex()]);
    const seen = new Set();
    let topics = [];
    for (const { text: label, ...topic } of topicRows.search(text, 30)) {
      const on = topic.applies_to?.length ? topic.applies_to : ["opus_5_6"];
      if (!on.includes("opus_5_6") && !on.includes("all_current")) topic.score = round2(topic.score * 0.6);
      if (topic.score >= MIN_SCORE && !seen.has(label)) {
        seen.add(label);
        topics.push(topic);
      }
    }
    topics.sort((a, b) => b.score - a.score);
    topics = topics.filter((t) => t.score >= topics[0].score * 0.4).slice(0, 10);
    return { topics, guardrails: ruleRows.search(text, 5) };
  }

  async function route(category, surface = "claude_api") {
    if (category !== null) requireText(category, "category");
    requireText(surface, "surface");
    const wanted = category ?? "null"; // the dataset writes a null category as the string "null"
    return (await load("routing")).find((r) => r.refusal_category === wanted && r.surface === surface) ?? null;
  }

  async function explainError(message) {
    const raw = requireText(message instanceof Error ? message.message : message, "message");
    const text = plain(raw);
    const rows = await load("messages");
    const same = rows.find((r) => plain(r.message) === text);
    if (same) return { ...same, match: "exact" };

    let best = null;
    for (const row of rows) {
      const hit = pattern(row)?.exec(text);
      if (hit && (!best || hit[0].length > best.size)) best = { row, size: hit[0].length };
    }
    if (best) return { ...best.row, match: "pattern" };

    // An API error body holds the type, or the reader has only the HTTP status.
    const coded = rows.filter((r) => /^[45]\d\d /.test(r.message));
    const type = coded.find((r) => text.includes(r.message.split(" ").at(-1)));
    const status = type ?? coded.find((r) => new RegExp(`^(?:http |status |error )*${r.message.slice(0, 3)}\\b`).test(text));
    if (status) return { ...status, match: "status" };

    // A wrong explanation is worse than none: the row must hold most of the words.
    const close = (await messageIndex()).search(text, 1)[0];
    if (!close || close.matched.length < Math.max(2, new Set(tokens(text)).size * 0.75)) return null;
    const { score, matched, ...row } = close;
    return { ...row, match: "words" };
  }

  async function handleRefusal(response, { surface = "claude_api" } = {}) {
    if (!isObject(response)) throw new TypeError("expected a Messages API response object");
    if (!isMessage(response)) {
      throw new TypeError("not a finished Messages API response: check stop_reason and content");
    }
    const { stop_reason: stop, content: blocks } = response;

    // A fallback block marks a handover. Sticky routing has no block, only the usage entry.
    const lastHandover = blocks.findLastIndex((b) => b.type === "fallback");
    const firstHandover = blocks.find((b) => b.type === "fallback");
    const attempt = (response.usage?.iterations ?? []).filter((a) => a.type === "fallback_message").at(-1);
    const fallbackRan = Boolean(firstHandover || attempt);

    const result = {
      status: "incomplete",
      stopReason: stop,
      // In a stream that fell back partway, the top-level model can still name the requested model.
      model: blocks[lastHandover]?.to?.model ?? attempt?.model ?? response.model ?? null,
      fallbackRan, category: null, explanation: null, text: "", toolCalls: [], route: null,
      nextStep: STOP_STEP.get(stop) ?? "Unknown stop_reason. Check the docs before using the response.",
    };

    if (stop === "refusal") {
      // Partial output is discarded: text and toolCalls stay empty.
      const details = response.stop_details ?? {};
      const category = details.category ?? null;
      let step = NEXT_STEP.get(category) ?? NEW_CATEGORY;
      if (category !== "reasoning_extraction") { // that one always needs a new prompt
        if (fallbackRan) step = "A fallback model ran and declined too. Rephrase the request.";
        else if (details.recommended_model) {
          step += ` The fallback did not run: send the request to ${details.recommended_model} directly.`;
        }
      }
      return {
        ...result, status: "refused", category, explanation: details.explanation ?? null, nextStep: step,
        // The next step does not need the table, so a table that does not load gives null here.
        route: await route(category, surface).catch(() => null),
      };
    }

    if (firstHandover) result.category = firstHandover.trigger?.category ?? null;
    if (stop !== "schema_enforcement_failed") {
      result.text = blocks.filter((b) => b.type === "text").map((b) => b.text ?? "").join("");
    }
    // A tool call before the last fallback block belongs to the model that declined.
    if (stop === "tool_use") result.toolCalls = blocks.slice(lastHandover + 1).filter((b) => b.type === "tool_use");
    if (COMPLETE.includes(stop)) result.status = fallbackRan ? "answered_by_fallback" : "answered";
    if (fallbackRan) result.nextStep += " Log that a fallback model served this response.";
    return result;
  }

  function withGuardrails(client, { onRefusal, surface = "claude_api" } = {}) {
    if (typeof client?.messages?.create !== "function") throw new TypeError("client must have messages.create");
    if (typeof onRefusal !== "function") throw new TypeError("onRefusal must be a function");

    // A failed report must not cost the caller a response that is already paid for.
    async function report(message) {
      if (!isMessage(message)) return;
      try {
        const outcome = await handleRefusal(message, { surface });
        if (outcome.status === "refused" || outcome.fallbackRan) await onRefusal(outcome);
      } catch (error) {
        console.error("opus56-guardrails: onRefusal failed:", error);
      }
    }

    function watched(messages) {
      return overlay(messages, {
        create(...args) {
          const call = messages.create(...args);
          let reported;
          const settle = () => (reported ??= Promise.resolve(call).then(async (value) => {
            if (args[0]?.stream && typeof value?.[Symbol.asyncIterator] === "function") follow(value, report);
            else await report(value);
            return value;
          }));
          // The SDK reads the body on the first then(). Wait for the caller, so that asResponse() still works.
          return overlay(call, {
            then: (ok, fail) => settle().then(ok, fail),
            catch: (fail) => settle().catch(fail),
            finally: (done) => settle().finally(done),
            ...(typeof call?.withResponse === "function" && {
              withResponse: async () => {
                const [data, full] = await Promise.all([settle(), call.withResponse()]);
                return { ...full, data };
              },
            }),
          });
        },
      });
    }

    const changes = { messages: watched(client.messages) };
    if (typeof client.beta?.messages?.create === "function") {
      changes.beta = overlay(client.beta, { messages: watched(client.beta.messages) });
    }
    return overlay(client, changes);
  }

  async function find(query, { table = "guardrails" } = {}) {
    const wanted = words(requireText(query, "query").toLowerCase());
    const keys = table === "guardrails" ? ["title", "guardrail", "category", "trigger", "system_action", "source_quote"] : null;
    const hits = [];
    for (const row of await load(table)) {
      const text = (keys ? keys.map((k) => row[k] || "") : Object.values(row).flat().map((v) => v ?? "")).join(" ").toLowerCase();
      const count = wanted.map((w) => text.split(w).length - 1);
      if (count.every(Boolean)) hits.push({ row, count: count.reduce((a, b) => a + b) });
    }
    return hits.sort((a, b) => b.count - a.count).map((hit) => hit.row);
  }

  return { load, check, route, explainError, handleRefusal, withGuardrails, find };
}

export const { load, check, route, explainError, handleRefusal, withGuardrails, find } = createGuardrails();
