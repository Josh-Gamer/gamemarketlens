# Phase 2B Architecture

## Current system

The Game Market Intelligence Agent is a small Python modular monolith. Its
current runnable path analyzes bundled Hades sample data and presents the
result in Streamlit. Phase 2C changes the public documentation only; the
runtime architecture remains the Phase 2B implementation described here.

The design favors a short, explicit pipeline over a general agent framework.
The main engineering goals are traceability, offline reproducibility, typed
boundaries, and clear failure behavior.

## Runtime workflow

```mermaid
flowchart TD
    UI["Streamlit UI"] --> SVC["run_sample_analysis application service"]
    SAMPLE["Bundled CSV and TXT sample"] --> LOAD["Load and validate"]
    LOAD --> NORM["Normalize records and assign cmp-* / fb-* IDs"]
    NORM --> SVC
    SVC --> FACTORY["Provider factory"]
    SETTINGS["Typed environment settings"] --> FACTORY
    FACTORY -->|default| MOCK["Deterministic mock provider"]
    FACTORY -->|explicit configuration| OPENAI["OpenAI competitor-summary provider"]
    MOCK --> SUMMARY["Structured competitor summary"]
    OPENAI --> SUMMARY
    SUMMARY --> CVALID["Validate cmp-* citations"]
    SVC --> FEEDBACK["Deterministic feedback theme analysis"]
    FEEDBACK --> FVALID["Validate fb-* citations"]
    CVALID --> REPORT["Markdown report renderer"]
    FVALID --> REPORT
    CVALID --> JSON["Validated JSON export 2b.1"]
    FVALID --> JSON
    REPORT --> UI
    JSON --> UI
```

## Execution sequence

1. The user selects **Run sample analysis** in Streamlit.
2. `run_sample_analysis()` loads the bundled competitor CSV and
   player-feedback TXT files.
3. Deterministic normalization builds a typed project and stable evidence IDs.
4. Typed settings select the competitor-summary provider. With no `.env` or
   provider variables, the factory selects mock mode.
5. The selected provider returns a structured competitor summary whose claims
   cite `cmp-*` evidence IDs.
6. A deterministic rule-based analyzer derives player-feedback themes and
   cites `fb-*` evidence IDs.
7. The application service rejects citations that do not resolve to normalized
   input records.
8. The validated result is rendered as cited Markdown and serialized through
   the JSON `2b.1` export contract.
9. Streamlit displays the analysis, normalized evidence, and two download
   controls.

## Module responsibilities

| Area | Current responsibility |
| --- | --- |
| `ingestion/` | Load the bundled sample and normalize stable evidence records |
| `models.py` | Define domain, provider-output, result, and export schemas |
| `llm/` | Define the provider protocol, mock provider, factory, OpenAI adapter, and versioned prompt |
| `analysis/feedback.py` | Produce deterministic feedback themes from bounded sample text |
| `analysis/report.py` | Render cited Markdown from validated domain objects |
| `analysis/export.py` | Build the explicit schema-versioned JSON export |
| `services/analysis.py` | Orchestrate the use case and enforce citation validation |
| `ui/streamlit_app.py` | Trigger the service and display or download results |

Domain and analysis modules do not import Streamlit. The UI is a delivery layer
over the application service rather than a second implementation of the
workflow.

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

Imported content is treated as untrusted data in the versioned OpenAI prompt.
The adapter requests structured output validated by Pydantic before the result
crosses the provider boundary.

## Traceability and output safety

Normalization assigns stable `cmp-*` IDs to competitors and `fb-*` IDs to
feedback records. Provider claims and feedback themes retain those IDs so each
report statement can be traced to the evidence register.

The report explicitly distinguishes supplied records from analysis/inference.
The export schema stores safe provider metadata: provider, model, prompt
version, and offline/online mode. It does not define fields for API keys,
tokens, or `.env` contents, and the exporter does not read environment
variables.

## Offline verification boundary

Core ingestion, normalization, evidence mapping, report rendering, export, and
provider selection are tested without network access. The OpenAI adapter uses
fake clients in tests. A Streamlit smoke test exercises the default mock UI and
its two download controls.

## Explicit non-goals

The current implementation does not include custom project creation, custom
file upload, local project persistence, a CLI, recommendations, localization,
live scraping, a vector database, LangGraph, FastAPI, Docker, background jobs,
multi-user authentication, or production deployment. Some appear in earlier
MVP planning material, but they are not current runtime capabilities.
