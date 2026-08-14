from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from game_market_intel.sources.steam_store_browser_capsule import (
    validate_steam_store_browser_capsule,
)
from game_market_intel.sources.steam_store_html import project_steam_store_html

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
FIXTURE_ROOT = REPOSITORY_ROOT / "webextension" / "test-fixtures"


def test_webextension_fixture_capsule_uses_the_production_python_parser() -> None:
    capsule = (
        (FIXTURE_ROOT / "expected-capsule.html")
        .read_text(encoding="utf-8")
        .rstrip("\n")
    )
    validated = validate_steam_store_browser_capsule(capsule)
    projection = project_steam_store_html(
        validated,
        steam_app_id=1_145_360,
        expected_title="Synthetic Quest",
        retrieved_at=datetime(2026, 8, 7, tzinfo=UTC),
    )
    assert projection.validated_title == "Synthetic Quest"
    assert projection.short_description == (
        "A bounded synthetic product description for offline acceptance."
    )
    assert projection.about_text == (
        "Explore a fully synthetic world in this local-only acceptance fixture.\n"
        "One bounded feature\n"
        "No live provider content\n"
        "Bounded visible detail\n"
        "Offline only\n"
        "Synthetic analyst note"
    )
    assert projection.canonical_source_url == (
        "https://store.steampowered.com/app/1145360/synthetic-quest/"
    )
    assert "OFFLINE_" not in projection.short_description
    assert "OFFLINE_" not in projection.about_text
    assert "OFFLINE_" not in projection.canonical_content_text()
