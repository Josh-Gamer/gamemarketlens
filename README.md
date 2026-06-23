# Game Market Intelligence Agent

A small, traceable MVP that turns bounded game-market inputs into an
evidence-backed brief. Phase 2B keeps the deterministic mock provider as the
default, adds an optional configured OpenAI provider for competitor analysis,
derives rule-based player feedback themes, and exports Markdown plus JSON.
The default workflow performs no network calls and requires no `.env` file or
API credentials.

## Demo

The bundled demo analyzes **Hades** against two adjacent action roguelikes and
four synthetic player-feedback records.

![Streamlit demo](docs/assets/streamlit-demo.png)

- [Sample Markdown report](docs/sample_report.md)
- Deterministic player feedback themes with valid `fb-*` citations
- Theme and sentiment labels explicitly marked as analysis/inference
- Markdown and schema-versioned JSON downloads
- Offline mock provider remains the default
- No API key, live scraping, or external network call in the default mode

## Run locally

Requires Python 3.12 or 3.13.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Then select **Run sample analysis**. The app shows the cited competitor
summary, deterministic player feedback themes, normalized evidence, and both
download options.

## Optional OpenAI provider

No provider configuration is required for the default mock demo. To manually
enable OpenAI, copy the example configuration:

```powershell
Copy-Item .env.example .env
```

Set these local values in `.env`:

```dotenv
GMI_PROVIDER=openai
OPENAI_API_KEY=
OPENAI_MODEL=
```

Provide the API key and a structured-output-capable model available to the
account, then run Streamlit and select **Run sample analysis**. If OpenAI is
selected without a key or model, the app returns an actionable configuration
error; it does not silently fall back to mock.

This is an optional manual smoke test only. Automated tests use fake clients
and never call the OpenAI API. Never commit `.env`, include its values in
screenshots, or paste credentials into reports or exported JSON.

## JSON export

The Phase 2B JSON download uses schema version `2b.1`. It keeps the Phase 2A
shape while expanding validated provider metadata for mock/offline and
OpenAI/online modes. It includes:

- `schema_version`
- normalized inputs
- competitor summary
- player feedback themes
- provider metadata
- generation timestamp
- rendered Markdown content

The exporter does not read environment variables and has no fields for API
keys or secrets.

## Quality checks

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
```

## Phase 2B boundaries

Player themes use fixed English keyword rules over a small illustrative input
set. They are reproducible analysis signals, not statistically representative
observations.

Phase 2B intentionally excludes LangGraph, LangChain, LlamaIndex, vector
databases, FastAPI, Docker, live scraping, the CLI, recommendations,
localization, production deployment, background jobs, and multi-user
authentication.
