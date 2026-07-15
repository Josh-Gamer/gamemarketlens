# Interview Positioning

## One-line pitch

An evidence-backed game-market intelligence workflow that turns bounded,
manually supplied competitor and player-feedback inputs into a cited,
reproducible decision-support brief through shared Streamlit, CLI, local FastAPI,
and React delivery layers, with offline-default execution and inspectable trust
boundaries.

## 60-second pitch

I built Game Market Intelligence Agent to explore how AI can support a real game
publishing and market-analysis workflow without becoming a generic chatbot or
pretending that small inputs are representative research.

The product runs offline in deterministic mock mode by default. Reviewers can
run checked-in Hades and Trails examples or supply a bounded title/context,
competitor CSV, and player-feedback TXT/CSV. The workflow normalizes accepted
records into stable `cmp-*` and `fb-*` evidence, derives deterministic
analysis signals, validates citations, and exports inspectable Markdown plus
public JSON schema `3c.3`.

The four-mode React workspace supports checked-in Examples, fresh-file Custom
preview/run, volatile Manual Intake mapping, explicit completed-run metadata
save, display-safe Project Records, and typed handoffs into a reset Custom
draft. Phase 4C-C13 addresses repetitive bounded feedback entry with explicit
tab-separated textarea text, atomic validation, a 50-record maximum, and
unapproved Candidate defaults. Phase 4C-C14 adds exact, non-scoring per-card
missing-field guidance plus aggregate approved-row blockers by original card
number. Phase 4C-C15 adds one shared, count-bearing presentation filter across
competitor and feedback candidates while preserving original card numbering.
Its Approved with blockers view is a derived subset of incomplete Approved for
mapping rows, not a new review state, score, evidence category, or API field.
Filtering never changes the underlying candidates, readiness, or approved-only
handoff. Phase 4C-C16 adds accessible per-card collapse/expand, compact summaries,
and separate visible-only section controls. Its ID-keyed density state remains in
React process memory; new rows start expanded, and collapse changes no candidate
value, note, review decision, original number, filter count, readiness, CSV order,
or handoff. Field requirements and batch behavior are unchanged, and mapping
approval controls CSV inclusion rather than evidence acceptance. Manual Intake
requires explicit human approval, creates fresh in-memory CSV Files from entered
structured text, and still requires a fresh Preview before Run. It performs no
backend call from the batch panel, connector, URL-fetch, scoring, automatic
promotion, or persistence behavior. Candidate state, notes, readiness guidance,
filter state, and density state remain volatile. The backend remains ingestion,
evidence, analysis, and startup-configured project-root authority. React cannot
edit arbitrary records, recover saved files/outputs, run automatically from
saved metadata, expose paths, or retain raw inputs/generated snapshots.

Mock remains default. Optional OpenAI is explicitly configured and limited to
competitor-summary generation. Player themes, opportunities/risks,
recommendation candidates, and the executive snapshot remain deterministic.

The architectural story is a modular monolith with thin delivery layers, typed
contracts, explicit privacy boundaries, and offline tests. Codex accelerated
implementation, while product scope, architecture constraints, acceptance
criteria, review, testing, and delivery decisions remained developer-controlled.

## What the project demonstrates

### Product and workflow judgment

- A concrete game publishing and market-analysis job replaces open-ended chat.
- Hades, Trails, and Custom inputs demonstrate repeatable paths over one service.
- Small supplied datasets are framed honestly with visible limitations.
- Recommendation candidates and the executive snapshot remain bounded signals,
  not final strategy or representative market conclusions.

### Trust and traceability

- accepted evidence is normalized into stable `cmp-*` / `fb-*` IDs;
- provider and deterministic outputs must cite resolvable evidence;
- project context, preview facts, and saved metadata do not become evidence;
- `evidence_audit` reports citation coverage;
- `source_register` groups supplied source metadata without scoring;
- public Markdown/JSON schema `3c.3` remains explicit and inspectable;
- mock-default execution makes the demo and tests reproducible.

### Architecture and delivery discipline

- the modular monolith keeps domain logic independent of delivery layers;
- Streamlit, CLI, local FastAPI, and React reuse shared services;
- React never duplicates analysis or reads externally selected File contents;
  Manual Intake constructs only new Files from explicit structured form input;
- the ninth operation adds strict, idempotent metadata capture through the
  existing persistence service, with no visible partial record;
- optional OpenAI is narrow, typed, structured, and competitor-summary only;
- deterministic analyzers remain provider-independent;
- local records are explicit-root and metadata-only;
- automated tests remain offline and use fake clients or mocked fetch.

## Key product and architecture trade-offs

**Bounded inputs over live collection.** Manual inputs keep the workflow
reproducible and evidence mapping explicit. Source connectors, URL fetching,
freshness, and scoring add compliance, retention, mapping, and test risk and
therefore require separate approval.

**Plain orchestration over a large agent stack.** The current pipeline is short
and typed. LangChain, LangGraph, LlamaIndex, vector storage, and general RAG
would add operational surface without improving the bounded workflow.

**Mock default over provider dependency.** Any reviewer can run the product
without credentials, cost, or provider availability. Optional OpenAI proves the
adapter boundary without controlling the entire analysis.

**Metadata continuity over raw retention.** Streamlit/CLI local records and the
React completed-run save improve continuity without copying uploads or retaining
report snapshots. Streamlit and React can copy saved display-safe context into a
new draft, but both require fresh files and a new review before rerun. React
does not recover saved files, preview, evidence, outputs, or history; CLI
saved-record rerun remains unavailable.

**Local wrapper over production platform.** Nine current backend operations prove
thin HTTP/React delivery for analysis plus bounded metadata continuity. Auth,
deployment, broader APIs, generated clients, history, and multi-user
infrastructure remain outside scope.

## Interview answer map

- **What is the product?** A bounded game-market workflow that converts supplied
  competitor and player-feedback inputs into an evidence-backed brief.
- **Why is it not a chatbot wrapper?** Structured inputs, typed contracts,
  deterministic analyzers, citation validation, and exportable outputs define
  the interaction.
- **What does React support now?** Examples, fresh-file Custom preview/run,
  ephemeral approved-only Manual Intake mapping with exact field-readiness
  guidance, completed-run metadata save, and display-safe Project Records
  list/show/delete.
- **Where is File content read?** The backend reads active upload contents.
  React does not read externally selected Files; Manual Intake constructs new
  Files only from explicit structured form text.
- **What persists?** Optional explicit-root metadata-only records written by
  Streamlit/CLI or a completed React run. Manual Intake candidates and notes do
  not persist; raw inputs and generated snapshots are never retained.
- **What does OpenAI do?** Optional competitor-summary generation only.
- **What is accepted evidence?** Normalized current-run `cmp-*` and `fb-*`
  records, not preview facts, saved metadata, source candidates, analyst notes,
  or `approved for mapping` review state.
- **Why no source connectors yet?** They require separate compliance, evidence,
  retention, schema, and testing decisions.
- **How was AI used?** Codex accelerated implementation under
  developer-controlled scope, architecture, acceptance, review, testing, and
  delivery decisions.

## Interview FAQ

### Why not a larger agent or RAG framework?

The current workflow is a short, explicit pipeline: ingest bounded inputs,
normalize evidence, call one optional provider boundary, validate citations,
derive deterministic analysis outputs, and render/export the result. A broad
agent or RAG framework would add operational surface without improving this
bounded evidence-backed workflow. The design can evolve later if an approved
use case actually needs retrieval, long-running state, or tool orchestration.

### Why is deterministic mock mode the default?

Any reviewer can run the product without credentials, network access, provider
availability, or cost. Offline tests remain reliable, and behavior is easier to
inspect. Optional OpenAI proves the provider boundary while remaining limited
to competitor-summary generation; it does not control player-theme analysis,
opportunities/risks, recommendation candidates, or the executive snapshot.

### Why are there no source connectors, Steam integration, or crawlers?

The product currently treats traceable user-supplied files as its evidence
boundary. Live collection introduces compliance, retention, freshness,
normalization, evidence-mapping, schema, and testing decisions. Those choices
need separate approval and should not be hidden inside an otherwise small UI or
backend change. Current `source_register` data groups supplied metadata; it is
not connector output, verification, ranking, or credibility scoring.

### What do FastAPI and React prove?

The local FastAPI wrapper proves that a thin HTTP delivery layer can expose five
analysis operations plus four metadata-only project operations without a second
persistence implementation. The project root exists only in backend startup
configuration, and explicit display models prevent internal storage records
from becoming public payloads.

React proves that a typed local UI can keep Examples, Custom Analysis, Manual
Intake, and Project Records state separate. Manual Intake owns volatile candidate
forms and analyst notes; App coordinates only typed one-time handoffs, navigation,
and overwrite confirmation; Custom owns transferred Files and all preview/run/
result/save state. Project Records remains independent and display-safe. The
product adds no candidate registry, automatic approval, arbitrary project editing,
saved-file recovery, automatic rerun, raw retention, snapshots, history, or
browser-selected path.

### Are recommendation candidates or the executive snapshot business strategy?

No. They are bounded `analysis/inference` outputs supported by supplied
`cmp-*` or `fb-*` evidence. They surface signals for further evaluation from a
small input set. They are not GTM strategy, localization advice, market sizing,
launch guidance, revenue forecasting, or representative market claims.

### How is this different from a generic chatbot?

The application does not hold an open-ended conversation or browse for answers.
It uses structured inputs, typed contracts, stable evidence IDs, deterministic
analyzers, citation validation, explicit limitations, and exportable Markdown
and JSON. A reviewer can inspect how supplied records become analysis and how
substantive claims resolve back to evidence.

### What does the `v0.5-portfolio-demo` tag represent?

It is a historical Phase 2 portfolio milestone, not the current product tip. It
does not include later Phase 4C FastAPI, React, Custom Analysis, or C10B v2
work. Current repository `main` is the authority for present capabilities.

## Accurate ownership statement

Describe the work as **AI-assisted development**, not as manually authored line
by line. Codex accelerated implementation, while product scope, architecture
constraints, acceptance criteria, review, testing, and delivery decisions
remained developer-controlled. The portfolio value is the developer-controlled product framing, bounded
architecture, evidence contract, verification discipline, and ability to explain
the current design trade-offs clearly.
