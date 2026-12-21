# Changelog

## v0.1.1, 2026-12-22

- New page design. Blue means that another model answers; orange means that the request stops.
- The menu has four items: Check, Browse, Get access and Use it. All section addresses stay the same.
- Icons: Lucide, ISC license.

## v0.1.0, 2026-12-22

The project starts at v0.1.0. This release replaces the tag v1.0.0 of 2026-12-21.

- Guardrails table: 2,896 rows from 265 sources, 716 specific to Opus 5.6. 2,834 quotes found on the source page, 62 on pages that need JavaScript, 0 not found.
- Second readers checked each new row against its source: 357 corrections. `configurable_by` is null where the source states no binding rule.
- Security fixes in `server.py`: a request with an unread body closes its connection, and a search over 2,000 characters gets 400.
- New logo: one line that stays, moves to another model, or stops. Files in `docs/logo/`.

- Ten tables: guardrails, downgrades, routing, requests, switches, messages, models, prompts, programs, timeline.
- Quote check against each source page.
- Web page, JSON API and CSV downloads.
- Command line for Python and Node, MCP server, Claude Code plugin and Docker image file.
