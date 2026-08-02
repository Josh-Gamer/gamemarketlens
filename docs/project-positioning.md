# Interview Positioning

## One-line pitch

**Current demonstrated product:** an offline-default game-market analyst workflow
that converts reviewed competitor/player-feedback inputs into cited analysis,
with bounded identity and provenance helpers plus deliberate continuity.

**Approved evolution direction:** enter a game name and receive a trustworthy,
traceable, downloadable game research report that can be refined when needed.
G1 ships the offline checked-in-packet service and CLI foundation for that
direction. G2 adds a user-facing checked-in synthetic report proof through two
example-only API operations and one React destination; it is not live research or
representative market evidence. Game-name report generation and history remain
planning, not a shipped end-to-end automatic-report claim.
G2.1 hardens only that current-response comprehension and local focus continuity;
it does not widen the service or evidence contract.

## 60-second pitch

Game Market Intelligence Agent turns a small, supplied set of competitor and
player-feedback inputs into a decision-ready, inspectable brief. React—the primary
product surface—opens on a search-first Research Workspace with compact backend
health; Automatic Report, Custom Analysis, Project Records, and Examples follow.
Both catalogues load only on first explicit entry. Automatic Report lists one
synthetic checked-in foundation, performs no automatic run, and after an explicit
action shows a non-scoring five-state section summary, an exact twelve-section
index with focus return, Top-finding-to-authoritative-claim round trips, and an
immediate focus-managed claim → fact → source inspector. It then offers exact
current-response-only Markdown/JSON downloads. One game name and one
explicit `Search games` action start credential-free Wikidata and configured IGDB
independently. Each source reports its own state, and nonempty groups append in
completion order without cross-provider merge, deduplication, ranking, fallback,
or automatic confirmation. Current IGDB cards show the first-release year and
version/parent context, with ordered alternative/localized titles, match reasons,
and ambiguity notes in a request-free disclosure. A manual zero-request fallback
remains available. Advanced options contain language, IGDB hints, and exact-ID-only
lookup. The analyst confirms one title; the optional research objective remains separate and
causes no provider request or identity invalidation. Manual inputs, mapping review,
and draft recovery use secondary disclosures while the analysis handoff stays
visible. Candidate work survives identity changes, but a workspace-local monotonic
confirmation epoch prevents silent reuse: a new confirmation, even with the same
title, requires explicit analyst association before title/objective-bearing handoff.
The association is a volatile page-session scope decision, not verification or
evidence, and browser draft v1 excludes it. `Continue file-only` explicitly sends
the same approved Files with empty title/question; Preview-before-Run remains a
mandatory safeguard. The same workspace may
explicitly fetch bounded Steam News Source Candidates for known AppIDs. Setup,
identity, source, and mapping states are non-evidence; only backend normalization
creates stable `cmp-*` / `fb-*` evidence. The Structured Review keeps findings and
recommendation candidates cited; the analyst owns the live shortlist, mixed
dispositions, and notes. After an explicit disclosure, the analyst can download
one deterministic current-response-only decision brief containing selected
decisions and only their referenced normalized evidence, with no API or
persistence effect.

Continuity is bounded and deliberate. Saving is metadata-only by default; an
explicit opt-in can capture one immutable decision projection, which Project
Records reveals only through a separate read-only action. It retains neither raw
uploads nor full reports and never reruns analysis.

The deterministic mock is the credential-free default for current analysis;
optional current-analysis OpenAI remains limited to competitor-summary
generation. The independent G1 service/CLI proof uses checked-in packets and
fixture extraction/synthesis by default, with optional OpenAI limited to one
bounded call per stage. G2 reuses that service without changing its provider
contract. Python still owns IDs, section and citation validation, prioritization,
and publication. React drives product evolution, Streamlit remains the stable
reference surface, and thin delivery layers reuse typed shared services. This is
not general live research, crawling, or representative market measurement.

The approved G0 evolution direction changes the future default journey to Select
game → Generate report → Inspect evidence → Download or reopen → Refine only
when needed. G1 proves the checked-in-packet `src-*` → `fact-*` → `claim-*`,
bounded extraction/synthesis, fixed report, citation audit, and current-run
Markdown/JSON foundation. G2 makes only that checked-in proof visible and
downloadable in React. G0's game-name orchestration, controlled live adapters,
live generation journey, optional refinement, and latest-five history remain
unimplemented and separately gated.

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
- the separate automatic-report contract exposes ordered `src-*` / `fact-*` /
  `claim-*` relationships, all twelve section statuses, and a citation audit;
- G2's synthetic report downloads are exact, current-response-only, and
  non-persistent;
- G2.1 derives section status and focus movement locally with no extra request,
  URL/history mutation, or browser-storage mutation;
- the separate `decision_brief_v1` download is disclosure-gated, deterministic,
  current-response-only, and referenced-evidence-only;
- mock-default execution makes the demo and tests reproducible.

### Architecture and delivery discipline

- the modular monolith keeps domain logic independent of delivery layers;
- Streamlit, CLI, local FastAPI, and React reuse shared services;
- the React MUI foundation centralizes theme and shared primitive presentation
  while external CSS Modules preserve an inspectable styling boundary;
- `CompletedResultPanel` alone owns the live shortlist and the pure confirm-time
  decision-brief capture/format path; the download adds no request or persistence;
- React never duplicates analysis. It generally does not read externally selected
  File contents; the sole exception is an explicit bounded Manual Intake-only
  local import that creates non-evidence Candidate rows. Custom continues not to
  read File contents;
- the ninth operation retains strict project capture, the sole tenth adds explicit
  run-scoped historical decision reads, the sole eleventh adds bounded Steam News
  candidate fetch, the sole twelfth adds bounded IGDB identity resolution, the
  sole thirteenth adds bounded explicit Wikidata identity resolution, and G2's
  checked-in catalogue/run are the sole fourteenth and fifteenth operations;
  optional continuity capture publishes one atomic four-object bundle with no
  visible partial record;
- current-analysis OpenAI remains competitor-summary-only; independent G1 OpenAI is limited to one structured fact-extraction and one structured synthesis call;
- deterministic analyzers remain provider-independent;
- local records are explicit-root; metadata-only remains compatible, and D1
  private sidecars are shortlisted, snapshot-scoped, plaintext JSON;
- automated tests remain offline and use fake clients or mocked fetch.

## Key product and architecture trade-offs

**Bounded provenance assistance over general live collection.** Manual inputs
keep evidence mapping explicit. The A1 experiment permits one fixed public Steam
News method only for known-AppID provenance gathering; its candidates stay
volatile and non-evidence. A1.2 adds no user story: it validates safe excerpts to
an internal 2,048-scalar / 8,192-byte receive ceiling before exact-prefix
projection to the unchanged public 1,200-scalar / 4,800-byte limit, and omits
valid foreign-AppID items while preserving matching original ordinals. A single
count-only partial warning makes those compatibility adjustments visible;
all-mismatch and other invalid matching responses still fail closed.

The first valid six-game comparison is **Result B — Mixed / Narrow Convenience
Only** at moderate-high confidence. It is Codex-operated real-data product-proxy
evidence: A1 completed 2 of 3 tasks, reduced the frozen median search-actions-
plus-context-switch metric by exactly 30%, and favored A1 in 2 of 3 matched
candidate-creation pairs. The 30% figure is not a general research-time claim,
and no human-user evidence exists. Source relevance and provenance strength were
inconsistent, so the adapter is retained as-is for auxiliary provenance help and
Steam News expansion is held pending human validation.

**Provider-independent game setup over AppID-first or black-box research.** Phase
6E-E1 makes the reliable credential-free path begin with a locally validated game
title, optional research objective, and explicit analyst confirmation labelled as
not externally verified. It can accompany approved Manual Intake mappings into a
fresh Custom draft without becoming evidence, persistence, or an automatic
research action; file-only handoff remains valid. Phase 6G-G0 now defines the
future product direction from selected game to automatic evidence-backed report,
evidence inspection, download/reopen, and optional refinement. Phase 6B-B0 is
retained as historical authority for its guided-autonomy decomposition and review
checkpoints. B4 approved one bounded identity-only slice, and Phase 6C-C1
implements it as the optional helper: name or exact-ID input returns at most
five attributed IGDB candidates and requires explicit confirmation. It never
silently identifies a game or continues into research.

C1 uses `Manual Intake Game identity and research setup` →
`POST /api/game-identities/resolve` → provider-neutral
`IdentityResolverService` → one `IgdbIdentityAdapter`. Backend-only credentials,
one-active-lookup guard, authentication-uncertainty latch, and Model D acquire/
validate/query/revoke-before-publish behavior make the fixed path fail closed.
Explicit confirmation may freeze only the canonical title plus current objective
as local setup. Candidate IDs and all provider metadata remain volatile and never
reach draft persistence, Custom, Project Records, D1, evidence, analysis, reports,
exports, or the brief. Synthetic fixtures prove deterministic contract behavior;
no live token or provider call is part of automated verification. Phase 6G-G3
adds only a frontend reading of already projected IGDB first-release, relation,
title, match-reason, and ambiguity fields; it makes no additional provider request
or state write and preserves explicit confirmation.
The [later completed Phase 6D-D1 real-data
checkpoint](igdb_real_data_product_checkpoint_result.md) recorded **Valid Fail —
quality thresholds failed**. Cleanup and latency were healthy, but atomic-
projection availability, taxonomy safety, and search coverage were insufficient.
Present C1 as an experimental or optional bounded helper, not
validated real-search quality or the primary game-name-first happy path. This is
single-operator product-proxy evidence, not human-user validation or a general
IGDB rejection.

A1 remains the sole implemented external source-acquisition request. C1's fixed
IGDB path and E5's one-call Wikidata path remain identity-only. E5 changes initial
Wikidata discovery to direct lightweight search results and lets React invoke both
existing routes independently after one explicit Search. G3 makes the current IGDB
response easier to disambiguate without changing its query, candidate order, or
public response. Completion order is not quality, and there is no backend
aggregation, provider fallback, reconciliation, cross-provider ranking, scoring,
or automatic confirmation. No candidate-specific IGDB detail link, deterministic
non-game filter, or cross-provider metadata combination is added. Manual title,
exact IGDB ID, and known Steam AppID remain analyst-controlled paths. A bounded
Hades acceptance cannot establish broad identity-search quality.

Schema `3c.3`, current-analysis mock default and OpenAI competitor-summary-only
scope, deterministic analyzers, and normalized current-run `cmp-*` / `fb-*`
accepted evidence remain unchanged. G1's separate
`automatic_research_report_v1` uses checked-in `src-*` / `fact-*` / `claim-*`
relationships only. Catalogue, cache, background jobs, identity persistence, live
report acquisition/orchestration, broader provider expansion, freshness, scoring,
and post-selection enrichment remain separately gated. E3 is historical for the
superseded rich fake-only Wikidata contract; E4 was web-only decision input.

**Plain orchestration over a large agent stack.** The current pipeline is short
and typed. LangChain, LangGraph, LlamaIndex, vector storage, and general RAG
would add operational surface without improving the bounded workflow.

**Mock default over provider dependency.** Any reviewer can run current analysis
and the G1 fixture proof without credentials, cost, or provider availability.
Optional OpenAI remains explicitly selected and narrowly stage-bounded in both
isolated pipelines.

**Metadata continuity over raw retention.** Streamlit/CLI local records and the
React completed-run save improve continuity without copying uploads or retaining
report snapshots. Streamlit and React can copy saved display-safe context into a
new draft, but both require fresh files and a new review before rerun. React
does not recover saved files, preview, evidence, outputs, or general run history;
CLI saved-record rerun remains unavailable.

**Explicit current-response handoff over export persistence.** The disclosure-
gated decision brief is created from one valid live response and its current
triage only after confirmation. It is deterministic and referenced-evidence-only,
but it is not a stored report, historical export, D1 projection, or new public
schema contract.

**Explicit browser recovery over invisible persistence.** Manual Intake supports
one same-origin saved draft, not a registry or history. Save and Replace disclose
that candidate text and notes stay in the current browser profile; there is no
autosave, automatic restore, app encryption, sync, or expiry. Restore and Clear
are explicit, storage failures preserve current memory, and every draft action is
network-free.

**Local wrapper over production platform.** Fifteen current backend operations
prove thin HTTP/React delivery for analysis, one bounded Steam News source-
candidate method, two bounded identity-only resolvers, metadata continuity, one
explicit run-scoped private decision-context read, and two checked-in automatic-
report example operations. Auth, deployment, live report acquisition,
representative evidence, broader APIs, generated clients, general run history,
and multi-user infrastructure remain outside current runtime scope.

## Interview answer map

- **What is the product?** Today, a bounded game-market workflow that converts
  supplied competitor and player-feedback inputs into an evidence-backed brief;
  the approved future direction is an automatic, traceable game research report.
- **Why is it not a chatbot wrapper?** Structured inputs, typed contracts,
  deterministic analyzers, citation validation, and exportable outputs define
  the interaction.
- **What does React support now?** A checked-in Automatic Report current-response
  proof with a five-state summary, exact twelve-section and Top-finding focus
  navigation, focus-managed evidence inspection, and downloads; Examples; fresh-
  file Custom preview/run; one
  bounded official Steam News Source Candidate fetch/review with metadata-only
  competitor draft mapping, Manual Intake bounded batch/file candidate creation,
  field-readiness guidance, visible-only confirmed selected review actions, one
  explicit browser-local saved draft, approved-only handoff, completed-run
  metadata or opt-in decision-continuity save, display-safe Project Records
  list/show/delete, explicit historical decision open, analyst-owned current-
  response shortlist and disposition/note triage, and one disclosure-gated
  deterministic current-response-only analyst decision brief download. Live
  triage and source candidates are neither analyzer output nor evidence; the
  download has no request or persistence effect, and only explicit save projects
  triage into private continuity.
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
- **What does OpenAI do?** In current analysis, optional competitor-summary
  generation only. In the independent G1 automatic-report path, optional
  structured fact extraction and fixed-report synthesis only, at one call per
  stage. G2 does not add a provider role or call.
- **What is accepted evidence?** Normalized current-run `cmp-*` and `fb-*`
  records, not preview facts, saved metadata, source candidates, analyst notes,
  or `approved for mapping` review state.
- **Why only one bounded source method?** A1's fixed public Steam News method is
  experimental; broader connectors require separate compliance, evidence,
  retention, schema, testing, and product-value decisions.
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

Any reviewer can run current analysis and the G1 fixture report without
credentials, network access, provider availability, or cost. Offline tests remain
reliable and behavior stays inspectable. Optional current-analysis OpenAI remains
competitor-summary-only; independent G1 OpenAI can replace the two fixture stages
but cannot choose trusted IDs, bypass citation validation, acquire sources, or
persist a report.

### Why only one bounded Steam News method, not general connectors or crawlers?

The product still treats normalized records derived from traceable user-supplied
files as its accepted-evidence boundary. A1 retrieves only volatile, non-evidence
Steam News Source Candidates and copies only provenance metadata into an
unapproved draft after an explicit analyst action. Broader live collection
introduces compliance, retention, freshness, normalization, evidence-mapping,
schema, testing, and product-value decisions that need separate approval. Current
`source_register` data groups supplied metadata; it is not verification, ranking,
credibility scoring, or automatic connector evidence.

### What do FastAPI and React prove?

The local FastAPI wrapper proves that a thin HTTP delivery layer can expose five
analysis operations, one bounded source-candidate operation, two separately
explicit bounded identity operations, five bounded project operations, and two
checked-in automatic-report example operations without a second analysis or
persistence implementation. D1's read is the sole tenth, A1's fixed Steam News
fetch is the sole eleventh, C1 IGDB identity resolution is the sole twelfth, E3
Wikidata identity resolution is the sole thirteenth, and G2's catalogue/run are
the sole fourteenth and fifteenth. Project create retains compatible metadata-
only and opt-in atomic continuity modes. The project root exists only in backend
startup configuration, and explicit display models keep list/show private-
content-free.

React proves that a typed local UI can keep Research Workspace, Automatic Report,
Custom Analysis, Project Records, and Examples state separate. Automatic Report
owns only a lazy checked-in catalogue, explicit run, strict current response,
derived status/index presentation, deterministic local focus navigation, a focus-
managed evidence-inspector lifecycle, and browser-local downloads. Those
interactions have no request, URL, history, or browser-storage edge.
Manual Intake owns progressive
volatile identity search, per-provider states, explicit confirmation, a separately
controlled research objective, the Steam News Source Candidate panel, mapping
forms, analyst notes, and one explicit same-origin saved draft. It also owns the
whole-workspace association and monotonic confirmation epoch that guard title-
bearing reuse without deleting candidate work. Identity, objective, epoch, and
association remain excluded from draft v1. App receives only the unchanged fresh
Files/counts/title/question allowlist; it never receives association state.
`CompletedResultPanel` owns live triage, its disclosure-gated current-
response brief, and only a narrow explicit save capture. App coordinates typed
handoffs, navigation, and overwrite confirmation. Custom owns Files and the
preview/run/result/save lifecycle; Project Records owns an explicit race-safe
historical read and separate read-only renderer. The product
adds no identity or candidate registry, multiple/named drafts, autosave, arbitrary
project editing, saved-file recovery, automatic rerun, decision edit/resave/
history, cross-run matching, comparison, replay, full report snapshots, general
run history, or browser-selected path.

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
