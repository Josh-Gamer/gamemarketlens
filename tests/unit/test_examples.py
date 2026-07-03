import json
from typing import Any

import pytest
from pytest import MonkeyPatch

from game_market_intel.examples import (
    EXAMPLE_PACKS,
    get_example_pack,
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.llm import MockCompetitorSummaryProvider


def test_example_pack_registry_preserves_hades_default() -> None:
    labels = [example_pack.label for example_pack in EXAMPLE_PACKS]

    assert labels == [
        "Hades bundled sample",
        "Trails in the Sky 1st Chapter offline example pack",
    ]
    assert EXAMPLE_PACKS[0].key == "hades_bundled_sample"
    assert EXAMPLE_PACKS[0].cli_id == "hades"
    assert EXAMPLE_PACKS[0].service_path == "sample"
    assert [example_pack.cli_id for example_pack in EXAMPLE_PACKS] == [
        "hades",
        "trails-first-chapter",
    ]


def test_example_pack_registry_resolves_cli_ids() -> None:
    assert get_example_pack_by_cli_id("hades").key == "hades_bundled_sample"
    assert get_example_pack_by_cli_id("trails-first-chapter").key == (
        "trails_first_chapter"
    )

    with pytest.raises(ValueError, match="Available example pack IDs"):
        get_example_pack_by_cli_id("missing-example")


def test_trails_example_pack_metadata_is_bounded_and_offline() -> None:
    example_pack = get_example_pack("trails_first_chapter")

    assert example_pack.service_path == "custom"
    assert example_pack.project_title == "Trails in the Sky 1st Chapter"
    assert example_pack.target_market == "North America and Western Europe"
    assert example_pack.platforms == (
        "Nintendo Switch",
        "Nintendo Switch 2",
        "PlayStation 5",
        "Steam",
    )
    assert example_pack.genre == "JRPG remake"
    assert "not live research" in example_pack.description
    assert example_pack.competitor_csv_path is not None
    assert example_pack.feedback_txt_path is not None
    assert example_pack.competitor_csv_path.is_file()
    assert example_pack.feedback_txt_path.is_file()


def test_trails_example_pack_runs_with_mock_provider(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.delenv("GMI_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    example_pack = get_example_pack("trails_first_chapter")

    result = run_example_pack_analysis(
        example_pack,
        provider=MockCompetitorSummaryProvider(),
    )
    payload: dict[str, Any] = json.loads(result.json_export)

    assert result.project.game.name == "Trails in the Sky 1st Chapter"
    assert result.summary.provider == "mock"
    assert payload["schema_version"] == "3c.3"
    assert payload["provider_metadata"]["mode"] == "offline"
    assert payload["analysis_trace"]["provider"] == "mock"
    assert payload["executive_snapshot"]["items"]
    assert payload["evidence_audit"]
    assert "Persona 3 Reload" in result.markdown
