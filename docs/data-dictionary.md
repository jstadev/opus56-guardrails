# Data dictionary

Each table is in `data/` as `.json` and `.csv`. `guardrails` also exists as `.jsonl`; `schema/guardrail.schema.json` describes its columns.

## Columns in every table

| Column | Meaning |
|---|---|
| `source_url`, `source_title` | The page |
| `source_quote` | Exact text from the page |
| `quote_verified` | `true`: found on the page. `false`: not found. `null`: the page did not load in the check |
| `retrieved` | Date of the reading |

## Outcomes

| Value | Meaning |
|---|---|
| `switches`, `fallback` | Another model answers by default in the Claude apps and Claude Code. The API returns a refusal until you turn on `fallbacks` |
| `may_switch` | The source says that it can or sometimes does get flagged |
| `blocked` | A classifier stops it and no other model answers |
| `prohibited` | A policy forbids it. This says nothing about the classifiers |
| `refused` | The model declines |
| `needs_verification`, `conditions`, `limited` | It works after a program, with conditions, or in part |
| `stays`, `allowed` | The source says that it works or is not a target |

## `downgrades`

A topic or prompt and its documented outcome.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `refusal_category` | API refusal category |
| `topic` | What the row is about |
| `verdict` | Documented outcome, see below |
| `example_prompt` | Example sentence, or null |
| `example_origin` | `source`: printed on the page. `written`: written for this dataset |
| `target_model` | Model that answers after the switch, or null if no page names it |
| `applies_to` | Models that the source names. Empty: the source names none |
| `what_to_do` | Next step that a source names |
| `confidence` | `documented`: first-party page. `reported`: a user or a third party |

## `switches`

A cause of a model change that is not a safety topic.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `cause` | What changes the model |
| `kind` | Group of the row |
| `surface` | Product or platform |
| `from_model` | Model before the change |
| `to_model` | Model after the change |
| `automatic` | True if it happens without an action of the user |
| `how_to_control` | Setting, flag or field |
| `how_to_see_it` | Where the change shows |

## `messages`

An error, banner, stop reason or event.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `message` | Text of the message, or the wording of the page if `meaning` says so |
| `surface` | Product or platform |
| `kind` | Group of the row |
| `refusal_category` | API refusal category |
| `meaning` | What it means |
| `model_changes` | True if another model answers |
| `what_to_do` | Next step that a source names |

## `requests`

A request type and its outcome.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `topic` | What the row is about |
| `request_type` | Kind of request |
| `example` | Example sentence, or null |
| `example_origin` | `source`: printed on the page. `written`: written for this dataset |
| `outcome` | Documented outcome, see below |
| `who_decides` | Layer that decides |
| `fallback_model` | Model that can answer after a refusal |
| `legitimate_path` | Permitted way that a source names |
| `opus_5_6_specific` | True only if the source names Opus 5.6 |

## `routing`

What happens to a refusal category in one place.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `refusal_category` | API refusal category |
| `surface` | Product or platform |
| `triggers` | What the source lists as a trigger |
| `outcome` | Documented outcome, see below |
| `fallback_model` | Model that can answer after a refusal |
| `fallback_default` | `on`, `opt_in`, `off` or `not_available` |
| `billed_before_output` | True if a refusal before any output is billed. Null: not stated |
| `how_to_control` | Setting, flag or field |
| `access_program` | Program that can lift the block |
| `notes` | Limits of the row |

## `models`

One fact about one model.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `model_id` | API model id |
| `model_name` | Display name |
| `fact` | Name of the fact. The same name means the same measurement |
| `value` | Value |
| `unit` | Unit |
| `notes` | Limits of the row |

## `prompts`

A test prompt with the documented outcome of its topic.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `prompt` | Test prompt |
| `refusal_category` | API refusal category |
| `topic` | What the row is about |
| `expected` | Documented outcome of the topic, see below. Not a measured result |
| `target_model` | Model that answers after the switch, or null if no page names it |
| `why` | Link between the prompt and the rule |
| `language` | Language of the prompt |
| `origin` | `source`: printed on the page. `written`: written for this dataset |

## `timeline`

A dated change of a safeguard. Future dates are announced dates.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `date` | Date, or the month |
| `change` | What changed |
| `detail` | Detail |
| `area` | Safeguard area |
| `models` | Models that the source names |
| `effect` | `stricter`, `looser`, `new`, `removed` or `clarified` |

## `programs`

One fact about an access program, an appeal, a setting or an API field.

| Column | Meaning |
|---|---|
| `id` | Row number. It can change between releases; use `source_url` and `source_quote` to follow a row. |
| `program` | Program or route |
| `tier` | Tier of the program |
| `topic` | What the row is about |
| `kind` | Group of the row |
| `rule` | The rule |
| `models` | Models that the source names |
| `surfaces` | Products or platforms |
| `link` | Page where you act |
