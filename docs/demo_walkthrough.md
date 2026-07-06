# Portfolio demo walkthrough

## Who this walkthrough is for

Use this guide when a GitHub reviewer or interviewer has 5-8 minutes to
understand the current offline portfolio demo. It is a review path for the
current offline demo behavior; `v0.5-portfolio-demo` remains the latest tagged portfolio-ready release, not a new runtime capability.

## What the reviewer should notice first

- The README positions the project as an evidence-backed game-market analysis
  MVP, not a generic chatbot.
- The Streamlit screenshot shows the default offline demo surface and the
  generated analysis sections.
- The app runs in deterministic `mock` mode by default, without credentials,
  live scraping, or external data collection.
- Report claims, recommendation candidates, and executive snapshot items trace
  back to normalized `cmp-*` and `fb-*` evidence IDs.
- Markdown and JSON exports are designed for inspection and reproducibility.

## 5-8 minute GitHub review path

1. Start with the [README](../README.md) to understand the product positioning,
   current demo paths, provider modes, output contract, and explicit
   limitations.
2. Open the Streamlit screenshot:
   [docs/assets/streamlit-demo.png](assets/streamlit-demo.png).
3. Skim the [sample Markdown report](sample_report.md), focusing on the
   Analysis trace, Scope and limitations, Executive snapshot, Recommendation
   candidates, Evidence audit, Source register, and Evidence register sections.
4. Check [docs/architecture.md](architecture.md) for the thin Streamlit/CLI
   delivery layers over one shared analysis service.
5. Use the CLI commands below to confirm the named Hades and Trails example
   packs can be reproduced from the same service path.
6. Optional planning context: review the
   [manual research packet format contract](research_packet_format.md) to see
   how future human-prepared source notes could map to the current competitor
   CSV and feedback TXT/CSV workflow. This is not part of the current demo path
   and does not add packet import in Streamlit or CLI.
7. Optional planning context: review the
   [manual research packet workflow](research_packet_workflow.md) to see the
   human process from manually gathered research material to packet review,
   conversion into current inputs, source register / evidence audit review, and
   report acceptance review. This is not part of the 5-8 minute demo path and
   does not add packet import, validation, diagnostics, scoring, report output
   changes, or JSON schema changes.
8. Optional planning/showcase context: review the
   [manual research packet showcase](manual_research_packet_showcase.md) to see
   the reviewer-facing closure from human-prepared packet to current inputs and
   output review. This is not part of the 5-8 minute core demo path and does not
   add packet import, parsing, validation, diagnostics, scoring, report output
   changes, JSON schema changes, Streamlit packet support, or CLI packet
   commands.
9. Optional planning context: review the
   [source intake planning index](source_intake_planning_index.md) as the
   compact overview when ChatGPT Project Sources budget is limited, then use
   the detailed deep-dive references as needed:
   [Phase 4-A0 data source strategy](phase4_data_source_strategy.md),
   [Phase 4A-A1 source connector contract and collection policy](source_connector_contract.md),
   [Phase 4A-A2 source connector readiness checklist](source_connector_readiness_checklist.md),
   [Phase 4A-A3 Steam / store page source family feasibility](source_family_steam_store_feasibility.md),
   [Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility](source_family_steamdb_third_party_feasibility.md),
   [Phase 4A-A5 source compliance casebook and source-family feasibility template](source_compliance_casebook.md),
   [Phase 4A-A6 official Steam API / SteamKit source family feasibility](source_family_steam_official_api_steamkit_feasibility.md),
   [Phase 4B-A0 productionization architecture boundary](productionization_architecture_boundary.md),
   [Phase 4B-A2 local project persistence planning](local_project_persistence_planning.md),
   [Phase 4B-A3 local persistence implementation readiness checklist](local_persistence_implementation_readiness_checklist.md),
   and [Phase 4B-A4 local persistence storage design decision](local_persistence_storage_design_decision.md)
   for future source-intake planning, review gates, Steam / store feasibility,
   derived third-party Steam source feasibility, reusable source decision
   patterns, future feasibility-template context, official API / SDK feasibility
   context, future productionization boundaries, future local single-user
   persistence boundaries, future local storage design readiness, and the
   recommended first future storage shape. These are not part of the
   current demo path and do not add crawler execution, source connectors,
   SteamDB support, third-party source support, official Steam API support,
   SteamKit support, API key handling, SDK dependencies, network behavior, Steam
   API integration, URL fetching, URL validation, source freshness tracking,
   scoring, diagnostics, persistence, backend/API behavior, deployment, report
   changes, or JSON/schema changes. The source intake planning index is a
   compact entry point for those docs; it is not a replacement for the detailed
   source-family references.
10. Optional planning context: review the
   [Phase 3 acceptance framework](phase3_acceptance_framework.md) to see the
   reviewer checklist for future slices. This is not part of the current demo
   path and does not add runtime scoring, diagnostics, report output changes, or
   JSON schema changes. Phase 3C-A1 is the separate runtime slice that adds
   feedback CSV source metadata support; Phase 3C-A2 adds the current source
   register over normalized evidence source metadata; Phase 3C-A4 adds optional
   competitor `source_type` metadata parity for that register.

## Streamlit demo path

From the repository root, after installing the project dependencies, run:

```powershell
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Keep **Example pack** selected and run the default **Hades bundled sample**.
This is the fastest path to the portfolio demo: it shows the executive
snapshot, competitor comparison matrix, cited competitor summary, deterministic
feedback themes, opportunities/risks, recommendation candidates, evidence
audit, source register, normalized evidence, and Markdown/JSON downloads.

Then switch the example selector to **Trails in the Sky 1st Chapter offline
example pack**. This demonstrates that the same offline pipeline can run a
second checked-in example without manual upload fields. Treat the Trails pack
as illustrative supplied data, not live research or representative market data.

Finally, switch to **Custom upload** mode. Notice the title/context fields,
competitor CSV upload, player-feedback TXT/CSV upload, and starter template
downloads for all supported custom formats. The templates are starter-format
helpers only; they are not upload diagnostics, validation scoring, or dataset
readiness reports.

## CLI demo path

Named example-pack commands mirror the Streamlit examples:

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli examples run trails-first-chapter --markdown-out trails-first-chapter-report.md --json-out trails-first-chapter-report.json
```

Backward-compatible explicit commands remain available for reviewers who want
to see the older sample/custom paths:

```powershell
python -m game_market_intel.cli sample --markdown-out sample-report.md --json-out sample-report.json
python -m game_market_intel.cli custom --title "Custom Hades" --target-market "North America" --platforms "PC; Nintendo Switch; PlayStation; Xbox" --genre "Action roguelike" --audience "Players interested in replayable combat and narrative progression" --business-question "What positioning signals and risks should be considered for a premium roguelike launch?" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json
```

## Optional advanced CLI persistence path

This path is outside the core 5-8 minute demo. Use it only when a reviewer wants
to inspect the C2/C3 CLI persistence surface after seeing the normal CLI report
export path:

```powershell
python -m game_market_intel.cli custom --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json --save-project --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects list --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects show <project_id> --project-storage-root .gmi-projects-demo
python -m game_market_intel.cli projects delete <project_id> --project-storage-root .gmi-projects-demo
```

The reviewer should notice that persistence is CLI-only, explicit opt-in, and
local to the supplied storage root. Records retain display-safe metadata,
user-supplied context, and reference-only input metadata; they do not copy raw
input files or retain generated Markdown/JSON snapshots. Public Markdown and
JSON exports remain isolated. This path does not add Streamlit save/load, CLI
load/rerun, full project management, backend/API behavior, source connectors,
deployment, or JSON/schema changes.

## What the Markdown report demonstrates

The Markdown report is the human-readable brief. It shows supplied project
context separately from analysis, records dataset size and limitations, labels
themes and findings as `analysis/inference`, and keeps evidence visible through
citations, a source register, and an evidence register.

The executive snapshot and recommendation candidates are bounded
analysis/inference outputs derived from already validated findings and evidence.
They are not GTM strategy, localization advice, market sizing, launch guidance,
revenue forecasting, or guaranteed business recommendations.

## What the JSON export demonstrates

The JSON export uses schema version `3c.3`. It includes normalized inputs,
safe provider metadata, rendered Markdown, recommendation candidates,
structured `analysis_trace`, structured `executive_snapshot`, structured
`evidence_audit`, structured `source_register`, and optional
competitor/feedback source metadata in normalized inputs.

`analysis_trace` is safe reproducibility metadata, not evidence.
`executive_snapshot` is deterministic analysis/inference from already validated
outputs. `evidence_audit` is a citation coverage map; it is not input quality
scoring, upload diagnostics, validation scoring, or dataset readiness scoring.
`source_register` groups supplied source metadata for normalized evidence rows;
it is not source credibility scoring, source ranking, upload diagnostics,
validation scoring, or dataset readiness assessment. The export contract does
not include credential or secret fields.

## How to explain the trust model

The project uses small, supplied datasets and assigns stable evidence IDs during
normalization. The service validates citations before rendering Markdown or
exporting JSON, so unresolved `cmp-*` or `fb-*` references fail instead of
appearing in the report.

Mock mode is deterministic and offline by default. The optional OpenAI provider
is explicitly configured and limited to the competitor-summary boundary; it does
not browse, scrape, or generate player themes, opportunities/risks,
recommendation candidates, or the executive snapshot.

## What this project intentionally does not do

The manual research packet format contract is optional reviewer reading for
Phase 3 planning. It does not change the current Streamlit or CLI demo path and
does not add input quality scoring, upload diagnostics, validation scoring, or
dataset readiness scoring.

The manual research packet workflow is optional post-demo product-direction
context. It explains human review and conversion before current runtime inputs;
it is not part of the current 5-8 minute demo path and does not add packet
import, parsing, validation, scoring, diagnostics, Streamlit packet support, CLI
packet support, report changes, JSON/schema changes, source adapters, or live
collection.

The manual research packet showcase is optional planning/showcase context. It
shows a reviewer-facing closure from human-prepared packet to converted current
inputs, current runtime output, and report acceptance review; it is not part of
the current 5-8 minute demo path and does not add packet import, parsing,
validation, scoring, diagnostics, Streamlit packet support, CLI packet commands,
report changes, JSON/schema changes, source adapters, or live collection.

The Phase 4-A0 data source strategy, Phase 4A-A1 source connector contract
and collection policy, Phase 4A-A2 source connector readiness checklist,
Phase 4A-A3 Steam / store page source family feasibility document, Phase
4A-A4 SteamDB / third-party Steam-derived source family feasibility document,
Phase 4A-A5 source compliance casebook / source-family feasibility template,
Phase 4A-A6 official Steam API / SteamKit source family feasibility document,
Phase 4B-D1 source intake planning index / Sources budget policy document,
Phase 4B-A0 productionization architecture boundary document, Phase 4B-A2
local project persistence planning document, Phase 4B-A3 local persistence
implementation readiness checklist, and Phase 4B-A4 local persistence storage
design decision are optional planning/review context. Phase 4B-B1 adds an
internal reference-only storage foundation, Phase 4B-B2 adds only an internal
project persistence service facade over that foundation, and Phase 4B-C2 adds
only CLI-first opt-in custom-run persistence plus `projects` list/show/delete.
These do not change the Streamlit demo path or add Steam support, SteamDB
support, third-party source support, official Steam API support, SteamKit
support, API key handling, SDK dependencies, network behavior, source
connectors, crawler execution, Steam API integration, URL fetching, URL
validation, source freshness tracking, source scoring, diagnostics, Streamlit
project persistence, SQLite, project load/rerun behavior, backend/API behavior,
deployment, report output, or JSON/schema behavior.

The Phase 3 acceptance framework is also optional planning context. It does not
change the current demo path and does not add acceptance scoring, diagnostics,
packet validation, provider behavior, analyzer behavior, report output, or JSON
schema behavior.

The current demo does not include LangGraph, LangChain, LlamaIndex, a vector
database, FastAPI, Docker, live scraping, production deployment, multi-user
auth, background jobs, Streamlit project persistence, CLI project load/rerun,
full project management, copied raw inputs, generated snapshots, input quality
scoring, upload diagnostics, dataset readiness scoring, GTM strategy,
localization advice, market sizing, full strategy recommendations, launch
guidance, or revenue forecasting.

## Interview talking points

- The product value is the scoped workflow: bounded game-market inputs become
  an inspectable brief with evidence, limitations, and exports.
- The engineering value is the explicit pipeline: typed contracts, provider
  boundary, citation validation, deterministic analyzers, and offline tests.
- The demo is intentionally reproducible: reviewers can run Hades or Trails
  from Streamlit or CLI without credentials.
- The main trade-off is deliberate simplicity. The project validates the
  portfolio workflow before adding heavier frameworks, scraping, persistence,
  or production infrastructure.
- Describe the work as AI-assisted development: Codex accelerated iteration,
  while product direction, scope, acceptance criteria, review, testing, and
  delivery decisions were developer-owned.

## Verification commands

Use the standard project quality gate before release follow-through:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
git diff --check
```

Manual review checks:

- README links to this walkthrough with `docs/demo_walkthrough.md`.
- Walkthrough CLI commands match the README CLI usage.
- The walkthrough does not imply live scraping, market sizing, GTM strategy,
  localization advice, production deployment, Streamlit project persistence,
  CLI project load/rerun, generated snapshot retention, copied raw input
  retention, upload diagnostics, or dataset readiness scoring.
- The optional CLI persistence path requires both `--save-project` and
  `--project-storage-root <path>`, uses `projects list/show/delete` only over
  that explicit root, and does not imply Streamlit persistence, project
  load/rerun, copied raw inputs, generated snapshots, backend/API behavior, or
  schema changes.
- The research packet format contract is described as planning/template-only,
  not as current packet import or runtime behavior.
- `PROJECT_HANDOFF.md` and `AGENTS.md` do not claim Phase 4B-D2 commit, merge,
  push, or tag completion before those actions happen.
