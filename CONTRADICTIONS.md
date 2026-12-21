# Where the sources disagree

Read on 2026-12-21. Both sides stay in the dataset. Several pages changed on that day, so a later reading can differ.

## Cybersecurity

- **Defensive work.** The Opus 5.6 system card says the classifiers block most defensive security work. The help article says most requests are not affected, and that code review and patching need no verification.
- **Alert triage, log analysis, threat hunting, firewall setup.** The list for Fable 5 calls these benign. The Opus 5.6 system card says its classifiers currently block most defensive work.
- **Tier list.** The topic list for prohibited and high-risk work was written for Fable 5. The Opus 5.6 system card links to it. Rows that quote it say so.
- **Zero data retention.** The Cyber Verification Program form excludes these organizations. The help article accepts some with an earlier exemption.

- **Zero data retention on Amazon Bedrock.** The October post says Enterprise Frontier Safeguards are enough. The help article asks for a retention exemption that covers the program.
- **API keys for a grant.** For Specialized Access, one article allows keys that change every seven days, and then says that keys must be off.
- **Review time.** The post says "a few days" and "a few weeks". The article says two days and two weeks.

## Biology

- **Scope of a grant.** The Life Sciences Verification Program post says a High-risk Use grant removes all safeguards that block life science requests. The system card describes more permissive classifiers for this grant, with exceptions when necessary.
- **Applying.** The support articles say organizations can apply. The form says it records interest and does not guarantee access.
- **Sonnet 5.5.** The system card says it has no blocking classifier for dual-use biology research. The refusal categories page lists `bio` for it, and the help article says it blocks serious biological harm.

## Cryptanalysis and math

- **Frequency.** The docs say research in cryptography and number theory is "often" refused. The launch post and the help article say "most".
- **Unrelated math.** The Usage Policy permits unrelated math research. The docs say the classifiers can refuse it.

## Frontier AI research

- **Accelerator kernels.** The published system prompt says Claude can help in these areas as usual. The system card says safeguards block kernel work on certain nonstandard accelerators.
- **Opus 5.** The support article says it does not fall back on these questions. The Claude Code table says "No fallback", which it defines as a refusal.

## Model switch

- **Managed Agents.** The server-side fallback page says fallback is not available there. Self-hosted Managed Agents request it by default.
- **Everywhere the same.** The support article says switching works the same everywhere. Claude Code on a cloud platform needs its own setting first.
- **`general_harms` on Opus 5.6.** The handling section of the categories page names it. The model table on the same page leaves it out, with the words "among others".

## Agents and platforms

- **Push to the default branch.** An engineering article from March 2026 lists it as blocked in auto mode. The current docs allow it.
- **CAPTCHA.** The Claude Code page says Claude pauses and gives it to you. A support article lets Claude try with permission.
- **Google Cloud data.** The API retention page says retained data stays with the cloud provider. The Google Cloud pages require data sharing with Anthropic for Opus 5.6, except for projects approved for zero data retention.
- **Size of a request.** The API errors page gives 128 MB for the Messages API. The Claude Code errors page says 32 MB.
- **Appeal of a ban.** The identity article links a form. The appeals article sends you to `claude.ai/restricted`.
- **Government exceptions.** The exceptions page limits them to ASL-2 models. The Usage Policy has no such limit.
- **Consumer Terms.** The text differs by region. Two rows apply only to the version for the EEA and Switzerland.
- **Supported countries.** The policy page and the API docs list different countries.

## Test results

- **Opus 5.5 self-harm conversations (API).** Its own system card reports 66%. The Opus 5.6 system card reports 32%.
- **Opus 5 refusal of malicious Claude Code prompts.** Its own card reports 89.0%. The Opus 5.5 card reports 83.6%.
