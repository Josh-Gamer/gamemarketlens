# Game Market Intelligence Agent

A small, traceable MVP that turns bounded game-market inputs into an
evidence-backed brief. Phase 2A runs fully offline: it assigns stable evidence
IDs, uses the default deterministic mock provider for competitor analysis,
derives rule-based player feedback themes, and exports Markdown plus JSON. It
performs no network calls and requires no `.env` file or API credentials.

## Demo

The bundled demo analyzes **Hades** against two adjacent action roguelikes and
four synthetic player-feedback records.

![Streamlit demo](docs/assets/streamlit-demo.png)

- [Sample Markdown report](docs/sample_report.md)
- Deterministic player feedback themes with valid `fb-*` citations
- Theme and sentiment labels explicitly marked as analysis/inference
- Markdown and schema-versioned JSON downloads
- Offline mock provider remains the default
- No API key, live scraping, or external network call

## Run locally

Requires Python 3.12 or 3.13.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
streamlit run src/game_market_intel/ui/streamlit_app.py
```

Then select **Run sample analysis**. The app shows the cited competitor
summary, deterministic player feedback themes, normalized evidence, and both
download options.

## JSON export

The JSON download is built from an explicit validated contract and includes:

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
ruff format --check .
ruff check .
mypy src
pytest
```

## Phase 2A boundaries

Player themes use fixed English keyword rules over a small illustrative input
set. They are reproducible analysis signals, not statistically representative
observations.

Phase 2A intentionally excludes real OpenAI calls, LangGraph, LangChain,
LlamaIndex, vector databases, FastAPI, Docker, live scraping, the CLI,
recommendations, localization, and production deployment.