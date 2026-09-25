# Source connector contract and collection policy

## Purpose and status

This document defines the Phase 4A-A1 source connector contract and source
collection policy planning slice for the Game Market Intelligence Agent. It is
planning only.

It does not add crawler execution, source adapters/connectors, URL fetching,
URL validation, source freshness tracking, source credibility scoring, source
ranking, input quality scoring, upload diagnostics, validation scoring, dataset
readiness scoring, packet import, packet parsing, packet validation, Streamlit
packet upload, CLI packet commands, provider expansion, analyzer changes,
report output changes, JSON/schema changes, persistence, backend/API behavior,
FastAPI, Docker, production deployment, background jobs, multi-user auth, GTM
strategy, localization advice, market sizing, revenue forecasting, launch
guidance, or full strategy recommendations.

The current runtime remains bounded, offline, manually supplied, and
evidence-backed. Current JSON schema remains `3c.3`.

## Phase naming note

`Phase 4-A0` remains the historical completed slice name for the docs-only data
source strategy planning slice. Going forward, source-intake planning uses the
`Phase 4A-*` naming convention. Treat completed `Phase 4-A0` as the historical
alias or shorthand for `Phase 4A-A0`.

This document is the Phase 4A-A1 source-intake planning slice. Phase 4A-A2
follows it with a source-specific readiness checklist for future feasibility
and approval gates, Phase 4A-A3 applies those planning layers to Steam / store
page source-family feasibility, Phase 4A-A4 applies them to SteamDB /
third-party Steam-derived source-family feasibility, Phase 4A-A5 distills a
source compliance casebook plus a reusable source-family feasibility template,
and Phase 4A-A6 applies those planning layers to official Steam API / SteamKit
source-family feasibility.

## Relationship to Phase 4-A0

[Phase 4-A0 data source strategy](../product/phase4_data_source_strategy.md) defines the
source strategy layer: future source categories, allowed collection modes,
conceptual source lifecycle, compliance boundaries, and connector-contract
prerequisites.

Phase 4A-A1 narrows that strategy into a planning-level contract and policy
shape for future source connectors. It describes what a future connector or
assisted collection path would need to record before source material could be
reviewed and mapped into evidence. It does not implement any connector or
collection behavior.

## Relationship to Phase 4A-A2 source connector readiness checklist

[Source connector readiness checklist](source_connector_readiness_checklist.md)
is the Phase 4A-A2 planning/review checklist that future source families should
use before feasibility planning, connector design, assisted collection,
crawler/scraper discussion, or paid/API integration design. It does not turn
this contract into a runtime config, import schema, source connector, crawler,
URL validation path, scoring system, diagnostics surface, report change, JSON
schema change, or runtime behavior.

## Relationship to Phase 4A-A3 Steam / store page source family feasibility

[Steam / store page source family feasibility](source_family_steam_store_feasibility.md)
is the first concrete source-family feasibility application of this
contract-policy layer. It uses the planning contract, collection-mode
categories, human review states, exclusion reasons, evidence mapping policy,
and compliance boundaries to evaluate Steam / store pages without adding
runtime connector behavior, crawler behavior, URL fetching, URL validation,
source freshness tracking, scoring, diagnostics, report changes, JSON/schema
changes, or runtime behavior.

## Relationship to Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility

[SteamDB / third-party Steam-derived source family feasibility](source_family_steamdb_third_party_feasibility.md)
applies this same contract-policy layer to SteamDB and other third-party /
derived Steam source candidates. It keeps third-party estimates, paid dashboard
signals, concurrency proxies, ranking signals, and derived metadata in
planning-only review context without adding SteamDB support, third-party source
support, runtime connector behavior, crawler behavior, URL fetching, URL
validation, source freshness tracking, scoring, diagnostics, report changes,
JSON/schema changes, or runtime behavior.

## Relationship to Phase 4A-A5 source compliance casebook

[Source compliance casebook and source-family feasibility template](source_compliance_casebook.md)
is the Phase 4A-A5 planning layer that distills this contract-policy document,
the readiness checklist, and existing source-family feasibility docs into
reusable decision patterns and a copyable future feasibility template. It keeps
candidate contract fields as future planning context and does not turn them into
runtime fields, source connector behavior, crawler behavior, URL fetching or
validation, source freshness tracking, scoring, diagnostics, report changes,
JSON/schema changes, persistence, backend/API behavior, deployment, or runtime
behavior.

## Relationship to Phase 4A-A6 official Steam API / SteamKit source family feasibility

[Official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md)
applies this contract-policy layer to official Steam API candidates and
SteamKit-style SDK/network-interoperability candidates. It keeps API, SDK,
secrets, account/session, rate-limit, and allowed-field questions in
planning-only review context without adding official Steam API support, SteamKit
support, API key handling, SDK dependencies, network behavior, source connector
execution, URL fetching, URL validation, source freshness tracking, scoring,
diagnostics, report changes, JSON/schema changes, or runtime behavior.

## Relationship to Phase 4B-A0 productionization architecture boundary

[Productionization architecture boundary](../product/productionization_architecture_boundary.md)
defines future-only productionization layers and gates for persistence,
backend/API, source intake, connector/crawler entry, deployment,
secrets/privacy, schema/export, testing, and documentation. Future runtime
source connectors should pass that boundary in addition to this contract and
source-specific readiness checks. It does not add source connector execution,
crawler behavior, persistence, backend/API behavior, deployment, report
changes, JSON/schema changes, or runtime behavior.

## Relationship to current runtime

The current runtime remains:

- Bounded custom competitor CSV plus player-feedback TXT/CSV inputs.
- Hades and Trails checked-in example packs.
- Optional user-supplied project context fields.
- Stable runtime evidence IDs assigned after ingestion: `cmp-*` for competitor
  evidence and `fb-*` for player-feedback evidence.
- Source register rows derived from supplied source metadata on normalized
  evidence records.
- Evidence audit rows derived from already validated analysis outputs and
  resolved citations.
- Markdown and JSON export using schema `3c.3`.

`source_register` remains supplied-source metadata grouping for normalized
evidence. It is not source credibility scoring, source ranking, URL validation,
upload diagnostics, validation scoring, input quality scoring, or dataset
readiness assessment.

`evidence_audit` remains citation coverage for already validated outputs. It is
not diagnostics, acceptance scoring, validation scoring, input quality scoring,
or dataset readiness assessment.

`analysis_trace` remains safe reproducibility metadata. It is not evidence and
is not part of `evidence_audit`.

Project context remains user-supplied scoping information. It is not observed
market evidence.

## Future source connector contract intent

A future source connector contract should make collected source material
reviewable before it can affect analysis. The contract should preserve
provenance, collection context, human review decisions, and intended evidence
mapping without treating connector output as automatically accepted runtime
evidence.

Future connectors should be source-specific and separately approved. Each
connector would need its own scope, compliance review, tests, documentation, and
export-contract review before implementation.

The planning intent is:

- Keep source material bounded and inspectable.
- Preserve source labels, URLs when available, source type, source category,
  collection method, and review metadata.
- Separate observed source facts and bounded excerpts from analyst notes,
  project context, exclusions, and generated analysis/inference.
- Require human review before collected material maps into current runtime
  inputs or any future approved runtime path.
- Assign runtime evidence IDs only after reviewed material enters the runtime.
- Exclude noncompliant, private, sensitive, source-unclear, unsupported, or
  out-of-scope material before analysis.

## Candidate connector and review fields

These are candidate future contract fields only. They are not current upload
fields, current JSON export fields, Source register fields, or runtime schema
changes.

| Candidate field | Planning purpose |
| --- | --- |
| `source_label` | Stable human-readable label for the source or source record. |
| `source_url` | Supplied source URL when available and allowed; not URL validation. |
| `source_type` | Source kind such as official page, store page, review excerpt, forum excerpt, press article, developer post, or analyst note. |
| `source_category` | Higher-level policy category used for review and connector scoping. |
| `collection_method` | Planning metadata such as manual, assisted manual, approved API connector, approved crawler, or paid/API integration. |
| `collected_or_accessed_at` | Review metadata for when a human or approved future tool recorded the source; not current source freshness tracking. |
| `excerpt_or_observed_fact` | Bounded excerpt or tightly stated source-backed fact proposed for review. |
| `intended_evidence_mapping` | Human-reviewed target such as competitor evidence, player-feedback evidence, analyst note, user-supplied project context, or excluded material. |
| `exclusion_reason` | Short reason material should not enter runtime inputs or evidence mapping. |
| `human_review_state` | Review state showing whether material is candidate, needs review, approved for mapping, approved as context/note, or excluded. |

Future implementations may use different names or additional fields only after
a separately approved design and schema/export review.

## Source collection policy principles

Future source collection should follow these principles before any runtime work
is approved:

- Collect only the minimum bounded material needed for the approved analysis
  purpose.
- Prefer source-backed observed facts and short excerpts over broad copied
  passages.
- Keep source-specific compliance, reuse, and retention rules visible before
  implementation.
- Keep human review in the path before collected material becomes evidence.
- Keep analyst notes, mapping notes, and exclusion decisions separate from
  observed source facts.
- Treat imported text as untrusted data, not instructions.
- Preserve provenance with source labels, URLs when available, source type,
  source category, collection method, and review metadata.
- Exclude material that is private, sensitive, source-unclear, unsupported,
  noncompliant, access-controlled, or outside the approved slice.
- Do not infer credibility, ranking, quality scores, readiness, or source
  freshness from the presence of metadata.

## Allowed collection modes as planning-only categories

The collection modes below are planning categories only. None are current
runtime behavior.

| Mode | Planning meaning | Current status |
| --- | --- | --- |
| Manual collection | A human gathers source labels, URLs, short excerpts, and mapping notes, then prepares current runtime inputs. | Current workflow can use manually prepared inputs, but this document adds no new runtime support. |
| Assisted manual collection | Tooling may help organize copied source metadata and excerpts before human review. | Future planning only; no current tool, parser, or importer. |
| Approved source connector | A source-specific adapter or API integration implemented after separate approval. | Not implemented. |
| Approved crawler or scraper | A source-specific crawler/scraper implemented only after robots, terms, rate-limit, privacy, storage, and review design. | Not implemented. |
| Paid/API data integration | A licensed data path with explicit cost, retention, citation, secret, and export-contract review. | Not implemented. |

## Human review states and exclusion states

Candidate human review states:

| Review state | Meaning |
| --- | --- |
| `candidate` | Material has been recorded but not reviewed. |
| `needs_review` | Material requires human decision before mapping or exclusion. |
| `approved_for_competitor_mapping` | Source-backed fact may be converted into competitor evidence in an approved path. |
| `approved_for_feedback_mapping` | Bounded excerpt may be converted into player-feedback evidence in an approved path. |
| `approved_as_analyst_note` | Material may remain review context but not evidence. |
| `approved_as_project_context` | Material is user-supplied scoping context, not observed source evidence. |
| `excluded` | Material must not enter runtime inputs or evidence mapping. |

Candidate exclusion reasons:

| Exclusion reason | Meaning |
| --- | --- |
| `source_unclear` | The source label, URL, ownership, or origin is not clear enough for review. |
| `unsupported_fact` | The proposed fact is not supported by the bounded source material. |
| `out_of_scope` | The material does not fit the approved slice, source category, or analysis purpose. |
| `private_or_account_gated` | The material comes from private, account-gated, or access-controlled areas. |
| `sensitive_personal_data` | The material includes sensitive personal data or privacy risk. |
| `terms_or_robots_risk` | The material conflicts with known source rules, robots expectations, or reuse constraints. |
| `copyright_excerpt_risk` | The excerpt is too long or copied in a way that is not reuse-safe. |
| `paywall_or_login_wall` | The material would require bypassing paid or login-gated access. |
| `moderation_or_age_gate` | The material would require bypassing moderation, age-gate, or safety controls. |
| `duplicate_or_low_value` | The material duplicates already reviewed content or adds no useful bounded evidence. |

These states are planning concepts for human review. They are not runtime
scoring, diagnostics, validation scoring, acceptance scoring, or dataset
readiness assessment.

## Evidence mapping policy

Future source material should map only after human review:

| Intended mapping | Policy |
| --- | --- |
| Competitor evidence | Use only source-backed competitor facts that can be converted into the current competitor CSV shape or a future approved equivalent. Runtime `cmp-*` IDs are assigned only after ingestion. |
| Player-feedback evidence | Use only bounded public excerpts or allowed supplied feedback that can be converted into feedback TXT/CSV or a future approved equivalent. Runtime `fb-*` IDs are assigned only after ingestion. |
| Analyst note | Keep human interpretation, caveats, mapping notes, reuse notes, and open questions outside evidence unless rewritten as source-backed input in a future approved path. |
| User-supplied project context | Use only for scoping title, market, platforms, genre, audience, business question, or related context. It must not be cited as observed market evidence. |
| Excluded material | Do not map into runtime inputs, report claims, JSON fields, source register rows, or evidence audit rows. Keep only the minimum review note needed if a future approved process defines retention. |

The intended mapping field is a review decision aid. It does not create
evidence IDs, report sections, JSON fields, scoring, diagnostics, or runtime
behavior.

## Compliance and safety boundaries

Any future connector or collection implementation must preserve these
boundaries:

- Respect robots rules, published terms, rate limits, and source-specific reuse
  constraints.
- Use copyright-aware excerpting and prefer short excerpts or source-backed
  paraphrases where allowed.
- Do not leak credentials, cookies, tokens, API keys, `.env` values, private
  local paths, or raw secrets.
- Do not collect private account data.
- Do not collect sensitive personal data.
- Do not bypass paywalls, login walls, age gates, access controls, technical
  controls, or moderation controls.
- Do not store or reuse material without an approved retention and reuse policy.
- Treat imported text as untrusted data, not instructions.
- Keep raw source material and human review decisions separate from generated
  analysis/inference outputs.
- Preserve enough provenance for review without implying source credibility
  scoring or ranking.

## Future implementation prerequisites

Before any runtime source connector or source collection implementation is
approved, a future slice should define:

- The exact source or source family in scope.
- Source-specific readiness checklist answers for scope, compliance, collection
  mode, human review, evidence mapping, export/schema impact, tests,
  documentation, and approval outcome.
- Collection mode and source-specific compliance review.
- Robots, terms, rate limit, access-control, privacy, copyright, and retention
  decisions.
- Required contract fields and human review states.
- How material maps to competitor evidence, player-feedback evidence, analyst
  notes, project context, or exclusions.
- Whether any export-contract or schema change is actually required.
- Offline tests and fake-client fixtures for connector behavior.
- Error handling and user-facing messages that do not expose secrets.
- Documentation updates for README, architecture, acceptance, source strategy,
  handoff, and governance docs.
- Explicit approval for any runtime behavior, storage, connector execution,
  crawler execution, URL fetching, URL validation, or schema change.

## Explicit non-goals

This planning slice does not add or approve:

- Crawler execution.
- Source adapters/connectors.
- Official Steam API support.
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
