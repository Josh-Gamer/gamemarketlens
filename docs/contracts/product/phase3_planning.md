# Phase 3 planning memo

## Purpose

This memo defines the post-`v0.5-portfolio-demo` product roadmap and decision
framework for Phase 3. It is primarily a planning artifact; runtime behavior is
implemented only by separately approved implementation slices. Phase 3C-A1 was
the first narrow Phase 3 runtime slice, Phase 3C-A2 added the source register,
Phase 3C-A4 added source-metadata parity, Phase 3D-A1 consolidated the
docs-only manual research packet workflow, and Phase 3D-A2 is the approved
docs-only manual research packet showcase closure. Phase 4-A0 adds docs-only
data source strategy planning as a bridge to future approved collectors, Phase
4A-A1 adds docs-only source connector contract and source collection policy
planning, Phase 4A-A2 adds docs-only source-specific readiness checklist
planning, Phase 4A-A3 adds docs-only Steam / store page source-family
feasibility planning, Phase 4A-A4 adds docs-only SteamDB / third-party
Steam-derived source-family feasibility planning, Phase 4A-A5 adds docs-only
source compliance casebook / source-family feasibility template refinement, and
Phase 4A-A6 adds docs-only official Steam API / SteamKit source-family
feasibility planning, Phase 4B-A0 adds docs-only productionization architecture
boundary planning, Phase 4B-A2 adds docs-only local single-user project
persistence planning, Phase 4B-A3 adds a docs-only local persistence
implementation readiness checklist, Phase 4B-A4 adds a docs-only local
persistence storage design decision, and Phase 4B-B1 adds the minimal internal
reference-only filesystem JSON storage foundation. The current JSON schema is
`3c.3`.

The goal is to help future ChatGPT, Codex, and editor sessions reason about
Phase 3 without confusing roadmap direction with current product behavior.

## Post-portfolio product direction

The current runtime remains a bounded, offline, manually supplied input
workflow. The project still has a stable portfolio-ready offline demo, but it
is not intended to be permanently limited to a portfolio-only artifact.

The long-term product direction is to evolve toward a real Game Market
Intelligence / Research Agent through separately approved, bounded future
slices. Future crawler architecture, source adapters, source freshness tracking,
full user-facing persistence, backend/API separation, and production deployment
are roadmap and planning directions only. Phase 4B-B1 is the narrow exception
for internal reference-only storage foundation work and does not add product
persistence UX.

Any future crawler, connector, broader persistence, backend/API, or production
deployment work must first go through planning, architecture, and compliance
boundary review before implementation. No future runtime capability is approved
by this roadmap alone.

## Phase 3B-A1 docs/template slice

Phase 3B-A1 documents the manual research packet format contract in
[docs/research_packet_format.md](../reports/research_packet_format.md). This is a
planning/template-only artifact for human-prepared, bounded, offline,
source-labeled packets. It does not add packet import, parsing, validation
scoring, upload diagnostics, dataset readiness scoring, Streamlit behavior, CLI
behavior, report output, provider behavior, analyzer behavior, or JSON/schema
behavior. JSON schema remains `2m.1`.

## Phase 3B-A2 docs/review slice

Phase 3B-A2 documents the Phase 3 acceptance framework in
[docs/phase3_acceptance_framework.md](phase3_acceptance_framework.md). This is
a planning/review-only artifact for future slice acceptance checks. It does not
add runtime behavior, CLI behavior, Streamlit behavior, report output,
provider behavior, analyzer behavior, example-pack behavior, custom upload
behavior, packet import, packet parsing, packet validation, input quality
scoring, upload diagnostics, dataset readiness scoring, or JSON/schema
behavior. JSON schema remains `2m.1`.

## Phase 3C-A1 feedback source metadata slice

Phase 3C-A1 is the first approved narrow Track A runtime step. It adds bounded
player-feedback CSV input support for manually supplied `source_url` and
`source_type` metadata, preserves the existing feedback TXT path, and updates
the current JSON export schema to `3c.1` because normalized feedback records can
now carry optional metadata.

This slice does not add packet import, packet parsing, packet validation, live
scraping, source credibility scoring, upload diagnostics, dataset readiness
scoring, provider expansion, analyzer changes, or new analysis categories.
Feedback metadata remains source metadata on normalized `fb-*` records; `fb-*`
IDs remain the citation surface for themes, opportunities/risks, recommendation
candidates, executive snapshot items, and the evidence audit.

## Phase 3C-A2 source register slice

Phase 3C-A2 is a narrow Track A runtime step over already normalized evidence.
It adds a deterministic Source register section to Markdown, Streamlit, and the
JSON export, grouping normalized competitor and player-feedback records by
supplied `source_label`, optional `source_type`, and optional `source_url`. It
updates the current JSON export schema to `3c.2` because `source_register` is a
new top-level export field.

This slice does not fetch, validate, score, rank, or classify source URLs. It
does not add packet import, packet parsing, packet validation, live scraping,
source credibility scoring, upload diagnostics, validation scoring, dataset
readiness scoring, provider expansion, analyzer changes, or new analysis
categories. The source register is separate from `evidence_audit`; source
metadata remains metadata, not evidence by itself.

## Phase 3C-A4 competitor source metadata parity slice

Phase 3C-A4 is a narrow Track A runtime step over the existing custom competitor
CSV path. It lets competitor CSV rows carry optional `source_type` metadata,
preserves that metadata on normalized `cmp-*` records, and lets the existing
Source register display/export supplied competitor source types. It updates the
current JSON export schema to `3c.3` because normalized competitor records can
now carry optional source metadata.

This slice preserves old 7-column competitor CSV compatibility, keeps `cmp-*`
IDs stable when only `source_type` changes, and does not add scraping, URL
fetching, URL validation, source credibility scoring, source ranking, input
quality scoring, upload diagnostics, validation scoring, dataset readiness
scoring, packet import/parsing/validation, provider expansion, analyzer changes,
or new analysis categories.

## What v0.5 already proves

`v0.5-portfolio-demo` already proves a bounded, offline, evidence-backed
workflow:

- Bounded offline example-pack workflow.
- Streamlit and CLI parity over the shared analysis service.
- Markdown and JSON `2m.1` exports.
- Stable `cmp-*` and `fb-*` evidence IDs.
- Citation validation before report rendering and export.
- Deterministic competitor matrix.
- Deterministic feedback themes.
- Deterministic opportunities and risks.
- Deterministic recommendation candidates.
- Deterministic executive snapshot.
- Structured `analysis_trace`.
- Structured `evidence_audit`.
- Reviewer-oriented demo walkthrough.

Phase 3 should build from that proof point. It should not replace the existing
portfolio demo or imply that the current tagged release already includes future
Phase 3 capabilities.

## Why Phase 3 exists

Phase 3 exists to decide how the product workflow should grow after the tagged
portfolio demo without weakening the constraints that make the project credible.
It should sharpen the manual research packet path, clarify report acceptance
criteria, preserve the evidence contract, and define productization boundaries
before any future runtime slice is approved.

## Phase 3 product question

Phase 3 should answer this product question:

How can the project grow from a stable portfolio-ready offline demo toward a
usable Game Market Intelligence / Research Agent while preserving traceability,
offline reproducibility for the current runtime, and explicit separation between
observed facts, user-supplied context, and analysis/inference?

That question keeps the project focused on the value already proven by `v0.5`:
decision-ready synthesis from inspectable inputs. Future live collection,
source adapters, persistence, or production infrastructure remain roadmap
directions until separately scoped and approved.

## Candidate Phase 3 tracks

### Track A: Manual research packet workflow

This track would define a clearer manual research packet format for future
approved work. The packet should stay small, offline, source-labeled, and
reviewable by a human before analysis.

Potential planning topics:

- Source labels, supplied URLs, excerpt fields, and note fields for manually
  gathered competitor and player-feedback inputs.
- Clear boundaries between observed source facts, user-supplied project
  context, and analysis/inference outputs.
- A packet review checklist that helps a future contributor confirm that inputs
  are bounded and citeable before running analysis.
- Optional additional offline example-pack material only if it improves
  portfolio clarity.

This track should not become live scraping, dataset scoring, upload diagnostics,
or automated market research.

Phase 3D-A1 consolidates this track's manual workflow layer in
[docs/research_packet_workflow.md](../../guides/legacy/research_packet_workflow.md). It should be
judged by whether it makes human evidence intake and conversion clearer, not by
whether it adds runtime behavior.

Phase 3D-A2 closes this track's reviewer-facing showcase layer in
[docs/manual_research_packet_showcase.md](../../guides/legacy/manual_research_packet_showcase.md).
It should be judged by whether it demonstrates the bridge from human-prepared
packet to current inputs, Source register / Evidence audit / Evidence register
review, Markdown/JSON review, and report acceptance review without adding
runtime behavior.

### Track B: Evaluation and acceptance framework

This track would make report-quality expectations easier to evaluate without
turning the app into a scoring product.

Potential planning topics:

- Acceptance criteria for citation coverage and unresolved citation failures.
- Review checks for whether claims are labeled as observed fact,
  user-supplied context, or analysis/inference.
- Regression expectations for Markdown structure, JSON `3c.3` contract fields,
  `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
  `source_register`.
- A reviewer checklist for deciding whether a future Phase 3 slice improved the
  workflow without expanding scope.

This track should not introduce input quality scoring, upload quality
diagnostics, dataset readiness scoring, or claims that a small packet is
representative market data.

Phase 3B-A2 realizes this track as a docs-only acceptance framework. It should
make future review more precise without adding runtime diagnostics, validation
scoring, dataset readiness scoring, product acceptance scoring, packet import,
or report/export behavior.

### Track C: Optional provider-depth improvements

This track would consider narrow provider-boundary improvements only if a
future approved slice needs them. The default mock path must remain
credential-free and offline.

Potential planning topics:

- Prompt-contract clarity for the existing competitor-summary boundary.
- Fake-client regression tests for any provider change.
- Provider metadata that remains safe for `analysis_trace`.
- Explicit review of whether any provider expansion is actually needed.

OpenAI remains optional and limited to competitor-summary generation unless a
future approved slice explicitly changes that boundary. Recommendation
candidates, the executive snapshot, player-feedback themes, opportunities, and
risks should remain deterministic and provider-independent.

### Track D: Productization architecture planning

This track would define the planning, architecture, and compliance boundaries
needed before the project can move beyond manually supplied offline inputs.

Potential planning topics:

- Source adapter boundaries for future explicitly approved connectors.
- Crawler architecture constraints, robots/compliance review, and safe
  collection limits before any crawler implementation exists.
- Source freshness tracking as metadata design, not current URL validation or
  live freshness checks.
- Persistence and backend/API separation as architecture planning before any
  storage or service runtime is added.
- Production deployment requirements, operational risks, privacy handling, and
  secrets management before any deployment work is approved.

This track is planning only. It does not add source adapters, crawling, URL
fetching, source freshness checks, persistence, FastAPI, Docker, background
jobs, cloud deployment, or production operations to the current runtime.

Phase 4B-A0 applies this Track D direction in
[docs/productionization_architecture_boundary.md](productionization_architecture_boundary.md)
by defining future-only boundaries for persistence, backend/API, source
intake, connector/crawler entry, deployment, secrets/privacy, schema/export,
testing, and documentation gates before any future runtime implementation is
approved.

## Phase 3B-A1 format-contract slice

Phase 3B-A1 is the docs/template-only realization of the first Track A planning
step: manual research packet workflow planning and format hardening. It defines
a small packet shape, boundary classifications, mapping notes to the existing
competitor CSV and player-feedback TXT/CSV model, and a human review checklist.

The slice should be judged by whether it makes future manually gathered inputs
easier to inspect and reuse, not by whether it adds analysis categories or
runtime behavior. Any future packet importer, parser, validator, diagnostics,
scoring, or UI/CLI support still requires a separate approved implementation
slice.

## Phase 3B-A2 acceptance-framework slice

Phase 3B-A2 is the docs-only realization of the first Track B planning step:
a reviewer-oriented acceptance framework for future Phase 3 slices. It defines
practical checks for citation coverage, boundary classifications, Markdown
structure, JSON `3c.3` export expectations, `analysis_trace`,
`executive_snapshot`, `evidence_audit`, `source_register`, runtime boundaries,
documentation updates, quality gates, and reviewer decisions.

The slice should be judged by whether it makes future review and acceptance
more precise, not by whether it adds runtime diagnostics or scoring. Any future
runtime acceptance feature, packet importer, parser, validator, diagnostics,
scoring, UI/CLI support, or schema change still requires a separate approved
implementation slice.

## Phase 3D-A0 productization-roadmap repositioning slice

Phase 3D-A0 is a docs-only roadmap repositioning slice. It clarifies that the
project can evolve beyond a portfolio demo toward a real Game Market
Intelligence / Research Agent while preserving the current offline evidence
contract.

This slice does not approve or implement runtime behavior. It does not add
source adapters, crawler execution, URL fetching, URL validation, source
freshness checks, persistence, backend/API separation, production deployment,
provider expansion, analyzer changes, report output changes, JSON/schema
changes, Streamlit behavior, CLI behavior, or tests. Each future runtime step
still requires a separately approved bounded vertical slice after planning,
architecture, and compliance-boundary review.

## Phase 3D-A1 manual research packet workflow consolidation slice

Phase 3D-A1 is the approved docs-only manual research packet workflow
consolidation slice. It builds on Phase 3B-A1 packet-format planning and Phase
3B-A2 acceptance-framework planning by describing the human workflow from real
manually gathered research material to a human-prepared packet, human review,
conversion into current competitor CSV plus feedback TXT/CSV inputs, current
bounded runtime execution, source register / evidence audit / evidence register
review, and report acceptance review.

This slice should be judged by whether it makes the human evidence intake
workflow clearer. It does not add packet import, packet parsing, packet
validation, Streamlit packet upload, CLI packet commands, source scoring,
diagnostics, live scraping, source adapters, crawler behavior, report output
changes, JSON/schema changes, provider expansion, analyzer changes, persistence,
backend/API behavior, production deployment, or tests. The current JSON schema
remains `3c.3`.

Crawler/source adapter work remains in later planning phases and still requires
separate planning, architecture, compliance-boundary review, and a separately
approved runtime slice.

## Phase 3D-A2 manual research packet showcase closure slice

Phase 3D-A2 is the approved docs-only reviewer-facing showcase closure for the
manual research packet path. It builds on the Phase 3B-A1 format contract,
Phase 3D-A1 workflow, and Phase 3B-A2 acceptance framework by showing a compact
synthetic packet skeleton, boundary classification table, conversion examples,
current Streamlit Custom upload / CLI custom run template, output review points,
and relationship to future Phase 4 data source strategy.

This slice should be judged by whether it makes the manual packet story easier
for reviewers to inspect as a bridge into the current evidence pipeline. It does
not add packet import, packet parsing, packet validation, Streamlit packet
upload, CLI packet commands, report output changes, JSON export shape changes,
JSON schema changes, provider expansion, analyzer changes, scoring, diagnostics,
source adapters, crawler behavior, URL fetching, URL validation, source
freshness tracking, persistence, backend/API behavior, production deployment, or
tags. The current JSON schema remains `3c.3`.

## Phase 4-A0 data source strategy planning slice

Phase 4-A0 is the docs-only planning bridge from the manual research packet
workflow toward future source connector strategy. Keep `Phase 4-A0` as the
historical completed slice name and treat it as the historical alias /
shorthand for `Phase 4A-A0`. It adds
[docs/phase4_data_source_strategy.md](phase4_data_source_strategy.md) to define
future source categories, collection modes, source lifecycle, compliance and
safety boundaries, and connector contract prerequisites.

This slice does not add crawler execution, source connectors, URL fetching, URL
validation, source freshness tracking, source credibility scoring, source
ranking, packet import, packet parsing, packet validation, provider expansion,
analyzer changes, report output changes, JSON export shape changes, JSON schema
changes, persistence, backend/API behavior, production deployment, or tests. The
current JSON schema remains `3c.3`.

## Phase 4A-A1 source connector contract and collection policy slice

Phase 4A-A1 is the docs-only follow-on planning slice for future source
connector contracts and source collection policy. It adds
[docs/source_connector_contract.md](../sources/source_connector_contract.md) to define
candidate connector/review fields, source collection policy principles,
allowed collection mode categories, human review states, exclusion states,
evidence mapping policy, compliance and safety boundaries, future
implementation prerequisites, and explicit non-goals.

This slice does not add crawler execution, source adapters/connectors, URL
fetching, URL validation, source freshness tracking, source credibility
scoring, source ranking, packet import, packet parsing, packet validation,
provider expansion, analyzer changes, report output changes, JSON export shape
changes, JSON schema changes, persistence, backend/API behavior, production
deployment, or tests. The current JSON schema remains `3c.3`.

## Phase 4A-A2 source connector readiness checklist slice

Phase 4A-A2 is the docs-only follow-on planning/review slice for future
source-specific readiness checks. It adds
[docs/source_connector_readiness_checklist.md](../sources/source_connector_readiness_checklist.md)
to define the questions each future source family should answer before
feasibility planning, connector design, assisted collection, crawler/scraper
discussion, or paid/API integration design.

This slice does not add crawler execution, source adapters/connectors, URL
fetching, URL validation, source freshness tracking, source credibility
scoring, source ranking, input quality scoring, upload diagnostics, validation
scoring, acceptance scoring, dataset readiness scoring, packet import, packet
parsing, packet validation, provider expansion, analyzer changes, report output
changes, JSON export shape changes, JSON schema changes, persistence,
backend/API behavior, production deployment, or tests. The current JSON schema
remains `3c.3`.

## Phase 4A-A3 Steam / store page source family feasibility slice

Phase 4A-A3 is the docs-only source-family feasibility planning slice for
Steam / store app pages. It adds
[docs/source_family_steam_store_feasibility.md](../sources/source_family_steam_store_feasibility.md)
as the first concrete source-family application of the Phase 4-A0 strategy,
Phase 4A-A1 source connector contract / collection policy, and Phase 4A-A2
readiness checklist.

This slice does not add Steam crawling, Steam API integration, source
adapters/connectors, URL fetching, URL validation, source freshness tracking,
source credibility scoring, source ranking, input quality scoring, upload
diagnostics, validation scoring, acceptance scoring, dataset readiness
scoring, packet import/parsing/validation, provider expansion, analyzer
changes, report output changes, JSON export shape changes, JSON schema
changes, persistence, backend/API behavior, production deployment, or tests.
The current JSON schema remains `3c.3`.

## Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility slice

Phase 4A-A4 is the docs-only source-family feasibility planning slice for
SteamDB and other third-party / derived Steam source candidates. It adds
[docs/source_family_steamdb_third_party_feasibility.md](../sources/source_family_steamdb_third_party_feasibility.md)
as the next concrete source-family application of the Phase 4-A0 strategy,
Phase 4A-A1 source connector contract / collection policy, Phase 4A-A2
readiness checklist, and Phase 4A-A3 Steam / store page feasibility boundary.

This slice does not add SteamDB support, third-party source support, source
adapters/connectors, crawler behavior, URL fetching, URL validation, source
freshness tracking, source credibility scoring, source ranking, input quality
scoring, upload diagnostics, validation scoring, acceptance scoring, dataset
readiness scoring, packet import/parsing/validation, provider expansion,
analyzer changes, report output changes, JSON export shape changes, JSON schema
changes, persistence, backend/API behavior, production deployment, or tests.
The current JSON schema remains `3c.3`.

## Phase 4A-A5 source compliance casebook / feasibility template slice

Phase 4A-A5 is the docs-only source compliance casebook and source-family
feasibility template refinement slice. It adds
[docs/source_compliance_casebook.md](../sources/source_compliance_casebook.md) to distill
reusable source-family decision patterns, a compact source compliance casebook,
and a copyable feasibility template from the existing Phase 4 source-intake
strategy, connector contract, readiness checklist, and source-family feasibility
docs.

This slice does not add source collection, source adapters/connectors, crawler
execution, scraper execution, API integration, URL fetching, URL validation,
source freshness tracking, source credibility scoring, source ranking, input
quality scoring, upload diagnostics, validation scoring, acceptance scoring,
dataset readiness scoring, packet import/parsing/validation, provider
expansion, analyzer changes, report output changes, JSON export shape changes,
JSON schema changes, persistence, backend/API behavior, production deployment,
runtime/upload templates, screenshots, example packs, or tests. The current
JSON schema remains `3c.3`.

## Phase 4A-A6 official Steam API / SteamKit source family feasibility slice

Phase 4A-A6 is the docs-only source-family feasibility planning slice for
official Steam API candidates and SteamKit-style SDK/network-interoperability
candidates. It adds
[docs/source_family_steam_official_api_steamkit_feasibility.md](../sources/source_family_steam_official_api_steamkit_feasibility.md)
as another concrete source-family application of the Phase 4-A0 strategy,
Phase 4A-A1 source connector contract / collection policy, Phase 4A-A2
readiness checklist, and Phase 4A-A5 source compliance casebook / feasibility
template.

This slice does not add official Steam API support, SteamKit support, API key
handling, SDK dependencies, source adapters/connectors, crawler behavior,
network behavior, URL fetching, URL validation, source freshness tracking,
source credibility scoring, source ranking, input quality scoring, upload
diagnostics, validation scoring, acceptance scoring, dataset readiness scoring,
packet import/parsing/validation, provider expansion, analyzer changes, report
output changes, JSON export shape changes, JSON schema changes, persistence,
backend/API behavior, production deployment, runtime/upload templates,
screenshots, example packs, or tests. The current JSON schema remains `3c.3`.

## Phase 4B-A0 productionization architecture boundary slice

Phase 4B-A0 is the docs-only productionization architecture boundary planning
slice. It adds
[docs/productionization_architecture_boundary.md](productionization_architecture_boundary.md)
as the concrete Track D planning application for future productionization
layers: current Streamlit/CLI delivery, conceptual persistence, conceptual
backend/API boundaries, future source intake/connectors/crawlers after
compliance and separate approval, future deployment/operations,
secrets/privacy separation, schema/export impact, testing readiness, and
documentation gates.

This slice does not add persistence, storage layers, backend/API behavior,
FastAPI, Docker, deployment, source adapters/connectors, crawler behavior,
URL fetching, URL validation, source freshness tracking, source scoring,
diagnostics, packet import/parsing/validation, report output changes, JSON
export shape changes, JSON schema changes, provider expansion, analyzer
changes, runtime/upload templates, screenshots, example packs, tests, or
runtime behavior. The current JSON schema remains `3c.3`.

## Phase 4B-A2 local project persistence planning slice

Phase 4B-A2 is the docs-only local single-user project persistence planning
slice. It adds
[docs/local_project_persistence_planning.md](../data/local_project_persistence_planning.md)
as a persistence-specific follow-on to the Phase 4B-A0 productionization
architecture boundary.

This slice defines future-only retained object boundaries, privacy boundaries,
retention/deletion expectations, schema/export impact gates, testing readiness,
documentation impact, approval decision language, and explicit non-goals for a
possible future local project persistence implementation.

This slice does not add persistence, storage layers, project repository
implementation, filesystem JSON persistence, SQLite, project save/load runtime
behavior, Streamlit project management, CLI project commands, backend/API
behavior, FastAPI, Docker, deployment, source connectors, crawlers, URL
fetching, URL validation, source freshness tracking, scoring, diagnostics,
packet import/parsing/validation, provider expansion, analyzer changes, report
output changes, JSON export shape changes, JSON schema changes, tests,
runtime/upload templates, screenshots, example packs, tags, or runtime behavior.
The current JSON schema remains `3c.3`.

## Phase 4B-A3 local persistence implementation readiness checklist slice

Phase 4B-A3 is the docs-only local persistence implementation readiness and
storage design checklist slice. It adds
[docs/local_persistence_implementation_readiness_checklist.md](../data/local_persistence_implementation_readiness_checklist.md)
as the pre-implementation review gate after Phase 4B-A2 local project
persistence planning.

This slice defines reviewer questions for future storage design, storage root
and path policy, retained objects, input references versus copied inputs, run
history and export snapshots, review/exclusion state boundaries, deletion
behavior, schema/export impact, testing readiness, documentation readiness,
approval outcomes, and explicit non-goals.

This slice does not add persistence, storage layers, project repository
implementation, filesystem JSON persistence, SQLite, project save/load runtime
behavior, Streamlit project management, CLI project commands, backend/API
behavior, FastAPI, Docker, deployment, source connectors, crawlers, URL
fetching, URL validation, source freshness tracking, scoring, diagnostics,
packet import/parsing/validation, provider expansion, analyzer changes, report
output changes, JSON export shape changes, JSON schema changes, tests,
runtime/upload templates, screenshots, example packs, tags, or runtime behavior.
The current JSON schema remains `3c.3`.

## Phase 4B-A4 local persistence storage design decision slice

Phase 4B-A4 is the docs-only local persistence storage design decision and
implementation-scope proposal slice. It adds
[docs/local_persistence_storage_design_decision.md](../data/local_persistence_storage_design_decision.md)
as the decision-record follow-on to Phase 4B-A3.

This slice recommends local single-user filesystem JSON with input references
only as the safest first future implementation candidate. It defines storage
root and path policy, conceptual storage-internal records, retained objects v1,
input reference versus copied input policy, run history and export snapshots,
deletion behavior, failure/recovery/migration policy, schema/export impact,
testing readiness, documentation readiness, approval outcome, and explicit
non-goals.

This slice does not add persistence, storage layers, project repository
implementation, filesystem JSON code, SQLite, project save/load runtime
behavior, Streamlit project management, CLI project commands, backend/API
behavior, FastAPI, Docker, deployment, source connectors, crawlers, URL
fetching, URL validation, source freshness tracking, scoring, diagnostics,
packet import/parsing/validation, provider expansion, analyzer changes, report
output changes, JSON export shape changes, JSON schema changes, tests,
runtime/upload templates, screenshots, example packs, tags, or runtime behavior.
The current JSON schema remains `3c.3`.

## Phase 4B-B1 minimal storage foundation slice

Phase 4B-B1 is the approved minimal runtime/storage foundation follow-up to the
Phase 4B-A4 decision record. It adds internal reference-only filesystem JSON
storage models and a local repository for explicit-root project manifests and
storage-internal run records. It keeps storage manifest/run versions separate
from public JSON export schema `3c.3`.

This slice does not add Streamlit project management, CLI project commands,
project save/load UX, durable user-facing run history, copied raw inputs,
generated export snapshots, source connectors, crawlers, backend/API behavior,
deployment, report output changes, JSON export shape changes, JSON schema
changes, provider expansion, or analyzer changes.

## Explicit non-goals

Phase 3 planning continues to exclude these items from the current runtime:

- LangGraph.
- LangChain.
- LlamaIndex.
- Vector database.
- FastAPI.
- Docker.
- Live scraping.
- Crawler execution.
- Source adapters.
- Official Steam API support.
- SteamKit support.
- API key handling.
- SDK dependencies.
- Network behavior.
- Source freshness tracking.
- Production deployment.
- Multi-user auth.
- Background jobs.
- User-facing project persistence beyond the internal Phase 4B-B1 foundation.
- Input quality scoring.
- Upload diagnostics.
- Dataset readiness scoring.
- GTM strategy.
- Localization advice.
- Market sizing.
- Full strategy recommendations.
- Revenue forecasting.
- Launch guidance.

The existing product boundaries also remain in force:

- Mock remains default and must work without `.env`, API keys, or external
  network calls.
- OpenAI remains optional and limited to competitor-summary only unless a future
  approved slice explicitly changes that boundary.
- Recommendation candidates and executive snapshot remain deterministic,
  provider-independent, and do not call OpenAI.
- `analysis_trace` is reproducibility metadata, not evidence.
- `evidence_audit` is citation coverage, not input quality scoring or upload
  diagnostics.
- `source_register` is supplied-source metadata grouping for normalized evidence,
  not source credibility scoring, upload diagnostics, validation scoring, or
  dataset readiness assessment.
- Project context is user-supplied scoping information, not observed market
  facts.
- The Trails example pack is illustrative offline input, not live research or
  representative market data.
- Custom upload templates are format helpers only.

Some excluded items may become future roadmap topics only after separate
planning, architecture, and compliance-boundary review. They are not current
capabilities and are not approved for implementation by this memo.

## Acceptance criteria for Phase 3

Phase 3 should be considered successful only if future approved slices preserve
the portfolio demo's trust model while making the product workflow clearer.

Useful acceptance criteria:

- The mock-default path still runs without credentials, API keys, or network
  calls.
- Existing Hades and Trails demo behavior remains reproducible unless a future
  slice explicitly approves a scoped change.
- New packet or workflow documentation clearly distinguishes observed source
  facts, user-supplied context, and analysis/inference.
- Every substantive generated claim remains cited to resolved `cmp-*` or
  `fb-*` evidence IDs, or is explicitly framed as bounded analysis/inference.
- `analysis_trace` remains reproducibility metadata and never becomes evidence.
- `evidence_audit` remains citation coverage and never becomes scoring,
  diagnostics, or dataset readiness assessment.
- `source_register` remains derived source metadata grouping and never becomes
  scoring, diagnostics, source ranking, validation scoring, or dataset readiness
  assessment.
- JSON schema changes happen only when the export contract shape changes.
- Any future provider change stays behind the current provider boundary and is
  covered by offline tests.
- Deferred capabilities remain visibly excluded until explicitly approved.

Use the [Phase 3 acceptance framework](phase3_acceptance_framework.md) for the
detailed reviewer checklist behind these criteria. The framework is
planning/review-only and does not add runtime scoring, diagnostics, or product
acceptance features.

## How this preserves the v0.5 portfolio demo

`v0.5-portfolio-demo` remains the portfolio-ready offline demo. Phase 3 planning
should make future product direction easier to discuss without moving the
existing tag, changing the current runtime behavior, or implying that the demo
performs live research, representative market sizing, launch guidance, source
freshness tracking, persistence, or production-grade workflow management.
Phase 4B-A2 adds local project persistence planning context only, Phase
4B-A3 adds local persistence implementation readiness checklist context only,
Phase 4B-A4 adds local persistence storage design decision context only, and
Phase 4B-B1 adds internal storage foundation code only; none moves the tag or
adds Streamlit/CLI project persistence.

The safest Phase 3 direction is additive and bounded: improve the manual
research-packet decision framework and productization roadmap around the
existing evidence contract, then only implement narrowly approved slices that
keep the current demo runnable and inspectable.
