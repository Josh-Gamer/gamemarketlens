# Official Steam API / SteamKit source family feasibility

## Purpose and status

This document defines Phase 4A-A6: official Steam API / SteamKit-style source
family feasibility planning for the Game Market Intelligence Agent. It is a
docs-only source-family feasibility planning slice.

The current runtime remains bounded, offline, manually supplied, and
evidence-backed. It continues to accept only the current example packs, custom
competitor CSV input with optional `source_type`, player-feedback TXT/CSV input
with optional feedback source metadata, and optional project context. Current
Markdown report output and JSON export shape are unchanged. Current JSON schema
remains `3c.3`.

This slice does not add official Steam API support, SteamKit support, API key
handling, SDK dependencies, source connector execution, network behavior, URL
fetching, URL validation, source freshness tracking, source credibility
scoring, source ranking, scoring diagnostics, persistence, backend/API
behavior, production deployment, or tags.

It also does not add a source adapter, crawler, scraper, packet importer,
runtime validator, Streamlit upload path, CLI command, provider expansion,
analyzer change, report output change, JSON/schema change, runtime/upload
template, screenshot, example pack, or any live data collection.

This document is not legal advice. Any future implementation must re-check
current official API terms, Steam/Valve terms, Steamworks or SDK terms where
applicable, authentication rules, API key handling, rate limits, allowed
fields, retention, attribution, privacy, and reuse constraints before runtime
work is considered.

## Relationship to existing Phase 4 source-intake docs

Phase 4A-A6 builds on the existing Phase 4 source-intake planning documents:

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
  covers public Steam / store app pages.
- [SteamDB / third-party Steam-derived source family feasibility](source_family_steamdb_third_party_feasibility.md)
  covers SteamDB and other third-party or derived Steam source candidates.
- [Source compliance casebook and source-family feasibility template](source_compliance_casebook.md)
  provides reusable decision patterns and a source-family feasibility template.

A6 complements A3 and A4 without approving any source collection mode. A3 covers
public Steam / store app pages. A4 covers SteamDB and third-party or derived
Steam sources. A6 covers official Steam API candidates and SteamKit-style SDK or
network-interoperability candidates. These are separate planning-only source
families, not runtime support.

## Why this source family matters

Official Steam API candidates may matter for future Game Market Intelligence
feasibility planning because they can provide structured official metadata
where terms, authentication rules, allowed fields, and retention constraints
permit use.

Potential future evidence value includes:

- Official IDs, such as public app IDs, where they are allowed and useful for
  provenance.
- App metadata where officially documented and legally or contractually usable.
- Service or player-related metadata only where officially available and
  permitted for the intended use.
- Player-count, ownership-like, wishlist-like, or other market-adjacent fields
  only if they are officially available, clearly documented, and legally or
  contractually usable.
- API-backed provenance, endpoint family names, and source labels where a
  future approved connector records them safely.

Official API candidates must be distinguished from third-party estimates.
Official API material should not be treated as market sizing, revenue truth,
representative coverage, launch guidance, guaranteed recommendation support, or
complete competitive intelligence. API availability or field structure does not
make a field appropriate for evidence mapping by itself.

SteamKit-style SDK or network-interoperability candidates may appear attractive
because they can expose structured platform interactions, but they carry higher
authorization, credentials, session, platform-rule, and reverse-engineering
risk. They should be deferred unless a source-specific, authorized path is
clear and separately approved.

## Candidate source family matrix

| Source candidate | Planning source type | Expected evidence value | Possible metadata | Compliance / reuse concerns | Likely evidence mapping | Suggested readiness decision |
| --- | --- | --- | --- | --- | --- | --- |
| Official Steam Web API / documented Steam API candidates | Official API family candidate. | Structured official metadata where endpoint docs, terms, authentication rules, rate limits, allowed fields, retention, and attribution permit use. | Source label, API family or endpoint name, app ID when public, documented field name, access mode, recorded date, rate-limit or terms note, source type. | API terms, API keys/secrets, allowed field use, retention, attribution, rate limits, privacy, operational errors, and avoiding live calls in tests. | Future approved connector output only after compliance review, secrets design, fake-client tests, and schema/export review; current mapping remains planning. | Accept for feasibility planning only; require compliance review before runtime consideration; require schema-version discussion before field or export changes. |
| Store-related public API-style endpoints | Public official/store-adjacent API candidate only if already documented or already discussed as an official/public candidate. | Possible app metadata or store metadata where official/public status, terms, and allowed fields are clear. | Source label, endpoint family name, app ID, documented field name, region/language caveat, recorded date, source type. | Avoid overclaiming undocumented support, reverse-engineered behavior, or fragile endpoints; terms, rate limits, retention, and attribution must be clear. | Competitor evidence only for source-backed app facts after human review and conversion into current competitor CSV shape or a future approved equivalent. | Defer or accept for feasibility planning only depending on official/public documentation clarity. |
| Steamworks partner-only APIs or account-gated developer data | Official but partner-only, account-gated, or license-bound developer data candidate. | Potentially useful app, sales, build, player, ownership, finance, or partner dashboard information for authorized developers only. | Source label, API family, partner/license context, access boundary, allowed field note, retention note. | Partner agreements, private account data, credentials, account/session boundaries, billing or purchase data, redistribution limits, retention, and confidentiality. | Likely excluded unless the user has explicit partner/license authorization and a separate approved design; no current mapping. | Exclude or require explicit partner/license review before any consideration. |
| SteamKit-style SDK / network-interoperability candidates | SDK, protocol, or network-interoperability candidate. | Possible structured access only when SDK terms, account/session boundaries, and platform rules authorize the exact use. | SDK/library name, protocol family, account/session boundary, credential type, allowed operation, source type, risk note. | SDK terms, reverse-engineering risk, credentials, cookies, tokens, session handling, platform rules, technical control boundaries, rate limits, and no bypassing controls. | No current mapping by default; future separate feasibility and architecture review required if ever approved. | Defer or require rescoping unless a clearly authorized source-specific path exists. |
| Adjacent official documentation sources | Official docs, terms, API reference pages, developer documentation, policy pages, and support pages. | Planning/reference material for terms, allowed fields, authentication, rate limits, attribution, and field caveats. | Source label, doc URL, doc title, publication or accessed date, terms section, source type. | Docs can become stale; this planning slice must not assert permanent legal conclusions. | Analyst notes and compliance notes only; not competitor evidence or feedback evidence unless separately reviewed and mapped as source-backed facts. | Accept for planning/reference material only; require future re-check before implementation. |

## Source family scope readiness

Allowed material for planning:

- Documented official API metadata.
- Official documentation pages and API reference pages.
- Public terms, policy, support, or developer documentation pages.
- Source labels, endpoint or API family names, allowed fields where clearly
  documented, app IDs where public, and bounded human-reviewed observations.
- Human review notes about API availability, field caveats, authentication
  requirements, rate limits, retention constraints, and uncertainty.

Explicitly excluded:

- Private account data.
- Partner-only data without explicit authorization.
- Credentials, cookies, tokens, API keys, session data, or login state.
- Purchase, billing, finance, or payment data.
- User private data or sensitive personal data.
- Bypassed controls, undocumented scraping, reverse engineering, or access that
  pressures technical, account, paywall, age-gate, moderation, or rate-limit
  boundaries.
- Full datasets, bulk review bodies, or retained API payload dumps.
- Any material requiring bypassing technical or access-control boundaries.

API docs, SDK behavior, endpoint availability, allowed fields, and terms can
change. Future review must record enough context for human judgment, but this
planning slice does not add source freshness tracking.

## Compliance readiness

Future implementation must re-check source-specific official API terms,
Steam/Valve terms, Steamworks or SDK terms where applicable, authentication and
API key rules, rate limits, allowed fields, retention, attribution, privacy, and
reuse constraints.

SteamKit-style SDK or network-interoperability paths are higher risk unless a
source-specific authorized path is clear. Future work must not bypass login
walls, partner gates, paywalls, age gates, moderation gates, technical controls,
account restrictions, API key restrictions, session boundaries, robots rules, or
rate limits.

No implementation should proceed if terms, access rights, retention, or field
use are unclear. If compliance is unclear, defer or rescope.

## Collection mode readiness

This slice classifies only planning-level collection modes:

| Mode | Planning status for this source family |
| --- | --- |
| Manual collection of documented facts / source notes | Feasible for humans recording official documentation facts, source labels, endpoint family names, allowed-field notes, and caveats for planning or current manual input preparation after review. |
| Assisted manual collection | Possible future organizer/helper only after separate approval; no helper UI, parser, importer, source connector, or organizer exists now. |
| Approved official API connector | Future only after separate runtime approval, compliance review, fake-client or fixture tests, secrets handling design, user-facing error handling, export/schema review, and documentation updates. |
| SteamKit / SDK integration | Future only after separate source-specific feasibility, explicit authorization, architecture review, compliance review, secrets/session boundary review, and fake-client or fixture test planning. |
| Crawler/scraper | Out of scope for this source family in this planning slice. |

Phase 4A-A6 does not approve any collection mode beyond feasibility planning.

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

- `api_terms_unclear`
- `api_key_or_secret_risk`
- `partner_or_account_gated`
- `sdk_authorization_unclear`
- `session_or_credential_boundary`
- `reverse_engineering_risk`
- `rate_limit_or_retention_unclear`
- `source_unclear`
- `unsupported_fact`
- `out_of_scope`
- `private_or_account_gated`
- `sensitive_personal_data`
- `terms_or_robots_risk`
- `copyright_excerpt_risk`
- `paywall_or_login_wall`
- `moderation_or_age_gate`
- `duplicate_or_low_value`

These are human review concepts only. They are not runtime diagnostics,
validation scoring, source scoring, readiness scoring, acceptance scoring,
input quality scoring, upload diagnostics, or dataset readiness assessment.

## Evidence mapping readiness

Competitor evidence candidates:

- Source-backed official app metadata or allowed fields that can map into the
  current competitor CSV shape or a future approved equivalent after human
  review.
- Public app IDs, source labels, source type, API family, endpoint family, or
  recorded date remain metadata or analyst notes unless a future approved export
  path defines otherwise.

Player-feedback evidence candidates:

- Official API candidates are not currently a primary path for feedback
  evidence.
- Do not imply review collection support. A future approved API path would need
  to expose allowed, bounded review excerpts with clear reuse rights before
  feedback mapping could be considered.

Analyst notes:

- API availability.
- Allowed-field caveats.
- Rate-limit notes.
- Retention caveats.
- Endpoint uncertainty.
- SDK, session, credential, or authorization risk.
- Compliance questions and exclusion decisions.

Project context:

- App IDs, target-title selection, platform selection, endpoint family notes, or
  API availability notes may be scoping context only unless source-backed and
  mapped after review.

Excluded material:

- Must not enter runtime inputs, report claims, JSON fields, source register
  rows, evidence audit rows, or generated analysis.

## Schema and export readiness

Phase 4A-A6 changes no Markdown report output.

Phase 4A-A6 changes no JSON export shape. Current JSON schema remains `3c.3`.

Current export meanings are preserved:

- `source_register` remains supplied-source metadata grouping for normalized
  evidence.
- `evidence_audit` remains citation coverage for already validated analysis
  outputs.
- `analysis_trace` remains safe reproducibility metadata, not evidence.

Any future API connector, SteamKit path, normalized evidence field, report
field, source-register reinterpretation, evidence-audit change, analysis-trace
change, CLI/Streamlit change, or provider metadata change requires explicit
schema-version and export-contract discussion before implementation.

## Testing readiness for a future runtime path

This A6 slice adds no tests because it is docs-only planning and changes no
runtime behavior.

A future official API connector would need:

- Offline fake-client or fixture tests.
- No live Steam calls in automated tests.
- Missing API key and invalid API key configuration coverage without leaking
  secrets.
- Rate-limited, permission-denied, malformed, empty, and error response
  handling.
- Excluded private, partner-only, account-gated, or unsupported material
  handling.
- Allowed-field mapping tests.
- Citation validation checks.
- Source-register grouping checks.
- Evidence-audit boundary checks.
- Analysis-trace boundary checks.
- Secret leakage checks for reports, JSON, logs, prompts, fixtures, and
  screenshots.
- Existing Hades, Trails, custom upload, CLI, mock provider, and optional OpenAI
  competitor-summary boundary regressions.

A future SteamKit / SDK path would require even stronger fake-client and
session-boundary tests if ever approved. No future source connector, SDK
integration, API integration, crawler, or scraper should be accepted without an
offline fake-client or fixture test plan.

## Documentation impact

Docs that should reference this feasibility document:

- `README.md`
- `AGENTS.md`
- `PROJECT_HANDOFF.md`
- `docs/phase4_data_source_strategy.md`
- `docs/source_connector_contract.md`
- `docs/source_connector_readiness_checklist.md`
- `docs/source_family_steam_store_feasibility.md`
- `docs/source_family_steamdb_third_party_feasibility.md`
- `docs/source_compliance_casebook.md`
- `docs/phase3_acceptance_framework.md`
- `docs/phase3_planning.md`
- `docs/architecture.md`
- `docs/project-positioning.md`
- `docs/demo_walkthrough.md`

Those references must describe Phase 4A-A6 as optional planning context or
current docs-only status. They must not claim official Steam API support,
SteamKit support, connector execution, network access, crawler execution, URL
fetching/validation, source scoring, diagnostics, persistence, backend/API, or
runtime behavior.

## Approval decision

Suggested decision for official Steam API candidates: `Accept for feasibility
planning only` plus `Require compliance review before runtime consideration`.

Suggested decision for SteamKit / SDK / network-interoperability candidates:
`Defer` or `Require rescoping` unless a clearly authorized source-specific path
exists.

Phase 4A-A6 is not accepted for runtime implementation. Future runtime approval
would require source-specific compliance review, architecture boundary review,
authentication/secrets design, offline fake-client or fixture tests, explicit
CLI/Streamlit/report/schema decisions, documentation updates, and explicit user
approval.

## Example feasibility review skeleton

```text
source_family: Official Steam API / SteamKit-style candidates
collection_mode: Manual collection of documented facts / source notes now; assisted manual, official API connector, or SteamKit / SDK integration only after separate approval
allowed_material: Documented official API metadata, official docs, public terms pages, source labels, endpoint or API family names, allowed fields where clearly documented, public app IDs, and bounded human-reviewed observations
excluded_material: Private account data, partner-only data without authorization, credentials, cookies, tokens, API keys, login/session data, purchase/billing data, user private data, bypassed controls, undocumented scraping, reverse engineering, full datasets, bulk review bodies, and material requiring bypassing access controls
candidate_evidence_mapping: Source-backed official app metadata or allowed fields may map to competitor evidence only after human review and conversion into current competitor CSV shape or a future approved equivalent; feedback evidence is not a primary path unless a future approved API path exposes allowed bounded review excerpts
human_review_states: candidate; needs_review; approved_for_competitor_mapping; approved_for_feedback_mapping; approved_as_analyst_note; approved_as_project_context; excluded
compliance_notes: Re-check official API terms, Steam/Valve terms, Steamworks or SDK terms, authentication rules, API key handling, rate limits, allowed fields, retention, attribution, privacy, reuse constraints, and no-bypass boundaries before implementation
schema_impact: No Markdown or JSON schema impact in this planning slice; schema remains 3c.3
test_plan: No runtime tests in this docs-only slice; future official API or SteamKit path requires offline fake-client/fixture tests and no live Steam calls in automated tests
documentation_impact: Link this A6 document from planning and reviewer docs without claiming official Steam API support, SteamKit support, connector execution, or network access
approval_decision: Official Steam API candidates accepted for feasibility planning only; SteamKit / SDK candidates deferred or require rescoping unless clearly authorized
```

## Explicit non-goals

This slice does not add or approve:

- Official Steam API support.
- SteamKit support.
- API keys.
- SDK dependencies.
- Source adapters/connectors.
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
- Deployment.
- Background jobs.
- Multi-user auth.
- GTM strategy.
- Localization advice.
- Market sizing.
- Revenue forecasting.
- Launch guidance.
- Full strategy recommendations.
- Runtime/upload templates.
- Screenshots.
- Example packs.
- Tags.
