# Game Market Intelligence Agent

A small, traceable game-market analysis MVP that turns bounded sample inputs
into an evidence-backed brief. It is designed as a portfolio project for AI
product and game-market roles, with emphasis on explainable workflow design,
validated outputs, and practical delivery rather than chatbot-style
conversation.

The application runs without credentials in deterministic mock mode by
default. Phase 2B also provides an optional, explicitly configured OpenAI
provider for the competitor-summary step. No live research, scraping, or
external data collection is performed.

## Demo

The bundled demo analyzes **Hades** against two adjacent action roguelikes and
four synthetic player-feedback records.
Phase 2D also accepts a bounded custom competitor CSV and player-feedback TXT
through the same validated pipeline.

![Streamlit demo](docs/assets/streamlit-demo.png)

- [Read the sample Markdown report](docs/sample_report.md)
- [Review the Phase 2B architecture](docs/architecture.md)
- [See the short interview positioning note](docs/project-positioning.md)

## What the current application does

- Runs either the bundled Hades sample or a custom uploaded input set.
- Accepts a project/game title, competitor CSV, and player-feedback TXT for
  custom analysis.
- Normalizes the records and assigns stable `cmp-*` and `fb-*` evidence IDs.
- Produces a cited competitor summary through a provider interface.
- Uses deterministic keyword rules to derive player-feedback themes.
- Labels themes and sentiment as `analysis/inference`, not observed facts.
- Validates citations before rendering or exporting results.
- Displays the result in Streamlit and exports Markdown plus schema-versioned
  JSON (`2b.1`).
- Keeps automated tests offline, including fake-client tests for the optional
  OpenAI adapter.

The UI does not provide project persistence, full project management, or a
CLI.

## Workflow

```text
Bundled sample CSV/TXT
        or
Custom title + uploaded CSV/TXT
    -> shared load and validation boundary
    -> normalize into stable cmp-* / fb-* evidence IDs
    -> shared competitor summary provider
         -> deterministic mock (default)
         -> OpenAI (optional, explicitly configured)
    -> validate competitor citations
    -> deterministic player-feedback theme analysis
    -> validate feedback citations
    -> render cited Markdown and validated JSON 2b.1
    -> Streamlit review and download
```

This structure keeps the delivery layer thin and makes the analysis service,
provider boundary, evidence validation, and export contracts testable without
Streamlit or network access.

## Run locally

Requires Python 3.12 or 3.13.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Keep **Bundled sample** selected and choose **Run sample analysis** for the
existing Hades demo. Select **Custom upload** to provide a title and two UTF-8
files. Both modes show the cited competitor summary, deterministic
player-feedback themes, normalized evidence, and Markdown and JSON downloads.

### Custom upload format

Each upload is limited to 1 MiB.

The competitor CSV uses the existing required columns:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url
```

Use semicolons inside `platforms` and `differentiators`. Each non-empty
player-feedback TXT line must use:

```text
<source label><TAB><feedback>
```

Only the title is collected for the target game. Other required `GameInput`
fields are stored with the explicit value `Not supplied by custom upload`;
they are not presented as market facts. Valid feedback that does not match the
current fixed English keyword rules returns an actionable no-theme message.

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
Never commit `.env` or include credentials in screenshots, reports, or JSON
exports.

## Evidence and output contracts

Every generated competitor claim must resolve to a normalized `cmp-*` record.
Every feedback theme must resolve to at least one `fb-*` record. Unknown
evidence IDs fail at the application-service boundary instead of appearing in
the report.

The JSON export uses schema version `2b.1` and contains normalized inputs,
competitor summary, player-feedback themes, safe provider metadata, generation
timestamp, and rendered Markdown. Its explicit schema has no credential or
secret fields.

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

The bundled inputs are illustrative, and custom uploads remain bounded
user-supplied datasets; neither should be treated as statistically representative.
Player themes use fixed English keyword rules and should be read as reproducible
analysis signals, not market measurements.

The current project intentionally excludes LangGraph, LangChain, LlamaIndex,
vector databases, FastAPI, Docker, live scraping, a CLI, recommendations,
localization, production deployment, background jobs, and multi-user
authentication. Those are not implied by the repository name or the longer-term
MVP planning notes.
