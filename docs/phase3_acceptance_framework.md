# Phase 3 acceptance framework

## Purpose

This document defines the Phase 3B-A2 acceptance framework for future Game
Market Intelligence Agent slices. It gives reviewers a practical way to decide
whether a proposed or completed Phase 3 change preserves the evidence contract,
boundary classifications, report/export contracts, and demo clarity established
by the current `v0.5-portfolio-demo` workflow.

The framework is meant to protect the current portfolio value: bounded supplied
inputs, resolved citations, explicit analysis boundaries, offline
reproducibility, and inspectable Markdown/JSON outputs.

## Status

This is a planning and review artifact only.

It does not implement runtime behavior, CLI behavior, Streamlit behavior,
packet import, packet parsing, packet validation, report output, JSON export
fields, provider behavior, deterministic analyzer rules, diagnostics, scoring,
or dataset readiness assessment. It is not a scoring product and does not
approve any deferred Phase 3 capability by documenting how future work should be
accepted.

The current user-facing runtime remains the existing Hades and Trails
example-pack paths, bounded custom competitor CSV with optional source-type
metadata plus feedback TXT/CSV inputs, deterministic mock-default analysis,
optional OpenAI competitor-summary provider, Markdown report output, and JSON
schema `3c.3`. Phase 4B-B1 adds only an internal reference-only storage
foundation, Phase 4B-B2 adds only an internal service facade over that
foundation, Phase 4B-C0 adds only UX contract planning over that foundation,
Phase 4B-C2 adds CLI opt-in persistence for completed custom runs plus
`projects` list/show/delete, Phase 4B-C3 adds test-only CLI persistence
contract hardening, Phase 4B-D0 adds docs-only decision checkpoint planning,
and Phase 4C-C1 adds Streamlit Custom upload opt-in save/list/view/delete
metadata; none changes those report/export contracts.

## What this framework evaluates

Use this framework to review whether a future slice keeps these contracts
intact:

- Citation coverage expectations for generated analysis outputs.
- Resolved `cmp-*` and `fb-*` evidence references before render or export.
- Correct separation between observed source facts, user-supplied project
  context, analyst notes, and analysis/inference outputs.
- Markdown report structure expectations from the current sample report.
- JSON `3c.3` export contract expectations unless a future approved slice
  explicitly changes the export shape and discusses a schema version change.
- `analysis_trace` as reproducibility metadata, not evidence.
- `evidence_audit` as a citation coverage map, not input quality scoring,
  upload diagnostics, validation scoring, or dataset readiness assessment.
- `source_register` as supplied-source metadata grouping for normalized evidence,
  not source credibility scoring, source ranking, upload diagnostics, validation
  scoring, or dataset readiness assessment.
- `executive_snapshot` and recommendation candidates as bounded deterministic
  analysis/inference, not GTM strategy, localization advice, launch guidance,
  revenue forecasting, market sizing, full strategy recommendations, or
  guaranteed business recommendations.
- Mock-default offline reproducibility without credentials, API keys, or
  network calls.
- Optional OpenAI provider scope remaining limited to competitor-summary
  generation unless a separately approved slice changes that boundary.
- Existing Hades and Trails example-pack reproducibility.
- Manual research packet planning remaining template-only unless a future slice
  explicitly implements runtime support.
- The manual research packet workflow remaining human review context, not
  runtime packet validation, diagnostics, scoring, or dataset readiness.
- The manual research packet showcase remaining reviewer-facing planning context,
  not packet import, runtime validation, diagnostics, scoring, report output, or
  JSON/schema behavior.
- Phase 4-A0, Phase 4A-A1, Phase 4A-A2, Phase 4A-A3, Phase 4A-A4,
  Phase 4A-A5, and Phase 4A-A6 source-intake planning remaining docs-only
  context, not connector execution, crawler behavior, official Steam API
  support, SteamKit support, API key handling, SDK dependencies, network
  behavior, URL fetching, URL validation, source freshness tracking, source
  scoring, diagnostics, persistence, backend/API behavior, deployment, report
  changes, or JSON/schema behavior.
- Phase 4B-A0 productionization architecture boundary planning, Phase 4B-A2
  local project persistence planning, Phase 4B-A3 local persistence
  implementation readiness checklist, Phase 4B-A4 local persistence storage
  design decision, Phase 4B-C0 local project persistence UX contract
  planning, and Phase 4B-D0 post-C3 persistence/productization decision
  checkpoint planning remaining docs-only context. Phase 4B-B1 is the narrow
  approved internal storage foundation follow-up, and Phase 4B-B2 is the
  narrow approved internal service facade over that storage foundation; neither
  is Streamlit/CLI project management, backend/API behavior, deployment, report
  changes, or JSON/schema behavior.

## Acceptance checklist for future slices

Before accepting a future Phase 3 slice, check whether it changes any of the
following surfaces:

- CLI usage.
- Streamlit behavior.
- Markdown report output.
- JSON or schema behavior.
- Provider behavior.
- Deterministic analyzer rules.
- Example-pack behavior.
- Custom upload behavior.
- Architecture.
- Public positioning.
- Run commands.
- Quality checks.
- Completed milestone state.

If any answer is yes, the affected documentation must be updated in the same
branch. At minimum, review `AGENTS.md`, `PROJECT_HANDOFF.md`, `README.md`,
`docs/architecture.md`, `docs/sample_report.md`,
`docs/project-positioning.md`, and `docs/demo_walkthrough.md`. Review this
acceptance framework and `docs/phase3_planning.md` when the change affects
Phase 3 planning, acceptance, packet workflow, or deferred-scope language.

For completed milestone wording, record only facts that have happened. Do not
claim merge, push, or tag status before those actions actually occur. Do not
move or recreate `v0.5-portfolio-demo` as part of ordinary Phase 3 planning or
implementation work.

## Evidence and citation expectations

Future slices should preserve the current trust model:

- Every substantive generated competitor-summary claim resolves to one or more
  normalized `cmp-*` evidence IDs.
- Every generated player-feedback theme resolves to one or more normalized
  `fb-*` evidence IDs.
- Every opportunity, risk, recommendation candidate, and executive snapshot
  item resolves to one or more normalized `cmp-*` or `fb-*` evidence IDs.
- Competitor matrix rows remain derived from normalized competitor records and
  retain their `cmp-*` evidence IDs.
- Unknown or unresolved evidence IDs fail at the application-service boundary
  before Markdown rendering or JSON export.
- Evidence references remain inspectable in the report and evidence register.
- Analysis/inference labels remain visible where the output is generated rather
  than directly observed.

Accept a citation-related slice only when it makes evidence resolution clearer
or safer without weakening these guarantees. Reject or rescope changes that
allow unresolved citations into the report, blur generated analysis with
observed source facts, or treat analyst notes as market evidence.

## Boundary classification checks

Future slices must keep these categories separate:

| Category | Meaning | Acceptance check |
| --- | --- | --- |
| Observed source facts | Source-backed competitor facts or player-feedback excerpts supplied through current inputs. | Can become cited evidence after normalization assigns `cmp-*` or `fb-*` IDs. |
| User-supplied project context | Target market, platforms, genre, audience, business question, and related scoping fields. | May scope analysis, but must not be cited as observed market evidence. |
| Analyst notes | Human comments, caveats, mapping notes, exclusions, or planning remarks. | Review aids only; not evidence unless rewritten as source-backed input in a future approved path. |
| Analysis/inference outputs | Themes, sentiment, opportunities, risks, recommendation candidates, and executive snapshot items generated by the app. | Must remain labeled as analysis/inference and cited to resolved evidence where substantive. |

A future slice should be corrected before acceptance if it presents project
context as external research, treats analyst notes as observed facts, turns
analysis/inference into market measurements, or implies representative coverage
from a small bounded input set.

## Report and JSON contract checks

Review Markdown output for the current structure and boundary language:

- Offline/no-live-research disclaimer remains clear.
- Analysis trace remains separate from evidence.
- Project context remains user-supplied scoping information.
- Scope and limitations include dataset counts and bounded-input caveats.
- Executive snapshot remains bounded analysis/inference.
- Competitor matrix, competitor summary, feedback themes, opportunities/risks,
  recommendation candidates, evidence audit, source register, and evidence
  register remain inspectable and cited.
- Evidence audit remains a coverage map and does not become scoring,
  diagnostics, or readiness assessment.
- Source register remains source metadata grouping and does not become source
  credibility scoring, source ranking, diagnostics, validation scoring, or
  readiness assessment.

Review JSON output against schema `3c.3` unless a future approved slice
explicitly changes the export contract. The manual research packet workflow is
not a JSON export contract and should not add or imply packet fields:

- `schema_version` remains `3c.3` when the export shape has not changed.
- `analysis_trace` contains safe reproducibility metadata, not evidence rows.
- `executive_snapshot` is derived from already validated analysis outputs and
  supporting evidence.
- `evidence_audit` contains citation coverage rows, not input quality scores or
  validation diagnostics.
- `source_register` contains supplied source metadata rows with resolved
  `cmp-*` and `fb-*` IDs, not source scores, source ranks, URL validation
  results, input quality scores, or readiness diagnostics.
- Provider metadata remains safe and does not include credentials, `.env`
  contents, private paths, raw provider payloads, or secrets.
- Rendered Markdown and structured JSON remain consistent about citations and
  boundary labels.

Any future export shape change requires explicit schema-version discussion
before proceeding.

## Runtime boundary checks

Accept future changes only if they preserve these runtime boundaries or are
part of a separately approved runtime slice:

- Mock remains the default provider and works without credentials or network
  calls.
- OpenAI remains optional and limited to competitor-summary generation.
- Player-feedback themes, opportunities/risks, recommendation candidates, and
  executive snapshot remain deterministic and provider-independent.
- Existing Hades and Trails example packs remain reproducible from Streamlit
  and CLI unless a future slice explicitly approves a scoped behavior change.
- Custom upload remains bounded competitor CSV plus feedback TXT/CSV input with
  starter templates only; competitor `source_type` remains optional source
  metadata, not scoring or diagnostics.
- Manual research packet documentation remains planning/template-only.

Do not accept a slice that silently adds packet import, parsing, validation,
diagnostics, scoring, live collection, provider expansion, broader/user-facing
persistence, or production infrastructure under the name of acceptance
hardening.

## Documentation update checks

For every future slice, reviewers should check documentation before final
handoff:

- `AGENTS.md` records approval state, completed milestones, and current next
  slice accurately.
- `PROJECT_HANDOFF.md` records current implemented state without treating
  planned features as shipped.
- `README.md` describes only current runtime behavior in feature, demo, CLI,
  provider, and output sections.
- `docs/architecture.md` includes only real runtime paths in the workflow
  diagram.
- `docs/sample_report.md` stays aligned with rendered Markdown when report
  output changes.
- `docs/project-positioning.md` preserves concise portfolio positioning.
- `docs/demo_walkthrough.md` keeps the 5-8 minute demo path focused on current
  `v0.5` behavior.
- Phase 3 planning docs clearly mark planning and template artifacts as not
  current runtime behavior.
- Phase 4 planning docs clearly mark source strategy, source connector
  contracts, collection policy, readiness checklists, source-family feasibility
  planning, productionization planning, and persistence UX planning as
  planning-only unless a separately approved runtime slice implements them.

If documentation changes are not needed, the final handoff should say which
required docs were reviewed without changes and why.

## Quality gate

Run the standard project quality gate before accepting implementation or
docs-only slices:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
git diff --check
```

For docs-only slices, also inspect:

```powershell
git diff -- README.md AGENTS.md PROJECT_HANDOFF.md docs/
git status --short
```

Manual checks:

- No document claims merge, push, or tag status before it happens.
- No document implies packet import, parser, validator, diagnostics, scoring,
  readiness assessment, Streamlit support, CLI support, report output change,
  provider change, analyzer change, or JSON schema change unless that behavior
  was explicitly implemented and approved.
- Planning docs remain visibly separate from current runtime docs.
- JSON schema remains `3c.3` unless the export contract shape changed.

## Explicit non-goals

This framework does not add or approve:

- Source credibility scoring.
- Source ranking.
- Input quality scoring.
- Upload diagnostics.
- Validation scoring.
- Dataset readiness scoring.
- Packet import.
- Packet parsing.
- Packet validation.
- Live scraping.
- Official Steam API support.
- SteamKit support.
- API key handling.
- SDK dependencies.
- Network behavior.
- Provider expansion.
- Schema changes.
- CLI behavior changes.
- Streamlit behavior changes.
- Report output changes.
- Deterministic analyzer rule changes.
- Example-pack behavior changes.
- Custom upload behavior changes.
- LangGraph.
- LangChain.
- LlamaIndex.
- Vector database.
- FastAPI.
- Docker.
- Production deployment.
- User-facing persistence beyond the Phase 4B-C2 CLI metadata boundary and the Phase 4C-C1 Streamlit Custom upload metadata boundary.
- Background jobs.
- Multi-user auth.
- GTM strategy.
- Localization advice.
- Market sizing.
- Full strategy recommendations.
- Revenue forecasting.
- Launch guidance.

## Relationship to Phase 3D-A1 manual research packet workflow

Phase 3D-A1 defines the manual research packet workflow in
`docs/research_packet_workflow.md`. Use it as workflow context when reviewing
future packet-related slices: packet-level human review before conversion,
converted-input human review before running the current app, and report-level
human review after the app output.

Do not treat the workflow as runtime scoring, diagnostics, packet validation,
dataset readiness assessment, Streamlit packet support, CLI packet support,
report output behavior, or JSON/schema behavior.

## Relationship to Phase 3D-A2 manual research packet showcase

Phase 3D-A2 defines the reviewer-facing showcase closure in
`docs/manual_research_packet_showcase.md`. Use it when reviewers need a compact
example of how a human-prepared packet can move through packet-level human
review, conversion into current inputs, current runtime execution, Source
register / Evidence audit / Evidence register inspection, Markdown/JSON review,
and report acceptance review.

Do not treat the showcase as runtime packet support, packet import, packet
validation, diagnostics, scoring, dataset readiness assessment, Streamlit packet
support, CLI packet support, report output behavior, or JSON/schema behavior.

## Relationship to Phase 4A-A1 source connector contract

Phase 4A-A1 defines the source connector contract and source collection policy
planning document in `docs/source_connector_contract.md`. Use it when
reviewing future source-intake slices that discuss connector/review fields,
collection modes, human review states, exclusion states, evidence mapping, or
compliance boundaries.

Do not treat the contract as runtime connector support, crawler behavior, URL
fetching, URL validation, source freshness tracking, source scoring, upload
diagnostics, validation scoring, dataset readiness assessment, report output
behavior, JSON/schema behavior, persistence, backend/API behavior, or
production deployment.

## Relationship to Phase 4A-A2 source connector readiness checklist

Phase 4A-A2 defines the source connector readiness checklist in
`docs/source_connector_readiness_checklist.md`. Use it when reviewing future
source-family feasibility proposals or runtime connector/crawler/API proposals
that need source-specific scope, compliance, collection mode, human review,
evidence mapping, export/schema, testing, documentation, and approval answers.

Do not treat the checklist as runtime connector support, crawler behavior, URL
fetching, URL validation, source freshness tracking, source scoring, upload
diagnostics, validation scoring, acceptance scoring, dataset readiness
assessment, report output behavior, JSON/schema behavior, persistence,
backend/API behavior, or production deployment.

## Relationship to Phase 4A-A3 Steam / store page source family feasibility

Phase 4A-A3 defines the Steam / store page source-family feasibility document
in `docs/source_family_steam_store_feasibility.md`. Use it when reviewing
future source-family feasibility work that needs source-specific scope,
compliance, collection mode, human review, evidence mapping, export/schema,
testing, documentation, and approval decisions for Steam / store pages.

Do not treat the feasibility document as Steam support, runtime connector
support, crawler behavior, Steam API integration, URL fetching, URL
validation, source freshness tracking, source scoring, diagnostics, report
output behavior, JSON/schema behavior, persistence, backend/API behavior, or
production deployment.

## Relationship to Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility

Phase 4A-A4 defines the SteamDB / third-party Steam-derived source-family
feasibility document in `docs/source_family_steamdb_third_party_feasibility.md`.
Use it when reviewing future source-family feasibility work involving SteamDB,
third-party Steam analytics, paid dashboards, concurrency proxies,
review-derived rankings, or other derived Steam source candidates.

Do not treat the feasibility document as SteamDB support, third-party source
support, runtime connector support, crawler behavior, URL fetching, URL
validation, source freshness tracking, source scoring, diagnostics, report
output behavior, JSON/schema behavior, persistence, backend/API behavior, or
production deployment.

## Relationship to Phase 4A-A5 source compliance casebook

Phase 4A-A5 defines the source compliance casebook and reusable source-family
feasibility template in `docs/source_compliance_casebook.md`. Use it when
reviewing future source-intake slices that need reusable decision patterns,
source-family case examples, or template fields before a source family is
accepted, deferred, rejected, rescoped, or sent to schema-version discussion.

Do not treat the casebook or template as runtime source compliance automation,
source scoring, URL validation, diagnostics, packet import, source connector
support, crawler behavior, report output behavior, JSON/schema behavior,
persistence, backend/API behavior, or production deployment.

## Relationship to Phase 4A-A6 official Steam API / SteamKit source family feasibility

Phase 4A-A6 defines the official Steam API / SteamKit source-family feasibility
document in `docs/source_family_steam_official_api_steamkit_feasibility.md`.
Use it when reviewing future source-family feasibility work involving official
Steam API candidates, documented API metadata, Steamworks or partner-gated API
questions, API key/secrets handling, or SteamKit-style SDK/network-
interoperability candidates.

Do not treat the feasibility document as official Steam API support, SteamKit
support, API key handling, SDK dependencies, runtime connector support, network
behavior, URL fetching, URL validation, source freshness tracking, source
scoring, diagnostics, report output behavior, JSON/schema behavior,
persistence, backend/API behavior, or production deployment.

## Relationship to Phase 4B-A2 local project persistence planning

Phase 4B-A2 defines local project persistence planning in
`docs/local_project_persistence_planning.md`. Use it when reviewing future work
that discusses local single-user project metadata, user-supplied context,
input references, normalized evidence snapshots, generated export snapshots,
run history, safe `analysis_trace`, review states, exclusion states, retention,
deletion, privacy, storage manifests, or schema/export impact.

Do not treat the planning document as current project load/rerun behavior,
full Streamlit project management, CLI load/rerun behavior, backend/API
behavior, report output behavior, JSON/schema behavior, or runtime behavior
beyond the later approved C2 and C1 metadata subsets. Phase 4B-B1 adds only the
separate internal storage foundation, and Phase 4B-B2 adds only the internal
service facade over it.

## Relationship to Phase 4B-A3 local persistence implementation readiness

Phase 4B-A3 defines the local persistence implementation readiness checklist in
`docs/local_persistence_implementation_readiness_checklist.md`. Use it when
reviewing whether a future local single-user persistence implementation is ready
to be scoped, deferred, or rescoped.

The checklist should keep future storage design, storage root policy, copied
input policy, retained object policy, deletion behavior, schema/export impact,
testing readiness, and documentation readiness separate from current runtime
behavior. Do not treat it as project load/rerun behavior, full Streamlit
project management, CLI load/rerun behavior, report output behavior,
JSON/schema behavior, diagnostics, scoring, or runtime behavior beyond the
later approved C2 and C1 metadata subsets. Phase 4B-B1 adds only the separate
internal storage foundation, and Phase 4B-B2 adds only the internal service
facade over it.

## Relationship to Phase 4B-A4 local persistence storage design decision

Phase 4B-A4 defines the local persistence storage design decision in
`docs/local_persistence_storage_design_decision.md`. Use it when reviewing
whether a future minimal local single-user persistence implementation is ready
to be scoped around reference-only filesystem JSON.

The decision record remains the storage-internal design rationale. Phase 4B-B1
implements its minimal reference-only filesystem JSON foundation, and Phase
4B-B2 implements a thin internal service facade over it. Later C2 and C1
metadata surfaces wrap that foundation, but they must not be treated as project
load/rerun behavior, full Streamlit project management, CLI load/rerun behavior,
report output behavior, JSON/schema behavior, diagnostics, scoring, backend/API
behavior, or production runtime.

## Relationship to Phase 4B-C0 local project persistence UX contract

Phase 4B-C0 defines the local project persistence UX contract in
`docs/local_project_persistence_ux_contract.md`. Use it when reviewing future
Streamlit or CLI persistence UX proposals over the Phase 4B-B1/B2 foundation.

The UX contract began as docs-only planning. Phase 4B-C2 implements only the
CLI `projects` list/show/delete subset plus opt-in custom-run saving, and Phase
4C-C1 implements only the Streamlit Custom upload metadata panel. Do not treat
those subsets as Streamlit project load/rerun behavior, CLI load/rerun, durable
generated snapshot management, copied raw inputs, report output behavior,
JSON/schema behavior, backend/API behavior, or broader runtime behavior.

## Relationship to Phase 4B-D0 post-C3 persistence/productization decision checkpoint

Phase 4B-D0 defines the post-C3 persistence/productization decision checkpoint
in `docs/post_c3_persistence_productization_decision.md`. Use it when reviewing
future persistence or productionization proposals after the C2 CLI persistence
UX and C3 contract hardening.

Do not treat D0 as runtime scoring, diagnostics, Streamlit load/rerun, CLI
load/rerun behavior, generated snapshot retention, copied raw input retention,
backend/API behavior, source connector behavior, deployment behavior, report
output behavior, JSON/schema behavior, or implementation approval.

## Relationship to Phase 4B-D1 source intake planning index / Sources budget policy

Phase 4B-D1 defines docs-only governance and ChatGPT Project Sources-budget
consolidation through `docs/source_intake_planning_index.md` and authority-doc
policy. Use it when future web conversations need a compact source-intake entry
point without uploading every detailed planning document.

D1 does not add acceptance scoring, diagnostics, source validation, URL
validation, runtime source collection, source connectors, report changes,
JSON/schema changes, or implementation approval. Future slices still use this
acceptance framework when they touch report/export/runtime boundaries.

## Relationship to Phase 3B-A1 manual research packet format

Phase 3B-A1 defines the manual research packet format contract in
`docs/research_packet_format.md`. That document helps humans prepare bounded,
offline, source-labeled packet material before converting it into the current
competitor CSV and player-feedback TXT/CSV inputs.

Phase 3B-A2 defines how future reviewers should judge whether Phase 3 work
preserves evidence, boundary, report/export, runtime, and documentation
contracts. It does not change the Phase 3B-A1 packet contract and does not add
packet import, parsing, validation, diagnostics, scoring, or dataset readiness
assessment.

Together, the two docs make future work easier to review without changing the
current product surface.

## Reviewer decision guide

Use these outcomes when reviewing a future slice:

| Decision | Use when |
| --- | --- |
| Accept as-is | The slice preserves evidence resolution, boundary labels, report/export contracts, runtime boundaries, docs accuracy, and offline verification. |
| Accept after documentation correction | The implementation or docs-only change is in scope, but docs omit affected surfaces or contain stale status, schema, provider, demo, or limitation wording. |
| Reject as scope expansion | The slice adds or implies deferred capabilities such as scoring, packet import, live scraping, provider expansion, production infrastructure, market sizing, GTM strategy, or localization advice without explicit approval. |
| Require a separately approved runtime slice | The idea may be useful, but it changes CLI, Streamlit, report output, JSON/schema behavior, provider behavior, analyzer rules, example-pack behavior, custom upload behavior, or architecture. |
| Require schema-version discussion before proceeding | The slice changes the JSON export contract shape, removes fields, changes field meaning, or reclassifies `analysis_trace`, `executive_snapshot`, or `evidence_audit`. |

When in doubt, preserve the current `v0.5-portfolio-demo` clarity and require a
smaller approved slice before expanding runtime behavior.
