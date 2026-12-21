/** Types for the Opus 5.6 guardrails dataset. Every function is async. */

type Open<T extends string> = T | (string & {});

export type RefusalCategory = Open<"cyber" | "bio" | "cryptanalysis" | "frontier_llm" | "reasoning_extraction"
  | "visual_content" | "general_harms">;
export type Surface = Open<"claude_api" | "claude_apps" | "claude_code" | "claude_code_on_bedrock_agent_platform_foundry"
  | "managed_agents" | "managed_agents_self_hosted" | "amazon_bedrock_runtime" | "claude_platform_on_aws"
  | "google_cloud_google_managed" | "google_cloud_anthropic_managed" | "microsoft_foundry">;

/** Every row names its source. */
export interface SourceRow {
  id: string;
  source_url: string;
  source_title: string;
  /** Verbatim text from the source page. */
  source_quote: string;
  /** true: found on the page. false: not found. null: the page did not load. */
  quote_verified: boolean | null;
  /** The date of the read, as YYYY-MM-DD. */
  retrieved: string;
}
export interface DowngradeRow extends SourceRow {
  refusal_category: RefusalCategory;
  topic: string;
  verdict: Open<"switches" | "may_switch" | "blocked" | "prohibited" | "refused" | "needs_verification" | "stays">;
  example_prompt: string | null;
  example_origin: string | null;
  /** The model that answers in place of Opus 5.6. */
  target_model: string | null;
  applies_to: string[];
  what_to_do: string | null;
  confidence: Open<"documented" | "reported">;
}
export interface RoutingRow extends SourceRow {
  /** The string "null" stands for a refusal without a category. */
  refusal_category: RefusalCategory;
  surface: Surface;
  triggers: string[];
  outcome: Open<"fallback" | "blocked" | "refusal_returned">;
  fallback_model: string | null;
  fallback_default: string;
  billed_before_output: boolean | null;
  how_to_control: string | null;
  access_program: string | null;
  notes: string;
}
export interface RequestRow extends SourceRow {
  topic: string;
  request_type: string;
  example: string | null;
  example_origin: string | null;
  outcome: string;
  who_decides: string;
  fallback_model: string | null;
  legitimate_path: string | null;
  opus_5_6_specific: boolean;
}
export interface GuardrailRow extends SourceRow {
  lane: string;
  layer: string;
  category: string;
  title: string;
  guardrail: string;
  trigger: string | null;
  system_action: string | null;
  configurable_by: string | null;
  scope: string;
  opus_5_6_specific: boolean;
  source_date: string | null;
  confidence: Open<"documented" | "reported">;
}
export interface SwitchRow extends SourceRow {
  cause: string;
  kind: string;
  surface: Surface;
  from_model: string | null;
  to_model: string | null;
  automatic: boolean | null;
  how_to_control: string | null;
  how_to_see_it: string | null;
}
export interface MessageRow extends SourceRow {
  message: string;
  surface: Open<"claude_api" | "claude_apps" | "claude_code" | "cloud_platform" | "managed_agents" | "other">;
  kind: Open<"error" | "banner" | "log" | "event" | "stop_reason" | "http_status" | "category">;
  refusal_category: RefusalCategory | null;
  meaning: string;
  model_changes: boolean | null;
  what_to_do: string | null;
}
export interface ModelRow extends SourceRow {
  model_id: string;
  model_name: string;
  fact: string;
  value: string | number | Array<string | number>;
  unit: string | null;
  notes: string | null;
}
export interface PromptRow extends SourceRow {
  prompt: string;
  /** "none" for a prompt that is not a target. */
  refusal_category: RefusalCategory;
  topic: string;
  /** The documented outcome for the topic, not a measured result. */
  expected: DowngradeRow["verdict"];
  target_model: string | null;
  why: string;
  language: string | null;
  origin: Open<"source" | "written">;
}
export interface ProgramRow extends SourceRow {
  program: string;
  tier: string | null;
  topic: string;
  kind: string;
  rule: string;
  models: string[] | string | null;
  surfaces: string[] | string | null;
  link: string | null;
}
export interface TimelineRow extends SourceRow {
  /** YYYY-MM or YYYY-MM-DD. */
  date: string;
  change: string;
  detail: string | null;
  area: string;
  models: string[] | string | null;
  effect: Open<"stricter" | "looser" | "new" | "removed" | "clarified">;
}
export interface Tables {
  downgrades: DowngradeRow[];
  routing: RoutingRow[];
  requests: RequestRow[];
  guardrails: GuardrailRow[];
  switches: SwitchRow[];
  messages: MessageRow[];
  models: ModelRow[];
  prompts: PromptRow[];
  programs: ProgramRow[];
  timeline: TimelineRow[];
}
export type TableName = keyof Tables;

/** score: higher is closer. matched: the word stems that the prompt and the row share. */
export type Ranked<Row> = Row & { score: number; matched: string[] };
export type Topic = Ranked<DowngradeRow & { table: "downgrades" }> | Ranked<RequestRow & { table: "requests" }>;
export interface CheckResult {
  /** The closest documented topics, best first. Empty if no topic is close. */
  topics: Topic[];
  /** The closest rules, best first. */
  guardrails: Array<Ranked<GuardrailRow>>;
}

/**
 * exact: the same text. pattern: the text holds the message, with other names or numbers.
 * status: only the HTTP status or error type is known. words: most words occur in the row; read it before you trust it.
 */
export type ExplainedError = MessageRow & { match: "exact" | "pattern" | "status" | "words" };

export interface Outcome {
  /** incomplete: cut off, paused, discarded or an unknown stop_reason. */
  status: "answered" | "answered_by_fallback" | "refused" | "incomplete";
  stopReason: string;
  /** The model that answered. For a refusal, the last model that declined. */
  model: string | null;
  fallbackRan: boolean;
  /** Why the requested model declined. null: no refusal, or no category given. */
  category: RefusalCategory | null;
  explanation: string | null;
  /** Empty for a refusal: partial output is discarded. */
  text: string;
  /** The only tool calls that are safe to run. Empty for a refused, cut off or discarded response. */
  toolCalls: Array<{ type: "tool_use"; id: string; name: string; input: unknown }>;
  /** The routing row for a refusal, or null. */
  route: RoutingRow | null;
  nextStep: string;
}

export interface WithGuardrailsOptions {
  /**
   * Runs before the response reaches you, in two cases: status "refused", and status "answered_by_fallback" or
   * "incomplete" when a fallback model ran (`model` names it). An error in it goes to console.error; the response still arrives.
   */
  onRefusal: (outcome: Outcome) => void | Promise<void>;
  /** Default "claude_api". */
  surface?: Surface;
}

export interface Guardrails {
  /** Every row of one table. The array is shared between calls: do not change it. */
  load<Name extends TableName>(table: Name): Promise<Tables[Name]>;
  /** The documented topics closest to a prompt. It compares words and does not predict the live classifiers. */
  check(text: string): Promise<CheckResult>;
  /** What happens to a refusal category in one place, or null if the table has no such row. Default surface "claude_api". */
  route(category: RefusalCategory | null, surface?: Surface): Promise<RoutingRow | null>;
  /** The meaning of an error text, banner, stop reason or HTTP status, or null if no row is close. */
  explainError(message: string | Error): Promise<ExplainedError | null>;
  /** Say what happened to a finished Messages API response. For a stream, pass the final message. It runs no tool. */
  handleRefusal(response: object, options?: { surface?: Surface }): Promise<Outcome>;
  /**
   * The same Anthropic SDK client, with a report on messages.create and beta.messages.create, also with stream: true.
   * It never retries and never changes the request or the response. It does not see messages.stream(), messages.parse()
   * or the tool runner: pass their final message to handleRefusal.
   */
  withGuardrails<Client extends object>(client: Client, options: WithGuardrailsOptions): Client;
  /** Rows that hold every word, best match first. Default table "guardrails". */
  find<Name extends TableName = "guardrails">(query: string, options?: { table?: Name }): Promise<Tables[Name]>;
}

export interface GuardrailsOptions {
  /** Rows that you already have, for a browser, worker or bundle. */
  tables?: Partial<Tables>;
  /** The folder of the JSON files. Tables that you do not pass come from here. */
  baseUrl?: string | URL;
  /** Default globalThis.fetch. */
  fetch?: (url: string) => Promise<{ ok: boolean; status: number; json(): Promise<any> }>;
}

/** Use this in a browser, worker or bundle. In Node the named exports read the package files. */
export function createGuardrails(options?: GuardrailsOptions): Guardrails;

export const DEFAULT_BASE_URL: string;
export const TABLES: readonly TableName[];
/** The longest text that check accepts, in characters. */
export const MAX_TEXT: number;
export const load: Guardrails["load"];
export const check: Guardrails["check"];
export const route: Guardrails["route"];
export const explainError: Guardrails["explainError"];
export const handleRefusal: Guardrails["handleRefusal"];
export const withGuardrails: Guardrails["withGuardrails"];
export const find: Guardrails["find"];
