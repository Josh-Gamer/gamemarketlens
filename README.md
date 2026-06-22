# Game Market Intelligence Agent

A small, traceable MVP for turning supplied game-market inputs into an
evidence-backed brief. The first vertical slice loads bundled competitor and
player-feedback samples, assigns stable evidence IDs, generates a deterministic
mock competitor summary, and renders an exportable Markdown report in
Streamlit. It performs no network calls and needs no API credentials.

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
