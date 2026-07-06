# Game Market Intelligence Agent

A small, traceable game-market analysis MVP that turns bounded sample inputs
into an evidence-backed brief. It currently ships as a stable portfolio-ready
offline demo for AI product and game-market roles, with emphasis on explainable
workflow design, validated outputs, and practical delivery rather than
chatbot-style conversation. The long-term direction is to evolve the project
toward a real Game Market Intelligence / Research Agent through separately
approved, bounded future slices.

The application runs without credentials in deterministic mock mode by default.
Phase 2B also provides an optional, explicitly configured OpenAI provider for
the competitor-summary step only. Phase 2E adds deterministic, evidence-backed
opportunity and risk signals over the same bounded inputs. Phase 2F adds a thin
CLI over the same analysis service. Phase 2G adds a deterministic competitor
comparison matrix derived from normalized records. Phase 2H adds a deterministic
evidence audit that maps rendered analysis outputs back to resolved `cmp-*` and
`fb-*` evidence IDs. Phase 2I lets custom Streamlit and CLI runs supply bounded
target market, platforms, genre, audience, and business question context through
existing project fields. Phase 2J adds deterministic evidence-backed
recommendation candidates derived from already validated findings. Phase 2K adds
the same evidence audit / citation coverage map as a structured JSON export
field. Phase 2L adds a deterministic executive snapshot near the top of the
report and as a top-level JSON export field. Phase 2M adds structured
`analysis_trace` JSON export parity for the existing Markdown Analysis trace
and introduced schema version `2m.1`. Phase 2O adds a second offline JRPG
remake example pack. Phase 2P exposes the Hades and Trails offline examples
through a Streamlit example-pack selector. Phase 2Q adds starter template
downloads for the existing Streamlit custom upload competitor CSV and feedback
TXT formats. Phase 2R adds CLI parity for named example packs through
non-interactive `examples list` and `examples run <id>` commands while keeping
existing `sample` and `custom` commands. Phase 3C-A1 adds bounded
player-feedback CSV support for manually supplied `source_url` and `source_type`
metadata and preserves the existing TXT path. Phase 3C-A2 adds a deterministic
source register derived from normalized competitor and feedback source metadata.
Phase 3C-A4 adds optional competitor `source_type` metadata parity and bumps
the current JSON schema to `3c.3`.
Executive snapshot items and recommendation candidates are analysis/inference
outputs, not GTM strategy, localization advice, market sizing, or guaranteed
business recommendations. No live research, scraping, or external data
collection is performed.

## Portfolio snapshot

- **Role fit:** AI product thinking applied to a concrete game publishing and
  market-analysis workflow, not a generic chatbot.
- **Trust model:** every generated claim, recommendation candidate, and
  executive snapshot item is tied to normalized `cmp-*` or `fb-*` evidence IDs
  and rejected if citations do not resolve.
- **Current demo:** Streamlit-selectable Hades bundled sample and Trails
  offline JRPG remake example pack, CLI named example-pack discovery/runs,
  bounded custom competitor CSV with optional source-type metadata plus
  player-feedback TXT or CSV uploads with starter templates, optional project
  context fields, and Markdown plus JSON `3c.3` exports with structured
  `analysis_trace`, structured `executive_snapshot`, structured
  `evidence_audit`, structured `source_register`, recommendation candidates,
  and Markdown/Streamlit/JSON citation coverage and source-register maps.
- **Delivery discipline:** mock mode works without credentials; optional OpenAI
  is limited to competitor summaries; automated tests stay offline.
- **Product direction:** the project is not locked permanently as a
  portfolio-only demo, but the current user-facing runtime remains bounded,
  offline, and manually supplied. Future crawler architecture, source adapters,
  source freshness tracking, user-facing project persistence, backend/API
  separation, and production deployment are roadmap directions only. Phase
  4-A0 adds docs-only data source strategy planning, Phase 4A-A1 adds docs-only
  source connector contract and source collection policy planning, Phase
  4A-A2 adds a docs-only source-specific readiness checklist, Phase 4A-A3 adds
  docs-only Steam / store page source-family feasibility planning, Phase
  4A-A4 adds docs-only SteamDB / third-party Steam-derived source-family
  feasibility planning, and Phase 4A-A5 adds a docs-only source compliance
  casebook / source-family feasibility template refinement. Phase 4A-A6 adds
  docs-only official Steam API / SteamKit source-family feasibility planning.
  Phase 4B-A0 adds docs-only productionization architecture boundary planning
  for future persistence, backend/API, source-intake, and deployment layers,
  without changing the current runtime. Phase 4B-A2 adds docs-only local
  single-user project persistence planning for future retained objects, privacy,
  deletion, schema/export, testing, and documentation gates, and Phase 4B-A3
  adds a docs-only local persistence implementation readiness checklist. Phase
  4B-A4 adds a docs-only local persistence storage design decision that
  recommends reference-only filesystem JSON as the first future implementation
  candidate. Phase 4B-B1 implements only the minimal internal reference-only
  filesystem JSON storage foundation, and Phase 4B-B2 adds only an internal
  project persistence service facade over that storage foundation; neither adds
  Streamlit or CLI save/load behavior, project management UX, report changes,
  or JSON/schema changes. Phase 4B-C0 adds docs-only local project persistence
  UX contract planning for future Streamlit or CLI exposure over that
  foundation. Phase 4B-C2 adds the first narrow CLI-only, explicit opt-in
  persistence UX for completed `custom` runs and minimal `projects`
  list/show/delete commands over the B1/B2 foundation; it does not add
  Streamlit persistence, load/rerun behavior, generated snapshots, copied raw
  inputs, report changes, or JSON/schema changes. Phase 4B-C3 adds test-only
  CLI persistence contract hardening over that C2 surface, and Phase 4B-D0 adds
  docs-only post-C3 persistence/productization decision checkpoint context.
  Phase 4B-D1 adds docs-only source-intake planning consolidation and ChatGPT
  Project Sources budget policy, and Phase 4B-D2 adds docs-only reviewer polish
  for the existing C2/C3 CLI persistence path. These docs-only slices do not add
  runtime behavior or approve a next runtime slice.

## Demo

The default Streamlit example analyzes **Hades** against two adjacent action
roguelikes and four synthetic player-feedback records. The same Streamlit
example selector can also run a second illustrative offline example pack under
`data/examples/trails_first_chapter/` centered on **Trails in the Sky 1st
Chapter**, without using manual upload fields. The same checked-in examples can
also be discovered and run from the CLI with short named example-pack commands.
Custom analysis also accepts a bounded competitor CSV and player-feedback TXT or
CSV through the same validated pipeline. Phase 2Q adds Streamlit-only starter
template downloads for competitor CSV and feedback TXT, Phase 3C-A1 adds a
feedback CSV template for optional source metadata, and Phase 3C-A4 updates the
competitor CSV template with optional `source_type` metadata while keeping the
existing sample/custom commands compatible.
Phase 2E derives opportunities and risks from the normalized competitor records
and deterministic player-feedback themes. Phase 2F adds a minimal CLI that calls
the same service and writes the same Markdown and JSON outputs. Phase 2G adds an
analyst-ready competitor comparison matrix to the report and Streamlit view.
Phase 2H adds an evidence audit / citation coverage map for matrix rows,
summary claims, feedback themes, and opportunity/risk findings. Phase 2I adds
optional custom project context fields to Streamlit and CLI custom runs. Phase
2J adds evidence-backed recommendation candidates after opportunities/risks and
before the evidence audit. Phase 2K exports that already-rendered evidence audit
as structured JSON without adding new analysis claims. Phase 2L adds a bounded
executive snapshot after scope/limitations and before the competitor matrix,
derived only from validated opportunities/risks, recommendation candidates, and
their supporting evidence. Phase 2M exports the already-rendered Analysis trace
as structured JSON without adding analysis claims or evidence rows. Phase 3C-A2
adds a Source register after the evidence audit so reviewers can see which
supplied sources contributed normalized `cmp-*` and `fb-*` evidence records.

![Streamlit demo](docs/assets/streamlit-demo.png)

- [Follow the portfolio demo walkthrough](docs/demo_walkthrough.md)
- [Read the sample Markdown report](docs/sample_report.md)
- [Review the current architecture](docs/architecture.md)
- [Review the interview positioning and FAQ](docs/project-positioning.md)
- [Review the manual research packet format contract](docs/research_packet_format.md)
  as Phase 3 planning context. It is not a current packet importer or runtime
  workflow.
- [Review the manual research packet workflow](docs/research_packet_workflow.md)
  as Phase 3D-A1 planning/workflow context. It explains human review and
  conversion into current inputs; it is not packet import, parsing, validation,
  scoring, diagnostics, or runtime behavior.
- [Review the manual research packet showcase](docs/manual_research_packet_showcase.md)
  as Phase 3D-A2 planning/showcase context. It demonstrates the reviewer-facing
  bridge from a human-prepared packet to current Custom upload / CLI custom
  inputs and output review; it is not current runtime capability.
- [Review the Phase 4-A0 data source strategy](docs/phase4_data_source_strategy.md)
  as planning context for future approved source collectors. It is not crawler
  execution, source connectors, URL fetching/validation, source scoring, source
  ranking, persistence, backend/API, production deployment, or runtime behavior.
- [Review the Phase 4A-A1 source connector contract and collection policy](docs/source_connector_contract.md)
  as planning context for future source connector contracts and source
  collection policy. It is not crawler execution, source adapters/connectors,
  URL fetching/validation, source freshness tracking, scoring, diagnostics,
  persistence, backend/API, deployment, or runtime behavior.
- [Review the Phase 4A-A2 source connector readiness checklist](docs/source_connector_readiness_checklist.md)
  as planning/review context for future source-family feasibility and connector
  approval gates. It is not crawler execution, source adapters/connectors, URL
  fetching/validation, source freshness tracking, scoring, diagnostics,
  report changes, JSON/schema changes, or runtime behavior.
- [Review the Phase 4A-A3 Steam / store page source family feasibility](docs/source_family_steam_store_feasibility.md)
  as optional planning context for the first source-family application of the
  Phase 4 source-intake strategy. It is not Steam support, crawler execution,
  source connectors, Steam API integration, URL fetching/validation, scoring,
  report changes, JSON/schema changes, or runtime behavior.
- [Review the Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility](docs/source_family_steamdb_third_party_feasibility.md)
  as optional planning context for SteamDB and other third-party /
  Steam-derived source candidates. It is not SteamDB support, third-party
  source support, source connectors, crawler execution, URL fetching,
  source scoring, report changes, JSON/schema changes, or runtime behavior.
- [Review the Phase 4A-A5 source compliance casebook and source-family feasibility template](docs/source_compliance_casebook.md)
  as optional planning context for reusable source-family decision patterns and
  feasibility-template guidance. It is not source collection, connector
  support, crawler execution, URL fetching/validation, source scoring,
  diagnostics, report changes, JSON/schema changes, or runtime behavior.
- [Review the Phase 4A-A6 official Steam API / SteamKit source family feasibility](docs/source_family_steam_official_api_steamkit_feasibility.md)
  as optional planning context for official Steam API candidates and
  SteamKit-style SDK/network-interoperability candidates. It is not official
  Steam API support, SteamKit support, API key handling, SDK dependencies,
  source connectors, network behavior, URL fetching/validation, report changes,
  JSON/schema changes, or runtime behavior.
- [Review the Phase 4B-A0 productionization architecture boundary](docs/productionization_architecture_boundary.md)
  as optional planning context for future productionization layers. It is not
  persistence, backend/API behavior, source connectors, crawler execution, URL
  fetching/validation, deployment, report changes, JSON/schema changes, or
  runtime behavior.
- [Review the Phase 4B-A2 local project persistence planning](docs/local_project_persistence_planning.md)
  as optional planning context for future local single-user persistence
  boundaries. By itself it is not Streamlit/CLI project persistence, project
  save/load behavior, project management UX, report changes, JSON/schema
  changes, or backend/API behavior.
- [Review the Phase 4B-A3 local persistence implementation readiness checklist](docs/local_persistence_implementation_readiness_checklist.md)
  as optional planning context for local storage design review. By itself it is
  not Streamlit/CLI project persistence, project save/load behavior, project
  management UX, report changes, JSON/schema changes, or backend/API behavior.
- [Review the Phase 4B-A4 local persistence storage design decision](docs/local_persistence_storage_design_decision.md)
  as optional planning context for the first local storage shape that Phase
  4B-B1 now implements only as internal reference-only infrastructure. It is not
  Streamlit or CLI project persistence, project save/load behavior, project
  management UX, SQLite, report changes, JSON/schema changes, or backend/API
  behavior.
- [Review the Phase 4B-C0 local project persistence UX contract](docs/local_project_persistence_ux_contract.md)
  as optional planning context for future Streamlit or CLI persistence UX over
  the internal Phase 4B-B1/B2 foundation. It is not Streamlit or CLI project
  save/load behavior, project commands, durable user-facing run history,
  generated snapshots, copied raw inputs, report changes, JSON/schema changes,
  backend/API behavior, or runtime behavior.
- [Review the Phase 4B-D0 post-C3 persistence/productization decision checkpoint](docs/post_c3_persistence_productization_decision.md)
  as optional planning/checkpoint context after the C2 CLI persistence UX and C3
  contract hardening. It does not add runtime behavior or approve Streamlit
  persistence, CLI load/rerun, backend/API behavior, source connectors,
  deployment, or schema changes.
- [Review the Phase 3 acceptance framework](docs/phase3_acceptance_framework.md)
  as planning/review context. It is not current runtime behavior or a scoring
  product.

## Roadmap planning

- [Review the Phase 3 planning memo](docs/phase3_planning.md) for the
  post-`v0.5` product roadmap and decision framework. This is planning only,
  not current runtime behavior.
- [Review the manual research packet format contract](docs/research_packet_format.md)
  for the Phase 3B-A1 docs/template-only packet shape. This is planning only;
  Streamlit and CLI do not currently import packet files.
- [Review the manual research packet workflow](docs/research_packet_workflow.md)
  for the Phase 3D-A1 docs-only workflow layer from human-gathered material to
  human-prepared packet, human review, current competitor CSV plus feedback
  TXT/CSV inputs, source register, evidence audit, and report acceptance review.
  This is planning/workflow context only; it does not add packet import,
  parsing, validation, scoring, diagnostics, report changes, JSON/schema
  changes, or runtime behavior. Current runtime remains Hades/Trails examples,
  custom competitor CSV plus feedback TXT/CSV, Streamlit/CLI, and Markdown/JSON
  `3c.3`.
- [Review the manual research packet showcase](docs/manual_research_packet_showcase.md)
  for the Phase 3D-A2 reviewer-facing showcase closure. This is
  planning/showcase context only; it does not add packet import, parsing,
  validation, scoring, diagnostics, report changes, JSON/schema changes, or
  runtime behavior.
- [Review the source intake planning index](docs/source_intake_planning_index.md)
  as a compact planning index for source-intake docs when ChatGPT Project
  Sources budget is limited. It is not source collection or runtime behavior.
- [Review the Phase 4-A0 data source strategy](docs/phase4_data_source_strategy.md)
  for docs-only planning about which future source categories and collection
  modes should be considered under compliance and human-review boundaries. This
  does not add connectors, crawlers, URL fetching, URL validation, source
  freshness tracking, source credibility scoring, source ranking, report
  changes, JSON/schema changes, or runtime behavior.
- [Review the Phase 4A-A1 source connector contract and collection policy](docs/source_connector_contract.md)
  for docs-only planning about future connector/review fields, source
  collection policy principles, allowed collection mode categories, human review
  states, exclusion states, and evidence mapping policy. This does not add
  connectors, crawlers, URL fetching, URL validation, source freshness tracking,
  source scoring, diagnostics, report changes, JSON/schema changes, or runtime
  behavior.
- [Review the Phase 4A-A2 source connector readiness checklist](docs/source_connector_readiness_checklist.md)
  for docs-only planning/review questions that each future source family should
  answer before feasibility planning or runtime connector approval. This does
  not add connectors, crawlers, URL fetching, URL validation, source freshness
  tracking, source scoring, diagnostics, report changes, JSON/schema changes,
  or runtime behavior.
- [Review the Phase 4A-A3 Steam / store page source family feasibility](docs/source_family_steam_store_feasibility.md)
  for docs-only planning about how Steam / store page material could be
  evaluated before any future approved source collection path. This does not
  add Steam support, connectors, crawlers, Steam API integration, URL fetching,
  URL validation, source freshness tracking, scoring, report changes,
  JSON/schema changes, or runtime behavior.
- [Review the Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility](docs/source_family_steamdb_third_party_feasibility.md)
  for docs-only planning about how SteamDB and other third-party /
  Steam-derived sources could be evaluated before any future approved source
  collection path. This does not add SteamDB support, third-party source
  support, connectors, crawlers, URL fetching, URL validation, source freshness
  tracking, scoring, report changes, JSON/schema changes, or runtime behavior.
- [Review the Phase 4A-A5 source compliance casebook and source-family feasibility template](docs/source_compliance_casebook.md)
  for docs-only planning about reusable source compliance decision patterns and
  a copyable future source-family feasibility template. This does not add
  source collection, connectors, crawlers, URL fetching, URL validation, source
  freshness tracking, scoring, diagnostics, report changes, JSON/schema
  changes, or runtime behavior.
- [Review the Phase 4A-A6 official Steam API / SteamKit source family feasibility](docs/source_family_steam_official_api_steamkit_feasibility.md)
  for docs-only planning about official Steam API candidates and SteamKit-style
  SDK/network-interoperability candidates. This does not add official Steam API
  support, SteamKit support, API keys, SDK dependencies, source connectors,
  network behavior, URL fetching, URL validation, source freshness tracking,
  scoring, diagnostics, report changes, JSON/schema changes, or runtime
  behavior.
- [Review the Phase 4B-A0 productionization architecture boundary](docs/productionization_architecture_boundary.md)
  for docs-only planning about future persistence, backend/API, source intake,
  connector/crawler entry, secrets/privacy, deployment, schema/export, testing,
  and documentation gates. This does not add persistence, backend/API behavior,
  source connectors, crawlers, URL fetching, URL validation, deployment, report
  changes, JSON/schema changes, or runtime behavior.
- [Review the Phase 4B-A2 local project persistence planning](docs/local_project_persistence_planning.md)
  for docs-only planning about future local single-user project persistence
  object boundaries, retention/deletion, privacy, schema/export gates, testing,
  and documentation gates. By itself this does not add Streamlit/CLI project
  persistence, project save/load behavior, project management UX, report
  changes, JSON/schema changes, or backend/API behavior.
- [Review the Phase 4B-A3 local persistence implementation readiness checklist](docs/local_persistence_implementation_readiness_checklist.md)
  for docs-only readiness questions about local storage design, retained
  objects, copied-input policy, deletion, schema/export gates, tests, and docs.
  By itself this does not add Streamlit/CLI project persistence, project
  save/load behavior, project management UX, report changes, JSON/schema
  changes, or backend/API behavior.
- [Review the Phase 4B-A4 local persistence storage design decision](docs/local_persistence_storage_design_decision.md)
  for the decision context behind Phase 4B-B1's internal reference-only
  filesystem JSON storage foundation. Phase 4B-C2 uses that foundation only for
  CLI opt-in custom-run metadata; it does not add SQLite, project load/rerun,
  Streamlit project management, generated snapshots, copied raw inputs, report
  changes, JSON/schema changes, or backend/API behavior.
- [Review the Phase 4B-C0 local project persistence UX contract](docs/local_project_persistence_ux_contract.md)
  for docs-only planning about how Streamlit or CLI persistence UX could safely
  expose the Phase 4B-B1/B2 foundation. Phase 4B-C2 implements only the CLI
  custom-run save plus `projects` list/show/delete subset; it does not add
  Streamlit persistence, CLI project load/rerun, durable generated snapshots,
  copied raw inputs, report changes, JSON/schema changes, or backend/API
  behavior.
- [Review the Phase 4B-D0 post-C3 persistence/productization decision checkpoint](docs/post_c3_persistence_productization_decision.md)
  for docs-only decision context after the C2/C3 persistence checkpoint. It
  compares next directions without approving runtime implementation.
- [Review the Phase 3 acceptance framework](docs/phase3_acceptance_framework.md)
  for the Phase 3B-A2 docs-only reviewer checklist. This is planning/review
  only; it does not change report output, JSON schema, provider behavior, or
  runtime acceptance scoring.

### Long-term productization direction

The current runtime remains a bounded, offline, manually supplied input
workflow. The longer-term product direction is to evolve toward a real Game
Market Intelligence / Research Agent without weakening the current evidence
contract.

Future source adapters, crawler architecture, source freshness tracking,
full user-facing project persistence, backend/API separation, and production
deployment remain roadmap and planning directions. Phase 4B-B1 now provides the
first narrow internal storage foundation for explicit-root project manifests and
run records, and Phase 4B-B2 adds a thin internal project persistence service
facade over that foundation. Phase 4B-C0 documents only the future UX contract
for exposing that foundation safely in Streamlit or CLI. Broader persistence,
project management, crawler, connector, production, backend/API, or deployment
work still requires separately approved vertical slices after planning,
architecture, and compliance-boundary review.
The Phase 4-A0 data source strategy, Phase 4A-A1 source connector contract and
collection policy, Phase 4A-A2 readiness checklist, Phase 4A-A3 Steam / store
page source-family feasibility document, Phase 4A-A4 SteamDB / third-party
Steam-derived source-family feasibility document, Phase 4A-A5 source
compliance casebook / source-family feasibility template, Phase 4A-A6 official
Steam API / SteamKit source-family feasibility, and Phase 4B-A0
productionization architecture boundary are part of that planning path. Phase
4B-A2 local project persistence planning narrows the future persistence part of
that boundary into a local single-user planning artifact, Phase 4B-A3 turns
that persistence planning into a storage-design readiness checklist, and Phase
4B-A4 records the storage design decision that Phase 4B-B1 implements only as
internal reference-only infrastructure, with Phase 4B-B2 adding only the
internal service facade over that infrastructure. Phase 4B-C0 records the
future user-facing UX contract over that foundation as planning only. Phase
4B-C2 implements only the CLI opt-in custom-run persistence subset, Phase 4B-C3
hardens that CLI contract with tests, and Phase 4B-D0 records the post-C3
decision checkpoint without approving further runtime implementation.

## Features

- Runs selectable offline example packs in Streamlit and through named CLI
  example-pack commands: the Hades bundled sample or the Trails JRPG remake
  example pack.
- Keeps bounded custom upload as a separate Streamlit mode, with starter
  template downloads for the competitor CSV and feedback TXT/CSV formats, and keeps the existing
  `custom` CLI path available for explicit competitor CSV and feedback TXT/CSV
  file inputs.
- Accepts a project/game title, optional target market, platforms, genre,
  audience, business question, competitor CSV, and player-feedback TXT or CSV for
  custom analysis.
- Displays project context as user-supplied scoping information, not observed
  market facts.
- Normalizes the records and assigns stable `cmp-*` and `fb-*` evidence IDs.
- Renders a deterministic competitor comparison matrix from normalized
  competitor records.
- Produces a cited competitor summary through a provider interface.
- Uses deterministic keyword rules to derive player-feedback themes.
- Derives deterministic opportunities and risks from supported competitor and
  feedback evidence.
- Produces deterministic recommendation candidates from already validated
  opportunities/risks and their supporting evidence.
- Produces a deterministic executive snapshot from validated opportunities/risks,
  recommendation candidates, and their supporting evidence.
- Renders a deterministic evidence audit / citation coverage map from already
  validated matrix rows, summary claims, themes, opportunity/risk findings,
  recommendation candidates, and executive snapshot items, and includes the same
  map as structured JSON.
- Renders a deterministic source register from supplied source metadata on
  normalized competitor and player-feedback evidence records, and includes the
  same rows as structured JSON without adding evidence-audit rows or scoring.
- Exports the existing Analysis trace as structured JSON reproducibility metadata
  without adding evidence rows or analysis claims.
- Labels themes, sentiment, opportunities, risks, recommendation candidates, and
  executive snapshot items as `analysis/inference`, not observed facts, final
  strategy, or representative measurements.
- Validates citations before rendering or exporting results.
- Displays the result in Streamlit and exports Markdown plus schema-versioned
  JSON (`3c.3`) with structured `analysis_trace`, `executive_snapshot`,
  `evidence_audit`, and `source_register`.
- Provides a thin CLI for named example-pack discovery/runs, existing
  sample/custom runs, and explicit opt-in local project persistence for
  completed custom runs.
- Includes a minimal internal storage package for explicit-root project
  manifests and run records with reference-only input retention, plus a thin
  internal project persistence service facade over that package.
- Keeps automated tests offline, including fake-client tests for the optional
  OpenAI adapter.

The UI does not provide project persistence or full project management. The CLI
is intentionally non-interactive: by default it writes Markdown and JSON outputs,
and only `custom --save-project --project-storage-root <path>` saves
display-safe project/run metadata. CLI `projects list/show/delete` can inspect
or remove those local storage records with the same explicit storage root. The
CLI does not load or rerun saved projects, and the internal storage foundation
and service facade are not wired into Streamlit save/load controls.

## Workflow

```text
Bundled Hades sample CSV/TXT through Streamlit, CLI `examples run hades`, or CLI `sample`
        or
Checked-in Trails example CSV/TXT through Streamlit, CLI `examples run trails-first-chapter`, or CLI `custom`
        or
Custom title/context + uploaded competitor CSV and feedback TXT/CSV or CLI file paths
    -> shared load and validation boundary
    -> normalize into stable cmp-* / fb-* evidence IDs
    -> derive competitor comparison matrix from normalized competitors
    -> shared competitor summary provider
         -> deterministic mock (default)
         -> OpenAI (optional, explicitly configured)
    -> validate competitor citations
    -> deterministic player-feedback theme analysis
    -> validate feedback citations
    -> deterministic opportunities/risks analysis
    -> validate opportunity/risk citations against cmp-* and fb-* evidence
    -> deterministic recommendation-candidate analysis
    -> validate recommendation-candidate citations against cmp-* and fb-* evidence
    -> deterministic executive snapshot from validated findings/candidates
    -> validate executive-snapshot citations against cmp-* and fb-* evidence
    -> derive evidence audit / citation coverage map from validated outputs
    -> derive source register from supplied source metadata on normalized evidence records
    -> render cited Markdown with user-supplied context, executive snapshot, recommendation candidates, evidence audit, source register, and validated JSON 3c.3 with structured analysis_trace, executive_snapshot, evidence_audit, source_register, and competitor/feedback source metadata
    -> Streamlit review/download or CLI file output
```

This structure keeps the delivery layers thin and makes the analysis service,
provider boundary, competitor matrix derivation, evidence validation,
deterministic opportunity/risk analysis, deterministic recommendation-candidate
analysis, deterministic executive-snapshot derivation, citation coverage
rendering, and export contracts testable without Streamlit, CLI subprocesses, or
network access.

## Run locally

Requires Python 3.12 or 3.13.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Keep **Example pack** selected and use the default **Hades bundled sample**, or
choose **Trails in the Sky 1st Chapter offline example pack** to run the second
checked-in offline example without manual uploads. Select **Custom upload** to
download starter templates or provide a title, optional project context fields,
and two UTF-8 files. Both paths show the executive
snapshot, competitor comparison matrix, cited competitor summary, deterministic
player-feedback themes, evidence-backed opportunities and risks, recommendation
candidates, an evidence audit / citation coverage map, a source register,
normalized evidence, and Markdown and JSON downloads.

### CLI usage

The CLI is a thin delivery layer over the same application service. It adds no
interactive prompts, scraping, or separate analysis logic. Named example-pack
commands provide short, stable access to checked-in examples, while the existing
`sample` and `custom` commands remain available for backward compatibility and
explicit file-path runs. Phase 4B-C2 adds explicit opt-in local persistence only
for completed `custom` runs when both `--save-project` and
`--project-storage-root <path>` are supplied, plus minimal `projects`
list/show/delete commands over that explicit root. CLI outputs automatically
include the executive snapshot, recommendation candidates, evidence audit, and
source register in Markdown and JSON and include structured `analysis_trace`,
`executive_snapshot`, `evidence_audit`, and `source_register` in JSON. Storage
records are not added to public Markdown or JSON exports.

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli examples run trails-first-chapter --markdown-out trails-first-chapter-report.md --json-out trails-first-chapter-report.json

# Backward-compatible explicit commands remain supported.
python -m game_market_intel.cli sample --markdown-out sample-report.md --json-out sample-report.json
python -m game_market_intel.cli custom --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --genre "Action roguelike" --audience "Players interested in replayable combat and narrative progression" --business-question "What positioning signals and risks should be considered for a premium roguelike launch?" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json

```

#### Optional reviewer mini-flow: opt-in local project persistence

Use this path only when you want to inspect the shipped C2 CLI persistence
surface. A completed `custom` run is saved only when both `--save-project` and
`--project-storage-root <path>` are supplied:

```powershell
python -m game_market_intel.cli custom --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json --save-project --project-storage-root .gmi-projects
python -m game_market_intel.cli projects list --project-storage-root .gmi-projects
python -m game_market_intel.cli projects show <project_id> --project-storage-root .gmi-projects
python -m game_market_intel.cli projects delete <project_id> --project-storage-root .gmi-projects
```

`projects list` returns the saved `project_id`; substitute that value in the
`show` and `delete` commands. The project persistence commands store
display-safe project/run metadata, user-supplied context, and reference-only
input metadata under the explicit local storage root. They do not copy raw input
files, retain generated Markdown or JSON snapshots, alter public Markdown or
JSON exports, load/rerun projects, provide Streamlit persistence, or provide
full project management.

### Custom upload format

Each upload is limited to 1 MiB. Optional project context fields are limited to
500 characters each. Use semicolons inside the custom `--platforms` value or the
Streamlit platforms field. Streamlit **Custom upload** mode includes starter
template downloads at
`data/templates/competitors_template.csv`,
`data/templates/player_feedback_template.txt`, and
`data/templates/player_feedback_template.csv`; they are format helpers only.

The competitor CSV keeps the existing required columns:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url
```

It may also include optional `source_type` metadata:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url,source_type
```

`source_type` is optional source metadata. It is preserved on normalized
competitor evidence and in the Source register, but it is not a citation ID,
source scoring, diagnostics, or an observed market fact by itself. Use
semicolons inside `platforms` and `differentiators`. Each non-empty
player-feedback TXT line must use:

```text
<source label><TAB><feedback>
```

Player-feedback CSV may be used when manually collected excerpts have source
metadata:

```text
source_label,source_url,source_type,feedback
```

`source_label` and `feedback` are required. Feedback `source_url` and
`source_type` are optional metadata, not evidence IDs, source scoring,
diagnostics, or observed market facts by themselves.

When optional project context fields are omitted, existing `GameInput` fields
store the explicit value `Not supplied by custom upload`. The Markdown report
shows those fields in a `Project context (user-supplied)` section so they are
read as scoping context, not observed market facts. Valid feedback that does not
match the current fixed English keyword rules returns an actionable no-theme
message. Opportunity/risk, recommendation-candidate, and executive-snapshot
analysis returns only supported findings and may be empty if no deterministic
rule is supported by the supplied evidence.

## Provider modes

| Mode | Default | Credentials | Network | Purpose |
| --- | --- | --- | --- | --- |
| Mock | Yes | None | None | Deterministic, reproducible portfolio demo and offline tests |
| OpenAI | No | API key and model | Provider call only | Optional competitor summary over the same bounded inputs |

No configuration is required for the default mock demo. To manually enable the
OpenAI provider, copy the example configuration:

```powershell
Copy-Item .env.example .env
```

Set local values in `.env`:

```dotenv
GMI_PROVIDER=openai
OPENAI_API_KEY=
OPENAI_MODEL=
```

OpenAI mode must be selected explicitly. Missing configuration produces an
actionable error and never silently falls back to mock. The adapter summarizes
only the supplied competitor records; it does not browse or collect live data.
Player-feedback themes, opportunities/risks, recommendation candidates, and the
executive snapshot remain deterministic in both provider modes. Never commit
`.env` or include credentials in screenshots, reports, or JSON exports.

## Evidence and output contracts

Every generated competitor claim must resolve to a normalized `cmp-*` record.
Every feedback theme must resolve to at least one `fb-*` record. Every
competitor comparison matrix row is derived from a normalized competitor record
and displays that record's `cmp-*` evidence ID. Every opportunity/risk item,
recommendation candidate, and executive snapshot item must resolve to at least
one normalized `cmp-*` or `fb-*` evidence ID. Unknown evidence IDs fail at the
application-service boundary instead of appearing in the report or JSON export.

The JSON export uses schema version `3c.3` and contains normalized inputs,
including the target-game project context fields, optional competitor and
player-feedback source metadata, competitor summary, player-feedback themes,
opportunities and risks, recommendation candidates, structured `analysis_trace`,
structured `executive_snapshot`, structured `evidence_audit`, structured
`source_register`, safe provider metadata, generation timestamp, and rendered
Markdown. The `analysis_trace` field contains safe reproducibility metadata
already shown in the Markdown Analysis trace, including provider/model, prompt
version, deterministic analyzer versions, and generation timestamp; it is not
evidence and is not part of `evidence_audit`. The `executive_snapshot` field is
deterministically derived from already validated analysis outputs and
supporting evidence; it does not use project context as evidence or introduce
new market facts. The `evidence_audit` field is a citation coverage map derived
from already validated matrix rows and analysis outputs; it adds no new claims
and is not input quality scoring, upload diagnostics, or dataset readiness
scoring. The `source_register` field is derived from supplied source metadata on
normalized competitor and feedback evidence records; it answers which supplied
sources contributed `cmp-*` or `fb-*` records and is not source credibility
scoring, source ranking, upload diagnostics, validation scoring, or dataset
readiness assessment. The schema has no credential or secret fields.

## Quality checks

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
```

Tests do not call live model or data-provider APIs. OpenAI behavior is covered
with fake clients and structured-output fixtures.

## Scope and limitations

The bundled Hades sample and Trails JRPG remake example pack are illustrative
offline inputs, and custom uploads remain bounded user-supplied datasets; none
should be treated as live research or statistically representative market
research. Player themes use fixed English keyword rules and should be
read as reproducible analysis signals, not market measurements. Opportunity/risk
findings, recommendation candidates, and the executive snapshot are bounded
deterministic analysis/inference; they are not GTM strategy, localization
advice, market sizing, guaranteed business recommendations, or representative
market claims. The evidence audit is a citation coverage map, not input quality
scoring, upload diagnostics, or dataset readiness scoring. The source register
is supplied-source metadata grouping, not source credibility scoring, source
ranking, upload diagnostics, validation scoring, or dataset readiness
assessment. The custom upload templates are starter-format helpers only, not
validation reports or dataset quality assessment.

The current user-facing runtime intentionally excludes LangGraph, LangChain,
LlamaIndex, vector databases, FastAPI, Docker, live scraping, crawler execution,
source adapters, source freshness tracking, input quality scoring, full strategy
recommendations, GTM strategy, localization advice, market sizing, production
deployment, project save/load UX, background jobs, and multi-user
authentication. Those are not current runtime capabilities. The Phase 4B-B1
storage foundation and Phase 4B-B2 project persistence service facade remain the
internal infrastructure behind the Phase 4B-C2 CLI-only opt-in persistence
commands. Phase 4B-C2 does not add Streamlit project management, project
load/rerun behavior, durable generated snapshot management, copied raw inputs,
backend/API behavior, report changes, or JSON/schema changes. Broader
capabilities may be considered only as future roadmap directions after separate
planning, architecture, and compliance boundary work.
The manual research packet format contract is a planning/template document for
human-prepared inputs; it does not add packet import, parsing, validation
scoring, upload diagnostics, dataset readiness scoring, or schema changes.
The manual research packet workflow is a planning/workflow artifact for human
review and conversion into current runtime inputs; it does not add packet
import, parsing, validation, scoring, diagnostics, source adapters, report
changes, JSON/schema changes, or live collection.
The manual research packet showcase is a planning/showcase artifact for
reviewers; it does not add packet import, parsing, validation, scoring,
diagnostics, report changes, JSON/schema changes, Streamlit packet support, CLI
packet commands, source adapters, or live collection.
The Phase 4-A0 data source strategy is planning-only context for future source
categories, collection modes, lifecycle, and connector contract prerequisites;
it does not add crawler execution, source connectors, URL fetching/validation,
source freshness tracking, source scoring, persistence, backend/API, production
deployment, report changes, JSON/schema changes, or runtime behavior.
The Phase 4A-A1 source connector contract and collection policy is
planning-only context for future connector/review fields, source collection
policy principles, allowed collection mode categories, human review states,
exclusion states, and evidence mapping policy; it does not add crawler
execution, source adapters/connectors, URL fetching/validation, source
freshness tracking, source scoring, diagnostics, persistence, backend/API,
deployment, report changes, JSON/schema changes, or runtime behavior.
The Phase 4A-A2 source connector readiness checklist is planning/review-only
context for future source-family feasibility and connector approval gates; it
does not add source connectors, crawler execution, URL fetching, URL
validation, source freshness tracking, source scoring, diagnostics, report
changes, JSON/schema changes, provider changes, analyzer changes, or runtime
behavior.
The Phase 4A-A3 Steam / store page source family feasibility document is
planning-only context for evaluating a future source family; it does not add
Steam support, source connectors, crawler execution, Steam API integration, URL
fetching, URL validation, source freshness tracking, source scoring, report
changes, JSON/schema changes, provider changes, analyzer changes, or runtime
behavior.
The Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility
document is planning-only context for evaluating SteamDB and other third-party /
Steam-derived source candidates; it does not add SteamDB support, third-party
source support, source connectors, crawler execution, URL fetching, URL
validation, source freshness tracking, source scoring, report changes,
JSON/schema changes, provider changes, analyzer changes, or runtime behavior.
The Phase 4A-A5 source compliance casebook and source-family feasibility
template is planning-only context for reusable source-family decision patterns
and future feasibility-document structure; it does not add source collection,
source connectors, crawler execution, API integration, URL fetching, URL
validation, source freshness tracking, source scoring, diagnostics, report
changes, JSON/schema changes, provider changes, analyzer changes,
runtime/upload templates, or runtime behavior.
The Phase 4A-A6 official Steam API / SteamKit source family feasibility
document is planning-only context for evaluating official Steam API candidates
and SteamKit-style SDK/network-interoperability candidates; it does not add
official Steam API support, SteamKit support, API keys, SDK dependencies, source
connectors, network behavior, URL fetching, URL validation, source freshness
tracking, source scoring, diagnostics, report changes, JSON/schema changes,
provider changes, analyzer changes, or runtime behavior.
The Phase 4B-A2 local project persistence planning document is planning-only
context for future local single-user persistence boundaries; by itself it does
not add Streamlit/CLI project persistence, project save/load behavior, project
management UX, report changes, JSON/schema changes, provider changes, analyzer
changes, or backend/API behavior.
The Phase 4B-A3 local persistence implementation readiness checklist is
planning-only context for local storage design review; by itself it does not add
Streamlit/CLI project persistence, project save/load behavior, project
management UX, report changes, JSON/schema changes, provider changes, analyzer
changes, or backend/API behavior.
The Phase 4B-A4 local persistence storage design decision is planning-only
context for the reference-only filesystem JSON candidate that Phase 4B-B1 now
implements as a minimal internal storage foundation. Phase 4B-B2 adds only a
thin internal project persistence service facade over that foundation, and Phase
4B-C2 uses it only for CLI opt-in custom-run metadata and `projects`
list/show/delete. These slices do not add Streamlit project management, project
load/rerun UX, copied raw inputs, generated snapshots, report changes,
JSON/schema changes, provider changes, or analyzer changes.
The Phase 4B-C0 local project persistence UX contract is planning-only context
for user-facing Streamlit or CLI persistence exposure over the internal B1/B2
foundation. Phase 4B-C2 implements only the narrow CLI subset for explicit
custom-run saving and `projects` list/show/delete. It does not add Streamlit
persistence, project load/rerun UX, durable generated snapshot management,
copied raw inputs, report changes, JSON/schema changes, backend/API behavior,
provider changes, analyzer changes, or broader runtime behavior.
The Phase 4B-D0 post-C3 persistence/productization decision checkpoint is
planning/checkpoint context after C2/C3. It does not add runtime behavior and
does not approve Streamlit persistence, CLI load/rerun, backend/API behavior,
source connectors, deployment, or schema changes.
The Phase 3 acceptance framework is also planning/review-only; it does not add
runtime scoring, diagnostics, report output, provider behavior, analyzer
behavior, or JSON schema changes.
