"""Local-only FastAPI delivery layer for the bounded backend wrapper MVP."""

from game_market_intel.api.app import app, create_app

__all__ = ["app", "create_app"]
