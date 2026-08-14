from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast

import pytest
from pydantic import AnyHttpUrl, TypeAdapter

from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.steam_store_browser_source_projection import (
    build_browser_steam_store_validated_material,
)
from game_market_intel.sources.steam_store_browser_capsule import (
    validate_steam_store_browser_capsule,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)

ExpectedOutcome = Literal[
    "success",
    "source_structure_changed",
    "source_identity_mismatch",
]


class CandidateExpectation(TypedDict):
    canonical: list[str]
    og_url: list[str]


class ParserParityCase(TypedDict):
    case_id: str
    source_html: NotRequired[str]
    source_html_inline: NotRequired[str]
    expected_capsule: NotRequired[str]
    expected_capsule_inline: NotRequired[str]
    steam_app_id: int
    expected_title: str
    expected_outcome: ExpectedOutcome
    expected_short_description: NotRequired[str]
    expected_about_text: NotRequired[str]
    ignored_sentinels: list[str]
    visible_sentinels: list[str]
    candidate_expectation: CandidateExpectation


BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
FIXTURE_ROOT = REPOSITORY_ROOT / "webextension" / "test-fixtures" / "parser-parity"
FIXED_NOW = datetime(2026, 8, 8, 1, 2, 3, tzinfo=UTC)
_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)
_MANIFEST_OBJECT = cast(
    dict[str, object],
    json.loads((FIXTURE_ROOT / "manifest.json").read_text(encoding="utf-8")),
)
CASES = cast(list[ParserParityCase], _MANIFEST_OBJECT["cases"])
PYTHON_STRIP_CODE_POINTS = cast(list[int], _MANIFEST_OBJECT["python_strip_code_points"])
PYTHON_NON_STRIP_BOUNDARY_CODE_POINTS = cast(
    list[int], _MANIFEST_OBJECT["python_non_strip_boundary_code_points"]
)
SUCCESS_CASES = [case for case in CASES if case["expected_outcome"] == "success"]
REJECTION_CASES = [case for case in CASES if case["expected_outcome"] != "success"]


def _fixture_payload(name: str) -> str:
    stored = (FIXTURE_ROOT / name).read_text(encoding="utf-8")
    assert stored.endswith("\n")
    assert "\r" not in stored
    return stored[:-1]


def _source_payload(fixture_case: ParserParityCase) -> str:
    inline = fixture_case.get("source_html_inline")
    file_name = fixture_case.get("source_html")
    assert (inline is None) != (file_name is None)
    return inline if inline is not None else _fixture_payload(cast(str, file_name))


def _capsule_payload(fixture_case: ParserParityCase) -> str:
    inline = fixture_case.get("expected_capsule_inline")
    file_name = fixture_case.get("expected_capsule")
    assert (inline is None) != (file_name is None)
    return inline if inline is not None else _fixture_payload(cast(str, file_name))


def _project(
    source: str, fixture_case: ParserParityCase
) -> SteamStoreProductPageProjectionV1:
    return project_steam_store_html(
        source,
        steam_app_id=fixture_case["steam_app_id"],
        expected_title=fixture_case["expected_title"],
        retrieved_at=FIXED_NOW,
    )


def _research_object(fixture_case: ParserParityCase) -> ResearchObject:
    research_object_input = ResearchObjectInput(
        title=fixture_case["expected_title"],
        canonical_source="igdb",
        canonical_source_id="1145360",
        canonical_url=_URL_ADAPTER.validate_python(
            "https://www.igdb.com/games/synthetic-quest"
        ),
        revision=1,
    )
    return ResearchObject(
        **research_object_input.model_dump(),
        research_object_id=create_research_object_id(research_object_input),
    )


def test_manifest_python_strip_set_matches_the_supported_interpreter_exactly() -> None:
    observed = [
        code_point
        for code_point in range(sys.maxunicode + 1)
        if chr(code_point).strip() == ""
    ]
    assert PYTHON_STRIP_CODE_POINTS == observed
    assert PYTHON_NON_STRIP_BOUNDARY_CODE_POINTS == [0xFEFF, 0x180E, 0x200B]
    for code_point in PYTHON_NON_STRIP_BOUNDARY_CODE_POINTS:
        character = chr(code_point)
        assert character.strip() == character

    raw_manifest = (FIXTURE_ROOT / "manifest.json").read_text(encoding="utf-8")
    for escaped in (r"\u001c", r"\u0085", r"\ufeff"):
        assert escaped in raw_manifest
    for invisible_literal in ("\x1c", "\x85", "\ufeff"):
        assert invisible_literal not in raw_manifest


@pytest.mark.parametrize(
    "fixture_case",
    SUCCESS_CASES,
    ids=[case["case_id"] for case in SUCCESS_CASES],
)
def test_success_source_and_capsule_have_identical_parser_semantics(
    fixture_case: ParserParityCase,
) -> None:
    source = _source_payload(fixture_case)
    expected_capsule = _capsule_payload(fixture_case)
    source_projection = _project(source, fixture_case)
    validated_capsule = validate_steam_store_browser_capsule(expected_capsule)
    capsule_projection = _project(validated_capsule, fixture_case)

    assert source_projection.steam_app_id == capsule_projection.steam_app_id
    assert (
        source_projection.canonical_source_url
        == capsule_projection.canonical_source_url
    )
    assert source_projection.observed_language == capsule_projection.observed_language
    assert source_projection.validated_title == capsule_projection.validated_title
    assert (
        source_projection.short_description
        == (fixture_case["expected_short_description"])
    )
    assert source_projection.about_text == fixture_case["expected_about_text"]
    assert source_projection.projection_limitation_events == (
        capsule_projection.projection_limitation_events
    )
    assert source_projection.canonical_dict() == capsule_projection.canonical_dict()
    assert source_projection.canonical_content_text() == (
        capsule_projection.canonical_content_text()
    )

    research_object = _research_object(fixture_case)
    source_material = build_browser_steam_store_validated_material(
        research_object,
        source_projection,
    )
    capsule_material = build_browser_steam_store_validated_material(
        research_object,
        capsule_projection,
    )
    assert source_material.material.content_text == (
        capsule_material.material.content_text
    )
    assert source_material.material.source_record.safe_excerpt == (
        capsule_material.material.source_record.safe_excerpt
    )
    assert [segment.text for segment in source_material.unstructured_segments] == [
        segment.text for segment in capsule_material.unstructured_segments
    ]

    parser_relevant_text = "\n".join(
        (
            source_projection.short_description,
            source_projection.about_text,
            source_projection.canonical_content_text(),
            source_material.material.content_text,
            source_material.material.source_record.safe_excerpt,
            *(segment.text for segment in source_material.unstructured_segments),
        )
    )
    for sentinel in fixture_case["ignored_sentinels"]:
        assert sentinel not in parser_relevant_text


@pytest.mark.parametrize(
    "fixture_case",
    REJECTION_CASES,
    ids=[case["case_id"] for case in REJECTION_CASES],
)
def test_rejected_source_and_capsule_fail_with_the_same_category(
    fixture_case: ParserParityCase,
) -> None:
    source = _source_payload(fixture_case)
    expected_capsule = _capsule_payload(fixture_case)

    with pytest.raises(SteamStoreHtmlProjectionError) as source_error:
        _project(source, fixture_case)
    validated_capsule = validate_steam_store_browser_capsule(expected_capsule)
    with pytest.raises(SteamStoreHtmlProjectionError) as capsule_error:
        _project(validated_capsule, fixture_case)

    assert source_error.value.category == fixture_case["expected_outcome"]
    assert capsule_error.value.category == fixture_case["expected_outcome"]
    assert source_error.value.category == capsule_error.value.category
