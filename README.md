# Game Market Intelligence Agent

A small, traceable MVP for turning supplied game-market inputs into an
evidence-backed brief. The first vertical slice loads bundled competitor and
player-feedback samples, assigns stable evidence IDs, generates a deterministic
mock competitor summary, and renders an exportable Markdown report in
Streamlit. It performs no network calls and needs no API credentials.

## Demo

The current MVP runs fully offline with bundled sample data. It analyzes **Hades** against comparable action roguelike titles, normalizes competitor and player-feedback inputs into stable evidence IDs, and generates a cited Markdown brief through a mock LLM provider.

![Streamlit demo](docs/assets/streamlit-demo.png)

- [Sample Markdown report](docs/sample_report.md)
- No API key required
- No live scraping or external network calls
- Validated with ruff, mypy, and pytest

## Run locally

Requires Python 3.12 or 3.13.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
streamlit run src/game_market_intel/ui/streamlit_app.py
```

Then use **Run sample analysis**. The app shows the normalized evidence,
generated summary, and a Markdown download button.

## Quality checks

```powershell
ruff format --check .
ruff check .
mypy
pytest
```

## Current scope

This slice intentionally excludes live collection, external LLMs, persistence,
JSON export, the CLI, player-theme analysis, recommendations, and localization.
See `AGENTS.md` for the approved MVP boundaries and implementation sequence.
