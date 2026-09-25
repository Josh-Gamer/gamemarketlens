# Source compliance casebook and source-family feasibility template

## Purpose and status

This document defines Phase 4A-A5: source compliance casebook / source-family
feasibility template refinement for the Game Market Intelligence Agent. It is a
docs-only planning slice.

It does not add source collection, runtime connector support, crawler
execution, API integration, URL fetching, URL validation, source freshness
tracking, source credibility scoring, source ranking, input quality scoring,
upload diagnostics, validation scoring, acceptance scoring, dataset readiness
scoring, packet import, packet parsing, packet validation, persistence,
backend/API behavior, FastAPI, Docker, deployment, report output changes,
JSON/schema changes, provider changes, analyzer changes, runtime/upload
templates, screenshots, example packs, or tags.

The current runtime remains bounded, offline, manually supplied, and
evidence-backed. It continues to support the Hades and Trails example packs,
custom competitor CSV with optional `source_type`, feedback TXT/CSV with
optional metadata, optional project context, mock-default provider behavior,
optional OpenAI competitor-summary only, Markdown plus JSON `3c.3` export,
`analysis_trace`, `executive_snapshot`, `evidence_audit`, and
`source_register`.

This document is not legal advice. It records planning patterns for human
review and future source-family feasibility docs. It does not approve any
source for runtime collection.

## Relationship to existing Phase 4 source-intake docs

Phase 4A-A5 does not replace the existing Phase 4 source-intake documents:

- [Phase 4-A0 data source strategy](../product/phase4_data_source_strategy.md) defines
  future source categories, collection modes, source lifecycle, compliance
  boundaries, and connector-contract prerequisites.
- [Source connector contract and collection policy](source_connector_contract.md)
  defines candidate connector/review fields, human review states, exclusion
  states, evidence mapping policy, and future implementation prerequisites.
- [Source connector readiness checklist](source_connector_readiness_checklist.md)
  defines source-specific readiness questions for future feasibility and
  approval gates.
- [Steam / store page source family feasibility](source_family_steam_store_feasibility.md)
  applies the earlier planning layers to public Steam / store app pages.
- [SteamDB / third-party Steam-derived source family feasibility](source_family_steamdb_third_party_feasibility.md)
  applies the same planning layers to SteamDB and other derived third-party
  Steam source candidates.
- [Official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md)
  applies the same template to official Steam API candidates and SteamKit-style
  SDK/network-interoperability candidates.

A5 distills reusable decision patterns and a copyable source-family
feasibility template so future docs can be more consistent. It is a planning
layer, not a connector, crawler, runtime validator, source scoring system, or
schema contract.

## Why a casebook exists

Future source-family docs should not restate the same compliance and runtime
boundary language from scratch. The casebook gives contributors a shared
starting point for deciding whether a source family should be accepted for
feasibility planning, deferred, rejected, rescoped, require compliance review,
require license or paid-data review, or require schema-version discussion.

A planning decision is not runtime approval. A source family can be accepted
for feasibility planning while still requiring separate compliance review,
architecture review, fake-client or fixture test planning, documentation
updates, and explicit user approval before any runtime implementation.

## Reusable decision patterns

| Decision pattern | When to use it | What it permits | What it does not permit | Common risks |
| --- | --- | --- | --- | --- |
| `Accept for feasibility planning only` | The source family has plausible evidence value and its public scope, allowed material, excluded material, and review questions can be stated clearly. | A docs-only feasibility slice, source-specific prose answers, and human review planning. | Runtime connector work, crawler execution, URL fetching, URL validation, API integration, scoring, persistence, or schema changes. | Future docs may accidentally sound like runtime support; keep "planning-only" visible. |
| `Require compliance review before runtime consideration` | Terms, robots rules, rate limits, privacy boundaries, quote reuse, retention, or source-specific access rules need explicit review. | Human planning notes and a compliance question list. | Runtime source collection, automated access, scraping, API calls, or reuse claims. | Missing or stale terms review, access-control ambiguity, overbroad excerpt reuse. |
| `Require license / paid-data review` | The source is a paid dashboard, licensed dataset, paid report, seat-restricted product, or commercial data vendor. | License and export-impact planning before any implementation discussion. | Copying paid data into public docs, redistributing dashboard material, storing licensed data, or treating licensed estimates as observed facts. | License restrictions, retention limits, attribution requirements, cost, account/seat boundaries. |
| `Require schema-version discussion before proceeding` | The proposal would change JSON export shape, normalized evidence fields, source-register meaning, evidence-audit meaning, analysis-trace meaning, report sections, or provider metadata. | Explicit export-contract review and schema-version discussion before implementation. | Silent schema changes, reinterpreting current fields, adding fields through docs-only work, or treating planning templates as JSON schema. | Breaking downstream assumptions, blurring metadata and evidence, changing report semantics. |
| `Require rescoping` | The source may be useful, but the material set, collection mode, compliance boundary, or evidence mapping is too broad. | A narrower feasibility proposal with clearer allowed and excluded material. | Broad source collection, full-site crawling, bulk dataset copying, or unsupported mappings. | Scope creep, unclear source family boundaries, private or account-gated material. |
| `Defer` | The source has possible value, but compliance, access, retention, data quality, export impact, or testability is not clear enough. | A future revisit after more source-specific research. | Runtime work or docs that imply the source is accepted. | Stale assumptions, missing terms, untestable future behavior. |
| `Reject as out of scope` | The source requires private/account-gated material, bypassed controls, sensitive personal data, unclear provenance, unsupported reuse, or capabilities outside the approved project boundary. | A documented exclusion decision if useful for future reviewers. | Runtime implementation, import, mapping, source-register rows, evidence-audit rows, report claims, or JSON fields. | Overriding explicit exclusions, retaining too much rejected material, treating private or restricted material as public. |

## Source compliance casebook

The cases below are reusable planning examples grounded in the existing source
strategy. They do not assert new legal conclusions and do not approve runtime
collection.

| Case type | Likely evidence value | Likely mapping | Compliance concerns | Default decision pattern | What must stay excluded |
| --- | --- | --- | --- | --- | --- |
| Official game / publisher pages | Source-backed positioning, platform, genre, feature, developer/publisher, and release-context facts. | Competitor evidence after human review and conversion into current competitor CSV shape; analyst notes for caveats. | Terms, stale marketing claims, regional variants, copyrighted copy, future-looking statements. | `Accept for feasibility planning only` | Automated collection, unsupported metrics, long copied passages, login-gated areas, media reuse without policy. |
| Steam / store app pages | Store-visible positioning, tags, categories, supported platforms, release metadata, feature bullets, and bounded public review snippets where allowed. | Competitor evidence for source-backed store facts; player-feedback evidence only for short allowed excerpts after review. | Store terms, robots rules, rate limits, region/language variation, dynamic fields, quote reuse, no account or age-gate bypass. | `Accept for feasibility planning only` plus `Require compliance review before runtime consideration` | Steam support claims, crawler execution, Steam API integration, URL fetching/validation, full review bodies, personalized/account pages. |
| Public review excerpts | Player-language signals, praise, pain points, onboarding friction, and qualitative sentiment. | Player-feedback evidence after excerpt review and conversion to feedback TXT/CSV. | Copyright-aware excerpting, platform terms, edited/deleted reviews, usernames, abusive content, representativeness limits. | `Require compliance review before runtime consideration` | Bulk review scraping, private reviews, long quotes, sensitive personal data, source-unclear excerpts. |
| Public community / forum excerpts | Qualitative discussion themes, feature requests, pain points, and caveats. | Player-feedback evidence only for bounded public excerpts; analyst notes for broader context. | Forum terms, privacy expectations, usernames, moderation context, deleted posts, quote length, access controls. | `Require compliance review before runtime consideration` | Private/account-gated communities, private messages, personal data, full threads copied at scale, moderation-gated material. |
| Press / news / articles | Launch coverage, interviews, public business facts, market context, and critical framing. | Competitor evidence for source-backed facts; analyst notes for context or interpretation. | Copyright, attribution, paywalls, editorial context, quote length, paraphrase drift. | `Accept for feasibility planning only` | Paywalled text without review, long copied passages, unsupported paraphrases, broad market claims from single articles. |
| Public patch notes / developer posts | Feature changes, roadmap statements, update cadence context, and developer intent. | Competitor evidence for observed product/update facts; analyst notes for version or roadmap caveats. | Changed/deleted posts, future-looking uncertainty, platform-specific updates, copyright, terms. | `Accept for feasibility planning only` | Treating roadmaps as guaranteed facts, source freshness tracking claims, full copied changelogs, private beta notes. |
| SteamDB / third-party Steam-derived pages | Directional derived metadata, chart/context observations, ranking/discovery context, and third-party estimate context. | Usually analyst notes or caveated third-party estimate context; competitor evidence only for source-backed facts after review. | Terms, robots, rate limits, dynamic values, attribution, retention, estimate methodology, no false precision. | `Require compliance review before runtime consideration` | SteamDB support claims, third-party source support claims, crawler execution, precise revenue/sales facts, market sizing, URL validation. |
| Third-party estimate sources | Directional ownership, popularity, revenue, wishlist, or activity estimates where methodology and reuse are clear enough. | Analyst notes or explicitly caveated estimate context by default. | Methodology uncertainty, terms, reuse rights, paid/free boundaries, attribution, retention, false precision. | `Require rescoping` or `Defer` | Observed sales/revenue claims, representative market sizing, exact player-base facts, unsupported export fields. |
| Paid dashboards / market-intelligence products | Licensed benchmark, trend, genre, revenue, pricing, wishlist, or player signals. | Analyst notes or paid benchmark context only after license/export review. | License terms, redistribution, screenshots, retention, seat/account limits, cost, attribution, export permissions. | `Require license / paid-data review` | Public redistribution, copied dashboard data, account sharing, storing licensed data without approval, source-register evidence claims without contract review. |
| Official API candidates | Structured official source data where API terms, keys, rate limits, and allowed fields are clear. | Future approved connector output only after compliance, fake-client tests, and schema/export review; current docs-only mapping remains planning. | API terms, keys/secrets, rate limits, retention, field restrictions, attribution, operational errors. | `Require compliance review before runtime consideration` and possibly `Require schema-version discussion before proceeding` | API keys in docs/logs/JSON, live calls in tests, silent field additions, current runtime support claims. |
| SDK / network-interoperability candidates | Potentially structured access for app or platform metadata only when the SDK/API use is authorized. | Future separate feasibility doc if approved; no current mapping by default. | SDK terms, reverse engineering risk, account/session boundaries, credentials, rate limits, platform rules. | `Defer` unless a source-specific approval path exists | Reverse engineering, bypassed controls, credentials, live network behavior, SteamKit or SDK support claims. |
| Analyst notes / manually conducted research notes | Human caveats, mapping decisions, exclusion reasons, interview notes, and context. | Analyst notes or user-supplied project context; source-backed excerpts only after consent and review. | Consent, confidentiality, private information, sensitive personal data, attribution, retention, separating notes from evidence. | `Accept for feasibility planning only` for note handling; `Require compliance review before runtime consideration` for private or interview material | Private or sensitive notes as evidence, uncited market facts, confidential material, packet import/validation claims. |

## Reusable source-family feasibility template

Copy the template below into a future source-family feasibility doc and answer
each field with source-specific prose. This template is not runtime config, not
an import schema, not a machine-readable validator, and not scoring.

```text
source_family:
source_category:
candidate_phase:
purpose:
current_runtime_status:
collection_mode_under_review:
allowed_material:
excluded_material:
candidate_evidence_mapping:
analyst_note_mapping:
user_project_context_mapping:
required_source_metadata:
human_review_states:
exclusion_reasons:
compliance_questions:
privacy_and_sensitive_data_boundary:
copyright_excerpt_policy:
robots_terms_rate_limit_questions:
paid_or_license_constraints:
schema_and_export_impact:
source_register_impact:
evidence_audit_impact:
analysis_trace_impact:
test_plan_for_future_runtime_path:
documentation_impact:
approval_decision:
explicit_non_goals:
```

Suggested field intent:

| Template field | Human review purpose |
| --- | --- |
| `source_family` | Exact source, source group, site section, API, publication class, or note type under review. |
| `source_category` | Higher-level category such as official page, store page, public review excerpt, community excerpt, press article, third-party estimate, paid dashboard, official API, SDK candidate, or analyst note. |
| `candidate_phase` | Planning phase or future slice name; this is not runtime approval. |
| `purpose` | Why the source family may matter for game-market intelligence. |
| `current_runtime_status` | Explicit statement that current runtime support is absent unless already implemented. |
| `collection_mode_under_review` | Manual, assisted manual, approved connector, crawler/scraper, paid/API integration, or other proposed mode. |
| `allowed_material` | Source material that may be considered in planning. |
| `excluded_material` | Material that must remain out of scope. |
| `candidate_evidence_mapping` | Source-backed facts or excerpts that could map to competitor or feedback evidence after review. |
| `analyst_note_mapping` | Material that should remain human context, caveat, mapping note, or exclusion note. |
| `user_project_context_mapping` | Scoping details that may guide a run but must not become observed evidence. |
| `required_source_metadata` | Source label, URL when allowed, source type, recorded date, region/language, app ID, publication date, license note, or similar review metadata. |
| `human_review_states` | Human-only review states needed before material can be mapped or excluded. |
| `exclusion_reasons` | Source-specific reasons to keep material out of runtime inputs and report/export surfaces. |
| `compliance_questions` | Open terms, robots, rate-limit, privacy, reuse, retention, attribution, and access-control questions. |
| `privacy_and_sensitive_data_boundary` | How private, account-gated, personal, or sensitive material will be excluded. |
| `copyright_excerpt_policy` | How excerpts stay bounded, source-labeled, and copyright-aware. |
| `robots_terms_rate_limit_questions` | Source-specific access, robots, API terms, rate-limit, and no-bypass questions. |
| `paid_or_license_constraints` | License, seat, cost, retention, redistribution, and export constraints. |
| `schema_and_export_impact` | Whether Markdown, JSON, normalized inputs, schema version, or export meanings would change. |
| `source_register_impact` | Whether the current supplied-source metadata grouping meaning is preserved. |
| `evidence_audit_impact` | Whether evidence audit remains citation coverage for already validated outputs. |
| `analysis_trace_impact` | Whether analysis trace remains safe reproducibility metadata and not evidence. |
| `test_plan_for_future_runtime_path` | Future offline fake-client or fixture plan if runtime work is later approved. |
| `documentation_impact` | Docs that must change with the feasibility or future runtime slice. |
| `approval_decision` | Decision pattern such as accept for feasibility planning only, defer, reject, rescope, require compliance review, require license review, or require schema-version discussion. |
| `explicit_non_goals` | Capabilities not added or approved by the feasibility document. |

## How to use this template in future source-family docs

Future source-family feasibility docs should answer the template with
source-specific prose rather than copying generic language alone. The answer
should be narrow enough that a reviewer can tell what material is allowed, what
material is excluded, what compliance questions remain, what mapping is
possible, and what approval decision is being made.

If a future source path changes Markdown output, JSON export shape, normalized
evidence fields, source-register meaning, evidence-audit meaning,
analysis-trace meaning, provider metadata, CLI behavior, or Streamlit behavior,
it requires explicit schema-version and export-contract discussion before
proceeding.

Runtime implementation still requires separate explicit approval. A feasibility
document can recommend a future path, but it does not add connector execution,
crawler behavior, URL fetching, URL validation, source freshness tracking,
scoring, diagnostics, persistence, backend/API behavior, deployment, report
changes, JSON/schema changes, provider changes, or analyzer changes.

## Relationship to Phase 4A-A6 official Steam API / SteamKit feasibility

[Official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md)
is the separate Phase 4A-A6 source-family feasibility document anticipated by
this casebook. It answers source-specific planning questions about official API
candidates, SteamKit-style SDK/network-interoperability candidates, API or SDK
terms, authentication, secrets, rate limits, allowed fields, retention, offline
fake-client testing, and export/schema impact.

Phase 4A-A5 remains the reusable casebook and template. A6 is the source-
specific planning application. Neither adds Steam API support, SteamKit support,
API keys, SDK dependencies, network behavior, or code.

## Explicit non-goals

Phase 4A-A5 does not add or approve:

- Runtime connectors.
- Source adapters.
- Official Steam API support.
- SteamKit support.
- API keys.
- SDK dependencies.
- Network behavior.
- Crawler execution.
- Scraper execution.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source credibility scoring.
- Source ranking.
- Input quality scoring.
- Upload diagnostics.
- Validation scoring.
- Acceptance scoring.
- Dataset readiness scoring.
- Packet import.
- Packet parsing.
- Packet validation.
- Streamlit packet upload.
- CLI packet command.
- Source compliance automation.
- Runtime source compliance checks.
- Report output changes.
- JSON/schema changes.
- Provider changes.
- Analyzer changes.
- Persistence.
- Backend/API.
- FastAPI.
- Docker.
- Deployment.
- Background jobs.
- Multi-user auth.
- Runtime/upload templates.
- Screenshots.
- Example packs.
- Tags.
