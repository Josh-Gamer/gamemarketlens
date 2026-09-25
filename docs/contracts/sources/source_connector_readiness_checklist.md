# Source connector readiness checklist

## Purpose and status

This document defines the Phase 4A-A2 source-specific connector readiness
checklist for the Game Market Intelligence Agent. It is a planning and review
artifact only.

The checklist helps future contributors decide whether a source family,
connector, assisted collection workflow, crawler, scraper, or paid/API
integration is ready to enter feasibility planning or a separately approved
runtime implementation slice.

It does not add crawler execution, source adapters/connectors, URL fetching,
URL validation, source freshness tracking, source credibility scoring, source
ranking, input quality scoring, upload diagnostics, validation scoring,
acceptance scoring, dataset readiness scoring, packet import, packet parsing,
packet validation, Streamlit packet upload, CLI packet commands, provider
expansion, analyzer changes, report output changes, JSON/schema changes,
persistence, backend/API behavior, FastAPI, Docker, production deployment,
background jobs, multi-user auth, GTM strategy, localization advice, market
sizing, revenue forecasting, launch guidance, or full strategy
recommendations.

The current runtime remains bounded, offline, manually supplied, and
evidence-backed. Current JSON schema remains `3c.3`.

## Relationship to Phase 4-A0 and Phase 4A-A1

`Phase 4-A0` remains the historical completed slice name for the data source
strategy planning slice. Future source-intake planning uses the `Phase 4A-*`
naming convention, so completed `Phase 4-A0` may be treated as the historical
alias or shorthand for `Phase 4A-A0`.

[Phase 4-A0 data source strategy](../product/phase4_data_source_strategy.md) defines the
source strategy layer: future source categories, allowed collection modes,
source lifecycle, compliance boundaries, and connector-contract prerequisites.

[Phase 4A-A1 source connector contract and collection policy](source_connector_contract.md)
defines the planning-level contract and policy layer: candidate
connector/review fields, collection modes, human review states, exclusion
states, evidence mapping policy, compliance boundaries, and future
implementation prerequisites.

Phase 4A-A2 turns those planning layers into a source-specific readiness
checklist. A future source family should pass this checklist before it is
accepted for feasibility planning, connector design, assisted collection,
crawler/scraper discussion, or paid/API integration design. Phase 4A-A3
uses this checklist as the first Steam / store page source-family
feasibility application, Phase 4A-A4 uses it for SteamDB / third-party
Steam-derived source-family feasibility, Phase 4A-A5 distills reusable
casebook decisions plus a source-family feasibility template, and Phase 4A-A6
uses those patterns for official Steam API / SteamKit source-family feasibility.
None turns checklist answers into runtime schema, scoring, diagnostics,
connector execution, crawler behavior, network behavior, or source collection.

## Relationship to Phase 4A-A5 source compliance casebook

[Source compliance casebook and source-family feasibility template](source_compliance_casebook.md)
is the Phase 4A-A5 planning layer that turns repeated checklist patterns into a
compact casebook and a reusable future source-family feasibility template. It
helps future docs answer checklist questions consistently, but it is not runtime
scoring, source validation, URL validation, diagnostics, source collection,
connector execution, crawler behavior, report changes, JSON/schema changes, or
runtime behavior.

## Relationship to Phase 4A-A6 official Steam API / SteamKit source family feasibility

[Official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md)
is the Phase 4A-A6 planning layer that applies this checklist to official Steam
API candidates and SteamKit-style SDK/network-interoperability candidates. It is
not official Steam API support, SteamKit support, API key handling, SDK
dependencies, source connector execution, network behavior, URL fetching, URL
validation, source freshness tracking, scoring, diagnostics, report changes,
JSON/schema changes, or runtime behavior.

## Relationship to current runtime

This checklist does not change current runtime input paths. The current app
still accepts only:

- Hades and Trails checked-in example packs.
- Bounded custom competitor CSV input, with optional `source_type` metadata.
- Bounded player-feedback TXT or CSV input, with optional feedback source
  metadata in CSV.
- Optional user-supplied project context fields.

Runtime `cmp-*` and `fb-*` evidence IDs are still assigned only after reviewed
material enters the current runtime input path or a separately approved future
runtime path.

`source_register` remains supplied-source metadata grouping for normalized
evidence. It is not source credibility scoring, source ranking, URL
validation, upload diagnostics, validation scoring, input quality scoring, or
dataset readiness assessment.

`evidence_audit` remains citation coverage for already validated outputs. It
is not diagnostics, acceptance scoring, validation scoring, input quality
scoring, upload diagnostics, or dataset readiness assessment.

`analysis_trace` remains safe reproducibility metadata. It is not evidence and
is not part of `evidence_audit`.

Source metadata does not become evidence by itself.

## How to use this checklist

Use this checklist before accepting a future source-family feasibility slice or
before approving a runtime source connector, crawler, scraper, assisted
collection workflow, or paid/API integration.

For each source family, a human reviewer should answer every section below.
Answers should be specific to the source, collection mode, allowed material,
excluded material, compliance constraints, human review states, evidence
mapping, export/schema impact, tests, documentation, and approval outcome.

This checklist is not a runtime config format, import schema, machine-readable
contract, scoring rubric, or automated validator. It is a human planning and
review template.

## Readiness decision outcomes

| Decision | Use when |
| --- | --- |
| Accept for feasibility planning | The source family scope, compliance questions, collection mode, human review states, evidence mapping, export/schema expectations, tests, and documentation impact are clear enough for a docs/planning slice. |
| Accept for separately approved runtime implementation | Feasibility questions are answered, source-specific compliance boundaries are clear, fake-client or fixture testing is planned, documentation impact is identified, and the user explicitly approves a bounded runtime slice. |
| Defer | The source may be useful, but compliance, access, retention, mapping, testability, or export/schema impact is not clear enough yet. |
| Reject as out of scope | The source requires private/account-gated material, bypassed controls, unsupported reuse, sensitive personal data, unclear provenance, or capabilities outside the approved project boundary. |
| Require rescoping | A narrower source subset, collection mode, material type, or review process is needed before the source can be evaluated safely. |
| Require schema-version discussion before proceeding | The proposed source path would change JSON export shape, source-register meaning, evidence-audit meaning, analysis-trace meaning, normalized evidence fields, or report/export contracts. |

## 1. Source family scope readiness

Before a future source family is accepted, answer:

- What exact source, source family, API, site section, publication type, or
  material class is in scope?
- Which pages, endpoints, data fields, source materials, or excerpts are
  allowed?
- Which pages, endpoints, account areas, private areas, media, metadata,
  comments, review bodies, or material classes are explicitly excluded?
- Is the material public, account-gated, private, restricted, paywalled,
  age-gated, moderation-gated, region-specific, or otherwise controlled?
- Is the source an official page, store page, public review excerpt, forum
  excerpt, press article, developer post, analyst note, paid/API integration,
  or another category?
- Does the source family have dynamic, personalized, region-specific,
  language-specific, deleted, edited, or time-sensitive material that affects
  review?
- What exact source labels, URLs, source types, source categories, or source
  identifiers would a human reviewer need to inspect provenance?

Do not accept a source family if the allowed and excluded material cannot be
stated precisely.

## 2. Compliance readiness

Before a future source family is accepted, answer:

- What robots rules, published terms, API terms, licensing terms, rate limits,
  reuse constraints, and retention constraints apply?
- Does the source require login, payment, age confirmation, moderation access,
  cookies, tokens, or any other access-control boundary?
- Does the collection mode bypass or pressure a login wall, paywall, age gate,
  moderation gate, technical control, rate limit, or access-control boundary?
- What material is public enough to quote, excerpt, paraphrase, or convert into
  a bounded review note?
- What copyright-aware quote or excerpt length policy applies to this source
  family?
- How will private account data, sensitive personal data, usernames, contact
  details, private messages, protected account data, or unsafe personal data be
  excluded?
- How will credentials, cookies, tokens, API keys, `.env` values, private local
  paths, and raw secrets be kept out of reports, logs, JSON, screenshots,
  prompts, fixtures, and documentation?
- What source-specific reuse, storage, deletion, retention, or attribution
  constraints must be visible before implementation?

Reject or rescope a source family when compliance constraints are unclear or
when the proposed mode would rely on bypassing controls.

## 3. Collection mode readiness

Classify the proposed collection mode:

| Mode | Readiness requirement |
| --- | --- |
| Manual collection | A human gathers bounded source labels, URLs when available, short excerpts or observed facts, and mapping notes, then prepares current runtime inputs. |
| Assisted manual collection | Tooling may help organize copied metadata and excerpts, but a human still reviews and converts material before runtime input. Requires explicit approval for any helper UI, parser, or organizer. |
| Approved source connector | A source-specific adapter or API integration. Requires separate runtime approval, fake-client or fixture tests, source-specific documentation, and export/schema review. |
| Approved crawler or scraper | A source-specific crawler/scraper. Requires separate architecture and compliance approval covering robots, terms, rate limits, privacy, storage, exclusion behavior, and human review. |
| Paid/API data integration | A licensed data path. Requires explicit approval for cost, terms, retention, secrets, citation/provenance, test fixtures, and export-contract impact. |

For any mode beyond manual collection, state the exact additional approval
needed before implementation. This checklist does not approve the mode by
describing it.

## 4. Human review readiness

Before a future source family is accepted, answer:

- Who reviews candidate source material before it can be mapped?
- What human review states are required for this source family?
- What exclusion states are required?
- When does candidate material become approved for competitor mapping?
- When does candidate material become approved for player-feedback mapping?
- When does material remain an analyst note rather than evidence?
- When may material become user-supplied project context?
- When must material be excluded from runtime inputs, report claims, JSON
  fields, source register rows, and evidence audit rows?
- What should happen to private, sensitive, unclear, unsupported,
  out-of-scope, duplicate, noncompliant, access-controlled, or low-value
  material?

Useful review states may include:

- `candidate`
- `needs_review`
- `approved_for_competitor_mapping`
- `approved_for_feedback_mapping`
- `approved_as_analyst_note`
- `approved_as_project_context`
- `excluded`

Useful exclusion reasons may include:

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

These states are human review concepts only. They are not runtime scoring,
diagnostics, validation scoring, acceptance scoring, or dataset readiness
assessment.

## 5. Evidence mapping readiness

Before a future source family is accepted, answer:

- Which source-backed facts could become competitor evidence?
- Which bounded excerpts could become player-feedback evidence?
- Which material should remain analyst notes?
- Which material should be treated only as user-supplied project context?
- Which material must be excluded?
- How will human reviewers confirm that source metadata is not treated as
  evidence by itself?
- How will runtime `cmp-*` and `fb-*` IDs remain assigned only after reviewed
  material enters the current runtime or a separately approved future runtime
  path?
- How will unresolved, unclear, unsupported, private, sensitive,
  noncompliant, duplicate, or out-of-scope material be blocked before it can
  affect analysis?

Mapping policy:

| Intended mapping | Readiness check |
| --- | --- |
| Competitor evidence | Material must be source-backed and convertible to the current competitor CSV shape or a future approved equivalent. Runtime `cmp-*` IDs are assigned only after ingestion. |
| Player-feedback evidence | Material must be a bounded allowed excerpt or supplied feedback row convertible to feedback TXT/CSV or a future approved equivalent. Runtime `fb-*` IDs are assigned only after ingestion. |
| Analyst note | Human interpretation, caveats, mapping notes, reuse notes, and open questions stay outside evidence unless rewritten as source-backed input in an approved path. |
| User-supplied project context | Scoping details can guide the run but must not be cited as observed market evidence. |
| Excluded material | Excluded material must not enter runtime inputs, report claims, JSON fields, source register rows, or evidence audit rows. |

## 6. Export and schema readiness

Before a future source family is accepted, answer:

- Does the proposal leave current Markdown report output unchanged?
- Does the proposal leave current JSON export shape unchanged?
- Does the proposal leave schema version `3c.3` unchanged?
- Does the proposal preserve current `source_register` meaning as supplied
  source metadata grouping for normalized evidence?
- Does the proposal preserve current `evidence_audit` meaning as citation
  coverage for already validated outputs?
- Does the proposal preserve current `analysis_trace` meaning as safe
  reproducibility metadata?
- Does the proposal preserve the existing distinction between observed source
  facts, source metadata, user-supplied project context, analyst notes, and
  analysis/inference outputs?
- Would any future connector or import path add, remove, rename, reinterpret,
  or require fields in normalized inputs, JSON export, report output, source
  register, evidence audit, analysis trace, or provider metadata?

JSON schema remains unchanged when a docs-only planning slice adds only human
review guidance and does not change export shape or runtime behavior.

A future runtime connector, crawler, API integration, importer, report change,
or JSON field change requires explicit schema-version discussion before
proceeding.

## 7. Testing readiness

Before a future runtime source path is approved, answer:

- How will tests stay offline?
- What fake client, fixture, local sample, or recorded synthetic response will
  cover connector behavior without live network calls?
- How will tests prove no live model or data-provider APIs are called?
- How will malformed, empty, unsupported, rate-limited, excluded, private,
  unclear, or noncompliant material produce user-facing errors?
- How will secret leakage be prevented in reports, logs, JSON, screenshots,
  prompts, fixtures, and documentation?
- How will citation validation, source-register grouping, evidence-audit
  boundaries, analysis-trace boundaries, and schema version expectations be
  covered?
- What regression tests will prove existing Hades, Trails, custom upload, CLI,
  mock provider, and optional OpenAI boundary behavior remain unchanged unless
  explicitly approved?

No future source connector, crawler, scraper, or API integration should be
accepted without an offline fake-client or fixture test plan.

## 8. Documentation readiness

Before a future source-family feasibility slice or runtime implementation slice
is accepted, review documentation impact for:

- `README.md`
- `AGENTS.md`
- `PROJECT_HANDOFF.md`
- `docs/architecture.md`
- `docs/project-positioning.md`
- `docs/demo_walkthrough.md`
- `docs/phase4_data_source_strategy.md`
- `docs/source_connector_contract.md`
- `docs/source_family_steam_store_feasibility.md`
- `docs/source_family_steamdb_third_party_feasibility.md`
- `docs/source_compliance_casebook.md`
- `docs/source_family_steam_official_api_steamkit_feasibility.md`
- `docs/phase3_acceptance_framework.md`
- Any new source-family feasibility docs.

Documentation must state what changed and what did not change. It must not
claim connector execution, crawler behavior, URL fetching, URL validation,
source freshness tracking, scoring, diagnostics, persistence, backend/API
behavior, deployment, report changes, JSON/schema changes, provider changes,
analyzer changes, or runtime behavior unless a separately approved slice
actually implements that behavior.

Completed status docs must not claim commit, merge, push, or tag state before
those actions actually happen.

## 9. Approval readiness

Before accepting a source-family feasibility slice, answer:

- What exact source family is being reviewed?
- Which collection mode is being considered?
- What source material is allowed?
- What material is excluded?
- What compliance constraints are known?
- What human review states and exclusion states apply?
- What evidence mapping is intended?
- What export/schema impact is expected?
- What documentation will change?
- What would make the feasibility slice rejected, deferred, or rescoped?

Before approving a runtime source connector, crawler, scraper, assisted
collection workflow, or paid/API integration slice, answer:

- What runtime behavior is explicitly approved?
- What source-specific compliance review has been completed?
- What architecture boundaries apply?
- What fake-client or fixture tests will cover the path offline?
- What user-facing errors are required?
- What secret-leakage protections are required?
- What report, JSON, source-register, evidence-audit, analysis-trace, provider,
  CLI, Streamlit, or schema behavior changes are approved?
- What documentation updates are required in the same branch?
- What tags, if any, are explicitly authorized?

If any answer is unclear, defer or require rescoping. Do not treat roadmap
interest as implementation approval.

## Example readiness review skeleton

This skeleton is generic. It is not Steam-specific, source-specific, a runtime
config format, an import schema, or a machine-readable contract.

```text
source_family:
collection_mode:
allowed_material:
excluded_material:
candidate_evidence_mapping:
human_review_states:
compliance_notes:
schema_impact:
test_plan:
documentation_impact:
approval_decision:
```

Use short source-specific prose under each placeholder. Add only the fields
needed for human review in a future planning document.

## Explicit non-goals

This checklist does not add or approve:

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
