# Current Architecture

## Current system

The Game Market Intelligence Agent is a small Python modular monolith. Its
current runnable path analyzes either the bundled Hades sample, the offline
Trails JRPG remake example pack through the Streamlit example-pack selector or
named CLI example-pack commands, the existing CLI `sample`/`custom` paths, or a
bounded custom title/context, competitor CSV, and player-feedback TXT or CSV.
Streamlit and the CLI are thin delivery layers over the same application service.

The design favors a short, explicit pipeline over a general agent framework.
The main engineering goals are traceability, offline reproducibility, typed
boundaries, and clear failure behavior. Phase 2E added deterministic,
evidence-backed opportunities and risks without expanding provider scope. Phase
2F added a minimal non-interactive CLI that writes the same rendered Markdown
and JSON export produced by the service. Phase 2G added a deterministic
competitor comparison matrix derived from normalized competitor records. Phase
2H added a deterministic evidence audit / citation coverage map rendered from
already validated outputs and normalized evidence IDs. Phase 2I lets custom
Streamlit and CLI runs supply bounded target market, platforms, genre, audience,
and business question context through existing `GameInput` fields. Phase 2J
adds validated deterministic recommendation candidates after opportunities/risks
and before evidence audit/report/export. Phase 2K adds the already-derived
evidence audit / citation coverage map as a structured JSON export field. Phase
2L adds a deterministic executive snapshot derived only from validated
opportunities/risks, recommendation candidates, and their supporting evidence.
Phase 2M adds structured `analysis_trace` JSON export parity for the already
rendered Markdown Analysis trace. Phase 2O adds only a checked-in offline JRPG
remake CSV/TXT example pack. Phase 2P adds a small Streamlit example-pack
selector so reviewers can run either Hades or the checked-in Trails example
without manual uploads. Phase 2Q adds Streamlit-only starter template downloads
for the existing custom upload competitor CSV and feedback TXT formats. Phase 2R
adds CLI example-pack parity with `examples list` and `examples run <id>` over
the same registry. Phase 3C-A1 adds bounded player-feedback CSV support for
optional `source_url` and `source_type` metadata while preserving the existing
TXT path. Phase 3C-A2 adds a deterministic source register derived from already
normalized competitor and player-feedback source metadata. Phase 3C-A4 adds
optional competitor `source_type` metadata parity into normalized `cmp-*`
records and the source register. Phase 4B-B1 adds a minimal internal
reference-only filesystem JSON storage foundation for explicit-root project
manifests and storage-internal run records. Phase 4B-B2 adds an internal
project persistence service facade over that storage foundation so future
delivery or API layers can call one application boundary. Neither slice is
wired to Streamlit or CLI project management. Phase 4B-C0 adds docs-only local
project persistence UX contract planning over that foundation and is not a
runtime node. Phase 4B-C2 adds the first narrow runtime exposure over the B1/B2
foundation: CLI `custom` can explicitly save a completed run with
`--save-project --project-storage-root <path>`, and CLI `projects list`,
`projects show`, and `projects delete` can inspect or remove those records.
Phase 4B-C3 adds test-only hardening for that CLI persistence contract. Phase
4B-D0 adds docs-only post-C3 persistence/productization decision checkpoint
planning and is not a runtime node. The current JSON export schema is `3c.3`;
provider scope, report output, Streamlit behavior, and deterministic analyzer
rules remain unchanged.

## Phase 3 planning artifacts

[docs/research_packet_format.md](research_packet_format.md) defines a manual
research packet format contract for future human-prepared source notes, review
checklists, and mapping notes. It is documentation only. It is not shown in the
runtime workflow because the current app does not import packet files, parse a
packet schema, score input quality, run upload diagnostics, assess dataset
readiness, change report output, or change JSON schema by itself. The current
runtime schema is `3c.3`.

[docs/research_packet_workflow.md](research_packet_workflow.md) describes the
human pre-runtime workflow from manually gathered research material to a
human-prepared packet, human review, conversion into current competitor CSV and
feedback TXT/CSV inputs, and report acceptance review. It is a planning artifact,
not an app runtime node, because the current app does not import packet files,
execute packet workflow, validate packets, score inputs, fetch URLs, or run
source adapters.

[docs/phase3_acceptance_framework.md](phase3_acceptance_framework.md) defines a
reviewer-oriented acceptance framework for future Phase 3 slices. It is also
documentation only and is not shown in the runtime workflow because the current
app does not perform acceptance scoring, validation scoring, upload diagnostics,
dataset readiness assessment, packet validation, provider expansion, analyzer
changes, report output changes, or JSON schema changes.

## Phase 4 planning artifacts

[docs/phase4_data_source_strategy.md](phase4_data_source_strategy.md) defines
docs-only data source strategy planning for future source categories, collection
modes, source lifecycle, compliance and safety boundaries, and connector
contract prerequisites. [docs/source_connector_contract.md](source_connector_contract.md)
defines Phase 4A-A1 source connector contract and source collection policy
planning for future connector/review fields, collection policy principles,
allowed collection mode categories, human review states, exclusion states, and
evidence mapping policy. [docs/source_connector_readiness_checklist.md](source_connector_readiness_checklist.md)
defines Phase 4A-A2 planning/review questions that future source families
should answer before feasibility planning or runtime connector approval.
[docs/source_family_steam_store_feasibility.md](source_family_steam_store_feasibility.md)
defines Phase 4A-A3 Steam / store page source-family feasibility planning as
the first concrete application of those Phase 4 planning layers.
[docs/source_family_steamdb_third_party_feasibility.md](source_family_steamdb_third_party_feasibility.md)
defines Phase 4A-A4 SteamDB / third-party Steam-derived source-family
feasibility planning as a separate application for derived third-party Steam
source candidates. [docs/source_compliance_casebook.md](source_compliance_casebook.md)
defines Phase 4A-A5 source compliance casebook / source-family feasibility
template refinement as a reusable planning layer for future source-family docs.
[docs/source_family_steam_official_api_steamkit_feasibility.md](source_family_steam_official_api_steamkit_feasibility.md)
defines Phase 4A-A6 official Steam API / SteamKit source-family feasibility
planning as a separate application for official API and SDK/network-
interoperability candidates.
[docs/productionization_architecture_boundary.md](productionization_architecture_boundary.md)
defines Phase 4B-A0 productionization architecture boundary planning for
future-only persistence, backend/API, source-intake, deployment,
secrets/privacy, schema/export, testing, and documentation gates.
[docs/local_project_persistence_planning.md](local_project_persistence_planning.md)
defines Phase 4B-A2 local single-user project persistence planning for future
retained objects, privacy, retention/deletion, schema/export, testing, and
documentation gates.
[docs/local_persistence_implementation_readiness_checklist.md](local_persistence_implementation_readiness_checklist.md)
defines Phase 4B-A3 local persistence implementation readiness planning for
future storage design, storage root/path policy, retained object policy,
deletion behavior, schema/export impact, testing, and documentation gates.
[docs/local_persistence_storage_design_decision.md](local_persistence_storage_design_decision.md)
defines Phase 4B-A4 local persistence storage design decision planning and
recommends reference-only filesystem JSON as the first future implementation
candidate. Phase 4B-B1 implements that first candidate only as an internal
`storage/` package for explicit-root project manifests and run records. Phase
4B-B2 adds only an internal `services/projects.py` facade over that storage
package. [docs/local_project_persistence_ux_contract.md](local_project_persistence_ux_contract.md)
defines Phase 4B-C0 docs-only local project persistence UX contract planning
for possible future Streamlit or CLI exposure over B1/B2; it is not user-facing
persistence behavior.
[docs/post_c3_persistence_productization_decision.md](post_c3_persistence_productization_decision.md)
defines Phase 4B-D0 docs-only post-C3 persistence/productization decision
checkpoint planning after the C2 CLI persistence UX and C3 contract hardening;
it does not add architecture behavior or approve runtime implementation.
[docs/source_intake_planning_index.md](source_intake_planning_index.md)
defines Phase 4B-D1 docs-only consolidation as a Sources-friendly
source-intake planning index for future web conversations with limited ChatGPT
Project Sources budget. It is not a runtime workflow node and does not add
source connectors, crawlers, URL fetching/validation, source scoring, report
changes, JSON/schema changes, backend/API behavior, deployment, provider
changes, or analyzer changes.
These planning docs are not shown in the runtime workflow because the current
app does not execute crawlers, connectors, Steam API integration, SteamKit
integration, API key handling, SDK dependencies, network behavior, URL fetching,
or URL validation, and does not provide SteamDB support, third-party source
support, official Steam API support, source compliance automation, source
freshness tracking, source credibility scoring, source ranking, diagnostics,
Streamlit project persistence, CLI project load/rerun, full project management,
backend/API behavior, production deployment, report changes, JSON schema
changes, provider changes, or analyzer changes. Phase 4B-C0 local project
persistence UX contract planning is not shown in the runtime workflow because
it is planning only. Phase 4B-D0 is also not shown because it is a docs-only
decision checkpoint. Phase 4B-D1 is not shown because it is a docs-only
planning index and Sources-budget policy. Phase 4B-C2 is shown only as an
optional CLI persistence side path after a successful custom run; it does not
add Streamlit project save/load, project load/rerun, generated snapshots,
copied raw inputs, report changes, JSON/schema changes, or backend/API
behavior.

## Why not a larger AI stack?

Phase 2M intentionally uses plain Python orchestration instead of LangChain,
LangGraph, LlamaIndex, a vector database, live scraping, FastAPI, Docker, or
production infrastructure. The core product question is whether a bounded game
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
    CLI --> SAMPLE
    CLI --> CUSTOMFILES["Custom title/context + competitor CSV + feedback TXT/CSV paths"]
    CLIEXAMPLES --> SAMPLE
    CLIEXAMPLES --> TRAILSCLI["Trails checked-in example pack"]
    CUSTOMFILES --> CUSTOM
    SAMPLE --> SAMPLEAPI["run_sample_analysis"]
    TRAILSUI --> CUSTOMAPI["run_custom_analysis"]
    TRAILSCLI --> CUSTOMAPI
    CUSTOM --> CUSTOMAPI["run_custom_analysis"]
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
    REPORT --> CLI
    JSON --> CLI
    CLI -->|"custom --save-project + explicit root"| PERSIST["ProjectPersistenceService"]
    PERSIST --> STORAGE["storage/ reference-only project manifest + run record"]
```

## Execution sequence

1. The user keeps **Example pack** selected in Streamlit and runs the default
   **Hades bundled sample**, chooses the **Trails in the Sky 1st Chapter offline
   example pack**, chooses **Custom upload**, invokes CLI `examples list`, runs
   CLI `examples run hades` or `examples run trails-first-chapter`, or uses the
   backward-compatible CLI `sample`/`custom` commands.
2. The sample entry point loads the repository fixtures. In Streamlit
   **Custom upload** mode, users can download starter competitor CSV and
   feedback TXT/CSV templates before supplying files. The custom entry point
   validates a title, optional project context fields limited to 500 characters,
   and UTF-8 competitor CSV and feedback TXT/CSV input, each upload limited to
   1 MiB. Streamlit supplies uploaded bytes; the CLI reads bytes from explicit
   file paths.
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
    evidence audit, source register, and download controls; the CLI writes the
    same Markdown and JSON strings to the requested output paths.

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
| `storage/` | Store internal reference-only filesystem JSON project manifests and run records under an explicit local root; not part of Markdown or public JSON export |
| `services/projects.py` | Provide the project persistence service facade over `storage/` for manifest and run-record CRUD; wired only to the Phase 4B-C2 CLI opt-in save/list/show/delete path and not part of Markdown or public JSON export |
| `services/analysis.py` | Provide sample/custom entry points over one citation-validating core |
| `examples.py` | Define the small checked-in example-pack registry, stable CLI IDs, and shared-service routing |
| `ui/streamlit_app.py` | Select example/custom input mode, expose custom upload starter template downloads, collect uploads, and display or download results |
| `cli.py` | Parse non-interactive sample/custom commands, named example-pack list/run commands, and the Phase 4B-C2 opt-in `custom --save-project` plus `projects list/show/delete` commands over the shared service and project persistence facade |

Domain and analysis modules do not import Streamlit or CLI code. Streamlit and
the CLI are delivery layers over the application service rather than separate
implementations of the workflow.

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
readiness assessment. The snapshot
and audit exports are derived from already validated outputs and add no new
market facts; the audit is not input quality scoring, upload diagnostics, or
dataset readiness scoring. Project context remains stored through existing
normalized game fields and rendered as user-supplied context. The export does
not define fields for API keys, tokens, or `.env` contents, and the exporter
does not read environment variables.

## Offline verification boundary

Core ingestion, normalization, evidence mapping, deterministic feedback analysis,
deterministic competitor matrix derivation, deterministic opportunity/risk
analysis, deterministic recommendation-candidate analysis, deterministic
executive-snapshot derivation, deterministic citation coverage rendering, deterministic source-register
derivation, report rendering, export, provider selection, CLI sample/custom
commands, CLI example-pack list/run commands, custom project context handling,
and CLI error handling are tested without network access. The internal storage
foundation has offline tests for manifest/run round trips, deletion, malformed
records, future-version rejection, write-failure wrapping, path-safe errors, and
confirmation that storage records do not change public JSON schema `3c.3`. The
internal project persistence service has offline boundary tests for facade CRUD,
reference-only input metadata, safe run metadata, typed storage-error
propagation, public export/report isolation, and Streamlit/CLI independence. The
OpenAI adapter uses fake clients in tests. Streamlit smoke tests
exercise the Hades and Trails example-pack selector paths, custom upload mode,
custom context fields, malformed uploads, the matrix display, the executive
snapshot section, the opportunities/risks section, the recommendation-candidates
section, the evidence audit section, the source register section, no-candidate
messaging, custom upload template download controls, competitor source-type metadata
handling, feedback CSV upload metadata handling, and the Markdown/JSON export
controls in default mock mode.

## Explicit non-goals

Phase 3B-A1 manual research packet documentation, Phase 3D-A1 manual workflow
documentation, Phase 3B-A2 acceptance framework documentation, Phase 4-A0
data source strategy documentation, Phase 4A-A1 source connector contract
documentation, Phase 4A-A2 source connector readiness checklist
documentation, Phase 4A-A3 Steam / store page source-family feasibility
documentation, Phase 4A-A4 SteamDB / third-party Steam-derived source-family
feasibility documentation, Phase 4A-A5 source compliance casebook /
source-family feasibility template documentation, Phase 4A-A6 official Steam
API / SteamKit source-family feasibility documentation, Phase 4B-A0
productionization architecture boundary documentation, Phase 4B-A2 local
project persistence planning documentation, Phase 4B-A3 local persistence
implementation readiness checklist documentation, Phase 4B-A4 local persistence
storage design decision documentation, Phase 4B-C0 local project persistence UX
contract documentation, Phase 4B-D0 post-C3 persistence/productization decision
checkpoint documentation, and Phase 4B-D1 source-intake planning index / Sources
budget policy documentation are planning artifacts, not new runtime input,
validation,
scoring, diagnostics, packet workflow execution, connector execution, crawler
execution, official Steam API support, SteamKit support, API key handling, SDK
dependencies, network behavior, URL fetching, URL validation, source freshness
tracking, or source-collection surfaces.

The current implementation does not include full project creation forms,
Streamlit project persistence, CLI project load/rerun, full project management,
durable generated snapshot management, copied raw input retention, full
strategy recommendations, GTM strategy, localization advice, market sizing,
input quality scoring, upload quality diagnostics, dataset readiness scoring,
live scraping, a vector database, LangGraph, LangChain, LlamaIndex, FastAPI,
Docker, background jobs, multi-user authentication, or production deployment.
Template
downloads are starter-format helpers only, not upload diagnostics, scoring,
validation reports, or dataset readiness checks. Some appear in earlier MVP
planning material, but they are not current runtime capabilities.
