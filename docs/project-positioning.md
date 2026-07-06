# Interview Positioning

## One-line description

An evidence-backed game-market analysis MVP that demonstrates how bounded
inputs, typed AI boundaries, deterministic analysis, an executive snapshot,
recommendation candidates, structured analysis-trace, evidence-audit, and
source-register exports, optional competitor and feedback source metadata, and
inspectable citations can support a practical research workflow while leaving a
clear roadmap toward a fuller Game Market Intelligence / Research Agent.

## Reviewer walkthrough

Use the [portfolio demo walkthrough](demo_walkthrough.md) for a short GitHub
review or interview path through the current offline demo.

For optional Phase 3 planning context, use the
[manual research packet format contract](research_packet_format.md). It explains
how future human-prepared source notes could map to the existing bounded input
workflow, but it is not current Streamlit, CLI, importer, or schema behavior.
Use the [manual research packet workflow](research_packet_workflow.md) to see how
manually gathered real research material can be prepared, reviewed, converted
into current inputs, and reviewed again after app output; it is not live
scraping, packet import, scoring, diagnostics, or production runtime. The
[manual research packet showcase](manual_research_packet_showcase.md) is the
v0.6 showcase closure for reviewers: it demonstrates workflow discipline and the
bridge from manual research to the current evidence pipeline without adding
runtime behavior. The [Phase 4-A0 data source strategy](phase4_data_source_strategy.md)
is optional planning context for future approved source collectors, and the
[Phase 4A-A1 source connector contract and collection policy](source_connector_contract.md)
is optional planning context for future connector/review fields and source
collection policy. The
[Phase 4A-A2 source connector readiness checklist](source_connector_readiness_checklist.md)
is optional planning/review context for future source-family feasibility and
connector approval gates. The
[Phase 4A-A3 Steam / store page source family feasibility](source_family_steam_store_feasibility.md)
is optional planning context for the first concrete source-family
application of those Phase 4 docs, and the
[Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility](source_family_steamdb_third_party_feasibility.md)
is optional planning context for derived third-party Steam source candidates,
and the [Phase 4A-A5 source compliance casebook and source-family feasibility template](source_compliance_casebook.md)
is optional planning context for reusable decision patterns and future
source-family feasibility structure. The
[Phase 4A-A6 official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md)
is optional planning context for official Steam API candidates and
SteamKit-style SDK/network-interoperability candidates. The
[Phase 4B-A0 productionization architecture boundary](productionization_architecture_boundary.md)
is optional planning context for future productionization boundaries. The
[Phase 4B-A2 local project persistence planning](local_project_persistence_planning.md)
is optional planning context for future local single-user persistence
boundaries, and the
[Phase 4B-A3 local persistence implementation readiness checklist](local_persistence_implementation_readiness_checklist.md)
is optional planning context for future local storage design review, and the
[Phase 4B-A4 local persistence storage design decision](local_persistence_storage_design_decision.md)
is optional planning context for the recommended first local storage shape that
Phase 4B-B1 now implements only as internal reference-only infrastructure. Phase
4B-B2 adds only an internal project persistence service facade over that
foundation, and Phase 4B-C2 adds only CLI-first opt-in custom-run persistence
plus `projects` list/show/delete over an explicit storage root. None of these
Phase 4 docs or slices are crawler execution, source connectors, SteamDB
support, third-party source support, official Steam API support, SteamKit
support, API key handling, SDK dependencies, network behavior, Steam API
integration, URL fetching/validation, scoring, diagnostics, Streamlit project
persistence, CLI load/rerun, backend/API, production deployment, or broader
public runtime behavior. The
[Phase 3 acceptance framework](phase3_acceptance_framework.md) is another
optional planning reference for future reviewers; it is not runtime behavior or
a scoring product.

## What this project demonstrates

- Product judgment: the scope targets a concrete game publishing and market
  analysis job instead of a general chatbot.
- Workflow design: users can compare the reproducible Hades demo and the
  offline Trails JRPG remake example pack from a Streamlit example selector or
  named CLI example-pack commands, while bounded custom uploads provide starter
  templates for competitor CSV and feedback TXT/CSV, keep optional project
  context, and reuse the same validation, competitor matrix, executive-snapshot,
  recommendation-candidate, and evidence contracts.
- AI application design: a mock-default provider boundary supports an optional
  OpenAI competitor summary without making credentials or network access a
  requirement.
- Trust and traceability: stable evidence IDs, citation validation, explicit
  `analysis/inference` labels, optional competitor and feedback source metadata,
  a deterministic executive snapshot, deterministic recommendation candidates, a
  citation coverage map, a source register, structured `executive_snapshot`,
  `evidence_audit`, and `source_register` JSON exports, and schema-versioned
  outputs make claims inspectable.
- Delivery discipline: the project was built as small vertical slices with
  offline tests, typed contracts, code review, and explicit exclusions.
- Roadmap discipline: Phase 3B-A1 documents a manual research packet format
  contract as planning-only context, keeping packet review separate from
  runtime import, scoring, diagnostics, or representative market claims.
- Runtime discipline: Phase 3C-A1 implements the first narrow Phase 3 runtime
  step by preserving manually supplied feedback source metadata without scraping,
  scoring, packet import, provider expansion, or analyzer changes; Phase 3C-A2
  adds a source register derived from normalized evidence source metadata without
  source scoring, diagnostics, packet import, or provider changes; Phase 3C-A4
  adds optional competitor source-type metadata parity without changing those
  boundaries.
- Review discipline: Phase 3B-A2 documents an acceptance framework for future
  slices as planning-only context, keeping review criteria separate from runtime
  scoring, diagnostics, provider expansion, or schema changes.
- Productization discipline: Phase 3D-A0 repositions the roadmap so future
  crawler architecture, source adapters, source freshness tracking, persistence,
  backend/API separation, and production deployment are visible long-term
  directions, not current runtime capabilities.
- Workflow discipline: Phase 3D-A1 clarifies how manually gathered real
  research material can be prepared and reviewed before entering the current
  evidence pipeline, without adding live scraping, packet import, scoring,
  diagnostics, or production runtime.
- Showcase discipline: Phase 3D-A2 closes the v0.6 manual research packet story
  for reviewers by showing the bridge from human-prepared packet to current
  Custom upload / CLI custom inputs, Source register, Evidence audit, Evidence
  register, Markdown/JSON review, and acceptance review without adding runtime
  behavior.
- Source strategy discipline: Phase 4-A0 defines docs-only planning for future
  source categories, collection modes, lifecycle, compliance boundaries, and
  connector contract prerequisites, Phase 4A-A1 defines the docs-only source
  connector contract and source collection policy planning layer, Phase
  4A-A2 defines source-specific readiness questions, Phase 4A-A3 applies those
  layers to Steam / store page source-family feasibility, Phase 4A-A4
  applies them to SteamDB / third-party Steam-derived source-family
  feasibility, Phase 4A-A5 adds a source compliance casebook plus reusable
  feasibility template, and Phase 4A-A6 applies the template to official Steam
  API / SteamKit feasibility, without adding source collection or runtime
  behavior.
- Productionization boundary discipline: Phase 4B-A0 defines docs-only
  architecture boundaries for future persistence, backend/API, source-intake,
  deployment, secrets/privacy, schema/export, testing, and documentation gates.
  Phase 4B-A2 narrows the persistence portion into local single-user retained
  object, privacy, deletion, schema/export, testing, and documentation planning.
  Phase 4B-A3 turns that persistence planning into a storage-design readiness
  checklist, Phase 4B-A4 records the reference-only filesystem JSON decision,
  Phase 4B-B1 implements only the minimal internal storage foundation, Phase
  4B-B2 adds only an internal project persistence service facade, and Phase
  4B-C2 adds only CLI-first opt-in custom-run persistence plus `projects`
  list/show/delete without adding Streamlit persistence, load/rerun, generated
  snapshots, copied inputs, or public export changes.

## Productization direction

The current user-facing runtime remains bounded, offline, and based on manually
supplied inputs. The project is not locked permanently as a portfolio-only demo,
but future source adapters, crawler architecture, source freshness tracking,
full user-facing persistence, backend/API separation, and production deployment
require separate planning, architecture, compliance-boundary review, and bounded
implementation slices before they become product behavior. Phase 4-A0 documents
source strategy planning only, Phase 4A-A1 documents source connector contract
and collection policy planning only, Phase 4A-A2 documents source-specific
readiness checklist planning only, Phase 4A-A3 documents Steam / store page
source-family feasibility planning only, Phase 4A-A4 documents SteamDB /
third-party Steam-derived source-family feasibility planning only, Phase 4A-A5
documents a source compliance casebook / source-family feasibility template
only, and Phase 4A-A6 documents official Steam API / SteamKit source-family
feasibility planning only, Phase 4B-A0 documents productionization architecture
boundary planning only, Phase 4B-A2 documents local single-user project
persistence planning only, Phase 4B-A3 documents local persistence
implementation readiness planning only, Phase 4B-A4 documents local persistence
storage design decision planning only, Phase 4B-B1 implements only the
minimal internal storage foundation, Phase 4B-B2 implements only the internal
service facade over that foundation, and Phase 4B-C2 implements only CLI-first
opt-in custom-run persistence plus `projects` list/show/delete; none approves
or implements collectors, official Steam API support, SteamKit support, API key
handling, SDK dependencies, network behavior, Streamlit project persistence,
CLI load/rerun, backend/API behavior, or deployment.

## Key trade-off to explain

The workflow deliberately uses plain Python orchestration and deterministic
analysis rules. This keeps the current system easy to test and explain while
validating the business workflow first. Frameworks, scraping, full user-facing
persistence, and production infrastructure remain future roadmap topics, not
current runtime capabilities, because each would need its own planning and
compliance boundary before implementation. The executive snapshot and
recommendation candidates
stay bounded: they are evidence-backed analysis/inference outputs, not GTM
strategy, localization advice, market sizing, or guaranteed business
recommendations.

## 60-second pitch

I built a Game Market Intelligence Agent MVP to explore how AI can support game
publishing and market research without turning the workflow into a generic
chatbot. The Streamlit demo lets reviewers choose either bounded Hades sample
data or a second offline Trails JRPG remake example pack without manual uploads,
and the CLI can list and run those same checked-in example packs by stable IDs.
Custom uploads still expose starter template downloads and explicit competitor
CSV plus feedback TXT/CSV file paths. These paths normalize records into stable
evidence IDs and produce a cited Markdown and schema-versioned JSON `3c.3` brief
with structured analysis trace metadata, optional competitor and feedback
source metadata, and a structured source register. Mock mode is deterministic
and offline by default; an optional OpenAI provider handles only the
competitor-summary step behind the same typed
interface. A deterministic competitor comparison matrix is derived from
normalized records, an executive snapshot surfaces the primary supported signals
near the top of the report, an evidence audit maps matrix rows and analysis
outputs back to resolved citations, and a source register shows which supplied
sources contributed normalized evidence records in both the rendered report and
structured JSON export. Player-feedback themes, opportunity/risk signals, recommendation
candidates, and the executive snapshot remain deterministic, cited, and clearly
labeled as analysis/inference rather than observed facts, GTM strategy,
localization advice, or market sizing. I used Codex to accelerate
implementation, while I controlled product scope, architecture constraints,
acceptance criteria, review, testing, and delivery.

## Interview FAQ

### Why not LangChain, LangGraph, or LlamaIndex?

The current workflow is a short, explicit pipeline: ingest bounded inputs,
normalize evidence, call one optional provider boundary, validate citations,
derive deterministic analysis outputs, render/export the result. A broad agent
or RAG framework would add conceptual and operational weight that the current
evidence-backed workflow does not need.

### Why not live scraping?

The project is designed around traceable, user-supplied inputs. Avoiding live
scraping keeps the current runtime reproducible, offline-testable, and honest
about the small dataset. Future crawler or source-adapter work is a roadmap
direction only; it would need planning, architecture, compliance-boundary
review, and separate approval before implementation.

### Why mock-default?

Mock-default execution lets any reviewer run the demo without credentials,
network access, or cost. It also makes tests deterministic. The optional OpenAI
path proves the provider boundary exists without making the whole product depend
on a live API.

### Are recommendation candidates and the executive snapshot strategy recommendations?

No. Phase 2J recommendation candidates and the Phase 2L executive snapshot are
bounded `analysis/inference` outputs that cite supplied `cmp-*` or `fb-*`
evidence IDs. They identify supported signals for further evaluation from the
bounded input set. They are not GTM strategy, localization advice, market
sizing, launch guidance, revenue forecasting, or representative market claims.

### How should AI-assisted development ownership be explained?

Describe the project as AI-assisted development. Codex accelerated coding and
iteration, but the product framing, scope boundaries, architecture constraints,
acceptance criteria, review decisions, testing, and release workflow were owned
by the developer.

### How is this different from a generic chatbot?

The app does not hold an open-ended conversation. It runs a bounded analysis
workflow with structured inputs, typed data contracts, citation validation,
explicit analysis/inference labels, and exportable Markdown/JSON outputs with
structured analysis trace metadata, a structured executive snapshot, structured
evidence audit coverage, and a structured source register.

## Accurate ownership statement

Describe the work as **AI-assisted development**, not as manually authored line
by line. The portfolio value is the product framing, bounded architecture,
evidence contract, verification discipline, and ability to explain the design
trade-offs.
