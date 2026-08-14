# Python backend workspace

This directory owns the Game Market Intelligence Agent Python modular monolith,
its FastAPI wrapper, and its CLI. The repository-root README remains the public
product entrance.

Run normal Python installation, CLI, FastAPI, and verification commands from
this directory. The editable development environment lives at `.venv/`, and an
optional local configuration file would live at `.env` beside the tracked
`.env.example` sample.

Checked-in examples, research-report fixtures, sample inputs, and format-only
templates live under `data/`. Backend diagnostics live under `tools/`.

The React application and Chrome/Edge WebExtension remain independent sibling
workspaces at `../frontend/` and `../webextension/`.

Maintenance.6 creates this explicit Python build/workspace boundary. It does not
implement Docker, deployment, production hosting, or a service split. The wheel
continues to package `game_market_intel`; external checked-in `data/` portability
for wheel-only installs remains a later package-design consideration.
