# Interview Positioning

## One-line description

An evidence-backed game-market analysis MVP that demonstrates how bounded
inputs, typed AI boundaries, display-safe Custom upload and CLI custom input
preview, metadata-only completed-run review records with Streamlit re-link /
re-upload context restoration, a local backend examples/custom wrapper, a local
React Examples/Custom Analysis workspace (branch-local C10B v2, review closed and
user-performed manual browser smoke reported passed), deterministic analysis, an
executive snapshot, recommendation candidates, structured
analysis-trace, evidence-audit, and source-register exports, optional competitor
and feedback source metadata, and inspectable citations can support a practical
research workflow while leaving a clear roadmap toward a fuller Game Market
Intelligence / Research Agent.

## Reviewer walkthrough

Use the [portfolio demo walkthrough](demo_walkthrough.md) for a short GitHub
review or interview path through the current offline demo.

For optional planning context, start with compact entry points instead of the
full docs backlog. Use the [source intake planning index](source_intake_planning_index.md)
for source-intake and source-family feasibility planning, and the
[post-C3 persistence/productization decision checkpoint](post_c3_persistence_productization_decision.md)
for persistence/productization context after the C2/C3 CLI persistence surface
and the C1/C2/C5/C6 local-records metadata and re-link surfaces. Manual
research packet and
acceptance docs remain useful interview context, but
they are planning/template/review artifacts rather than current packet import,
source collection, scoring, diagnostics, or runtime behavior. Detailed
source-family, productionization, and local-persistence docs are deep-dive
references for future approved slices only.

## Interview answer map

- 60-second pitch: this is an evidence-backed game-market intelligence
  workflow that turns bounded supplied inputs into a cited Markdown/JSON brief,
  with Hades and Trails demos plus custom uploads over one shared service.
- Not a generic chatbot: it has structured inputs, typed contracts, citation
  validation, deterministic analyzers, explicit limitations, and inspectable
  exports rather than open-ended conversation.
- Mock default: deterministic offline execution is a product and
  reproducibility choice, so reviewers and tests do not need credentials,
  network access, or live provider availability.
- No Steam/source connectors/crawler yet: live collection raises compliance,
  retention, mapping, test, and schema questions that must be approved before
  implementation. Phase 4C-B1 keeps source candidates separate from accepted
  evidence until reviewed and manually mapped into the current `cmp-*` / `fb-*`
  evidence path.
- Backend/API after Phase 4C-A3 / Phase 4C-C7 / Phase 4C-C8 / Phase 4C-C9 /
  Phase 4C-C10A: Phase 4C-A3 and Phase 4C-C7 established the service-wrapper
  and React/backend contract boundary; Phase 4C-C8 implements only a local
  FastAPI examples wrapper for health, examples catalogue, and Hades/Trails
  example runs over the existing service path; Phase 4C-C9 implements only a
  local React shell over those example endpoints; Phase 4C-C10A implements only
  backend custom preview/run multipart operations over the existing custom
  preview and analysis boundaries; branch-local C10B v2 adds the React Custom
  consumer with factual preview gating and no storage/history.
- Backend/API + React boundary: C10B v2 consumes only the five current local
  operations and remains uncommitted. Review closure is complete, and the
  user-performed manual browser smoke was reported passed. It adds no project
  records APIs, generated clients, auth, deployment, source connectors, snapshot
  or raw-input retention, schema/provider/analyzer changes, or production API
  platform.
- Codex usage: AI-assisted implementation under developer-defined product
  scope, architecture constraints, acceptance criteria, testing, delivery
  review, and Git follow-through rules.

## What this project demonstrates

- Product judgment: the scope targets a concrete game publishing and market
  analysis job instead of a general chatbot.
- Workflow design: users can compare the reproducible Hades demo and the
  offline Trails JRPG remake example pack from a Streamlit example selector,
  named CLI example-pack commands, the Phase 4C-C8 local backend examples
  wrapper, or the Phase 4C-C9 React examples shell, while bounded custom
  uploads can also use the Phase 4C-C10A backend-only preview/run wrapper and
  provide starter
  templates for competitor CSV and feedback TXT/CSV, show factual input
  preview/review in Streamlit and through CLI `custom-preview`, keep optional
  project context, show display-safe input review metadata in completed local
  records when saved, and reuse the same validation, competitor matrix,
  executive-snapshot, recommendation-candidate, and evidence contracts.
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
- Roadmap discipline: manual packet, acceptance, source-intake,
  persistence/productization, and source-family docs are kept as planning-only
  appendix context rather than current runtime behavior.
- Runtime discipline: Phase 3C-A1, Phase 3C-A2, and Phase 3C-A4 add only narrow
  manually supplied source metadata and source-register support without scraping,
  source scoring, packet import, provider expansion, or analyzer changes.
- Productization discipline: Phase 4B-B1/B2 provide internal reference-only
  storage/service boundaries, Phase 4B-C2 exposes only CLI-first opt-in
  custom-run persistence plus `projects` list/show/delete, Phase 4C-C1 exposes
  only Streamlit Custom upload explicit-root save/list/view/delete metadata,
  Phase 4C-C2 aligns Streamlit/CLI local-records wording and tests without
  expanding persistence behavior, Phase 4C-C3 adds only Streamlit Custom upload
  input preview/review without report/export/schema or persistence expansion,
  Phase 4C-C4 adds only CLI custom input preview parity without analysis,
  report/export/schema, provider/analyzer, scoring, persistence, load/rerun, or
  source-connector/backend/API expansion, Phase 4C-C5 adds only display-safe
  completed-run input review metadata to existing local record details without
  raw input copying, generated snapshots, load/rerun, report/export/schema
  changes, scoring, provider/analyzer expansion, or backend/API behavior, Phase
  4C-C6 adds only Streamlit saved context restoration for re-link / re-upload
  reruns, requiring fresh competitor and feedback uploads before analysis and
  leaving CLI load/rerun, raw input copying, snapshots, reports/exports/schema,
  providers/analyzers and source connectors unchanged, Phase 4C-A3 records the
  future backend/API service-wrapper boundary, Phase 4C-A4 polishes the
  reviewer/demo narrative, Phase 4C-B1 defines source-candidate lifecycle
  planning without changing runtime behavior or approving deferred capabilities,
  Phase 4C-C7 clarifies future React and backend wrapper contract boundaries,
  Phase 4C-C8 implements the local backend examples wrapper over the existing
  service, Phase 4C-C9 the historical React examples shell, Phase 4C-C10A/C10A.1
  the backend custom operations, and branch-local Phase 4C-C10B v2 the React
  Custom preview/run consumer without project records, retention,
  provider/analyzer expansion, source connectors, or public export changes.

## Productization direction

The current user-facing runtime remains bounded, offline, and manually supplied.
The project is not locked permanently as a portfolio-only demo, but future source
adapters, crawler architecture, source freshness tracking, broader persistence,
backend/API separation beyond the Phase 4C-C8 examples wrapper and Phase
4C-C10A backend custom operations, broader React runtime beyond the Phase
4C-C9 examples shell, and production deployment require separate planning,
architecture,
compliance-boundary review, and bounded implementation approval before they
become product behavior.

The compact planning entry points are the
[source intake planning index](source_intake_planning_index.md) and the
[post-C3 persistence/productization decision checkpoint](post_c3_persistence_productization_decision.md).
Detailed planning docs stay available for future approved deep dives; they do not
approve collectors, Steam/SteamDB/API/SteamKit support, API key handling, SDK
dependencies, network behavior, automatic Streamlit load/rerun from saved
inputs or broader persistence, CLI load/rerun, backend/API runtime behavior
beyond the Phase 4C-C8 examples wrapper and Phase 4C-C10A backend custom
operations, broader React runtime beyond the Phase 4C-C9 examples shell,
deployment, schema changes, or runtime implementation. Phase 4C-A3 records the service-wrapper boundary for possible
backend/API work; Phase 4C-C7 records future React + TypeScript frontend and
Python backend wrapper contract planning; Phase 4C-C8 implements only the local
backend examples wrapper subset; Phase 4C-C9 implements only the local React
examples shell over that subset; Phase 4C-C10A implements only backend custom
preview/run operations over fresh uploads; Phase 4C-A4 only clarifies
reviewer/demo positioning over the current surface.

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
the CLI can list and run those same checked-in example packs by stable IDs, the
Phase 4C-C8 local backend wrapper exposes the same checked-in examples
through a safe response/error envelope, the Phase 4C-C9 React shell displays
that envelope through a local examples UI, and the Phase 4C-C10A backend wrapper
accepts fresh custom uploads for backend-only preview/run operations.
Custom uploads still expose starter template downloads, a display-safe
Streamlit input preview/review, CLI `custom-preview` input review, explicit
competitor CSV plus feedback TXT/CSV file paths, and optional Streamlit saved
context restoration for re-link / re-upload reruns. The analysis paths normalize
records into stable evidence IDs and
produce a cited Markdown and schema-versioned JSON `3c.3` brief with structured
analysis trace metadata, optional competitor and feedback
source metadata, and a structured source register. Mock mode is deterministic
and offline by default; an optional OpenAI provider handles only the
competitor-summary step behind the same typed
interface. A deterministic competitor comparison matrix is derived from
normalized records, an executive snapshot surfaces the primary supported signals
near the top of the report, an evidence audit maps matrix rows and analysis
outputs back to resolved citations, and a source register shows which supplied
sources contributed normalized evidence records in both the rendered report and
structured JSON export. Player-feedback themes, opportunity/risk signals,
recommendation candidates, and the executive snapshot remain deterministic,
cited, and clearly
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

### Why not source connectors, Steam support, or a crawler now?

The project is designed around traceable, user-supplied inputs. Avoiding live
scraping keeps the current runtime reproducible, offline-testable, and honest
about the small dataset. Steam/store pages, source connectors, crawler
architecture, URL fetching, source freshness, and source scoring all raise
compliance, retention, evidence-mapping, schema, and test-planning questions.
They remain roadmap planning only until separately approved.

### Why mock-default?

Mock-default execution is a product and reproducibility decision. Any reviewer
can run the demo without credentials, network access, cost, or provider
availability, and the automated tests stay deterministic. The optional OpenAI
path proves the provider boundary exists without making the whole product depend
on a live API.

### Are recommendation candidates and the executive snapshot strategy recommendations?

No. Phase 2J recommendation candidates and the Phase 2L executive snapshot are
bounded `analysis/inference` outputs that cite supplied `cmp-*` or `fb-*`
evidence IDs. They identify supported signals for further evaluation from the
bounded input set. They are not GTM strategy, localization advice, market
sizing, launch guidance, revenue forecasting, or representative market claims.

### What do the C8/C10A backend wrapper and C9/C10B React workspace prove?

Phase 4C-C8 proves a narrow local backend delivery layer can wrap the existing
example registry and shared analysis service without duplicating analysis logic.
It exposes health, examples catalogue, and Hades/Trails example-run paths with a
safe response/error envelope. Phase 4C-C10A/C10A.1 proves that the same backend
wrapper can accept fresh custom uploads for preview/run operations while still
using the existing preview and custom-analysis boundaries. Phase 4C-C9 proves a
small React + TypeScript examples shell can consume the example endpoints, and
branch-local Phase 4C-C10B v2 adds the frontend-only Custom preview/run consumer
over the unchanged backend contracts. The workspace adds no project records
APIs, generated clients, auth, deployment, generated snapshot retention, raw
input retention, source connectors, schema changes, provider/analyzer expansion,
or production API platform.

### How should AI-assisted development ownership be explained?

Describe the project as AI-assisted development. Codex accelerated coding and
iteration under developer-defined product scope, architecture constraints,
acceptance criteria, tests, review decisions, delivery checks, and Git workflow.
Codex did not independently define the product or acceptance bar.

### How is this different from a generic chatbot?

The app does not hold an open-ended conversation or browse for answers. It runs
a bounded game-market intelligence workflow with structured inputs, typed data
contracts, citation validation, explicit analysis/inference labels, and
exportable Markdown/JSON outputs with structured analysis trace metadata, a
structured executive snapshot, structured evidence audit coverage, and a
structured source register.

## Accurate ownership statement

Describe the work as **AI-assisted development**, not as manually authored line
by line. The portfolio value is the product framing, bounded architecture,
evidence contract, verification discipline, and ability to explain the design
trade-offs.
