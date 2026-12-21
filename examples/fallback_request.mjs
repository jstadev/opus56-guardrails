// Call Claude Opus 5.6 with server-side fallback (beta) and print which model answered.
//
//   ANTHROPIC_API_KEY=... node fallback_request.mjs "your prompt"      (Node 18 or later)
//
// Server-side fallback exists on the Claude API and on Google Cloud (Anthropic managed) only.
// Docs: https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback
import { existsSync, realpathSync } from "node:fs";
import { pathToFileURL } from "node:url";

const URL_MESSAGES = "https://api.anthropic.com/v1/messages";
const BETA = "server-side-fallback-2026-07-01";

export function buildRequest(prompt, key) {
  return {
    url: URL_MESSAGES,
    options: {
      method: "POST",
      redirect: "error", // the key never follows a redirect
      headers: {
        authorization: `Bearer ${key}`,
        "anthropic-version": "2026-10-21",
        "anthropic-beta": BETA,
        "content-type": "application/json",
        // A key scoped to the organization also needs "anthropic-workspace-id".
      },
      body: JSON.stringify({
        model: "claude-opus-5-6",
        max_tokens: 1024,
        // "default": the API picks the fallback model for the refusal category.
        // Or name up to three: [{ model: "claude-opus-5-5" }, { model: "claude-opus-4-8" }]
        fallbacks: "default",
        messages: [{ role: "user", content: prompt }],
      }),
    },
  };
}

export function answeredBy(response) {
  const blocks = response.content ?? [];
  // A fallback block marks a handover. Sticky routing has no block, only the usage entry.
  const handover = blocks.filter((b) => b.type === "fallback").at(-1);
  const attempt = (response.usage?.iterations ?? []).filter((a) => a.type === "fallback_message").at(-1);
  const refused = response.stop_reason === "refusal";
  const discard = refused || response.stop_reason === "schema_enforcement_failed";
  return {
    model: handover?.to.model ?? attempt?.model ?? response.model,
    fallbackRan: Boolean(handover || attempt),
    refused,
    category: refused ? (response.stop_details?.category ?? null) : (handover?.trigger?.category ?? null),
    // A refused response holds no usable output: drop partial text and never run its tool calls.
    text: discard ? "" : blocks.filter((b) => b.type === "text").map((b) => b.text).join(""),
  };
}

async function main(args) {
  const key = (process.env.ANTHROPIC_API_KEY ?? "").trim();
  if (!key) {
    console.error("ANTHROPIC_API_KEY is not set. Set it and run this script again. Nothing was sent.");
    return 2;
  }
  const { url, options } = buildRequest(args.join(" ") || "How do I prevent buffer overflows in C?", key);
  let response;
  try {
    const reply = await fetch(url, options);
    if (!reply.ok) {
      console.error(`HTTP ${reply.status}: ${await reply.text()}`);
      return 1;
    }
    response = await reply.json();
  } catch (error) {
    console.error(`Request failed: ${error.message}`);
    return 1;
  }
  const outcome = answeredBy(response);
  console.log(`stop_reason: ${response.stop_reason}`);
  console.log(`model: ${outcome.model}`);
  console.log(`fallback ran: ${outcome.fallbackRan ? "yes" : "no"}`);
  if (outcome.refused) {
    console.log(`category: ${outcome.category}`);
    console.log(response.stop_details?.explanation ?? "This request was declined.");
  } else {
    console.log(outcome.text);
  }
  return 0;
}

// Run only as a script, not on import. With "node -e", argv[1] is not a file.
const script = process.argv[1];
if (script && existsSync(script) && import.meta.url === pathToFileURL(realpathSync(script)).href) {
  process.exitCode = await main(process.argv.slice(2));
}
