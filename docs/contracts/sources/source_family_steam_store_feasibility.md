# Steam / store page source family feasibility

## Purpose and status

This document defines Phase 4A-A3: Steam / store page source family
feasibility planning for the Game Market Intelligence Agent. It is a docs-only
source-family feasibility planning slice.

The current runtime remains bounded, offline, manually supplied, and
evidence-backed. It continues to accept only the current example packs, custom
competitor CSV input, player-feedback TXT/CSV input, and optional project
context. Current Markdown report output and JSON export shape are unchanged.
Current JSON schema remains `3c.3`.

This slice does not add Steam crawling, Steam API integration, source connector
execution, URL fetching, URL validation, source freshness tracking, source
credibility scoring, source ranking, scoring diagnostics, persistence,
backend/API behavior, production deployment, or tags.

## Why this source family matters

Steam and adjacent store app pages are high-value candidates for future Game
Market Intelligence feasibility planning because they can contain public,
source-visible material that helps an analyst understand how games are
positioned in storefront contexts.

Potential future evidence value includes:

- Storefront positioning and short descriptions.
- Tags, genres, categories, and other store-visible genre signals.
- Supported platforms.
- Release metadata where visible and stable enough for review.
- Feature bullets and product description signals.
- Publisher and developer labels where visible.
- Pricing visibility only as review metadata if allowed, region-bounded, and
  time-bounded.
- Public review snippets only if allowed, bounded, short, source-labeled, and
  human-reviewed.

This source family must not be used to claim representative market coverage,
market sizing, launch guidance, revenue forecasting, or broad audience
measurement from small or manually gathered material.

## Relationship to current runtime

The current runtime still accepts only:

- Hades and Trails checked-in example packs.
- Bounded custom competitor CSV input, with optional `source_type` metadata.
- Bounded player-feedback TXT input.
- Bounded player-feedback CSV input, with optional `source_url` and
  `source_type` metadata.
- Optional user-supplied project context fields.

Steam / store material can affect the current runtime only after a human
converts approved source-backed facts or excerpts into the current competitor
CSV or player-feedback TXT/CSV inputs. No runtime source collector exists.

Runtime `cmp-*` and `fb-*` IDs remain assigned only after reviewed material
enters the current runtime input path or a separately approved future runtime
path. Source metadata does not become evidence by itself.

`source_register` remains supplied-source metadata grouping for normalized
evidence. It is not source credibility scoring, URL validation, source ranking,
diagnostics, validation scoring, input quality scoring, or dataset readiness
assessment.

## Relationship to Phase 4A-A4 SteamDB / third-party Steam-derived feasibility

[SteamDB / third-party Steam-derived source family feasibility](source_family_steamdb_third_party_feasibility.md)
covers SteamDB and other third-party or derived Steam source candidates as a
separate planning-only source family. Phase 4A-A3 remains focused on Steam /
store app pages. Phase 4A-A4 does not replace this A3 document, does not add
SteamDB or third-party source support, and does not approve runtime source
collection.

## Relationship to Phase 4A-A5 source compliance casebook

[Source compliance casebook and source-family feasibility template](source_compliance_casebook.md)
provides reusable decision patterns and a source-family feasibility template for
future source docs. Phase 4A-A3 remains this source family's specific planning
record and approval decision; A5 does not change A3's `Accept for feasibility
planning only` decision and does not add Steam support, connector behavior,
crawler behavior, Steam API integration, URL fetching/validation, scoring,
report changes, JSON/schema changes, or runtime behavior.

## Relationship to Phase 4A-A6 official Steam API / SteamKit feasibility

[Official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md)
covers official Steam API candidates and SteamKit-style SDK/network-
interoperability candidates as a separate planning-only source family. Phase
4A-A3 remains focused on public Steam / store app pages. A6 does not replace
this A3 document, does not add official Steam API support, SteamKit support, API
key handling, SDK dependencies, network behavior, or runtime source collection,
and does not approve API or SDK integration.

## Source family scope readiness

In scope for feasibility planning:

- Public Steam store app pages.
- Public store-visible app metadata such as app title, store URL, app ID when
  visible, developer/publisher labels, visible genres, tags, categories,
  supported platforms, release timing or status, short description or
  positioning, feature bullets, language or region context, and bounded public
  review snippets only if reuse is allowed and human-reviewed.

Explicitly excluded:

- Logged-in account areas.
- Private account data.
- Wishlist, library, cart, and account pages.
- Purchase or billing flows.
- Age-gated or moderation-gated material.
- Login-gated material.
- Personalized recommendations.
- Community profile data.
- Private messages.
- Usernames or contact details unless unavoidable in a short public excerpt;
  normally exclude or redact them.
- Full review bodies at scale.
- Media assets unless a later approved policy covers screenshots, trailers, or
  capsule art.
- Automated scraping or crawling.

Store pages can contain dynamic, region-sensitive, language-sensitive, and
time-sensitive fields. Future review must record the region, language, and
recorded or accessed date where those details matter, but that review metadata
is not current source freshness tracking.

## Compliance readiness

Future implementation must review current Steam and Valve terms, Steam Store
robots rules, Steam Web API Terms if API usage is considered, rate limits,
privacy expectations, copyright and excerpt reuse, retention, and attribution
before implementation.

This document is not legal advice. If compliance is unclear, the source family
should be deferred or rescoped.

Planning notes from official public materials checked on 2026-07-04:

- [Steam Store `robots.txt`](https://store.steampowered.com/robots.txt)
  exists for `store.steampowered.com` and includes disallowed paths.
- [Steam Web API Terms of Use](https://steamcommunity.com/dev/apiterms)
  apply when API usage is considered; API use requires an API key and
  agreement to those terms.
- Steam Web API Terms include confidentiality expectations for API keys,
  restrictions on Steam Data use, a requirement not to degrade Steam operation
  or performance, and API call limits.

Future work must not bypass login walls, paywalls, age gates, moderation gates,
technical controls, robots rules, or rate limits.

## Collection mode readiness

This slice classifies only planning-level collection modes:

| Mode | Planning status for this source family |
| --- | --- |
| Manual collection | Feasible for humans preparing current competitor CSV and feedback TXT/CSV inputs after review. |
| Assisted manual collection | Possible future organizer/helper only after separate approval; no helper UI, parser, importer, or organizer exists now. |
| Approved source connector/API integration | Future only after separate approval, source-specific compliance review, fake-client or fixture tests, export/schema review, and documentation updates. |
| Crawler/scraper | Future only after separate architecture and compliance approval covering robots, terms, rate limits, privacy, storage, exclusion behavior, and human review. |
| Paid/API integration | Future only after terms, cost, retention, secrets, provenance, citation, and export-contract review. |

Phase 4A-A3 does not approve any mode beyond feasibility planning.

## Human review readiness

Recommended human review states for this source family:

- `candidate`
- `needs_review`
- `approved_for_competitor_mapping`
- `approved_for_feedback_mapping`
- `approved_as_analyst_note`
- `approved_as_project_context`
- `excluded`

Source-family-specific exclusion reasons:

- `source_unclear`
- `unsupported_fact`
- `out_of_scope`
- `private_or_account_gated`
- `sensitive_personal_data`
- `terms_or_robots_risk`
- `copyright_excerpt_risk`
- `paywall_or_login_wall`
- `moderation_or_age_gate`
- `region_or_language_ambiguous`
- `dynamic_or_stale_store_field`
- `duplicate_or_low_value`

These are review concepts only. They are not runtime diagnostics, validation
scoring, source scoring, acceptance scoring, input quality scoring, upload
diagnostics, or dataset readiness assessment.

## Evidence mapping readiness

Competitor evidence candidates:

- App title.
- Supported platforms.
- Developer/publisher label.
- Source-backed genres, tags, or categories.
- Short positioning or store description.
- Feature bullets.
- Release status or release date if public and stable enough for review.
- Store URL and app ID as metadata.

Player-feedback evidence candidates:

- Only bounded, short, public, allowed review snippets after human review.
- Preserve source label, source URL, source type, region/language when
  relevant, and review context where allowed.

Analyst notes:

- Region caveats.
- Language caveats.
- Dynamic store field caveats.
- Mapping uncertainty.
- Compliance notes.
- Exclusion decisions.

Project context:

- Target market, platforms, genre, audience, and business question supplied by
  the user remain scoping context only.

Excluded material:

- Must not enter runtime inputs, report claims, JSON fields, source register
  rows, evidence audit rows, or generated analysis.

## Schema and export readiness

Phase 4A-A3 changes no Markdown report output.

Phase 4A-A3 changes no JSON export shape. Current JSON schema remains `3c.3`.

Current export meanings are preserved:

- `source_register` remains supplied-source metadata grouping for normalized
  evidence.
- `evidence_audit` remains citation coverage for already validated analysis
  outputs.
- `analysis_trace` remains safe reproducibility metadata, not evidence.

Any future runtime connector, crawler, API integration, importer, report
change, or JSON field change needs explicit schema-version discussion before
proceeding.

## Testing readiness for a future runtime path

This A3 slice adds no tests because it is docs-only planning and changes no
runtime behavior.

A future runtime slice for this source family would need:

- Offline fake-client or fixture tests.
- No live Steam calls in tests.
- Malformed, empty, rate-limited, excluded, private, and noncompliant material
  handling.
- Secret-leakage checks for reports, JSON, logs, prompts, fixtures, and
  screenshots.
- Citation validation checks.
- Source-register grouping checks.
- Evidence-audit boundary checks.
- Existing Hades, Trails, custom upload, CLI, mock provider, and optional
  OpenAI boundary regressions.

No future source connector, crawler, scraper, or API integration should be
accepted without an offline fake-client or fixture test plan.

## Documentation impact

Docs that should reference this feasibility document:

- `README.md`
- `AGENTS.md`
- `PROJECT_HANDOFF.md`
- `docs/phase4_data_source_strategy.md`
- `docs/source_connector_contract.md`
- `docs/source_connector_readiness_checklist.md`
- `docs/source_family_steamdb_third_party_feasibility.md`
- `docs/source_compliance_casebook.md`
- `docs/source_family_steam_official_api_steamkit_feasibility.md`
- `docs/phase3_acceptance_framework.md`
- `docs/phase3_planning.md`
- `docs/architecture.md`
- `docs/project-positioning.md`
- `docs/demo_walkthrough.md`

Those references must describe Phase 4A-A3 as optional planning context or
current approved docs-only status. They must not claim runtime behavior changed.

## Approval decision

Suggested decision: `Accept for feasibility planning only`.

Phase 4A-A3 is not accepted for runtime implementation. Future runtime approval
would require source-specific compliance review, architecture boundary review,
fake-client or fixture test planning, explicit CLI/Streamlit/report/schema
decisions, documentation updates, and explicit user approval.

## Example feasibility review skeleton

```text
source_family: Steam / store app pages
collection_mode: Manual collection now; assisted manual / connector / crawler / API integration only after separate approval
allowed_material: Public Steam store app pages and public store-visible app metadata such as title, store URL, app ID when visible, developer/publisher labels, genres/tags/categories, supported platforms, release timing/status, short description/positioning, feature bullets, language/region context, and bounded public review snippets only if allowed and human-reviewed
excluded_material: Logged-in, private, account, wishlist, library, cart, purchase, billing, age-gated, moderation-gated, login-gated, personalized recommendation, community profile, private message, username/contact detail, full-review-at-scale, media-asset, and automated crawling material
candidate_evidence_mapping: Source-backed store facts may map to competitor CSV fields after review; bounded public allowed review snippets may map to feedback TXT/CSV after review; store URL/app ID/source type remain metadata
human_review_states: candidate; needs_review; approved_for_competitor_mapping; approved_for_feedback_mapping; approved_as_analyst_note; approved_as_project_context; excluded
compliance_notes: Re-check current Steam/Valve terms, Steam Store robots rules, Steam Web API Terms if API usage is considered, rate limits, privacy, copyright, retention, attribution, and no-bypass constraints before any implementation
schema_impact: No Markdown or JSON schema impact in this planning slice; schema remains 3c.3
test_plan: No runtime tests in this docs-only slice; future runtime path requires offline fake-client/fixture tests
documentation_impact: Link this A3 document from planning and reviewer docs without claiming runtime Steam support
approval_decision: Accept for feasibility planning only
```

## Explicit non-goals

This slice does not add or approve:

- Crawler execution.
- Source adapters/connectors.
- Official Steam API support.
- Steam API integration.
- SteamKit support.
- API key handling.
- SDK dependencies.
- Network behavior.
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
- Provider expansion.
- Analyzer changes.
- Report output changes.
- JSON/schema changes.
- Persistence.
- Backend/API.
- FastAPI.
- Docker.
- Production deployment.
- Background jobs.
- Multi-user auth.
- GTM strategy.
- Localization advice.
- Market sizing.
- Revenue forecasting.
- Launch guidance.
- Full strategy recommendations.
- Tags.
