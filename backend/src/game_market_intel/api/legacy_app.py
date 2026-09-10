"""Explicit local development and historical-data access factory."""

from fastapi import FastAPI

from game_market_intel.api.app import create_app


def create_legacy_app() -> FastAPI:
    """Create the retained workbench; this is not a hosted product entry."""
    return create_app(surface="legacy_workbench")
