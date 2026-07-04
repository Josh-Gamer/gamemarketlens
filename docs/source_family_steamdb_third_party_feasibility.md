# SteamDB / third-party Steam-derived source family feasibility

## Purpose and status

This document defines Phase 4A-A4: SteamDB / third-party Steam-derived source
family feasibility planning for the Game Market Intelligence Agent. It is a
docs-only source-family feasibility planning slice.

The current runtime remains bounded, offline, manually supplied, and
evidence-backed. It continues to accept only the current example packs, custom
competitor CSV input with optional `source_type`, player-feedback TXT/CSV input
with optional feedback source metadata, and optional project context. Current
Markdown report output and JSON export shape are unchanged. Current JSON schema
remains `3c.3`.

This slice does not add SteamDB support, third-party source support, source
connector execution, crawler behavior, Steam API integration, URL fetching, URL
validation, source freshness tracking, source credibility scoring, source
ranking, scoring diagnostics, persistence, backend/API behavior, production
deployment, or tags.

## Why this source family matters

Third-party and derived Steam sources are high-value candidates for future Game
Market Intelligence feasibility planning because they can provide directional
context around Steam catalog metadata, player activity proxies, discovery
signals, third-party estimates, ranking context, or paid benchmark signals.

Potential future evidence value includes:

- Directional app metadata or derived store metadata where allowed.
- Player-chart or concurrency observations as activity proxies.
- Price/history-like observations as time-bounded context, not price truth.
- Update/history-like observations as review context, not source freshness
  tracking.
- Tags, categories, genre labels, and ranking/discovery signals.
- Third-party sales, revenue, ownership, wishlist, or player estimates only as
  caveated estimate context.
- Paid dashboard benchmark or trend signals only after license and export
  review.

This source family must not be used to claim representative market coverage,
market sizing, revenue truth, sales facts, launch guidance, guaranteed business
recommendations, or precise total player base from third-party or manually
gathered material.

Adjacent future source families such as OpenCritic or critic-review
aggregators, TwitchTracker / SullyGnome / Streams Charts or other
streaming-attention analytics, GameDiscoverCo, Newzoo, and broader paid analyst
or market-intelligence sources may deserve separate feasibility documents. They
are not the main body of Phase 4A-A4 and are not current runtime support.

## Relationship to current runtime

The current runtime still accepts only:

- Hades and Trails checked-in example packs.
- Bounded custom competitor CSV input, with optional `source_type` metadata.
- Bounded player-feedback TXT input.
- Bounded player-feedback CSV input, with optional `source_url` and
  `source_type` metadata.
- Optional user-supplied project context fields.

SteamDB or third-party Steam-derived material can affect the current runtime
only after a human reviews it and converts approved source-backed facts,
bounded excerpts, or caveated analyst notes into the current competitor CSV or
player-feedback TXT/CSV inputs. No runtime source collector exists.

Runtime `cmp-*` and `fb-*` IDs remain assigned only after reviewed material
enters the current runtime input path or a separately approved future runtime
path. Source metadata is not evidence by itself.

`source_register` remains supplied-source metadata grouping for normalized
evidence. It is not source credibility scoring, URL validation, source ranking,
diagnostics, validation scoring, input quality scoring, or dataset readiness
assessment.

## Relationship to Phase 4A-A3 Steam / store page feasibility

[Steam / store page source family feasibility](source_family_steam_store_feasibility.md)
covers public Steam / store app pages as source-family feasibility planning.
It focuses on store-visible source material such as positioning, app metadata,
tags/categories, public store fields, and bounded public review snippets where
allowed.

Phase 4A-A4 covers SteamDB and other third-party or derived Steam sources. It
does not replace Phase 4A-A3, does not approve runtime source collection, and
does not turn third-party derived material into observed Steam facts.

## Relationship to Phase 4A-A5 source compliance casebook

[Source compliance casebook and source-family feasibility template](source_compliance_casebook.md)
provides reusable decision patterns and a source-family feasibility template for
future source docs. Phase 4A-A4 remains this source family's specific planning
record and approval decision; A5 does not change A4's `Accept for feasibility
planning only` decision and does not add SteamDB support, third-party source
support, connector behavior, crawler behavior, URL fetching/validation,
scoring, report changes, JSON/schema changes, or runtime behavior.

## Relationship to Phase 4A-A6 official Steam API / SteamKit feasibility

[Official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md)
covers official Steam API candidates and SteamKit-style SDK/network-
interoperability candidates as a separate planning-only source family. Phase
4A-A4 remains focused on SteamDB and other third-party or derived Steam source
candidates. A6 does not replace this A4 document, does not turn third-party
estimates into official facts, does not add official Steam API support, SteamKit
support, API key handling, SDK dependencies, network behavior, or runtime source
collection, and does not approve API or SDK integration.

## Candidate source family matrix

| Source candidate | Planning source type | Expected evidence value | Possible metadata | Compliance / reuse concerns | Likely evidence mapping | Suggested readiness decision |
| --- | --- | --- | --- | --- | --- | --- |
| SteamDB | Third-party Steam catalog / derived Steam metadata source. | Directional app metadata, player-chart context, price/history-like observations, update/history-like observations, tags/categories-like context, and store-related derived material. | Source label, source URL, app ID when visible, source type, observed field, chart or history context, recorded date, region/language caveat if relevant. | Terms, robots, dynamic fields, rate limits, derived-source reuse, attribution, retention, and no bypassing technical controls. | Store/catalog facts may become competitor evidence only after review and conversion; chart/history observations are analyst notes unless a future approved path defines a safer mapping. | Accept for feasibility planning only; require compliance review before runtime consideration. |
| Gamalytic | Third-party estimate / Steam analytics candidate. | Directional sales, revenue, popularity, player-related, or genre benchmark estimates with high caveat. | Source label, source URL, estimate type, estimate range or label, methodology caveat if visible, recorded date. | Estimate methodology, terms, paid/free access boundaries, reuse limits, retention, and risk of treating estimates as observed facts. | Analyst note or explicitly labeled third-party estimate context only unless a future approved path defines otherwise. | Require compliance review before runtime consideration; require rescoping for any estimate-to-evidence mapping. |
| VG Insights / Sensor Tower VGI | Paid / dashboard / third-party estimate candidate. | Possible sales, wishlist, pricing, rating, genre, benchmark, and trend signals as paid or dashboard context. | Source label, dashboard/report name, license context, metric label, benchmark cohort, recorded date, export permission note. | Licensing, paid dashboard terms, retention, redistribution, export permissions, attribution, seat/account restrictions, and estimate caveats. | Analyst note or paid benchmark context only after license/export review; do not map paid estimates as observed sales facts. | Require paid/API/license review before runtime consideration. |
| Steam Charts | Narrow third-party concurrency observation source. | Concurrent-player activity proxy for selected Steam apps. | Source label, source URL, app ID/name, chart period, observed concurrent-player field, recorded date. | Terms, reuse limits, dynamic chart values, rate limits, attribution, and avoiding market-size claims. | Analyst note or activity proxy; not sales, revenue, total player base, or market sizing. | Accept for feasibility planning only; require compliance review before runtime consideration. |
| PlayTracker | Third-party ownership/activity estimate candidate. | Directional popularity, owner, active-owner, or activity estimate context. | Source label, source URL, estimate label/range, app ID/name, methodology caveat if visible, recorded date. | Estimate uncertainty, access terms, reuse, retention, attribution, and risk of false precision. | Analyst note or caveated third-party estimate context; must not become a precise observed fact. | Require compliance review before runtime consideration; require rescoping for precise claims. |
| Steam250 | Review-derived ranking / discovery candidate. | Competitor discovery, review-derived ranking context, and possible genre/tag discovery signals. | Source label, source URL, ranking list, rank context, app ID/name, recorded date. | Terms, dynamic rankings, review-derived methodology, reuse limits, attribution, and no sales or market-size inference. | Discovery context or analyst note; source-backed app facts may map only after review and conversion. | Accept for feasibility planning only. |
| SteamSpy | Known but high-caveat third-party estimate candidate. | Possible ownership or popularity estimate context if access, availability, and methodology are clear enough. | Source label, source URL, estimate label/range, app ID/name, methodology caveat if visible, recorded date. | Data availability, access uncertainty, speculative estimate nature, terms, reuse, retention, and risk of treating estimates as observed facts. | Defer by default; analyst note only if future compliance and data-quality review is stronger. | Defer or require rescoping. |

## Source family scope readiness

In scope for feasibility planning:

- Publicly visible third-party Steam-derived pages or dashboards that can be
  manually reviewed.
- Directional app metadata, derived store metadata, third-party estimates,
  ranking signals, concurrency observations, benchmark context, player-chart
  context, price/history-like observations, update/history-like observations,
  tags/categories-like observations, and store-related derived material where
  allowed.
- Bounded, source-labeled observations and clearly labeled analyst notes.

Explicitly excluded:

- Account-gated dashboards unless license terms permit review.
- Private account data.
- Paywalled material without license review.
- Login-gated material.
- API scraping or automated crawling.
- Full copied datasets.
- Bulk review bodies.
- Personal data.
- Credentials, cookies, tokens, API keys, or private local paths.
- Any data requiring bypassing technical, paywall, login, moderation,
  age-gate, or rate-limit controls.

Third-party and derived Steam fields can be dynamic, estimated, methodology
dependent, personalized, region-specific, language-specific, or stale. Future
review must record enough context for human judgment, but this planning slice
does not add source freshness tracking.

## Compliance readiness

Future implementation must review source-specific terms, robots rules,
API/license terms, paid dashboard terms, reuse constraints, quote/excerpt
rules, retention limits, attribution expectations, and rate limits before any
runtime path is considered.

This document is not legal advice. It does not assert current legal conclusions
for SteamDB, Gamalytic, VG Insights / Sensor Tower VGI, Steam Charts,
PlayTracker, Steam250, SteamSpy, or adjacent sources. If compliance is unclear,
defer or rescope.

Future work must not bypass login walls, paywalls, age gates, moderation gates,
technical controls, account restrictions, robots rules, or rate limits.

## Collection mode readiness

This slice classifies only planning-level collection modes:

| Mode | Planning status for this source family |
| --- | --- |
| Manual collection | Possible for humans preparing source-labeled notes and current competitor CSV or feedback TXT/CSV inputs after review, where source terms and reuse allow it. |
| Assisted manual collection | Possible future organizer/helper only after separate approval; no helper UI, parser, importer, or organizer exists now. |
| Approved source connector/API integration | Future only after separate approval, source-specific compliance review, fake-client or fixture tests, export/schema review, and documentation updates. |
| Approved crawler/scraper | Future only after separate architecture and compliance approval covering robots, terms, rate limits, privacy, storage, exclusion behavior, and human review. |
| Paid/API data integration | Future only after license, terms, cost, retention, secrets, provenance, citation, and export-contract review. |

Phase 4A-A4 does not approve any mode beyond feasibility planning.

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
- `dynamic_or_stale_derived_field`
- `third_party_estimate_unclear`
- `license_or_subscription_unclear`
- `duplicate_or_low_value`

These are review concepts only. They are not runtime diagnostics, validation
scoring, source scoring, acceptance scoring, input quality scoring, upload
diagnostics, or dataset readiness assessment.

## Evidence mapping readiness

Competitor evidence candidates:

- Store/catalog facts may become competitor evidence only after human review
  and conversion into the current competitor CSV shape or a future approved
  equivalent.
- Source-backed app title, supported platform, genre/category/tag, positioning,
  or differentiator facts may map only when the source supports the field and
  the mapping is bounded.
- Source URL, app ID, source type, chart period, dashboard name, and recorded
  date remain metadata or analyst notes unless a future approved export path
  defines otherwise.

Analyst notes and estimate context:

- Third-party estimates should usually remain analyst notes or explicitly
  labeled third-party estimate context.
- Concurrency observations may be activity proxies only, not sales, revenue,
  total player base, or market-size facts.
- Review-derived rankings may support discovery or analyst notes, not
  market-size claims.
- Paid dashboard material requires license/export review before any mapping.

Excluded material:

- Must not enter runtime inputs, report claims, JSON fields, source register
  rows, evidence audit rows, or generated analysis.

## Schema and export readiness

Phase 4A-A4 changes no Markdown report output.

Phase 4A-A4 changes no JSON export shape. Current JSON schema remains `3c.3`.

Current export meanings are preserved:

- `source_register` remains supplied-source metadata grouping for normalized
  evidence.
- `evidence_audit` remains citation coverage for already validated analysis
  outputs.
- `analysis_trace` remains safe reproducibility metadata, not evidence.

Any future runtime connector, crawler, API integration, importer, paid data
integration, report change, or JSON field change needs explicit schema-version
discussion before proceeding.

## Testing readiness for a future runtime path

This A4 slice adds no tests because it is docs-only planning and changes no
runtime behavior.

A future runtime slice for this source family would need:

- Offline fake-client or fixture tests.
- No live SteamDB or third-party source calls in tests.
- Malformed, empty, paid-gated, login-gated, rate-limited, excluded, private,
  noncompliant, stale, and unclear-estimate material handling.
- Secret-leakage checks for reports, JSON, logs, prompts, fixtures, and
  screenshots.
- Citation validation checks.
- Source-register grouping checks.
- Evidence-audit boundary checks.
- Existing Hades, Trails, custom upload, CLI, mock provider, and optional
  OpenAI boundary regressions.

No future source connector, crawler, scraper, API integration, or paid data
integration should be accepted without an offline fake-client or fixture test
plan.

## Documentation impact

Docs that should reference this feasibility document:

- `README.md`
- `AGENTS.md`
- `PROJECT_HANDOFF.md`
- `docs/phase4_data_source_strategy.md`
- `docs/source_connector_contract.md`
- `docs/source_connector_readiness_checklist.md`
- `docs/source_family_steam_store_feasibility.md`
- `docs/source_compliance_casebook.md`
- `docs/source_family_steam_official_api_steamkit_feasibility.md`
- `docs/phase3_acceptance_framework.md`
- `docs/phase3_planning.md`
- `docs/architecture.md`
- `docs/project-positioning.md`
- `docs/demo_walkthrough.md`

Those references must describe Phase 4A-A4 as optional planning context or
current approved docs-only status. They must not claim runtime behavior changed
or that SteamDB / third-party source support exists.

## Approval decision

Suggested decision: `Accept for feasibility planning only`.

Phase 4A-A4 is not accepted for runtime implementation. Future runtime approval
would require source-specific compliance review, architecture boundary review,
fake-client or fixture test planning, explicit CLI/Streamlit/report/schema
decisions, documentation updates, and explicit user approval.

## Example feasibility review skeleton

```text
source_family: SteamDB / third-party Steam-derived sources
collection_mode: Manual collection now only where terms and reuse allow it; assisted manual / connector / crawler / API integration / paid integration only after separate approval
allowed_material: Publicly visible third-party Steam-derived pages or dashboards that can be manually reviewed, including bounded app metadata, player-chart context, price/history-like observations, update/history-like observations, tags/categories-like observations, ranking signals, concurrency observations, third-party estimates, and paid benchmark context only where allowed
excluded_material: Account-gated dashboards without license permission, private account data, paywalled material without license review, login-gated material, API scraping, automated crawling, full copied datasets, bulk review bodies, personal data, credentials, and any material requiring bypassing technical, paywall, login, moderation, age-gate, or rate-limit controls
candidate_evidence_mapping: Source-backed store/catalog facts may map to competitor CSV fields after review; third-party estimates and paid benchmarks usually remain analyst notes or caveated estimate context; concurrency observations are activity proxies only; review-derived rankings are discovery context only
human_review_states: candidate; needs_review; approved_for_competitor_mapping; approved_for_feedback_mapping; approved_as_analyst_note; approved_as_project_context; excluded
compliance_notes: Re-check source-specific terms, robots rules, API/license terms, paid dashboard terms, reuse, quote/excerpt, retention, attribution, and rate-limit constraints before any implementation
schema_impact: No Markdown or JSON schema impact in this planning slice; schema remains 3c.3
test_plan: No runtime tests in this docs-only slice; future runtime path requires offline fake-client/fixture tests and no live SteamDB / third-party calls
documentation_impact: Link this A4 document from planning and reviewer docs without claiming SteamDB or third-party source support
approval_decision: Accept for feasibility planning only
```

## Explicit non-goals

This slice does not add or approve:

- SteamDB support.
- Third-party source support.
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
