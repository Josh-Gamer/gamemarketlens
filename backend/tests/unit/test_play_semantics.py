"""Exact play evidence, independent purposes, numeric bindings and custody."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.play_semantics import (
    PLAY_LIMITATIONS,
    PlayChannel,
    play_semantics,
)
from game_market_intel.research_reports.strategy_numeric_facts import NumericCatalog
from game_market_intel.research_reports.strategy_play_numbers import play_numeric_facts

if TYPE_CHECKING:
    from test_igdb_competitive_profile import NOW, TARGET
    from test_igdb_news_identity import use
    from test_igdb_play_profile import payload, save
else:
    from tests.unit.test_igdb_competitive_profile import NOW, TARGET
    from tests.unit.test_igdb_news_identity import use
    from tests.unit.test_igdb_play_profile import payload, save


def dense_payload() -> dict[str, Any]:
    source = payload()
    source["multiplayer_modes"] = [
        {
            "id": index + 100,
            "game": TARGET,
            "platform": {"id": index + 1, "name": "平台" * 40 + str(index)},
            "campaigncoop": True,
            "dropin": False,
            "lancoop": None,
            "offlinecoop": True,
            "onlinecoop": True,
            "splitscreen": False,
            "splitscreenonline": None,
            "offlinecoopmax": 2,
            "offlinemax": 4,
            "onlinecoopmax": 8,
            "onlinemax": 16,
        }
        for index in range(64)
    ]
    return source


def test_all_64_rows_survive_chunking_with_platform_mode_and_unknowns() -> None:
    saved = save(dense_payload())
    before = saved.model_dump_json()
    assert saved.multiplayer is not None
    material = play_semantics(saved, "subject-0", now=NOW)
    assert len(material.evidence) > 1
    rows = [
        row
        for evidence in material.evidence
        for row in json.loads(evidence.statement)["multiplayer_rows"]
    ]
    assert rows == [row.model_dump(mode="json") for row in saved.multiplayer.rows]
    assert [row["source_index"] for row in rows] == list(range(64))
    assert all(len(row.statement) <= 6000 for row in material.evidence)
    assert all(row.original_sha256 == saved.content_sha256 for row in material.evidence)
    assert saved.model_dump_json() == before
    facts = play_numeric_facts(material, "Fixture game")
    assert len(facts) == len({fact.reference for fact in facts}) == 256
    assert {fact.value for fact in facts} == {Decimal(n) for n in (2, 4, 8, 16)}
    assert all(fact.unit == "players" for fact in facts)
    indices = {fact.play_context.source_index for fact in facts if fact.play_context}
    assert indices == set(range(64))
    catalog = NumericCatalog(version="semantic-numeric-catalog-v4", facts=facts)
    assert NumericCatalog.model_validate_json(catalog.model_dump_json()) == catalog


@pytest.mark.parametrize("rows", [None, [], "invalid", [False]])
def test_missing_invalid_or_empty_relations_do_not_invent_non_support(
    rows: Any,
) -> None:
    source = payload()
    if rows is None:
        del source["multiplayer_modes"]
    else:
        source["multiplayer_modes"] = rows
    material = play_semantics(save(source), "subject-0", now=NOW)
    assert material.evidence == ()
    assert play_numeric_facts(material, "Fixture game") == ()
    assert material.status("model")["state"] == "unavailable"
    assert material.status("model")["absence"] == "unknown_not_unsupported"


def test_zero_unknown_and_conflicting_platform_rows_remain_distinct() -> None:
    source = payload()
    first = source["multiplayer_modes"][0]
    first.update(offlinecoopmax=0, offlinemax=0)
    material = play_semantics(save(source), "subject-0", now=NOW)
    assert material.chunks[0].rows[0].features.offlinecoopmax == 0
    assert play_numeric_facts(material, "Fixture game") == ()
    source["multiplayer_modes"] = [
        {**first, "id": 81, "offlinecoop": True},
        {**first, "id": 82, "offlinecoop": False},
        {**first, "id": 83, "platform": None, "offlinecoopmax": 2, "offlinemax": 2},
    ]
    material = play_semantics(save(source), "subject-0", now=NOW)
    assert material.status("model")["state"] == "partial"
    assert [row.source_index for chunk in material.chunks for row in chunk.rows] == [2]
    facts = play_numeric_facts(material, "Fixture game")
    assert len(facts) == 2
    assert "platform unspecified" in facts[0].read("en")
    assert any("cross-play" in text for text in PLAY_LIMITATIONS)


@pytest.mark.parametrize(
    ("denied", "channel", "flag"),
    [
        ("model_text", "model", "model_allowed"),
        ("display", "web", "web_allowed"),
        ("export", "pdf", "pdf_allowed"),
    ],
)
def test_purposes_close_independently(
    denied: str, channel: PlayChannel, flag: str
) -> None:
    grant = use()
    grant = grant.model_validate({**grant.model_dump(), denied: False})
    material = play_semantics(save(grant=grant), "subject-0", now=NOW)
    assert material.status(channel) == {
        "subject_id": "subject-0",
        "state": "purpose_not_permitted",
    }
    assert not getattr(material.evidence[0], flag)
    assert bool(play_numeric_facts(material, "Fixture game")) == (channel != "model")
    channels: tuple[PlayChannel, ...] = ("model", "web", "pdf")
    for other in channels:
        if other != channel:
            assert material.status(other)["state"] == "available"


def test_retained_reading_does_not_renew_execution_or_ignore_custody() -> None:
    source = save()
    retained = play_semantics(source, "subject-0", now=NOW + timedelta(hours=2))
    assert retained.source == source
    with pytest.raises(ValueError, match="retention"):
        play_semantics(source, "subject-0", now=NOW + timedelta(days=1))
    with pytest.raises(ValidationError, match="differs"):
        play_semantics(
            source.model_copy(update={"content_sha256": "f" * 64}), "subject-0", now=NOW
        )


@pytest.mark.parametrize(
    "change",
    [
        {"value": Decimal(0)},
        {"value": Decimal("1.5")},
        {"value": Decimal(2_147_483_648)},
        {"unit": "count"},
        {"qualification": "source_term_only"},
        {"play_context": None},
        {"country_code": "US"},
        {"window_start": NOW, "window_end": NOW},
        {"meaning": "estimated_players"},
    ],
)
def test_player_ceiling_rejects_changed_semantic_shape(change: dict[str, Any]) -> None:
    fact = play_numeric_facts(play_semantics(save(), "subject-0", now=NOW), "Game")[0]
    with pytest.raises(ValidationError):
        fact.model_validate({**fact.model_dump(), **change})


def test_equal_values_keep_exact_platform_mode_and_trilingual_labels() -> None:
    source = payload()
    source["multiplayer_modes"].append(
        {
            **source["multiplayer_modes"][0],
            "id": 72,
            "platform": {"id": 48, "name": "PS4"},
        }
    )
    material = play_semantics(save(source), "subject-0", now=NOW)
    facts = play_numeric_facts(material, "Game")
    assert len(facts) == len({fact.reference for fact in facts}) == 4
    assert len({fact.value for fact in facts}) == 1
    for language in ("en", "zh-CN", "zh-TW"):
        for fact in facts:
            assert fact.play_context is not None
            platform = fact.play_context.platform
            assert platform is not None and platform.name is not None
            assert platform.name in fact.read(language, detailed=False, inline=True)
            assert "2" in fact.read(language, detailed=False, inline=True)
    assert "offline co-op" in facts[0].read("en", detailed=False, inline=True)
    assert "离线合作" in facts[0].read("zh-CN", detailed=False, inline=True)
    assert "離線合作" in facts[0].read("zh-TW", detailed=False, inline=True)
    for version in (
        "semantic-numeric-catalog-v1",
        "semantic-numeric-catalog-v2",
        "semantic-numeric-catalog-v3",
    ):
        with pytest.raises(ValidationError, match="versioned catalog"):
            NumericCatalog.model_validate({"version": version, "facts": facts})


def test_catalog_keeps_separate_original_and_play_bounds() -> None:
    material = play_semantics(save(dense_payload()), "subject-0", now=NOW)
    one = play_numeric_facts(material, "Game")
    six = tuple(
        fact.model_copy(update={"subject_id": f"subject-{index}"})
        for index in range(6)
        for fact in one
    )
    catalog = NumericCatalog(version="semantic-numeric-catalog-v4", facts=six)
    assert len(catalog.facts) == 1536
    extra = one[0].model_copy(update={"subject_id": "subject-extra"})
    with pytest.raises(ValidationError, match="bounded retained row count"):
        NumericCatalog(version="semantic-numeric-catalog-v4", facts=(*six, extra))
    regular = one[0].model_validate(
        {
            **one[0].model_dump(),
            "meaning": "observations",
            "unit": "count",
            "qualification": "events_not_days",
            "play_context": None,
        }
    )
    regulars = tuple(
        regular.model_copy(update={"evidence_id": f"e-{index}"}) for index in range(193)
    )
    with pytest.raises(ValidationError, match="original boundary"):
        NumericCatalog(version="semantic-numeric-catalog-v4", facts=regulars)
