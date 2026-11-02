"""Audience reading preserves exact languages, omissions and independent purposes."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.audience_presentation import (
    ReaderChannel,
    SubjectLanguageReading,
    present_audience_languages,
    present_language_profile,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

if TYPE_CHECKING:
    from test_competition_bundle import bundle as old_bundle
    from test_igdb_competitive_profile import NOW
    from test_igdb_language_support import row
    from test_language_collection import graph
    from test_language_semantics import retained
else:
    from tests.unit.test_competition_bundle import bundle as old_bundle
    from tests.unit.test_igdb_competitive_profile import NOW
    from tests.unit.test_igdb_language_support import row
    from tests.unit.test_language_collection import graph
    from tests.unit.test_language_semantics import retained


def test_all_relations_and_exact_support_labels_survive_without_model_output() -> None:
    rows = [row(index) for index in range(192)]
    for index, value in enumerate(rows):
        value["language_support_type"] = {
            "id": index % 4 + 1,
            "name": ("Interface", "Subtitles", "Audio", "Sign")[index % 4],
        }
    source = retained({"language_supports": rows})
    before = source.model_dump_json()
    result = present_language_profile(
        source, "subject-0", channel="web", now=NOW, check=lambda: None
    )
    assert result.coverage == source.coverage
    assert result.source is not None and result.coverage is not None
    assert result.source.content_sha256 == source.content_sha256
    assert [r.source_index for r in result.coverage.rows] == list(range(192))
    assert {r.language_support_type.kind for r in result.coverage.rows} == {
        "interface",
        "subtitles",
        "audio",
        "other",
    }
    assert source.model_dump_json() == before
    assert "authorization_reference" not in result.model_dump_json()


@pytest.mark.parametrize(
    ("denied", "channel", "state"),
    [
        ("display", "web", "withheld"),
        ("display", "pdf", "available"),
        ("export", "pdf", "withheld"),
        ("export", "web", "available"),
        ("model_text", "web", "available"),
        ("model_text", "pdf", "available"),
    ],
)
def test_model_web_and_pdf_permissions_do_not_substitute_for_one_another(
    denied: str, channel: ReaderChannel, state: str
) -> None:
    source = retained({"language_supports": [row()]}, denied=denied)
    result = present_language_profile(
        source, "subject-0", channel=channel, now=NOW, check=lambda: None
    )
    assert result.state == state
    if state == "withheld":
        assert result.model_dump() == {
            "subject_id": "subject-0",
            "state": "withheld",
            "source": None,
            "coverage": None,
        }


@pytest.mark.parametrize(
    ("payload", "state", "reason"),
    [
        ({}, "unavailable", "not_returned"),
        ({"language_supports": None}, "unavailable", "null"),
        ({"language_supports": []}, "unavailable", "empty"),
        ({"language_supports": [row(), {"id": -1}]}, "partial", None),
    ],
)
def test_missing_and_invalid_rows_never_mean_unsupported(
    payload: dict[str, Any], state: str, reason: str | None
) -> None:
    source = retained(payload)
    result = present_language_profile(
        source, "subject-0", channel="pdf", now=NOW, check=lambda: None
    )
    assert result.state == state and result.coverage is not None
    assert result.coverage.reason == reason
    assert result.coverage.absence == "unknown_not_unsupported"
    assert result.coverage.omissions == source.coverage.omissions


def test_execution_expiry_is_not_retention_expiry_and_no_term_is_renewed() -> None:
    source = retained({"language_supports": [row()]})
    before = source.model_dump_json()
    result = present_language_profile(
        source,
        "subject-0",
        channel="web",
        now=NOW + timedelta(hours=2),
        check=lambda: None,
    )
    assert result.state == "available" and source.model_dump_json() == before
    with pytest.raises(ValueError, match="retention"):
        present_language_profile(
            source,
            "subject-0",
            channel="web",
            now=NOW + timedelta(days=1),
            check=lambda: None,
        )


def test_denied_current_access_or_changed_custody_cannot_release_a_projection() -> None:
    source = retained({"language_supports": [row()]})
    for check in (
        Mock(side_effect=ResearchCostUnavailable()),
        Mock(side_effect=[None, ResearchCostUnavailable()]),
    ):
        with pytest.raises(ResearchCostUnavailable):
            present_language_profile(
                source, "subject-0", channel="web", now=NOW, check=check
            )
    with pytest.raises(ValidationError):
        present_language_profile(
            source.model_copy(update={"content_sha256": "f" * 64}),
            "subject-0",
            channel="web",
            now=NOW,
            check=lambda: None,
        )
    with pytest.raises(ValueError, match="channel"):
        present_language_profile(
            source, "subject-0", channel=cast(Any, "model"), now=NOW, check=lambda: None
        )


def test_false_missing_state_and_cross_game_rows_are_rejected() -> None:
    result = present_language_profile(
        retained({"language_supports": [row()]}),
        "subject-0",
        channel="web",
        now=NOW,
        check=lambda: None,
    )
    data = result.model_dump()
    with pytest.raises(ValidationError):
        SubjectLanguageReading.model_validate({**data, "state": "not_saved"})
    data["source"]["igdb_id"] += 1
    with pytest.raises(ValidationError):
        SubjectLanguageReading.model_validate(data)


@pytest.mark.parametrize("scenario", ["available", "missing", "unavailable"])
def test_saved_source_graph_keeps_selected_subjects_and_ordinary_source_gaps(
    scenario: str,
) -> None:
    bundle, _, _, _ = graph(scenario)
    before = bundle.model_dump_json()
    result = present_audience_languages(
        bundle, channel="web", now=bundle.collected_at, check=lambda: None
    )
    assert result is not None and result.bundle_sha256 == bundle.sha256
    assert [r.subject_id for r in result.subjects] == [
        s.subject_id for s in bundle.scope.subjects
    ]
    for reading in result.subjects:
        if reading.source is not None:
            subject = next(
                s for s in bundle.scope.subjects if s.subject_id == reading.subject_id
            )
            assert subject.identity == f"IGDB:{reading.source.igdb_id}"
    assert bundle.model_dump_json() == before
    assert result.subjects[0].state == (
        "unavailable" if scenario == "missing" else "available"
    )


def test_old_report_bytes_are_not_retroactively_given_language_coverage() -> None:
    bundle = old_bundle()
    before = bundle.model_dump_json()
    assert (
        present_audience_languages(
            bundle, channel="web", now=bundle.collected_at, check=lambda: None
        )
        is None
    )
    assert bundle.model_dump_json() == before
