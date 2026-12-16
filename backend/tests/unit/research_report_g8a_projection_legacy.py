"""Phase 6G-G8A private projection, locator, owner, and budget contracts."""

from __future__ import annotations

import hashlib
import json
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError
from research_report_test_support import load_normalized

from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    FactProjectionValidationError,
    OwnedFactDraft,
    bind_extracted_drafts,
    checked_in_fixture_budget,
    merge_owned_drafts,
    selected_igdb_profile_budget,
    validate_owned_drafts,
)
from game_market_intel.research_reports.igdb_fact_projector import (
    IgdbStructuredFactProjector,
)
from game_market_intel.research_reports.models import (
    FactDraft,
    FactType,
    ResearchObject,
    SourceReference,
)
from game_market_intel.research_reports.source_projection import (
    GENERIC_BODY_LOCATOR,
    IGDB_STORYLINE_LOCATOR,
    IGDB_SUMMARY_LOCATOR,
    SourceProjectionValidationError,
    ValidatedIgdbProjectedSourceMaterial,
    build_generic_text_materials,
    decode_rfc6901_pointer,
    parse_canonical_locator,
    resolve_structured_locator,
)
from game_market_intel.services.selected_igdb_research_report import (
    build_igdb_validated_material,
)
from game_market_intel.sources.igdb_game_profile import (
    PROJECTED_LIST_CAP,
    SUMMARY_PROJECTED_SCALARS,
    IgdbProjectionListTruncationEvent,
    IgdbProjectionLongTextTruncationEvent,
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)

_NOW = datetime(2026, 8, 2, tzinfo=UTC)


def _payload(**updates: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": 1942,
        "name": "Synthetic Quest",
        "url": "https://www.igdb.com/games/synthetic-quest",
        "summary": "A bounded synthetic profile.",
        "storyline": "A synthetic storyline.",
        "genres": [{"id": 1, "name": "Adventure"}],
        "game_modes": [{"name": "Single player"}],
        "themes": [{"name": "Fantasy"}],
        "player_perspectives": [{"name": "Third person"}],
        "game_type": {"id": 0, "type": "Main Game"},
        "game_status": {"id": 0, "status": "Released"},
        "version_parent": None,
        "version_title": None,
        "parent_game": None,
        "involved_companies": [
            {
                "developer": True,
                "publisher": False,
                "company": {"name": "Dev"},
            },
            {
                "developer": False,
                "publisher": True,
                "company": {"name": "Pub"},
            },
        ],
        "platforms": [{"name": "PC"}],
        "first_release_date": 1_700_000_000,
        "release_dates": [
            {
                "date": 1_700_000_000,
                "human": "2023",
                "platform": {"name": "PC"},
                "release_region": {"region": "Worldwide"},
                "status": {"name": "Full Release"},
            }
        ],
    }
    payload.update(updates)
    return payload


def _selected_material(
    **updates: Any,
) -> tuple[
    ProjectedIgdbGameProfile,
    ResearchObject,
    ValidatedIgdbProjectedSourceMaterial,
]:
    profile = project_igdb_game_profile(
        [_payload(**updates)],
        1942,
        retrieved_at=_NOW,
    )
    research_object, material = build_igdb_validated_material(profile, revision=7)
    return profile, research_object, material


def _extracted_fact(
    source_id: str,
    *,
    locator: str = IGDB_SUMMARY_LOCATOR,
    fact_type: FactType = "product_positioning",
    statement: str = "The bounded summary positions the synthetic game.",
) -> FactDraft:
    return FactDraft(
        fact_type=fact_type,
        subject="Synthetic Quest",
        statement=statement,
        classification="quotation_summary",
        source_references=(SourceReference(source_id=source_id, locator=locator),),
    )


def test_typed_projection_exactly_matches_canonical_body_and_stable_source() -> None:
    profile, research_object, material = _selected_material()
    projection = profile.structured_projection

    assert projection.canonical_dict() == json.loads(profile.content_text)
    assert projection.canonical_title == "Synthetic Quest"
    assert projection.canonical_url == ("https://www.igdb.com/games/synthetic-quest")
    assert projection.developers == ("Dev",)
    assert projection.publishers == ("Pub",)
    assert projection.first_release_date == 1_700_000_000
    assert projection.game_modes == ("Single player",)
    assert projection.game_status == "Released"
    assert projection.game_type == "Main Game"
    assert projection.genres == ("Adventure",)
    assert projection.parent_game is None
    assert projection.platforms == ("PC",)
    assert projection.player_perspectives == ("Third person",)
    assert projection.release_dates == (
        (1_700_000_000, "2023", "PC", "Worldwide", "Full Release"),
    )
    assert projection.storyline == "A synthetic storyline."
    assert projection.summary == "A bounded synthetic profile."
    assert projection.themes == ("Fantasy",)
    assert projection.version_parent is None
    assert projection.version_title is None
    assert profile.limitation_events[0].kind == "one_source_scope"
    assert len(profile.limitation_events) == 1

    encoded = profile.content_text.encode("utf-8")
    assert hashlib.sha256(encoded).hexdigest() == (
        "7a0b961645ae54c9c0d3f2f499abbd6de95900453e5096cc3ff327e58cf0709a"
    )
    assert (
        material.material.source_record.content_sha256
        == hashlib.sha256(encoded).hexdigest()
    )
    assert material.material.source_record.source_id == "src-651e401fc473"
    assert hashlib.sha256(
        material.material.source_record.safe_excerpt.encode("utf-8")
    ).hexdigest() == (
        "31d6d184c46fa00e09a63ce7d5408a9f50bd8fa477935056f2efb694ef42cd95"
    )
    assert research_object.research_object_id == "game-3542e1c5ec8b"
    assert set(vars(profile)) == {
        "source_game_id",
        "title",
        "canonical_url",
        "retrieved_at",
        "content_text",
        "structured_projection",
        "limitation_events",
        "release_assessment",
    }
    outcome = profile.release_assessment
    assert outcome is not None
    assert outcome.checked == outcome.retained == 1
    assert outcome.overall == "Released" and outcome.windows_full == 0
    assert outcome.verdict != "supported"
    assert "release_assessment" not in projection.canonical_dict()
    _, legacy = build_igdb_validated_material(
        replace(profile, release_assessment=None), revision=7
    )
    assert legacy == material
    assert "raw" not in repr(profile).lower()
    with pytest.raises(FrozenInstanceError):
        profile.title = "mutated"  # type: ignore[misc]


def test_projection_absence_exact_bounds_and_typed_truncation_events() -> None:
    minimal = project_igdb_game_profile(
        [
            {
                "id": 1942,
                "name": "Synthetic Quest",
                "url": "https://www.igdb.com/games/synthetic-quest",
            }
        ],
        1942,
        retrieved_at=_NOW,
    )
    canonical = minimal.structured_projection.canonical_dict()
    assert canonical["summary"] is None
    assert canonical["storyline"] is None
    assert canonical["developers"] == []
    assert canonical["release_dates"] == []
    assert len(minimal.limitation_events) == 1

    exact = [{"name": f"Platform {index}"} for index in range(PROJECTED_LIST_CAP)]
    exact_profile = project_igdb_game_profile(
        [_payload(platforms=exact)],
        1942,
        retrieved_at=_NOW,
    )
    assert len(exact_profile.structured_projection.platforms) == PROJECTED_LIST_CAP
    assert len(exact_profile.limitation_events) == 1

    over = [*exact, {"name": "Platform over cap"}]
    long_summary = "S" * (SUMMARY_PROJECTED_SCALARS + 1)
    truncated = project_igdb_game_profile(
        [_payload(platforms=over, summary=long_summary)],
        1942,
        retrieved_at=_NOW,
    )
    assert len(truncated.structured_projection.platforms) == PROJECTED_LIST_CAP
    assert len(truncated.structured_projection.summary or "") == (
        SUMMARY_PROJECTED_SCALARS
    )
    list_event = next(
        event
        for event in truncated.limitation_events
        if isinstance(event, IgdbProjectionListTruncationEvent)
    )
    text_event = next(
        event
        for event in truncated.limitation_events
        if isinstance(event, IgdbProjectionLongTextTruncationEvent)
    )
    assert (
        list_event.field,
        list_event.received_count,
        list_event.projected_count,
    ) == ("platforms", PROJECTED_LIST_CAP + 1, PROJECTED_LIST_CAP)
    assert (
        text_event.field,
        text_event.received_scalars,
        text_event.projected_scalars,
    ) == ("summary", SUMMARY_PROJECTED_SCALARS + 1, SUMMARY_PROJECTED_SCALARS)


def test_canonical_locator_grammar_resolves_registered_values_only() -> None:
    profile, _, _ = _selected_material()
    projection = profile.structured_projection

    parsed = parse_canonical_locator("json:igdb_game_profile_source_v1#/developers")
    assert (parsed.kind, parsed.schema_version, parsed.target) == (
        "json",
        "igdb_game_profile_source_v1",
        "/developers",
    )
    assert resolve_structured_locator(
        "json:igdb_game_profile_source_v1#/developers", projection
    ) == ["Dev"]
    assert (
        resolve_structured_locator(
            "json:igdb_game_profile_source_v1#/release_dates/0/platform",
            projection,
        )
        == "PC"
    )
    assert decode_rfc6901_pointer("/developers/a~0b/c~1d") == (
        "developers",
        "a~b",
        "c/d",
    )
    assert parse_canonical_locator(GENERIC_BODY_LOCATOR).target == "body"

    invalid = (
        " json:igdb_game_profile_source_v1#/developers",
        "json:igdb_game_profile_source_v1#/developers ",
        "json:wrong_schema#/developers",
        "json:igdb_game_profile_source_v1#/unknown",
        "json:igdb_game_profile_source_v1#/",
        "json:igdb_game_profile_source_v1#/developers%2F0",
        "json:igdb_game_profile_source_v1#C:\\payload.json",
        "json:igdb_game_profile_source_v1#$.developers",
        "text:source_material_text_v1#unknown",
        "file:igdb_game_profile_source_v1#/developers",
        "x" * 301,
    )
    for locator in invalid:
        with pytest.raises(SourceProjectionValidationError):
            parse_canonical_locator(locator)


def test_igdb_projector_emits_exact_slot_order_and_safe_statements() -> None:
    _, _, material = _selected_material()
    facts = IgdbStructuredFactProjector().project(material)

    assert [fact.owner for fact in facts] == ["structured_projector"] * 10
    assert [fact.owner_key for fact in facts] == [
        "igdb.identity",
        "igdb.organizations",
        "igdb.first_release",
        "igdb.release_context",
        "igdb.platforms",
        "igdb.taxonomy",
        "igdb.game_modes",
        "igdb.themes",
        "igdb.player_perspectives",
        "igdb.source_scope_limitation",
    ]
    assert [fact.draft.fact_type for fact in facts] == [
        "game_profile",
        "game_profile",
        "game_profile",
        "game_profile",
        "game_profile",
        "game_profile",
        "core_experience",
        "core_experience",
        "core_experience",
        "limitation",
    ]
    assert all(fact.draft.classification == "observation" for fact in facts)
    assert all(fact.draft.subject for fact in facts)
    assert all(fact.draft.conflict_group is None for fact in facts)
    assert [reference.locator for reference in facts[0].draft.source_references] == [
        "json:igdb_game_profile_source_v1#/canonical_title",
        "json:igdb_game_profile_source_v1#/source_game_id",
    ]
    assert facts[0].draft.statement == (
        'IGDB identifies the exact-ID game profile as "Synthetic Quest" '
        "with source game ID 1942."
    )
    assert facts[1].draft.statement == (
        "IGDB lists developers: Dev. IGDB lists publishers: Pub."
    )
    assert facts[2].draft.statement == (
        "IGDB reports the first release date as 2023-11-14 UTC."
    )
    assert facts[-1].draft.statement == (
        "One exact-ID IGDB game-profile source was collected; no second source "
        "was collected and no provider fallback was used."
    )
    rendered = " ".join(fact.draft.statement.casefold() for fact in facts)
    for forbidden in (
        "strength",
        "weakness",
        "market performance",
        "player feedback",
        "official developer",
        "official publisher",
    ):
        assert forbidden not in rendered


def test_projector_optional_relationship_and_projection_limitations() -> None:
    platforms = [
        {"name": f"Platform {index}"} for index in range(PROJECTED_LIST_CAP + 1)
    ]
    long_summary = "S" * (SUMMARY_PROJECTED_SCALARS + 1)
    _, _, material = _selected_material(
        version_title="Edition",
        version_parent={"id": 12, "name": "Parent Edition"},
        parent_game={"id": 13, "name": "Parent Game"},
        platforms=platforms,
        summary=long_summary,
    )

    facts = IgdbStructuredFactProjector().project(material)
    by_owner = {fact.owner_key: fact for fact in facts}

    relationship = by_owner["igdb.version_relationship"].draft
    assert relationship.statement == (
        'IGDB reports the version title as "Edition". '
        'IGDB links the version parent to "Parent Edition" (ID 12). '
        'IGDB links the parent game to "Parent Game" (ID 13).'
    )
    assert [reference.locator for reference in relationship.source_references] == [
        "json:igdb_game_profile_source_v1#/version_title",
        "json:igdb_game_profile_source_v1#/version_parent",
        "json:igdb_game_profile_source_v1#/parent_game",
    ]
    platforms_fact = by_owner["igdb.platforms"].draft
    assert platforms_fact.limitation == (
        "Statement represents 8 of 12 available projected values for platforms."
    )
    projection_limit = by_owner["igdb.projection_bound_limitation"].draft
    assert "2 truncation events" in projection_limit.statement
    assert "platforms, summary" in projection_limit.statement
    assert str(PROJECTED_LIST_CAP) in projection_limit.statement
    assert str(SUMMARY_PROJECTED_SCALARS) in projection_limit.statement
    assert projection_limit.source_references[0].locator.endswith(
        "#/projection_limitations"
    )


def test_projector_uses_whole_values_and_explicit_pre_fact_statement_budgets() -> None:
    _, _, material = _selected_material()
    assert material.structured_projection is not None
    long_values = tuple(f"{index:02d}-" + ("X" * 197) for index in range(12))
    projection = replace(
        material.structured_projection,
        canonical_title="T" * 180,
        developers=long_values,
        publishers=long_values,
        platforms=long_values,
        genres=long_values,
        game_modes=long_values,
        themes=long_values,
        player_perspectives=long_values,
        game_type="Y" * 200,
        game_status="Z" * 200,
        version_title="V" * 200,
        version_parent=(12, "P" * 200),
        parent_game=(13, "G" * 200),
        release_dates=tuple(
            (
                1_700_000_000 + index,
                "H" * 200,
                "L" * 200,
                "R" * 200,
                "S" * 200,
            )
            for index in range(12)
        ),
    )
    extreme = replace(material, structured_projection=projection)

    facts = IgdbStructuredFactProjector().project(extreme)

    assert facts
    assert all(len(item.draft.statement) <= 800 for item in facts)
    limited = {
        item.owner_key: item.draft.limitation
        for item in facts
        if item.draft.limitation is not None
    }
    assert {
        "igdb.version_relationship",
        "igdb.organizations",
        "igdb.release_context",
        "igdb.platforms",
        "igdb.taxonomy",
        "igdb.game_modes",
        "igdb.themes",
        "igdb.player_perspectives",
    } <= set(limited)
    assert "available projected" in (limited["igdb.platforms"] or "")
    platform_statement = next(
        item.draft.statement for item in facts if item.owner_key == "igdb.platforms"
    )
    assert long_values[0] in platform_statement
    assert long_values[0][:-1] + "truncated" not in platform_statement


def test_projector_omits_null_empty_fields_but_always_emits_scope() -> None:
    profile = project_igdb_game_profile(
        [
            {
                "id": 1942,
                "name": "Synthetic Quest",
                "url": "https://www.igdb.com/games/synthetic-quest",
            }
        ],
        1942,
        retrieved_at=_NOW,
    )
    _, material = build_igdb_validated_material(profile, revision=7)
    facts = IgdbStructuredFactProjector().project(material)
    assert [fact.owner_key for fact in facts] == [
        "igdb.identity",
        "igdb.source_scope_limitation",
    ]
    assert all(
        "canonical_url" not in reference.locator
        and "schema_version" not in reference.locator
        for fact in facts
        for reference in fact.draft.source_references
    )


def test_projector_represents_a_nonempty_release_row_with_no_populated_fields() -> None:
    _, _, material = _selected_material()
    assert material.structured_projection is not None
    projection = replace(
        material.structured_projection,
        release_dates=((None, None, None, None, None),),
    )

    facts = IgdbStructuredFactProjector().project(
        replace(material, structured_projection=projection)
    )

    release_fact = next(
        fact.draft for fact in facts if fact.owner_key == "igdb.release_context"
    )
    assert release_fact.statement == (
        "IGDB reports release context: row 1 has no populated bounded release fields."
    )
    assert release_fact.limitation is None


def test_selected_owned_merge_is_deterministic_first_and_zero_fact_safe() -> None:
    _, research_object, material = _selected_material()
    plan = selected_igdb_profile_budget()
    deterministic = IgdbStructuredFactProjector().project(material)

    empty = FactExtractionResult()
    extracted = bind_extracted_drafts(
        empty,
        (material,),
        plan,
        fixture_owner=False,
    )
    merged = merge_owned_drafts(
        deterministic,
        extracted,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        sources=(material,),
        plan=plan,
    )
    assert tuple(merged.facts) == tuple(item.draft for item in deterministic)

    source_id = material.material.source_record.source_id
    extraction = FactExtractionResult(
        facts=(
            _extracted_fact(source_id),
            _extracted_fact(
                source_id,
                fact_type="core_experience",
                statement="The summary describes the bounded core experience.",
            ),
            _extracted_fact(
                source_id,
                locator=IGDB_STORYLINE_LOCATOR,
                fact_type="core_experience",
                statement="The storyline describes the bounded core experience.",
            ),
        )
    )
    extracted = bind_extracted_drafts(
        extraction,
        (material,),
        plan,
        fixture_owner=False,
    )
    assert [item.owner_key for item in extracted] == [
        "summary.product_positioning",
        "summary.core_experience",
        "storyline.core_experience",
    ]
    merged = merge_owned_drafts(
        deterministic,
        extracted,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        sources=(material,),
        plan=plan,
    )
    assert tuple(merged.facts[: len(deterministic)]) == tuple(
        item.draft for item in deterministic
    )
    assert tuple(merged.facts[len(deterministic) :]) == extraction.facts


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        ("structured_locator", "segment"),
        ("wrong_type", "Summary"),
        ("wrong_classification", "owner"),
        ("conflict", "owner"),
        ("unknown_source", "unknown"),
        ("unknown_locator", "segment"),
    ],
)
def test_selected_extractor_owner_violations_fail_closed(
    mutation: str,
    expected: str,
) -> None:
    _, _, material = _selected_material()
    source_id = material.material.source_record.source_id
    fact = _extracted_fact(source_id)
    if mutation == "structured_locator":
        reference = fact.source_references[0].model_copy(
            update={"locator": ("json:igdb_game_profile_source_v1#/canonical_title")}
        )
        fact = fact.model_copy(update={"source_references": (reference,)})
    elif mutation == "wrong_type":
        fact = fact.model_copy(update={"fact_type": "game_profile"})
    elif mutation == "wrong_classification":
        fact = fact.model_copy(update={"classification": "observation"})
    elif mutation == "conflict":
        fact = fact.model_copy(update={"conflict_group": "synthetic"})
    elif mutation == "unknown_source":
        reference = fact.source_references[0].model_copy(
            update={"source_id": "src-ffffffffffff"}
        )
        fact = fact.model_copy(update={"source_references": (reference,)})
    else:
        reference = fact.source_references[0].model_copy(
            update={"locator": "text:source_material_text_v1#body"}
        )
        fact = fact.model_copy(update={"source_references": (reference,)})

    with pytest.raises(FactProjectionValidationError, match=expected):
        bound = bind_extracted_drafts(
            FactExtractionResult(facts=(fact,)),
            (material,),
            selected_igdb_profile_budget(),
            fixture_owner=False,
        )
        validate_owned_drafts(
            material.material.source_record.research_object_id,
            material.material.source_record.research_object_revision,
            (material,),
            bound,
            selected_igdb_profile_budget(),
        )


def test_structured_owner_rejects_text_locator_duplicate_slot_and_wrong_revision() -> (
    None
):
    _, research_object, material = _selected_material()
    plan = selected_igdb_profile_budget()
    deterministic = IgdbStructuredFactProjector().project(material)
    first = deterministic[0]
    text_reference = first.draft.source_references[0].model_copy(
        update={"locator": IGDB_SUMMARY_LOCATOR}
    )
    bad_projector = replace(
        first,
        draft=first.draft.model_copy(update={"source_references": (text_reference,)}),
    )
    with pytest.raises(FactProjectionValidationError, match="forbidden"):
        validate_owned_drafts(
            research_object.research_object_id,
            research_object.revision,
            (material,),
            (bad_projector,),
            plan,
        )

    second = replace(
        first,
        draft=first.draft.model_copy(
            update={"statement": first.draft.statement + " Duplicate slot."}
        ),
    )
    with pytest.raises(FactProjectionValidationError, match="slot budget"):
        validate_owned_drafts(
            research_object.research_object_id,
            research_object.revision,
            (material,),
            (first, second),
            plan,
        )

    with pytest.raises(FactProjectionValidationError, match="revision"):
        validate_owned_drafts(
            research_object.research_object_id,
            research_object.revision + 1,
            (material,),
            deterministic,
            plan,
        )


def _fixture_owned(
    fact_types: tuple[FactType, ...],
    *,
    conflicts_after_first: bool = False,
) -> tuple[OwnedFactDraft, ...]:
    _, materials = load_normalized()
    source_id = materials[0].source_record.source_id
    owned: list[OwnedFactDraft] = []
    for index, fact_type in enumerate(fact_types):
        owned.append(
            OwnedFactDraft(
                owner="checked_in_fixture",
                owner_key=f"fixture.synthetic.{index}",
                draft=FactDraft(
                    fact_type=fact_type,
                    subject=f"Synthetic subject {index}",
                    statement=f"Synthetic statement {index}.",
                    classification="observation",
                    source_references=(
                        SourceReference(
                            source_id=source_id,
                            locator=f"legacy fixture locator {index}",
                        ),
                    ),
                    conflict_group=(
                        f"synthetic-conflict-{index}"
                        if conflicts_after_first and index > 0
                        else None
                    ),
                ),
            )
        )
    return tuple(owned)


def _validate_fixture_owned(drafts: tuple[OwnedFactDraft, ...]) -> None:
    research_object, materials = load_normalized()
    validate_owned_drafts(
        research_object.research_object_id,
        research_object.revision,
        build_generic_text_materials(materials),
        drafts,
        checked_in_fixture_budget(),
    )


def test_fixture_legacy_locators_and_order_remain_an_explicit_exception() -> None:
    research_object, materials = load_normalized()
    from research_report_test_support import load_extraction

    extraction = FactExtractionResult(facts=load_extraction().facts)
    wrappers = build_generic_text_materials(materials)
    owned = bind_extracted_drafts(
        extraction,
        wrappers,
        checked_in_fixture_budget(),
        fixture_owner=True,
    )
    merged = merge_owned_drafts(
        (),
        owned,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        sources=wrappers,
        plan=checked_in_fixture_budget(),
    )
    assert tuple(merged.facts) == extraction.facts
    assert merged.facts[0].source_references[0].locator == (
        "synthetic metadata identity paragraph"
    )


def _repeat_fact_type(fact_type: FactType, count: int) -> tuple[FactType, ...]:
    return (fact_type,) * count


def test_general_budget_accepts_exact_43_distribution_and_rejects_44() -> None:
    exact_types = (
        _repeat_fact_type("game_profile", 8)
        + _repeat_fact_type("product_positioning", 4)
        + _repeat_fact_type("core_experience", 5)
        + _repeat_fact_type("strength_signal", 4)
        + _repeat_fact_type("weakness_signal", 4)
        + _repeat_fact_type("player_feedback_signal", 4)
        + _repeat_fact_type("competitor_signal", 5)
        + _repeat_fact_type("recent_development", 3)
        + _repeat_fact_type("opportunity_signal", 3)
        + ("next_check",)
        + _repeat_fact_type("limitation", 2)
    )
    assert len(exact_types) == 43
    exact = _fixture_owned(exact_types)
    _validate_fixture_owned(exact)

    with pytest.raises(FactProjectionValidationError, match="Publishable"):
        _validate_fixture_owned((*exact, _fixture_owned(("risk_signal",))[0]))


def test_total_draft_budget_accepts_64_and_rejects_65_without_slicing() -> None:
    exact = _fixture_owned(
        tuple("game_profile" for _ in range(64)),
        conflicts_after_first=True,
    )
    _validate_fixture_owned(exact)
    over = (
        *exact,
        replace(
            exact[-1],
            owner_key="fixture.synthetic.64",
            draft=exact[-1].draft.model_copy(
                update={
                    "subject": "Synthetic subject 64",
                    "statement": "Synthetic statement 64.",
                    "conflict_group": "synthetic-conflict-64",
                }
            ),
        ),
    )
    with pytest.raises(FactProjectionValidationError, match="Total draft"):
        _validate_fixture_owned(over)


@pytest.mark.parametrize(
    ("fact_type", "accepted", "rejected"),
    [
        ("game_profile", 8, 9),
        ("core_experience", 5, 6),
        ("limitation", 2, 3),
    ],
)
def test_per_section_caps_fail_instead_of_truncating(
    fact_type: FactType,
    accepted: int,
    rejected: int,
) -> None:
    _validate_fixture_owned(_fixture_owned(tuple(fact_type for _ in range(accepted))))
    with pytest.raises(FactProjectionValidationError, match="Per-section"):
        _validate_fixture_owned(
            _fixture_owned(tuple(fact_type for _ in range(rejected)))
        )


def test_exact_duplicate_fails_but_semantic_similarity_is_not_deduplicated() -> None:
    first = _fixture_owned(("game_profile",))[0]
    with pytest.raises(FactProjectionValidationError, match="duplicated"):
        _validate_fixture_owned((first, first))

    second = replace(
        first,
        owner_key="fixture.synthetic.2",
        draft=first.draft.model_copy(
            update={"statement": "Synthetic statement 0 with one more detail."}
        ),
    )
    _validate_fixture_owned((first, second))


def test_selected_plan_reaches_exact_fifteen_and_rejects_sixteen() -> None:
    platforms = [
        {"name": f"Platform {index}"} for index in range(PROJECTED_LIST_CAP + 1)
    ]
    _, research_object, material = _selected_material(
        version_title="Edition",
        platforms=platforms,
    )
    plan = selected_igdb_profile_budget()
    deterministic = IgdbStructuredFactProjector().project(material)
    assert len(deterministic) == 12
    assert sum(item.draft.fact_type == "game_profile" for item in deterministic) == 7
    assert sum(item.draft.fact_type == "core_experience" for item in deterministic) == 3
    assert sum(item.draft.fact_type == "limitation" for item in deterministic) == 2

    source_id = material.material.source_record.source_id
    extraction = FactExtractionResult(
        facts=(
            _extracted_fact(source_id),
            _extracted_fact(
                source_id,
                fact_type="core_experience",
                statement="Summary core experience.",
            ),
            _extracted_fact(
                source_id,
                locator=IGDB_STORYLINE_LOCATOR,
                fact_type="core_experience",
                statement="Storyline core experience.",
            ),
        )
    )
    extracted = bind_extracted_drafts(
        extraction,
        (material,),
        plan,
        fixture_owner=False,
    )
    merged = merge_owned_drafts(
        deterministic,
        extracted,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        sources=(material,),
        plan=plan,
    )
    assert len(merged.facts) == 15

    sixteenth = replace(
        extracted[0],
        draft=extracted[0].draft.model_copy(
            update={"statement": "Second product positioning draft."}
        ),
    )
    with pytest.raises(FactProjectionValidationError, match="Total draft"):
        merge_owned_drafts(
            deterministic,
            (*extracted, sixteenth),
            research_object_id=research_object.research_object_id,
            research_object_revision=research_object.revision,
            sources=(material,),
            plan=plan,
        )


def test_private_extraction_result_accepts_zero_and_caps_at_64() -> None:
    assert FactExtractionResult().facts == ()
    one = _fixture_owned(("game_profile",))[0].draft
    assert len(FactExtractionResult(facts=(one,)).facts) == 1
    assert len(FactExtractionResult(facts=tuple(one for _ in range(64))).facts) == 64
    with pytest.raises(ValidationError):
        FactExtractionResult(facts=tuple(one for _ in range(65)))
