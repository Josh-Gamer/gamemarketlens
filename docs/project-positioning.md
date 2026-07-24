# Interview Positioning

## One-line pitch

An offline-default game-market analyst workflow that pairs explicit human review
of bounded competitor and player-feedback candidates with cited analysis,
explicit browser-local draft recovery, and display-safe completed-run continuity—
without treating mapping state as evidence or retaining generated outputs.

## 60-second pitch

I built Game Market Intelligence Agent to explore how AI can support a real game
publishing and market-analysis workflow without becoming a generic chatbot or
pretending that small supplied inputs are representative research.

The v0.6 Local Analysis Workspace checkpoint established an offline-default path
across Streamlit, CLI, local FastAPI, and React. Reviewers can run checked-in
examples or supply bounded competitor and player-feedback files; the backend
normalizes accepted rows into stable `cmp-*` and `fb-*` evidence, validates
citations, and exports inspectable Markdown plus public JSON schema `3c.3`.

The current React workspace provides a broader four-mode analyst workflow.
Manual Intake requires explicit human review, shows exact non-scoring mapping
blockers, and provides presentation-only filters and density controls. Its local
find matches only approved competitor and feedback content with trimmed, case-
insensitive substring semantics, then combines that match with the review-state
filter using AND. It changes no candidate arrays, IDs, order, decisions,
readiness, blockers, or approved-only handoff. The query stays in process memory,
enters neither the saved draft nor its dirty state, makes no request, and clears
on successful Restore or Reset; an aggregate blocker action also clears it only
when it hides that current target. Two independent competitor/feedback controls
sort the copied visible rows by original order, review state, mapping readiness,
or primary label after filter and find. They preserve authoritative array order,
card numbering, draft/dirty state, blockers, generated File order, requests, and
approved-only handoff. Aggregate handoff blockers are now native local actions:
each stable-ID activation revalidates the current approved candidate and first
missing field, minimally reconciles filter/find, preserves both sorts and all
non-target collapse state, expands only the target, and focuses that exact field.
Stale or unavailable targets fail closed. Selected-review blockers remain plain
text, and blocker navigation adds no request, storage, URL/history, evidence, or
backend behavior.
Reviewers can explicitly select visible cards and apply Candidate, Approved for
mapping, Deferred, or Excluded through one confirmed atomic action; incomplete
bulk Approved attempts fail closed with every exact missing-field blocker. Bounded
atomic batch surfaces create unapproved Candidate rows from explicit textarea
text: competitors use fixed 7/8-column tab-separated rows with semicolon multi-
values and a 25-record limit; feedback retains its first-tab two-field contract
and 50-record limit. One optional same-origin browser draft supports explicit
Save, Restore, Replace, and Clear with page-session retention consent, no
autosave or automatic restore, and zero network requests. Only complete Approved
for mapping rows become fresh in-memory CSV Files, and a fresh successful Preview
is still required before Run. Mapping approval and saved draft state remain non-
evidence; only backend normalization creates accepted evidence.

Completed Hades, Trails, and Custom results now open on a shared structured
Review before the unchanged Markdown, JSON, Trace, Audit, and Sources raw tabs.
The Review presents the decision-relevant consumed schema `3c.3` subset in fixed
order and labels supplied scope and analysis/inference. Evidence IDs are semantic
controls: an analyst can inspect one exact normalized current-run competitor or
feedback record inline, switch references, and close back to the trigger without
leaving the decision card. Missing, duplicate, or malformed detail fails closed
for that ID without hiding the other Review sections, raw views, or downloads.
The inspector performs no request, analysis, citation resolution, validation,
credibility scoring, ranking, freshness assessment, Markdown parsing, or
persistence.

After a successful Custom run, React can save one metadata-only Project Record or
explicitly include the authoritative current shortlist, four-value dispositions,
untrimmed bounded notes, generated item context, and only referenced normalized
evidence. Project Records reveals only availability until **Open saved decision**
requests a separate historical read-only view; it never restores live triage or
reruns analysis. That opened view adds bounded process-memory-only substring find
across decision fields, notes, and referenced evidence, independent matching-card
counts, and a four-section focus index with matching Back controls. Those controls
add zero requests and no URL, history, or saved query state. They do not highlight,
sort, rank, or become general Project Records search/history, and no API, storage,
schema, provider, analyzer, or evidence contract changes. Another run still
requires fresh files and a new Preview. The private sidecars are plaintext JSON
with no application-layer encryption,
automatic TTL, or secure-erase guarantee. Raw uploads, full report exports,
complete datasets, unshortlisted items, candidate state, and full paths are not
retained. The separate browser draft remains unrelated and may retain candidate
text and notes only after its own explicit privacy disclosure.

Mock remains the deterministic default. Optional OpenAI is explicitly configured
and limited to competitor-summary generation, while the remaining analyzers stay
provider-independent. The architecture remains a modular monolith with thin
delivery layers, typed contracts, explicit privacy boundaries, and offline tests.

`v0.7 — Analyst Intake and Continuity` is the current GitHub Release checkpoint,
represented by annotated tag `v0.7-intake-continuity` at fixed peeled target
`708caad3a40cf64ba0ba70d930e79aa153af55f2`. It captures explicit human review,
approved-only mapping, and privacy-preserving metadata continuity. Phase 4 is
complete at this checkpoint; current `main` remains authoritative and may be
later because post-Release governance does not move the tag.

React is the primary product-evolution workspace, while Streamlit remains the
stable credential-free demo and reference analysis surface. Phase 5A-A1
establishes the bounded MUI theme/shared-primitives foundation; Phase 5A-A2 uses
it for symmetric competitor/feedback batch panels; Phase 5A-A3A migrates
candidate cards; and Phase 5A-A3B migrates the Manual Intake workspace chrome
and review controls. Phase 5A-A4 adds visible-only card selection and confirmed
atomic review-state actions. Phase 5C-C1 adds one explicit saved browser draft
without changing backend, Project Records, evidence, provider, analyzer, schema,
or report/export contracts. Phase 5B-B1 adds the strict shared structured-result
Review core; Phase 5B-B2 adds local normalized-evidence trace navigation; and
Phase 5B-B3 adds stateless local focus navigation. Phase 5B-B4 adds an
analyst-owned, current-response-only shortlist for explicit follow-up selection,
and Phase 5B-B6 adds volatile disposition and optional-note triage within that
shortlist. Phase 5B-B7 adds exact shortlist-to-source and source-to-shortlist
focus continuity derived from the same family/index identity, without changing
raw result views, downloads, persistence, or backend contracts. Visual overrides
stay in external CSS Modules. None approves a full redesign or adjacent backend
capability. This role split still does not require automatic cross-surface feature
parity. Codex accelerated implementation, while product scope, architecture,
acceptance criteria, review, testing, and delivery decisions remained developer-
controlled.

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
- the React MUI foundation centralizes theme and shared primitive presentation
  while external CSS Modules preserve an inspectable styling boundary;
- React never duplicates analysis. It generally does not read externally selected
  File contents; the sole exception is an explicit bounded Manual Intake-only
  local import that creates non-evidence Candidate rows. Custom continues not to
  read File contents;
- the ninth operation retains strict, idempotent project capture, while the sole
  tenth operation adds explicit run-scoped historical decision reads; optional
  continuity capture publishes one atomic four-object bundle with no visible
  partial record;
- optional OpenAI is narrow, typed, structured, and competitor-summary only;
- deterministic analyzers remain provider-independent;
- local records are explicit-root; metadata-only remains compatible, and D1
  private sidecars are shortlisted, snapshot-scoped, plaintext JSON;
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
does not recover saved files, preview, evidence, outputs, or general run history;
CLI saved-record rerun remains unavailable.

**Explicit browser recovery over invisible persistence.** Manual Intake supports
one same-origin saved draft, not a registry or history. Save and Replace disclose
that candidate text and notes stay in the current browser profile; there is no
autosave, automatic restore, app encryption, sync, or expiry. Restore and Clear
are explicit, storage failures preserve current memory, and every draft action is
network-free.

**Local wrapper over production platform.** Ten current backend operations prove
thin HTTP/React delivery for analysis plus bounded metadata continuity and one
explicit run-scoped private decision-context read. Auth, deployment, broader
APIs, generated clients, general run history, and multi-user infrastructure
remain outside scope.

## Interview answer map

- **What is the product?** A bounded game-market workflow that converts supplied
  competitor and player-feedback inputs into an evidence-backed brief.
- **Why is it not a chatbot wrapper?** Structured inputs, typed contracts,
  deterministic analyzers, citation validation, and exportable outputs define
  the interaction.
- **What does React support now?** Examples, fresh-file Custom preview/run,
  Manual Intake mapping with bounded atomic competitor/feedback batch creation
  and explicit competitor CSV plus feedback TXT/CSV candidate import, exact
  field-readiness guidance, visible-only confirmed selected review actions, one
  explicit browser-local saved draft, approved-only handoff, completed-run
  metadata or opt-in decision-continuity save, display-safe Project Records
  list/show/delete, explicit historical decision open, and analyst-owned current-
  response shortlist and disposition/note triage. Live triage is neither analyzer
  output nor evidence; only explicit save projects it into private continuity.
- **Where is File content read?** The backend reads active Custom upload contents.
  In React, only an explicit bounded Manual Intake Import action reads a selected
  File locally to create non-evidence Candidate rows. Custom does not read File
  contents; Manual Intake handoff constructs new Files from approved mappings.
- **What persists?** Streamlit/CLI remain explicit-root metadata-only. A completed
  React run may also opt into private snapshot/decision sidecars containing only
  shortlisted generated context, referenced normalized evidence, disposition,
  and note. Those sidecars are plaintext JSON retained until explicit deletion.
  The separately consented Manual Intake browser draft remains independent; raw
  uploads and full generated report snapshots are never retained.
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
analysis operations plus five bounded project operations without a second
persistence implementation. The sole new operation is the explicit run-scoped
read; project create remains one operation with compatible metadata-only and
opt-in atomic continuity modes. The project root exists only in backend startup
configuration, and explicit display models keep list/show private-content-free.

React proves that a typed local UI can keep Examples, Custom Analysis, Manual
Intake, and Project Records state separate. Manual Intake owns current-memory
candidate forms, analyst notes, and one explicit same-origin saved draft;
`CompletedResultPanel` owns live triage and exposes only a narrow explicit capture;
App coordinates only typed handoffs, navigation, and overwrite confirmation;
Custom owns Files and preview/run/result/save lifecycle; Project Records owns an
explicit race-safe historical read and separate read-only renderer. The product
adds no candidate registry, multiple/named drafts, autosave, arbitrary project
editing, saved-file recovery, automatic rerun, decision edit/resave/history,
cross-run matching, comparison, replay, full report snapshots, general run
history, or browser-selected path.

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
