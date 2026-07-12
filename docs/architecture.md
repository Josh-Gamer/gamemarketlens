# Current Architecture

## Current system

The Game Market Intelligence Agent is a small Python modular monolith. Its
current runnable path analyzes either the bundled Hades sample, the offline
Trails JRPG remake example pack through the Streamlit example-pack selector or
named CLI example-pack commands, the existing CLI `sample`/`custom` paths, or a
bounded custom title/context, competitor CSV, and player-feedback TXT or CSV.
The CLI can also run `custom-preview` to review custom input structure before
analysis. The Phase 4C-C8 local FastAPI backend wrapper can list checked-in
examples and run Hades or Trails through the same example registry and shared
service path. Phase 4C-C10A adds backend-only custom preview/run operations for
fresh multipart uploads, reusing the existing custom input preview helper and
`run_custom_analysis()` service path. The Phase 4C-C9 local React shell consumes
the C8 examples subset. The branch-local C10B v2 frontend adds Custom preview/run
over the unchanged C10A/C10A.1 operations with mandatory current-preview gating,
request snapshots, and no browser File content reads or storage. Streamlit, the
CLI, backend wrapper, and React workspace remain thin delivery layers over the
same application service and shared ingestion boundary.

The design favors a short, explicit pipeline over a general agent framework.
The main engineering goals are traceability, offline reproducibility, typed
boundaries, and clear failure behavior. The current runtime includes:

- Streamlit Hades and Trails example packs plus bounded custom uploads.
- CLI `examples list`, `examples run <id>`, `sample`, `custom`, and
  `custom-preview` commands over the same service and ingestion boundary.
- Local-only FastAPI backend wrapper for `GET /api/health`, `GET /api/examples`,
  `POST /api/examples/{example_id}/run`, `POST /api/custom/preview`, and
  `POST /api/custom/run`; custom operations use fresh multipart uploads and the
  existing preview/custom-analysis boundaries. The completed and pushed C10A.1
  hardening maps malformed custom requests to a fixed safe envelope, closes
  known uploads after bounded request-local reads and before shared helper/service
  execution on endpoint-executed paths, leaves pre-endpoint cleanup under
  framework ownership, and validates the complete existing `AnalysisExport`
  plus Markdown equality before assembling a successful run response.
- Local React + TypeScript shell under `frontend/` for backend health, examples
  catalogue, checked-in example runs, safe envelope messages, rendered Markdown,
  JSON export inspection, structured result sections, and current-result
  downloads over those C8 endpoints only.
- Custom competitor CSV plus player-feedback TXT/CSV, optional source metadata,
  optional user-supplied project context, Streamlit Custom upload input
  preview/review, and CLI `custom-preview` input review.
- Deterministic competitor matrix, feedback themes, opportunities/risks,
  recommendation candidates, executive snapshot, evidence audit, and source
  register.
- Markdown and JSON `3c.3` exports with structured `analysis_trace`,
  `executive_snapshot`, `evidence_audit`, and `source_register`.
- Mock-default provider behavior, with optional OpenAI limited to competitor
  summary generation.
- CLI opt-in persistence for completed `custom` runs through
  `--save-project --project-storage-root <path>` plus `projects`
  list/show/delete over that explicit root.
- Streamlit Custom upload opt-in local project records for completed runs:
  explicit-root save/list/view/delete of display-safe metadata only, plus
  Streamlit-only saved context restoration for re-link / re-upload reruns.
- Phase 4C-C5 completed-run review metadata for those local records: compact
  display-safe input review facts shown in Streamlit saved-record details and
  CLI `projects show` when available.
- Phase 4C-C6 saved Custom run re-link / rerun MVP: selected Streamlit saved
  records can prefill display-safe title/context fields, but fresh competitor CSV
  and feedback TXT/CSV uploads are required before rerun and saved metadata is
  not analysis input.
- Phase 4C-C2 local-records UX/parity hardening aligns Streamlit and CLI
  terminology for those metadata-only surfaces without adding automatic
  load/rerun from saved inputs, raw input copying, generated snapshots, or full
  project management.

The Phase 4B-B1 storage foundation and Phase 4B-B2 project service are internal
infrastructure behind the C2 CLI persistence path, C1 Streamlit Custom upload
metadata panel, C2 local-records UX/parity hardening, C5 completed-run
review metadata, and C6 Streamlit saved-context restoration for re-link /
re-upload reruns. They are not automatic project load/rerun from saved inputs,
generated snapshot retention, copied raw input retention, backend/API behavior,
report output changes, or public JSON schema changes.

## Planning artifacts (not runtime nodes)

Planning docs are intentionally separated from the runtime workflow diagram. Use
compact entry points first, then open detailed deep dives only when a future
approved slice needs them.

| Planning area | Compact entry point | Runtime status |
| --- | --- | --- |
| Manual packet and acceptance planning | [docs/phase3_planning.md](phase3_planning.md), [docs/research_packet_format.md](research_packet_format.md), [docs/research_packet_workflow.md](research_packet_workflow.md), [docs/manual_research_packet_showcase.md](manual_research_packet_showcase.md), [docs/phase3_acceptance_framework.md](phase3_acceptance_framework.md) | Planning/template/review context only; no packet import, parsing, scoring, diagnostics, or runtime acceptance scoring. |
| Source intake and source-family planning | [docs/source_intake_planning_index.md](source_intake_planning_index.md), [docs/source_candidate_lifecycle_evidence_review_planning.md](source_candidate_lifecycle_evidence_review_planning.md), [docs/assisted_manual_source_intake_review_workbench_planning.md](assisted_manual_source_intake_review_workbench_planning.md) | Compact source-intake entry point plus Phase 4C-B1 candidate-to-evidence review planning and Phase 4C-B2 assisted manual workbench planning; detailed source-family docs remain deep-dive references and do not add connectors, crawlers, URL fetching/validation, source scoring, runtime workbenches, candidate registries, review queues, or source freshness tracking. |
| Persistence/productization planning | [docs/post_c3_persistence_productization_decision.md](post_c3_persistence_productization_decision.md) | Compact checkpoint after C2/C3; now superseded only for the narrow approved C1 Streamlit metadata panel, C2 Streamlit/CLI wording/test hardening, C5 display-safe input review metadata, and C6 Streamlit re-link / re-upload context restoration while automatic load/rerun from saved inputs, generated snapshots, backend/API behavior, deployment, and schema changes remain unapproved. |
| Backend/API and React contract boundary planning | [docs/backend_api_boundary_planning.md](backend_api_boundary_planning.md), [docs/backend_api_react_contract_boundary_planning.md](backend_api_react_contract_boundary_planning.md) | Narrow runtime subset: C8 local FastAPI examples paths; C9 historical React examples shell; C10A/C10A.1 backend custom operations; and branch-local C10B v2 React Custom preview/run. Project records APIs, generated clients, auth, Docker, deployment, schema changes, persistence/history, and broader backend/API behavior remain unapproved. |

Phase 4C-A3 is a docs-only backend/API boundary planning slice. It keeps the
runtime workflow diagram unchanged and records that a future backend/API, if
separately approved later, should wrap existing shared service concepts instead
of becoming a second analysis path. Phase 4C-A4 is docs-only
reviewer/demo/portfolio polish after A3; it also leaves the runtime workflow
diagram unchanged. Phase 4C-C7 is docs-only Backend API / React Frontend Contract Boundary
Planning. It clarifies future operation families, payload categories, response
envelope principles, error taxonomy, upload/download principles, C6 re-link /
re-upload boundaries, storage/privacy retention, and evidence preservation
without adding backend/API runtime, routes, endpoint paths, HTTP methods,
concrete schemas, generated snapshot retention, raw input retention, or runtime
behavior. C8 implements the local examples-wrapper subset, C9 the historical
examples-only React shell, C10A/C10A.1 the backend custom operations, and
branch-local C10B v2 the React Custom consumer. Phase 4C-B0/B1/B2 remain
planning-only source-intake/workbench context. No project records API, source
connector, crawler, runtime workbench, candidate registry, review queue,
deployment box, production API schema, persistence/history, or broader backend
platform belongs in the current architecture.

## Why not a larger AI stack?

Phase 2M intentionally uses plain Python orchestration instead of LangChain,
LangGraph, LlamaIndex, a vector database, live scraping, Docker, or production
infrastructure; Phase 4C-C8 adds only a thin local FastAPI delivery layer over the
same plain-Python service boundary, and Phase 4C-C9 adds only a thin React
examples shell over that local backend subset. The core product question is whether a bounded game
market-analysis workflow can preserve evidence, validate citations, and produce
an inspectable brief. Typed models, explicit provider boundaries, deterministic
analyzers, thin delivery layers, and offline tests answer that question with
less operational surface area than a general agent or RAG stack.

## Runtime workflow

```mermaid
flowchart TD
    UI["Streamlit input mode selector"] --> EXAMPLES["Example pack selector"]
    EXAMPLES --> SAMPLE["Hades bundled sample"]
    EXAMPLES --> TRAILSUI["Trails checked-in example pack"]
    UI --> CUSTOM["Custom title/context + competitor CSV + feedback TXT/CSV uploads"]
    CLI["CLI command"] --> CLIEXAMPLES["examples run named ID"]
    API["Local FastAPI backend wrapper"] --> APIHEALTH["GET /api/health"]
    API --> APILIST["GET /api/examples"]
    REACT["React local examples shell"] --> APIHEALTH
    REACT --> APILIST
    API --> APIEXAMPLES["POST /api/examples/{example_id}/run"]
    API --> APICUSTOMPREVIEW["POST /api/custom/preview"]
    API --> APICUSTOMRUN["POST /api/custom/run"]
    REACT --> APIEXAMPLES
    APICUSTOMPREVIEW --> PREVIEW
    APICUSTOMRUN --> CUSTOMAPI
    APIEXAMPLES --> SAMPLE
    APIEXAMPLES --> TRAILSAPI["Trails checked-in example pack"]
    TRAILSAPI --> CUSTOMAPI
    CLI --> SAMPLE
    CLI --> CUSTOMFILES["Custom title/context + competitor CSV + feedback TXT/CSV paths"]
    CLI --> CLIPREVIEW["custom-preview custom file paths"]
    CLIEXAMPLES --> SAMPLE
    CLIEXAMPLES --> TRAILSCLI["Trails checked-in example pack"]
    CUSTOMFILES --> CUSTOM
    CLIPREVIEW --> PREVIEW
    SAMPLE --> SAMPLEAPI["run_sample_analysis"]
    TRAILSUI --> CUSTOMAPI["run_custom_analysis"]
    TRAILSCLI --> CUSTOMAPI
    CUSTOM --> PREVIEW["Display-safe input preview/review"]
    CUSTOM --> CUSTOMAPI["run_custom_analysis"]
    CUSTOM -->|"completed run + explicit root"| UIPERSIST["Streamlit optional local project records"]
    UIPERSIST -->|"restore safe context only; re-upload files"| CUSTOM
    SAMPLEAPI --> LOAD["Shared load and context validation"]
    CUSTOMAPI --> LOAD
    LOAD --> NORM["Normalize and assign cmp-* / fb-* IDs"]
    NORM --> MATRIX["Deterministic competitor comparison matrix"]
    NORM --> CORE["Shared analysis core"]
    CORE --> FACTORY["Provider factory"]
    SETTINGS["Typed environment settings"] --> FACTORY
    FACTORY -->|default| MOCK["Deterministic mock provider"]
    FACTORY -->|explicit configuration| OPENAI["OpenAI competitor-summary provider"]
    MOCK --> SUMMARY["Structured competitor summary"]
    OPENAI --> SUMMARY
    SUMMARY --> CVALID["Validate cmp-* citations"]
    CORE --> FEEDBACK["Deterministic feedback theme analysis"]
    FEEDBACK --> FVALID["Validate fb-* citations"]
    CORE --> ORISK["Deterministic opportunities/risks analysis"]
    FVALID --> ORISK
    ORISK --> ORVALID["Validate cmp-* / fb-* citations"]
    ORVALID --> REC["Deterministic recommendation candidates"]
    REC --> RECVALID["Validate cmp-* / fb-* citations"]
    RECVALID --> SNAP["Deterministic executive snapshot"]
    SNAP --> SNAPVALID["Validate cmp-* / fb-* citations"]
    CVALID --> AUDIT["Evidence audit / citation coverage map"]
    FVALID --> AUDIT
    ORVALID --> AUDIT
    RECVALID --> AUDIT
    SNAPVALID --> AUDIT
    MATRIX --> AUDIT
    NORM --> SOURCE["Source register from supplied source metadata"]
    CVALID --> REPORT["Markdown report renderer"]
    ORVALID --> REPORT
    RECVALID --> REPORT
    SNAPVALID --> REPORT
    MATRIX --> REPORT
    AUDIT --> REPORT
    SOURCE --> REPORT
    CVALID --> JSON["Validated JSON export 3c.3 with competitor/feedback metadata + analysis_trace + executive_snapshot + evidence_audit + source_register"]
    ORVALID --> JSON
    RECVALID --> JSON
    SNAPVALID --> JSON
    AUDIT --> JSON
    SOURCE --> JSON
    REPORT --> UI
    JSON --> UI
    UIPERSIST --> PERSIST
    REPORT --> CLI
    JSON --> CLI
    REPORT --> APIRESULT["Safe local backend envelope"]
    JSON --> APIRESULT
    APIRESULT --> REACTRESULT["React result views"]
    CLI -->|"custom --save-project + explicit root"| PERSIST["ProjectPersistenceService"]
    PERSIST --> STORAGE["storage/ reference-only project manifest + run record"]
```

## Execution sequence

1. The user keeps **Example pack** selected in Streamlit and runs the default
   **Hades bundled sample**, chooses the **Trails in the Sky 1st Chapter offline
   example pack**, chooses **Custom upload**, invokes CLI `examples list`, runs
   CLI `examples run hades` or `examples run trails-first-chapter`, calls the
   local backend wrapper or React examples shell for `GET /api/examples` or
   `POST /api/examples/{example_id}/run`, runs CLI `custom-preview` for
   display-safe custom input review, or uses the backward-compatible CLI
   `sample`/`custom` commands.
2. The sample entry point loads the repository fixtures. In Streamlit
   **Custom upload** mode, users can download starter competitor CSV and
   feedback TXT/CSV templates before supplying files. The custom entry point
   validates a title, optional project context fields limited to 500 characters,
   and UTF-8 competitor CSV and feedback TXT/CSV input, each upload limited to
   1 MiB. Streamlit Custom upload mode also shows a display-safe input
   preview/review with recognized input kinds, record counts, source metadata
   presence, source-label coverage, required competitor columns, and
   user-supplied context. CLI `custom-preview` prints the same class of
   display-safe facts for explicit file paths without running analysis, provider
   selection, report/export writing, or local project persistence. Streamlit
   supplies uploaded bytes; the CLI reads bytes from explicit file paths. A
   selected Streamlit saved record can prefill display-safe title/context fields
   for a re-link / re-upload rerun, but the competitor CSV and feedback TXT/CSV
   must be supplied again before analysis.
3. Both entry points pass typed inputs into one shared analysis core.
4. Deterministic normalization builds a typed project and stable evidence IDs.
5. Matrix rows are derived from the normalized competitor records and retain the
   corresponding `cmp-*` evidence IDs.
6. Typed settings select the competitor-summary provider. With no `.env` or
   provider variables, the factory selects mock mode.
7. The selected provider returns a structured competitor summary whose claims
   cite `cmp-*` evidence IDs.
8. A deterministic rule-based analyzer derives player-feedback themes and cites
   `fb-*` evidence IDs.
9. A deterministic opportunity/risk analyzer derives supported findings from the
   normalized competitor records and generated feedback themes.
10. A deterministic recommendation-candidate analyzer derives bounded candidates
    from already validated opportunity/risk findings and their supporting
    evidence.
11. A deterministic executive-snapshot analyzer selects the first supported
    opportunity, the first supported risk, and a preferred research follow-up
    candidate from already validated outputs. It does not call OpenAI, does not
    use project context as evidence, and does not introduce market facts.
12. The application service rejects unknown competitor, feedback,
    opportunity/risk, recommendation-candidate, or executive-snapshot citations
    before report rendering or export.
13. A deterministic source register groups normalized competitor and feedback
    evidence by supplied `source_label`, optional `source_type`, and optional
    `source_url`, preserving resolved `cmp-*` and `fb-*` IDs without scoring or
    URL validation.
14. The validated result is rendered as cited Markdown with user-supplied
    project context, an executive snapshot, a competitor matrix, recommendation
    candidates, evidence audit, and source register, then serialized through the
    JSON `3c.3` export contract with structured `analysis_trace`,
    `executive_snapshot`, `evidence_audit`, `source_register`, and optional
    competitor and feedback source metadata.
15. Streamlit displays the snapshot, matrix, analysis, recommendation candidates,
    evidence audit, source register, and download controls; in Custom upload
    mode, a completed run can also be saved/listed/viewed/deleted as
    display-safe local project metadata under an explicit storage root, with
    compact input review metadata when available. A selected saved Streamlit
    record can restore display-safe project context for a re-link / re-upload
    rerun, but saved metadata is not used as analysis input. The CLI writes the same Markdown and JSON strings to requested output paths
    and can also use its C2 explicit-root persistence commands for completed
    custom runs; CLI `projects show` displays the saved input review metadata
    when present and a not-stored state for older records. The local backend
    wrapper returns checked-in example results in a safe envelope with rendered
    Markdown, the existing JSON export object, and copied structured
    `analysis_trace`, `executive_snapshot`, `evidence_audit`, and
    `source_register` fields for frontend rendering.

## Module responsibilities

| Area | Current responsibility |
| --- | --- |
| `ingestion/` | Parse bundled files or bounded uploads, including feedback TXT/CSV, and normalize stable evidence records |
| `models.py` | Define domain, provider-output, result, opportunity/risk, recommendation-candidate, executive-snapshot, analysis-trace, evidence-audit export, and export schemas |
| `llm/` | Define the provider protocol, mock provider, factory, OpenAI adapter, and versioned prompt |
| `analysis/competitors.py` | Derive display-ready competitor matrix rows from normalized records |
| `analysis/evidence_audit.py` | Derive citation coverage rows from matrix rows, summary claims, themes, opportunity/risk findings, recommendation candidates, and executive snapshot items |
| `analysis/executive_snapshot.py` | Derive a bounded executive snapshot from validated findings/candidates without provider calls |
| `analysis/feedback.py` | Produce deterministic feedback themes from bounded supplied text |
| `analysis/opportunities.py` | Produce deterministic opportunity/risk findings from supported evidence |
| `analysis/recommendations.py` | Produce deterministic recommendation candidates from validated opportunity/risk findings |
| `analysis/source_register.py` | Derive source-register rows from normalized competitor and feedback evidence source metadata |
| `analysis/report.py` | Render cited Markdown from validated domain objects, including evidence audit and source register sections |
| `analysis/export.py` | Build the explicit schema-versioned JSON export, including structured analysis trace, executive snapshot, evidence-audit rows, and source-register rows from validated outputs |
| `storage/` | Store internal reference-only filesystem JSON project manifests and run records under an explicit local root, including optional display-safe input review metadata; not part of Markdown or public JSON export |
| `services/projects.py` | Provide the project persistence service facade over `storage/` for manifest and run-record CRUD; wired to the Phase 4B-C2 CLI opt-in path, Phase 4C-C1 Streamlit Custom upload metadata panel, C2 wording/test hardening, C5 completed-run review metadata, and C6 Streamlit saved-context restoration, and not part of Markdown or public JSON export |
| `services/input_review.py` | Convert existing custom input preview facts into compact storage-safe completed-run review metadata |
| `services/analysis.py` | Provide sample/custom entry points over one citation-validating core |
| `examples.py` | Define the small checked-in example-pack registry, stable CLI IDs, and shared-service routing |
| `api/` | Provide the Phase 4C-C8/C10A local-only FastAPI wrapper for health, examples catalogue, checked-in Hades/Trails example runs over `examples.py`, and backend-only custom preview/run multipart operations over `preview_custom_inputs()` and `run_custom_analysis()`; not a production API platform, project records API, history API, or snapshot-retention surface |
| `frontend/` | Provide the local React + TypeScript Examples/Custom Analysis workspace over the five current local endpoints, with factual preview gating and shared current-response results; not generated clients, project records APIs, run history, persistence, deployment, or a broader React product surface |
| `ui/streamlit_app.py` | Select example/custom input mode, expose custom upload starter template downloads, show Custom upload input preview/review, collect uploads, display/download results, and optionally save/list/view/delete display-safe local project records with input review metadata for completed Custom upload runs under an explicit storage root; saved records may prefill display-safe title/context fields for re-link / re-upload reruns, but fresh uploads are required before analysis |
| `cli.py` | Parse non-interactive sample/custom commands, `custom-preview` input review, named example-pack list/run commands, and the Phase 4B-C2 opt-in `custom --save-project` plus `projects list/show/delete` commands over the shared service and project persistence facade, including display of saved input review metadata when available |

Domain and analysis modules do not import Streamlit, CLI, or FastAPI code.
Streamlit, the CLI, the Phase 4C-C8/C10A local backend wrapper, and the
Phase 4C-C9 React shell are delivery layers over the application service rather
than
separate implementations of the workflow.
Any broader backend/API, if approved later, should follow the same pattern by
wrapping the shared service boundary instead of duplicating analysis logic or
bypassing citation validation.

## Provider boundary

Both provider modes implement the same competitor-summary protocol.

- **Mock is the default.** It is deterministic, credential-free, and makes no
  network calls.
- **OpenAI is optional.** It requires explicit `GMI_PROVIDER=openai`, an API
  key, and a model. It operates only on the bounded normalized competitor
  inputs.
- **There is no silent fallback.** Invalid OpenAI configuration or provider
  failure becomes an actionable application error.
- **Player-feedback themes are not provider-generated.** They remain the same
  deterministic rule-based analysis in both modes.
- **Opportunities and risks are not provider-generated.** They remain the same
  deterministic rule-based analysis in both modes.
- **Recommendation candidates are not provider-generated.** They are derived by
  deterministic rules from validated opportunity/risk findings and supporting
  `cmp-*` / `fb-*` evidence IDs.
- **The executive snapshot is not provider-generated.** It is derived by
  deterministic rules from validated opportunities/risks, recommendation
  candidates, and supporting `cmp-*` / `fb-*` evidence IDs.

Imported content is treated as untrusted data in the versioned OpenAI prompt.
The adapter requests structured output validated by Pydantic before the result
crosses the provider boundary. Custom uploads, CLI file inputs, and optional
project context fields are parsed as data, never executed as instructions.
Custom context fields that are omitted use the explicit value
`Not supplied by custom upload` and are rendered only as user-supplied context,
not observed market facts.

## Traceability and output safety

Normalization assigns stable `cmp-*` IDs to competitors and `fb-*` IDs to
feedback records. Provider claims, feedback themes, opportunity/risk findings,
recommendation candidates, and executive snapshot items retain those IDs so each
report statement can be traced to the evidence register. The competitor
comparison matrix is derived from normalized competitor records and displays the
same `cmp-*` IDs that resolve in the evidence register. The evidence audit maps
each matrix row, competitor-summary claim, player-feedback theme,
opportunity/risk finding, recommendation candidate, and executive snapshot item
back to its already validated `cmp-*` or `fb-*` citations.

The report explicitly distinguishes supplied records and project context from
analysis/inference. Project context is rendered as user-supplied scoping
information, not observed market facts. Opportunity/risk findings are bounded
evidence signals, not recommendations, GTM strategy, localization advice, or
market sizing. Recommendation candidates and the executive snapshot are bounded
analysis/inference outputs, not GTM strategy, localization advice, market
sizing, guaranteed business recommendations, launch guidance, revenue
forecasting, or representative market claims. The export schema stores safe
provider metadata: provider, model, prompt version, and offline/online mode. In
schema `3c.3`, `analysis_trace` is a structured top-level export field for
safe reproducibility metadata already shown in Markdown: provider, model,
prompt version, deterministic analyzer versions, and generation timestamp.
`executive_snapshot` remains a structured top-level export field and
`evidence_audit` remains structured citation coverage with `analysis_output`,
`item`, `evidence_scope`, and `resolved_evidence_ids`. The analysis trace is not
evidence and is not included in `evidence_audit`. Competitor CSV
`source_type` values and feedback CSV `source_url` / `source_type` values are
preserved as source metadata on normalized `cmp-*` or `fb-*` records; they do
not become evidence IDs or evidence-audit rows. The top-level
`source_register` groups normalized competitor and feedback evidence by supplied
source metadata and resolved evidence IDs; it is not evidence-audit coverage,
source credibility scoring, upload diagnostics, validation scoring, or dataset
readiness assessment. Phase 4C-B1 planning keeps source candidates outside this
runtime and export contract until a reviewed candidate is manually mapped into
the current approved input path and normalized into accepted `cmp-*` or `fb-*`
evidence. Phase 4C-B2 assisted manual workbench planning remains outside runtime
and export contracts; candidate-card attributes and review decisions do not
become report sections, source-register rows, evidence-audit rows, or JSON
fields. The snapshot and audit exports are derived from already validated
outputs and add no new market facts; the audit is not input quality scoring,
upload diagnostics, validation scoring, or dataset readiness scoring. Project
context remains stored through existing normalized game fields and rendered as
user-supplied context. The export does not define fields for API keys, tokens, or
`.env` contents, and the exporter does not read environment variables.

## Offline verification boundary

Core ingestion, normalization, evidence mapping, deterministic feedback analysis,
deterministic competitor matrix derivation, deterministic opportunity/risk
analysis, deterministic recommendation-candidate analysis, deterministic
executive-snapshot derivation, deterministic citation coverage rendering, deterministic source-register
derivation, report rendering, export, provider selection, CLI sample/custom
commands, CLI custom-preview input review, CLI example-pack list/run commands,
custom project context handling, and CLI error handling are tested without
network access. The internal storage
foundation has offline tests for manifest/run round trips, deletion, malformed
records, future-version rejection, write-failure wrapping, path-safe errors,
optional input review metadata, older-record compatibility, and confirmation
that storage records do not change public JSON schema `3c.3`. The internal
project persistence service has offline boundary tests for facade CRUD,
reference-only input metadata, safe run metadata, typed storage-error
propagation, input review metadata, public export/report isolation, and
Streamlit/CLI independence. The OpenAI adapter uses fake clients in tests.
Streamlit local persistence tests cover C1 display-safe metadata
save/list/detail/delete behavior, C5 input review metadata display and
not-stored fallback, C6 saved-record context restoration and re-upload
requirement, explicit-root handling, public export isolation, no raw upload or
snapshot retention, and C2 metadata-only wording. CLI persistence
contract tests cover the matching explicit-root metadata-only save/list/show/delete
wording, C5 input review metadata display, older-record fallback, and public
export isolation. FastAPI backend tests cover app creation without credentials, health, examples
catalogue metadata, Hades and Trails example-run envelopes, safe unknown-ID
errors, and shared example-registry/service routing. Frontend tests cover the
React API client and UI states with mocked `fetch`,
including health success/failure, examples catalogue and runs, branch-local
Custom preview/run, staleness and race guards, shared result tabs, warnings/
errors, envelope separation, and the absence of project-records, run-history,
persistence, or snapshot-retention UI. Streamlit smoke tests
exercise the Hades and Trails example-pack selector paths, custom upload mode,
custom input preview/review, custom context fields, malformed uploads, the matrix
display, the executive snapshot section, the opportunities/risks section, the
recommendation-candidates section, the evidence audit section, the source
register section, no-candidate messaging, custom upload template download
controls, competitor source-type metadata handling, feedback CSV upload metadata
handling, and the Markdown/JSON export controls in default mock mode.

## Explicit non-goals

The branch-local C10B v2 working tree, not `origin/main`, implements the
frontend-only React Custom form, metadata-only client validation, mandatory
backend preview, revision-based preview staleness, custom run from the reviewed
snapshot and exact File references, shared completed-result presentation, and
current-response-only downloads over unchanged C10A/C10A.1 contracts. It reads
no browser File content and adds no persistence or history. The work remains
uncommitted and unstaged, but documentation closure is complete and the
user-performed manual browser smoke was reported passed; it is not merged or
pushed.

Remaining non-goals include live scraping, source connectors/crawlers, Steam
support, SteamDB support, official Steam API support, SteamKit support, SDK
dependencies, network collection, URL fetching/validation, source freshness,
source scoring/ranking/compliance automation, candidate registries, runtime
review queues, input quality/validation/acceptance/readiness scoring, packet
import/parsing, full project creation, automatic Streamlit load/rerun beyond the
C1/C6 metadata and re-link surfaces, CLI project load/rerun, React project-record
APIs/UI, React C6 saved-record re-link/rerun, run history, browser/server
persistence, durable generated snapshots, copied raw-input retention,
provider/model/API-key UI, broader C11/C12/C13 runtime, full strategy/GTM/
localization/market-sizing behavior, vector databases, LangGraph, LangChain,
LlamaIndex, Docker, background jobs, multi-user authentication, production
deployment, or backend/API behavior beyond the five current local operations.

Planning artifacts in `docs/` describe future approval questions and retained
design context. They are not runtime configs, source adapters, validators,
scoring systems, production backend/API contracts, or deployment plans. The
backend/API and Backend API / React boundary notes remain planning context except
for the C8 local examples wrapper, C9 pushed React examples shell, C10A/C10A.1
backend custom operations, and branch-local C10B v2 frontend Custom consumer.
That C10B implementation remains uncommitted and unstaged and is not on
`origin/main`, merged, or pushed. The user-performed manual browser smoke was
reported passed.
The planning notes do not define a production API, React project-record API,
generated client, deployment plan, persistence/history surface, broader React
runtime beyond C10B v2, or broader backend/API behavior.
Template downloads are starter-format helpers only, not upload diagnostics,
scoring, validation reports, or dataset readiness checks.
