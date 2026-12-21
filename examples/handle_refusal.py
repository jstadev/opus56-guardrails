"""Read one Messages API response from Claude Opus 5.6 and say what happened.

    outcome = handle_refusal(client.messages.create(...))

The function takes a dict or an SDK object. It never runs a tool. Run only the calls in
outcome["tool_calls"]. That list is empty for a refused, cut off or discarded response.
For a stream, pass the final message, not an event.

Docs: https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback
"""
import json
from pathlib import Path

# Optional. Without this file the next step still works and "route" is None.
ROUTING = Path(__file__).resolve().parent.parent / "data" / "routing.json"

RETRY = "Retry on a fallback model."
# From "Handling by category" on the Refusal categories page. That table has no general_harms row,
# so its text follows "Continuing after a refusal" and the server-side fallback page.
NEXT_STEP = {
    "cyber": RETRY,
    "cryptanalysis": RETRY,
    "bio": RETRY,
    "frontier_llm": RETRY,
    "reasoning_extraction": "Change the prompt: ask for a short explanation, not for the reasoning itself. "
                            "Do not retry on another model.",
    "general_harms": "Server-side fallback does not retry this. Remove or rephrase the declined turn, "
                     "or retry on a fallback model from your own code.",
    None: "Retry on a fallback model and show your own message.",
}
# The docs say that more categories can be added.
NEW_CATEGORY = "New category. Show your own message, then rephrase the turn or retry on a fallback model."
# From the quick reference table on the stop reasons page.
STOP_STEP = {
    "end_turn": "Use the answer.",
    "stop_sequence": "Use the answer.",
    "tool_use": "Run the calls in tool_calls and send the results back.",
    "max_tokens": "The answer is cut off. Raise max_tokens or continue the response.",
    "model_context_window_exceeded": "Treat the answer as cut off.",
    "pause_turn": "Send the assistant content back to continue.",
    "schema_enforcement_failed": "Discard the response and do not run its tool calls.",
}
COMPLETE = ("end_turn", "stop_sequence", "tool_use")


def find_route(category, surface, routing):
    """Return the dataset row for one category and surface, or None."""
    if isinstance(routing, (str, Path)):
        path = Path(routing)
        routing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    wanted = category or "null"  # the dataset writes a null category as the string "null"
    return next((row for row in routing
                 if row.get("refusal_category") == wanted and row.get("surface") == surface), None)


def handle_refusal(response, surface="claude_api", routing=ROUTING):
    """Return a dict. status is "answered", "answered_by_fallback", "refused" or "incomplete"."""
    dump = getattr(response, "model_dump", None)  # SDK objects
    data = dump() if callable(dump) else response
    if not isinstance(data, dict):
        raise TypeError("expected a Messages API response as a dict or an SDK object")
    stop, blocks = data.get("stop_reason"), data.get("content")
    if not isinstance(stop, str) or not isinstance(blocks, list) or not all(isinstance(b, dict) for b in blocks):
        raise ValueError("not a finished Messages API response: check stop_reason and content")

    # A fallback block marks a handover. Sticky routing has no block, only the usage entry.
    handovers = [i for i, block in enumerate(blocks) if block.get("type") == "fallback"]
    attempts = [a for a in (data.get("usage") or {}).get("iterations") or [] if a.get("type") == "fallback_message"]
    fallback_ran = bool(handovers or attempts)

    # In a stream that fell back partway, the top-level model can still name the requested model.
    if handovers:
        model = blocks[handovers[-1]]["to"]["model"]
    elif attempts:
        model = attempts[-1]["model"]
    else:
        model = data.get("model")

    result = {"status": "incomplete", "stop_reason": stop, "model": model, "fallback_ran": fallback_ran,
              "category": None, "explanation": None, "text": "", "tool_calls": [], "route": None,
              "next_step": STOP_STEP.get(stop, "Unknown stop_reason. Check the docs before using the response.")}

    if stop == "refusal":
        # Partial output is discarded: text and tool_calls stay empty.
        details = data.get("stop_details") or {}
        category = details.get("category")
        step = NEXT_STEP.get(category, NEW_CATEGORY)
        if category != "reasoning_extraction":  # that one always needs a new prompt
            if fallback_ran:
                step = "A fallback model ran and declined too. Rephrase the request."
            elif details.get("recommended_model"):
                step += f" The fallback did not run: send the request to {details['recommended_model']} directly."
        result.update(status="refused", category=category, explanation=details.get("explanation"),
                      route=find_route(category, surface, routing), next_step=step)
        return result

    if handovers:
        result["category"] = (blocks[handovers[0]].get("trigger") or {}).get("category")
    if stop != "schema_enforcement_failed":
        result["text"] = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
    if stop == "tool_use":
        # A tool call before the last fallback block belongs to the model that declined.
        start = handovers[-1] + 1 if handovers else 0
        result["tool_calls"] = [b for b in blocks[start:] if b.get("type") == "tool_use"]
    if stop in COMPLETE:
        result["status"] = "answered_by_fallback" if fallback_ran else "answered"
    if fallback_ran:
        result["next_step"] += " Log that a fallback model served this response."
    return result
