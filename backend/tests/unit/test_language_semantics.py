"""Offline language semantics: exact provenance, purpose closure and old bytes."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.language_semantics import (
    LANGUAGE_LIMITATIONS,
    LanguageChannel,
    language_semantics,
)
from game_market_intel.sources.igdb_language_profile import (
    IgdbLanguageProfileAdapter,
    LanguageProfileRequest,
    LanguageProfileUse,
    RetainedLanguageProfile,
)

if TYPE_CHECKING:
    from test_competition_bundle import bundle as old_bundle
    from test_igdb_competitive_profile import NOW, TARGET, profile
    from test_igdb_language_support import row
    from test_igdb_news_identity import use
    from test_language_collection import graph
else:
    from tests.unit.test_competition_bundle import bundle as old_bundle
    from tests.unit.test_igdb_competitive_profile import NOW, TARGET, profile
    from tests.unit.test_igdb_language_support import row
    from tests.unit.test_igdb_news_identity import use
    from tests.unit.test_language_collection import graph


def retained(
    payload: dict[str, Any], *, denied: str | None = None
) -> RetainedLanguageProfile:
    authority = use()
    if denied is not None:
        authority = authority.model_validate({**authority.model_dump(), denied: False})
    projected = IgdbLanguageProfileAdapter().project(
        [{**profile(), **payload}], TARGET, retrieved_at=NOW
    )
    return RetainedLanguageProfile.retain(
        projected,
        LanguageProfileUse(
            request_sha256=LanguageProfileRequest(igdb_id=TARGET).sha256,
            profile_use=authority,
        ),
    )


@pytest.mark.parametrize("wide", [False, True])
def test_every_source_position_survives_evidence_chunking(wide: bool) -> None:
    rows = [row(index) for index in range(192)]
    if wide:
        for index, item in enumerate(rows):
            item["language"].update(
                name="語" * 70 + str(index), native_name="字" * 70 + str(index)
            )
    source = retained({"language_supports": rows})
    original = source.model_dump_json()
    material = language_semantics(source, "subject-0", now=NOW)
    assert material.status("model")["state"] == "available"
    assert len(material.evidence) > 1
    entries = sorted(
        [index, *entry[1:]]
        for evidence in material.evidence
        for entry in json.loads(evidence.statement)["listed_relations"]
        for index in entry[0]
    )
    assert entries == [
        [
            index,
            item["language"]["name"],
            item["language"]["native_name"],
            item["language"]["locale"],
            "Interface",
            "interface",
        ]
        for index, item in enumerate(rows)
    ]
    assert all(len(item.statement) <= 6000 for item in material.evidence)
    assert all(
        item.original_sha256 == source.content_sha256
        and item.subject_id == "subject-0"
        and item.locator == "/language_supports"
        for item in material.evidence
    )
    assert source.model_dump_json() == original


@pytest.mark.parametrize(
    ("payload", "state", "reason", "positions"),
    [
        ({}, "unavailable", "not_returned", []),
        ({"language_supports": []}, "unavailable", "empty", []),
        ({"language_supports": "invalid"}, "unavailable", "invalid_shape", []),
        (
            {"language_supports": [{"game": TARGET + 1}, row(1)]},
            "partial",
            None,
            [1],
        ),
    ],
)
def test_gaps_cannot_become_supported_or_unsupported_claims(
    payload: dict[str, Any], state: str, reason: str | None, positions: list[int]
) -> None:
    material = language_semantics(retained(payload), "subject-0", now=NOW)
    status = material.status("model")
    assert status["state"] == state and status["reason"] == reason
    assert status["absence"] == "unknown_not_unsupported"
    assert [
        index
        for evidence in material.evidence
        for entry in json.loads(evidence.statement)["listed_relations"]
        for index in entry[0]
    ] == positions
    assert bool(status["omissions"]) == (state == "partial")
    assert any(
        "Country shares do not identify" in item for item in LANGUAGE_LIMITATIONS
    )


@pytest.mark.parametrize(
    ("denied", "channel", "flag"),
    [
        ("model_text", "model", "model_allowed"),
        ("display", "web", "web_allowed"),
        ("export", "pdf", "pdf_allowed"),
    ],
)
def test_channel_permissions_are_independent(
    denied: str, channel: LanguageChannel, flag: str
) -> None:
    source = retained({"language_supports": [row()]}, denied=denied)
    material = language_semantics(source, "subject-0", now=NOW)
    assert material.status(channel) == {
        "subject_id": "subject-0",
        "state": "purpose_not_permitted",
    }
    assert not getattr(material.evidence[0], flag)
    channels: tuple[LanguageChannel, ...] = ("model", "web", "pdf")
    for other in channels:
        if other != channel:
            assert material.status(other)["state"] == "available"


def test_collection_expiry_does_not_renew_or_expire_retained_reading() -> None:
    source = retained({"language_supports": [row()]})
    material = language_semantics(source, "subject-0", now=NOW + timedelta(hours=2))
    assert material.evidence
    assert material.source.use == source.use
    with pytest.raises(ValueError, match="retention"):
        language_semantics(source, "subject-0", now=NOW + timedelta(days=1))


def test_mutated_saved_content_is_rejected_even_after_model_copy() -> None:
    source = retained({"language_supports": [row()]})
    changed = source.model_copy(update={"content_sha256": "f" * 64})
    with pytest.raises(ValidationError, match="differs"):
        language_semantics(changed, "subject-0", now=NOW)


def test_model_input_binds_selected_subjects_and_preserves_prior_bundle() -> None:
    previous = old_bundle()
    before = previous.model_dump_json()
    old_input = previous.model_input()
    assert "language_coverage" not in old_input
    old_evidence = cast(list[dict[str, Any]], old_input["evidence"])
    assert not any(
        item["evidence_id"].startswith("e-language-") for item in old_evidence
    )
    current, _, _, _ = graph()
    assert current.language_profiles is not None
    visible = current.model_input()
    materials = current.language_materials()
    statuses = cast(list[dict[str, Any]], visible["language_coverage"])
    assert len(statuses) == len(materials) > 0
    current_evidence = cast(list[dict[str, Any]], visible["evidence"])
    by_id = {item["evidence_id"]: item for item in current_evidence}
    for material in materials:
        assert material.source.request.igdb_id == next(
            int(subject.identity.split(":")[1])
            for subject in current.scope.subjects
            if subject.subject_id == material.subject_id
        )
        for evidence in material.evidence:
            assert by_id[evidence.evidence_id] == evidence.model_dump(mode="json")
    assert previous.model_dump_json() == before
    assert previous.model_input() == old_input, (
        "Historical input must remain unchanged."
    )


def test_equal_display_text_keeps_distinct_source_positions_and_support_types() -> None:
    rows = [row(index) for index in range(5)]
    for item in rows:
        item["language"].update(name="English", native_name="English", locale="en")
    for index, name in enumerate(
        ("Interface", "Subtitles", "Audio", "Sign", "Interface")
    ):
        rows[index]["language_support_type"] = {
            "id": 1 if name == "Interface" else index + 2,
            "name": name,
        }
    source = retained({"language_supports": rows})
    material = language_semantics(source, "subject-0", now=NOW)
    entries = [
        entry
        for evidence in material.evidence
        for entry in json.loads(evidence.statement)["listed_relations"]
    ]
    assert [entry[0] for entry in entries] == [[0, 4], [1], [2], [3]]
    assert [entry[-1] for entry in entries] == [
        "interface",
        "subtitles",
        "audio",
        "other",
    ]
    assert entries[-1][-2] == "Sign"
    assert len({row.language.id for row in material.source.coverage.rows}) == 5
    assert material.source == source
