# Game Market Intelligence Agent - Project Handoff

Last updated: 2026-07-12

## Authority and repository baseline

Repository: [Josh-Gamer/game-market-intelligence-agent](https://github.com/Josh-Gamer/game-market-intelligence-agent)

Authoritative repository state must be resolved directly from GitHub pushed
`main` at session start. Fetch the remote, resolve the exact remote SHA, and use
repository files at that SHA as the source of truth.

Baseline used to prepare this handoff:
`8418c0068ec4e5cd758c38bb324b1d446f20f1fd`

Latest docs/governance implementation:
`199714d75c752bf548962a095ab98b8714b72139` (Phase 4C-D1)

Last runtime implementation:
`733f1d2e67692ff1042eb975fdc4aefda31a40f2` (Phase 4C-C10B v2)

The final status-maintenance commit is reported in the completion handoff and
must be resolved from GitHub in the next session rather than self-recorded
inside its own commit.

Use [AGENTS.md](AGENTS.md) for stable contributor, approval, Windows editing,
Windows verification, Git, documentation-review, and GitHub-first Project
Sources policy. Use
[docs/history/milestone_history.md](docs/history/milestone_history.md) for
completed milestones and original MVP planning history.

### Phase 4C-D0 pushed status

Phase 4C-D0 Authority Truth Extraction and GitHub-First Sources Policy is
complete. Implementation commit
`2b6191a2f21418e3b0233ce62a092825e6c3122c` was fast-forward merged into
`main` and the first push to `origin/main` succeeded. Immediately after that
push, local `main`, local `origin/main`, and remote `main` all resolved to the
implementation commit.

The authority hierarchy and historical ledger are now the pushed design.
GitHub-first repository authority and the Project Sources fallback policy are
active. Runtime behavior, schema `3c.3`, mock-default, optional OpenAI
competitor-summary-only behavior, provider/analyzer/evidence/storage contracts,
and tag state did not change. Ruff, mypy, pytest, frontend typecheck, frontend
tests, and frontend build were intentionally omitted because this slice changed
only Markdown authority/history documentation and no runtime, tests,
dependencies, commands, report/export behavior, data, assets, or configuration.

The final status-maintenance commit SHA is reported in the completion response
and must be resolved from GitHub in the next session rather than self-recorded
inside this commit.

### Phase 4C-D1 pushed status

Phase 4C-D1 Current Public and Reviewer Documentation Consolidation is complete.
Implementation commit `199714d75c752bf548962a095ab98b8714b72139`
consolidated `README.md`, `docs/architecture.md`, `docs/demo_walkthrough.md`, and
`docs/project-positioning.md`, was fast-forward merged into `main`, and was
pushed to `origin/main`. After the first push, local `main`, local
`origin/main`, and remote `main` all resolved to the implementation commit.

The slice changed only those four Markdown files. Link, heading/anchor, Mermaid,
terminology, stale-phrase, encoding, EOL, compression, complete-diff, and
`git diff --check` reviews passed. Ruff, mypy, pytest, frontend typecheck/tests,
and frontend build were intentionally omitted because runtime, tests,
dependencies, command contracts, report/export behavior, data, assets, and
configuration did not change. Public schema `3c.3`, mock-default, optional
OpenAI competitor-summary-only behavior, provider/analyzer/evidence/storage
contracts, and tag state remain unchanged.

## Current product state

The project is a portfolio-grade, productizable, evidence-backed game-market
intelligence assistant for bounded manually supplied inputs. It remains an
offline-default modular monolith, not a live research agent or production
platform.

Current positioning:

- small, traceable competitor and player-feedback inputs become a
  decision-ready brief;
- normalized evidence and citation validation make claims inspectable;
- deterministic analysis plus a narrow provider boundary keeps the workflow
  reproducible;
- Streamlit, CLI, FastAPI, and React are delivery layers over shared Python
  services rather than separate analysis implementations;
- current product usability is preferred over extra portfolio polish unless a
  slice explicitly selects reviewer/interview work.

## Current runtime surfaces

### Shared analysis paths

The checked-in Hades and Trails example packs and bounded custom inputs use the
same ingestion, normalization, analysis, citation-validation, report, and export
boundaries.

The workflow accepts:

- competitor CSV, including optional `source_type` metadata;
- player-feedback TXT or CSV, including optional supplied source metadata;
- title and optional target market, platforms, genre, audience, and business
  question;
- checked-in Hades and Trails example packs.

The shared pipeline:

1. validates and normalizes inputs into stable `cmp-*` and `fb-*` evidence;
2. derives the competitor comparison matrix;
3. invokes the selected competitor-summary provider;
4. derives deterministic player themes, opportunities/risks, recommendation
   candidates, and executive snapshot;
5. validates citations;
6. derives `evidence_audit` and `source_register`;
7. renders Markdown and serializes public JSON schema `3c.3`.

### Streamlit

Streamlit supports:

- Hades and Trails example-pack selection;
- bounded Custom upload analysis;
- display-safe Custom input preview/review;
- starter template downloads;
- current-result Markdown/JSON downloads;
- optional explicit-root metadata-only local project records for completed
  Custom runs;
- save, list, view, and delete of storage-owned records;
- display-safe C5 input review metadata when available;
- Streamlit-only C6 saved context restoration before required fresh re-link /
  re-upload and rerun through `run_custom_analysis()`.

Streamlit does not run analysis automatically from saved metadata and does not
retain raw uploads or generated snapshots.

### CLI

The CLI supports:

- `examples list`;
- `examples run hades`;
- `examples run trails-first-chapter`;
- backward-compatible `sample` and `custom`;
- `custom-preview` for display-safe factual review without analysis;
- optional explicit-root persistence for completed `custom` runs through
  `--save-project --project-storage-root <path>`;
- `projects list`, `projects show`, and `projects delete`.

The CLI does not provide project load/rerun or full project management.

### Local FastAPI wrapper

The local-only FastAPI wrapper exposes exactly five current operations:

- `GET /api/health`;
- `GET /api/examples`;
- `POST /api/examples/{example_id}/run`;
- `POST /api/custom/preview`;
- `POST /api/custom/run`.

The wrapper reuses the example registry, custom preview helper, ingestion, and
shared analysis service. It returns a fixed safe `data` / `warnings` / `errors`
envelope. C10A.1 hardens malformed-request errors, validates the complete
existing `AnalysisExport` and Markdown equality before HTTP 200 assembly, and
uses bounded request-local upload reads with project-controlled close on
endpoint-executed paths. Pre-endpoint cleanup remains framework-owned.

### React workspace

The pushed Vite React + TypeScript workspace under `frontend/` contains:

- the C9 backend health, examples catalogue, and Hades/Trails run flow;
- the frontend-only C10B v2 Custom Analysis mode;
- fresh browser File selection with metadata-only local validation;
- mandatory current backend preview and revision-based staleness;
- custom run from the reviewed request snapshot and exact File references;
- safe field and operation errors;
- cancellation and race protection;
- shared five-tab completed-result rendering;
- current-response-only Markdown/JSON downloads;
- reset behavior.

The browser does not read File contents and adds no storage, history,
persistence, project records, or snapshot retention. The backend remains the
content authority.

## Current architecture boundaries

The Python application remains a modular monolith. Delivery layers call shared
service and ingestion boundaries:

```text
Streamlit / CLI / FastAPI
        -> example registry or custom preview/ingestion
        -> shared analysis service
        -> deterministic analyzers + narrow provider boundary
        -> citation validation
        -> Markdown renderer + JSON 3c.3 export

React
        -> five current local FastAPI operations only
        -> no duplicated analysis or evidence interpretation
```

Storage remains internal behind `LocalJsonStorage` and
`ProjectPersistenceService`. Those boundaries support explicit-root,
metadata-only CLI and Streamlit records; they are not public export storage,
raw input storage, generated snapshot storage, or a project load engine.

See [docs/architecture.md](docs/architecture.md) for the current module and
execution flow.

## Evidence and output contracts

- Accepted evidence is limited to normalized `cmp-*` and `fb-*` records.
- Provider claims and all deterministic analysis outputs are citation-validated
  before render or export.
- User-supplied project context is scoping information, not observed evidence.
- Preview and saved-record review metadata is display-only and not analysis
  input.
- `analysis_trace` is safe reproducibility metadata, not evidence.
- `executive_snapshot` is derived from already validated analysis outputs.
- `evidence_audit` is citation coverage, not scoring or readiness assessment.
- `source_register` is supplied source-metadata grouping, not evidence,
  credibility scoring, ranking, or validation.
- Markdown labels player themes, opportunities/risks, recommendation candidates,
  and executive snapshot items as analysis/inference.
- Public JSON schema remains `3c.3` and includes normalized inputs, safe provider
  metadata, `analysis_trace`, `executive_snapshot`, `evidence_audit`,
  `source_register`, and rendered Markdown.
- Public contracts contain no credential, token, or secret fields.

## Persistence and privacy boundary

Implemented local persistence is explicit-root and metadata-only:

- internal reference-only JSON storage and project service boundaries;
- CLI save/list/show/delete for completed custom runs;
- Streamlit Custom upload save/list/view/delete;
- optional compact display-safe input review metadata;
- Streamlit saved context restoration followed by mandatory fresh re-upload.

Not retained:

- raw uploaded bytes;
- copied input files;
- full local file paths in display-safe review metadata;
- feedback excerpts or competitor rows as record metadata;
- source URLs as preview metadata;
- generated Markdown/JSON snapshots;
- browser storage or server run history;
- secrets or provider responses.

Saved review metadata remains display-only and cannot become analysis evidence.

## Provider behavior

1. Mock mode is the default and requires no credential or network call.
2. OpenAI mode must be explicitly selected and configured.
3. Missing configuration or provider failure produces an actionable error; the
   application does not silently fall back to mock.
4. OpenAI is limited to competitor-summary generation over bounded normalized
   competitor records.
5. Player themes, opportunities/risks, recommendation candidates, and executive
   snapshot remain deterministic and provider-independent.
6. Tests use fake clients and remain offline.

## Current verification state

Phase 4C-C10B v2 is the latest material implementation:

- implementation commit:
  `733f1d2e67692ff1042eb975fdc4aefda31a40f2`;
- frontend-only React Custom preview/run over unchanged C10A/C10A.1 operations;
- 54 frontend tests across five files passed;
- full Python regression passed;
- documentation review and independent review closure completed;
- the user performed the real-browser Custom smoke checklist and reported it
  passed;
- Codex did not perform that browser smoke;
- backend contracts, public Markdown/JSON, schema `3c.3`, mock-default,
  provider/analyzer/evidence/storage boundaries, and tag state did not change.

Known tag anchors:

| Tag | Peeled target |
| --- | --- |
| `v0.1-mvp` | `dd349a2e718183c3444bbf7da50c491f7b80620b` |
| `v0.2-feedback-json` | `644946b81b75435f23bd5ebece150ba606c91220` |
| `v0.3-openai-provider` | `da027aa66e76ddd9d92c2784ca259ff6ab821b96` |
| `v0.4-opportunities-risks` | `886fa413717bf91669f968a94a0e4e5fc0edee5d` |
| `v0.5-portfolio-demo` | `cadd587c563d4c0af7eabece190b13a1dcdec899` |

`v0.5-portfolio-demo` is a historical Phase 2 portfolio release and does not
contain Phase 4C or C10B.

Verification must follow the mandatory Windows widened-execution policy in
[AGENTS.md](AGENTS.md).

## Current non-goals

The repository does not currently implement or approve:

- live research, scraping, source connectors/adapters, crawlers, Steam support,
  URL fetching/validation, freshness, or source scoring/ranking;
- React project records, React C6 saved-record re-link/rerun, CLI load/rerun,
  full project management, durable run history, or generated clients;
- copied raw input retention, full local path retention/display, generated
  export snapshot retention, browser storage, or broader server persistence;
- backend/API behavior beyond the five current local operations;
- auth, Docker, deployment, queues, schedules, notifications, or multi-user
  behavior;
- provider expansion, analyzer changes, evidence expansion, Markdown report
  changes, public JSON changes, or schema changes;
- input-quality, upload-diagnostic, validation, acceptance, source, or dataset
  readiness scoring;
- packet import/parsing/validation;
- GTM strategy, localization advice, market sizing, revenue forecasting, launch
  guidance, or statistically representative claims;
- C11, C12, or C13 implementation;
- tag actions.

## Development and Git workflow

Before work:

1. read [AGENTS.md](AGENTS.md);
2. fetch and resolve the exact pushed `main` SHA;
3. verify the expected baseline and tag state when supplied;
4. inspect branch, worktree, and dirty-tree state;
5. state files to modify/create, design, risks, and verification;
6. preserve user-authored work and stop on overlap or authority mismatch.

Windows repository edits must follow the mandatory exact-edit protocol in
[AGENTS.md](AGENTS.md).

Verification must follow the mandatory Windows widened-execution policy in
[AGENTS.md](AGENTS.md).

Git actions require exact user authorization. Use fast-forward merge only, do
not force push, and do not touch tags without exact tag authorization. The
canonical two-push follow-through and factual status rules are in
[AGENTS.md](AGENTS.md).

The GitHub-first repository authority and Project Sources fallback policy is
also canonical in [AGENTS.md](AGENTS.md). Routine re-upload of repository
documents after every push is not required.

## Documentation map

Current public/runtime documentation:

- [README.md](README.md): public overview, setup, usage, and limitations.
- [docs/architecture.md](docs/architecture.md): current runtime architecture.
- [docs/sample_report.md](docs/sample_report.md): canonical mock report.
- [docs/demo_walkthrough.md](docs/demo_walkthrough.md): reviewer demo path.
- [docs/project-positioning.md](docs/project-positioning.md): interview framing.
- [docs/backend_api_boundary_planning.md](docs/backend_api_boundary_planning.md):
  backend wrapper boundary and narrow implemented subset.
- [docs/backend_api_react_contract_boundary_planning.md](docs/backend_api_react_contract_boundary_planning.md):
  React/backend boundary and C8-C10B evolution.

Planning indexes and deep dives remain planning authority for their subjects,
not runtime approval:

- [docs/source_intake_planning_index.md](docs/source_intake_planning_index.md);
- [docs/source_candidate_lifecycle_evidence_review_planning.md](docs/source_candidate_lifecycle_evidence_review_planning.md);
- [docs/assisted_manual_source_intake_review_workbench_planning.md](docs/assisted_manual_source_intake_review_workbench_planning.md);
- [docs/post_c3_persistence_productization_decision.md](docs/post_c3_persistence_productization_decision.md);
- other source-family, persistence, packet, acceptance, and productionization
  planning documents under `docs/`.

## Current approval state and next decision

Phase 4C-D0 and Phase 4C-D1 are complete and pushed. D1 consolidated the
current public and reviewer documentation without changing runtime behavior or
contracts.

No C11, C12, C13, source connector, broader backend/API, React project records,
persistence expansion, schema, provider, analyzer, deployment, tag work, or
additional documentation slice is currently approved. The next slice requires
separate explicit authorization.

## History

For the complete milestone and original planning history, see:
[docs/history/milestone_history.md](docs/history/milestone_history.md).
