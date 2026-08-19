from __future__ import annotations

import json
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime

import pytest
from pydantic import AnyHttpUrl, TypeAdapter

from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    FactProjectionValidationError,
    selected_igdb_profile_budget,
    selected_igdb_steam_player_feedback_budget,
    selected_igdb_steam_store_budget,
)
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.models import (
    FactDraft,
    FactType,
    ResearchObject,
    ResearchObjectInput,
    SourceReference,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedSteamUserReviewProjectedSourceMaterial,
)
from game_market_intel.research_reports.steam_user_review_fact_projector import (
    SteamUserReviewLimitationProjector,
)
from game_market_intel.research_reports.steam_user_review_source_projection import (
    build_steam_user_review_validated_material,
)
from game_market_intel.research_reports.steam_user_review_trust import (
    STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY,
    STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY,
    STEAM_USER_REVIEW_WORDING_POLICY,
    ReviewSupportMode,
    _validate_overlap,
    steam_user_review_quotation_overlap_metadata,
    steam_user_review_quotation_overlap_threshold,
    validate_steam_user_review_extraction,
)
from game_market_intel.sources.steam_user_reviews import (
    SteamReviewLanguage,
    SteamReviewPolarity,
    SteamUserReviewPairFailure,
    SteamUserReviewPairResult,
    SteamUserReviewsCollection,
    SteamUserReviewsHttpResponse,
    SteamUserReviewStratumProjectionV1,
    project_steam_user_review_response,
)

_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)
_ENGLISH_TEXTS = (
    "Fake sample alpha describes responsive controls and readable encounter pacing.",
    "Fake sample beta describes useful progression and clear tactical choices.",
    "Fake sample gamma describes stable performance and understandable feedback.",
    "Fake sample delta describes varied challenges and coherent combat flow.",
)
_CHINESE_TEXTS = (
    "虚构样本甲描述战斗节奏清晰而且操作反馈稳定流畅",
    "虚构样本乙描述成长路线明确而且策略选择容易理解",
    "虚构样本丙描述画面信息清楚而且关卡变化保持连贯",
    "虚构样本丁描述合作体验顺畅而且挑战设计层次分明",
)


def _research_object() -> ResearchObject:
    value = ResearchObjectInput(
        title="Synthetic Quest",
        canonical_source="IGDB",
        canonical_source_id="1942",
        canonical_url=_URL_ADAPTER.validate_python(
            "https://www.igdb.com/games/synthetic-quest"
        ),
        revision=7,
    )
    return ResearchObject(
        **value.model_dump(),
        research_object_id=create_research_object_id(value),
    )


def _projection(
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    *,
    texts: tuple[str, ...] | None = None,
) -> SteamUserReviewStratumProjectionV1:
    selected = texts or (_ENGLISH_TEXTS if language == "english" else _CHINESE_TEXTS)
    reviews = [
        {
            "language": language,
            "review": text,
            "timestamp_created": 1_700_000_000 + index,
            "timestamp_updated": 1_700_000_100 + index,
            "voted_up": polarity == "positive",
            "steam_purchase": index % 2 == 0,
            "received_for_free": index % 2 == 1,
            "written_during_early_access": index == 0,
            "author": {"steamid": "76561198000000000"},
            "recommendationid": f"private-{index}",
            "developer_response": "private response",
        }
        for index, text in enumerate(selected)
    ]
    body = json.dumps(
        {
            "success": 1,
            "reviews": reviews,
            "query_summary": {"num_reviews": len(reviews)},
            "cursor": "ignored",
            "unknown": {"private": True},
        },
        ensure_ascii=False,
    ).encode("utf-8")
    return project_steam_user_review_response(
        SteamUserReviewsHttpResponse(
            status_code=200,
            content_type="application/json; charset=utf-8",
            content_encoding="identity",
            content_length=str(len(body)),
            body=body,
        ),
        steam_app_id=1145360,
        language=language,
        polarity=polarity,
        retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
    )


def _material(
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    *,
    texts: tuple[str, ...] | None = None,
) -> ValidatedSteamUserReviewProjectedSourceMaterial:
    return build_steam_user_review_validated_material(
        _research_object(),
        _projection(language, polarity, texts=texts),
    )


def _reference(
    material: ValidatedSteamUserReviewProjectedSourceMaterial, index: int
) -> SourceReference:
    return SourceReference(
        source_id=material.material.source_record.source_id,
        locator=material.unstructured_segments[index].locator,
    )


def _fact(
    fact_type: FactType,
    statement: str,
    references: tuple[SourceReference, ...],
    *,
    subject: str = "Bounded fake review aggregate",
    limitation: str | None = None,
    conflict_group: str | None = None,
) -> FactDraft:
    return FactDraft(
        fact_type=fact_type,
        subject=subject,
        statement=statement,
        classification="quotation_summary",
        source_references=references,
        conflict_group=conflict_group,
        limitation=limitation,
    )


def test_source_record_is_count_only_and_private_projection_keeps_exact_locators() -> (
    None
):
    material = _material("schinese", "positive")
    record = material.material.source_record
    public = json.dumps(record.model_dump(mode="json"), ensure_ascii=False)
    assert record.source_family == "player_feedback"
    assert record.source_type == "steam_user_reviews_recent_simplified_chinese_positive"
    assert record.provider_source_id == "1145360:schinese:positive"
    assert str(record.canonical_url) == (
        "https://store.steampowered.com/appreviews/1145360?json=1&filter=recent&"
        "language=schinese&cursor=%2A&review_type=positive&purchase_type=all&"
        "num_per_page=20"
    )
    assert record.safe_excerpt == (
        "Four recent Simplified Chinese positive Steam reviews were included in "
        "the bounded analysis sample."
    )
    assert "received=4; eligible_unique=4; projected=4" in (record.time_scope or "")
    assert "oldest_projected_at=2023-11-14T22:13:20Z" in (record.time_scope or "")
    assert "虚构样本" not in public
    assert "7656119" not in public
    assert "private-" not in public
    assert tuple(segment.locator for segment in material.unstructured_segments) == (
        "reviews[schinese:positive:01]",
        "reviews[schinese:positive:02]",
        "reviews[schinese:positive:03]",
        "reviews[schinese:positive:04]",
    )
    assert all(
        segment.allowed_fact_types == ("strength_signal", "player_feedback_signal")
        and segment.allowed_classifications == ("quotation_summary",)
        for segment in material.unstructured_segments
    )


def test_new_budget_has_exact_dynamic_sources_slots_caps_and_old_totals() -> None:
    english = (_material("english", "positive"), _material("english", "negative"))
    schinese = (
        _material("schinese", "positive"),
        _material("schinese", "negative"),
    )
    expected_caps = (
        ("game_profile", 7),
        ("product_positioning", 4),
        ("core_experience_and_differentiation", 5),
        ("strengths", 4),
        ("weaknesses_and_player_pain_points", 4),
        ("player_feedback_themes", 4),
        ("competitor_comparison", 0),
        ("recent_developments", 0),
        ("opportunities_and_risks", 0),
        ("agent_summary_and_next_checks", 0),
        ("evidence_and_limitations", 4),
    )
    for reviews, source_count in (((), 2), (english, 4), ((*english, *schinese), 6)):
        plan = selected_igdb_steam_player_feedback_budget(reviews)
        assert plan.preset_id == "selected_igdb_steam_store_player_feedback_v1"
        assert plan.total_draft_cap == plan.publishable_ordinary_fact_cap == 32
        assert plan.section_caps == expected_caps
        assert len(plan.source_slots) == source_count
    assert selected_igdb_profile_budget().total_draft_cap == 15
    assert selected_igdb_steam_store_budget().total_draft_cap == 18


def test_valid_language_specific_strength_and_feedback_support_are_accepted() -> None:
    positive = _material("english", "positive")
    negative = _material("english", "negative")
    strength = _fact(
        "strength_signal",
        "Within the recent English Steam review sample, the bounded fake aggregate "
        "notes clear moment-to-moment interaction.",
        (_reference(positive, 0), _reference(positive, 1)),
    )
    feedback = _fact(
        "player_feedback_signal",
        "Within the recent English Steam review sample, the bounded fake aggregate "
        "contains both favorable and critical themes.",
        (
            _reference(positive, 0),
            _reference(positive, 1),
            _reference(positive, 2),
            _reference(negative, 0),
            _reference(negative, 1),
            _reference(negative, 2),
        ),
    )
    extraction = FactExtractionResult(facts=(strength, feedback))
    validate_steam_user_review_extraction(
        extraction,
        (positive, negative),
        research_title="Synthetic Quest",
        support_modes={0: "positive", 1: "contested"},
    )


def test_cross_language_distribution_policy_is_exact_and_immutable() -> None:
    assert (
        STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY.minimum_references_per_language
        == (("english", 2), ("schinese", 2))
    )
    assert STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY.required_language_pairs == (
        "english",
        "schinese",
    )


@pytest.mark.parametrize(
    ("english_count", "schinese_count"),
    [(2, 2), (3, 2), (2, 3), (3, 3)],
)
def test_valid_cross_language_reference_distributions_are_accepted(
    english_count: int,
    schinese_count: int,
) -> None:
    english_positive = _material("english", "positive")
    english_negative = _material("english", "negative")
    schinese_positive = _material("schinese", "positive")
    schinese_negative = _material("schinese", "negative")
    references = tuple(
        _reference(english_positive, index) for index in range(english_count)
    ) + tuple(_reference(schinese_positive, index) for index in range(schinese_count))
    fact = _fact(
        "player_feedback_signal",
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, the bounded fake aggregates note a shared interaction theme.",
        references,
    )
    validate_steam_user_review_extraction(
        FactExtractionResult(facts=(fact,)),
        (
            english_positive,
            english_negative,
            schinese_positive,
            schinese_negative,
        ),
        research_title="Synthetic Quest",
        support_modes={0: "positive"},
    )


@pytest.mark.parametrize(
    ("english_count", "schinese_count"),
    [(1, 3), (3, 1), (1, 4), (4, 1)],
)
def test_cross_language_reference_concentration_is_rejected(
    english_count: int,
    schinese_count: int,
) -> None:
    english_positive = _material("english", "positive")
    english_negative = _material("english", "negative")
    schinese_positive = _material("schinese", "positive")
    schinese_negative = _material("schinese", "negative")
    references = tuple(
        _reference(english_positive, index) for index in range(english_count)
    ) + tuple(_reference(schinese_positive, index) for index in range(schinese_count))
    fact = _fact(
        "player_feedback_signal",
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, the bounded fake aggregates note a shared interaction theme.",
        references,
    )
    with pytest.raises(
        FactProjectionValidationError,
        match="requires two references per language",
    ):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            (
                english_positive,
                english_negative,
                schinese_positive,
                schinese_negative,
            ),
            research_title="Synthetic Quest",
            support_modes={0: "positive"},
        )


@pytest.mark.parametrize(
    ("support_mode", "reference_specs", "message"),
    [
        (
            "contested",
            (
                ("english", "positive", 0),
                ("english", "positive", 1),
                ("schinese", "positive", 0),
                ("schinese", "negative", 1),
            ),
            "Contested support requires both polarities in each language",
        ),
        (
            "contested",
            (
                ("english", "positive", 0),
                ("english", "negative", 1),
                ("schinese", "negative", 0),
                ("schinese", "negative", 1),
            ),
            "Contested support requires both polarities in each language",
        ),
        (
            "contested",
            (
                ("english", "positive", 0),
                ("english", "positive", 1),
                ("schinese", "negative", 0),
                ("schinese", "negative", 1),
            ),
            "Contested support requires both polarities in each language",
        ),
        (
            "positive",
            (
                ("english", "positive", 0),
                ("english", "positive", 1),
                ("schinese", "positive", 0),
                ("schinese", "negative", 1),
            ),
            "Positive support mode contains a non-positive locator",
        ),
        (
            "negative",
            (
                ("english", "negative", 0),
                ("english", "negative", 1),
                ("schinese", "positive", 0),
                ("schinese", "negative", 1),
            ),
            "Negative support mode contains a non-negative locator",
        ),
    ],
    ids=(
        "contested_english_lacks_negative",
        "contested_schinese_lacks_positive",
        "contested_global_mix_is_locally_unmixed",
        "positive_rejects_mixed_polarity",
        "negative_rejects_mixed_polarity",
    ),
)
def test_cross_language_support_mode_polarity_distribution_is_fail_closed(
    support_mode: ReviewSupportMode,
    reference_specs: tuple[tuple[SteamReviewLanguage, SteamReviewPolarity, int], ...],
    message: str,
) -> None:
    materials = {
        ("english", "positive"): _material("english", "positive"),
        ("english", "negative"): _material("english", "negative"),
        ("schinese", "positive"): _material("schinese", "positive"),
        ("schinese", "negative"): _material("schinese", "negative"),
    }
    references = tuple(
        _reference(materials[(language, polarity)], index)
        for language, polarity, index in reference_specs
    )
    fact = _fact(
        "player_feedback_signal",
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, the cited items support a bounded synthetic theme.",
        references,
    )

    with pytest.raises(FactProjectionValidationError, match=message):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            tuple(materials.values()),
            research_title="Synthetic Quest",
            support_modes={0: support_mode},
        )


@pytest.mark.parametrize(
    ("support_mode", "reference_specs"),
    [
        (
            "positive",
            (
                ("english", "positive", 0),
                ("english", "positive", 1),
                ("schinese", "positive", 0),
                ("schinese", "positive", 1),
            ),
        ),
        (
            "negative",
            (
                ("english", "negative", 0),
                ("english", "negative", 1),
                ("schinese", "negative", 0),
                ("schinese", "negative", 1),
            ),
        ),
        (
            "contested",
            (
                ("english", "positive", 0),
                ("english", "negative", 1),
                ("schinese", "positive", 0),
                ("schinese", "negative", 1),
            ),
        ),
    ],
)
def test_valid_cross_language_support_mode_polarity_distributions_are_accepted(
    support_mode: ReviewSupportMode,
    reference_specs: tuple[tuple[SteamReviewLanguage, SteamReviewPolarity, int], ...],
) -> None:
    materials = {
        ("english", "positive"): _material("english", "positive"),
        ("english", "negative"): _material("english", "negative"),
        ("schinese", "positive"): _material("schinese", "positive"),
        ("schinese", "negative"): _material("schinese", "negative"),
    }
    references = tuple(
        _reference(materials[(language, polarity)], index)
        for language, polarity, index in reference_specs
    )
    fact = _fact(
        "player_feedback_signal",
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, the cited items support a bounded synthetic theme.",
        references,
    )

    validate_steam_user_review_extraction(
        FactExtractionResult(facts=(fact,)),
        tuple(materials.values()),
        research_title="Synthetic Quest",
        support_modes={0: support_mode},
    )


def test_population_wording_policy_is_exact_and_immutable() -> None:
    assert STEAM_USER_REVIEW_WORDING_POLICY.scope == "bounded_sample_only"
    assert STEAM_USER_REVIEW_WORDING_POLICY.prohibited_population_phrases == (
        "Chinese players think",
        "Western players think",
        "China prefers",
        "Global players agree",
        "Players generally",
        "Most users",
        "The Steam community agrees",
        "representative",
        "market preference",
        "national preference",
        "prevalence",
    )
    assert STEAM_USER_REVIEW_WORDING_POLICY.forbidden_generalized_actor_subjects == (
        "Players",
        "The players",
        "Some players",
        "Many players",
        "Users",
        "The users",
        "Some users",
        "Reviewers",
        "The reviewers",
        "Some reviewers",
        "The community",
        "The Steam community",
    )
    assert STEAM_USER_REVIEW_WORDING_POLICY.numeric_percentage_claims_forbidden
    assert STEAM_USER_REVIEW_WORDING_POLICY.preferred_sample_centric_subjects == (
        "the cited reviews",
        "the bounded sample",
        "the sampled feedback",
        "the cited positive items",
        "the cited negative items",
        "the cited English and Simplified Chinese items",
    )


@pytest.mark.parametrize(
    "prohibited",
    [
        variant
        for phrase in STEAM_USER_REVIEW_WORDING_POLICY.prohibited_population_phrases
        for variant in (phrase, phrase.swapcase())
    ],
)
def test_every_prohibited_population_phrase_rejects_the_complete_extraction(
    prohibited: str,
) -> None:
    positive = _material("english", "positive")
    fact = _fact(
        "strength_signal",
        "Within the recent English Steam review sample, " + prohibited + ".",
        (_reference(positive, 0), _reference(positive, 1)),
    )
    with pytest.raises(FactProjectionValidationError):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            (positive,),
            research_title="Synthetic Quest",
            support_modes={0: "positive"},
        )


@pytest.mark.parametrize(
    "prohibited",
    [
        "88% of players",
        "88.5 % of reviewers",
        "８８％ of users",
        "Ｐｌａｙｅｒｓ　ｇｅｎｅｒａｌｌｙ described a synthetic interaction",
    ],
)
def test_percentage_and_nfkc_population_wording_remain_rejected(
    prohibited: str,
) -> None:
    positive = _material("english", "positive")
    fact = _fact(
        "strength_signal",
        "Within the recent English Steam review sample, " + prohibited + ".",
        (_reference(positive, 0), _reference(positive, 1)),
    )
    with pytest.raises(FactProjectionValidationError):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            (positive,),
            research_title="Synthetic Quest",
            support_modes={0: "positive"},
        )


@pytest.mark.parametrize(
    ("scope", "statement"),
    [
        (
            "english_positive",
            "Within the recent English Steam review sample, players praised the "
            "movement.",
        ),
        (
            "english_positive",
            "Within the recent English Steam review sample, players found the "
            "controls satisfying.",
        ),
        (
            "english_negative",
            "Within the recent English Steam review sample, some players criticized "
            "the stages.",
        ),
        (
            "english_positive",
            "Within the recent English Steam review sample, users enjoyed the pacing.",
        ),
        (
            "schinese_negative",
            "Within the recent Simplified Chinese Steam review sample, reviewers "
            "disliked the controls.",
        ),
        (
            "cross_positive",
            "Observed in both the recent English and Simplified Chinese Steam review "
            "samples, players in both languages praised the fast-paced gameplay.",
        ),
        (
            "english_positive",
            "Within the recent English Steam review sample, pLaYeRs praised the "
            "movement.",
        ),
        (
            "english_positive",
            "Within the recent English Steam review sample, Ｐｌａｙｅｒｓ praised the "
            "movement.",
        ),
    ],
)
def test_generalized_actor_subject_framing_rejects_the_complete_extraction(
    scope: str,
    statement: str,
) -> None:
    english_positive = _material("english", "positive")
    english_negative = _material("english", "negative")
    schinese_positive = _material("schinese", "positive")
    schinese_negative = _material("schinese", "negative")
    fact_type: FactType
    materials: tuple[ValidatedSteamUserReviewProjectedSourceMaterial, ...]
    references: tuple[SourceReference, ...]
    if scope == "english_positive":
        fact_type = "strength_signal"
        materials = (english_positive,)
        references = (
            _reference(english_positive, 0),
            _reference(english_positive, 1),
        )
    elif scope == "english_negative":
        fact_type = "weakness_signal"
        materials = (english_negative,)
        references = (
            _reference(english_negative, 0),
            _reference(english_negative, 1),
        )
    elif scope == "schinese_negative":
        fact_type = "weakness_signal"
        materials = (schinese_negative,)
        references = (
            _reference(schinese_negative, 0),
            _reference(schinese_negative, 1),
        )
    else:
        fact_type = "player_feedback_signal"
        materials = (
            english_positive,
            english_negative,
            schinese_positive,
            schinese_negative,
        )
        references = (
            _reference(english_positive, 0),
            _reference(english_positive, 1),
            _reference(schinese_positive, 0),
            _reference(schinese_positive, 1),
        )
    with pytest.raises(FactProjectionValidationError):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(_fact(fact_type, statement, references),)),
            materials,
            research_title="Synthetic Quest",
            support_modes={0: "negative" if "negative" in scope else "positive"},
        )


def test_required_sample_centric_subject_framing_cases_remain_lawful() -> None:
    english_positive = _material("english", "positive")
    english_negative = _material("english", "negative")
    schinese_positive = _material("schinese", "positive")
    schinese_negative = _material("schinese", "negative")
    facts = (
        _fact(
            "strength_signal",
            "Within the recent English Steam review sample, the cited positive "
            "reviews praise the movement.",
            (_reference(english_positive, 0), _reference(english_positive, 1)),
        ),
        _fact(
            "weakness_signal",
            "Within the recent English Steam review sample, the cited negative "
            "reviews describe dissatisfaction with the controls.",
            (_reference(english_negative, 0), _reference(english_negative, 1)),
        ),
        _fact(
            "weakness_signal",
            "Within the recent Simplified Chinese Steam review sample, the bounded "
            "sample contains criticism of later-stage mechanics.",
            (_reference(schinese_negative, 0), _reference(schinese_negative, 1)),
        ),
        _fact(
            "player_feedback_signal",
            "Observed in both the recent English and Simplified Chinese Steam review "
            "samples, the cited items support a shared positive theme around "
            "fast-paced play.",
            (
                _reference(english_positive, 0),
                _reference(english_positive, 1),
                _reference(schinese_positive, 0),
                _reference(schinese_positive, 1),
            ),
        ),
    )
    validate_steam_user_review_extraction(
        FactExtractionResult(facts=facts),
        (
            english_positive,
            english_negative,
            schinese_positive,
            schinese_negative,
        ),
        research_title="Synthetic Quest",
        support_modes={0: "positive", 1: "negative", 2: "negative", 3: "positive"},
    )


@pytest.mark.parametrize(
    "sample_centric_statement",
    [
        "The cited reviews discuss player difficulty expectations.",
        "The bounded sample includes references to users learning complex controls.",
        "The sampled feedback describes reviewer frustration with one mechanic.",
    ],
)
def test_actor_words_remain_lawful_outside_generalized_subject_position(
    sample_centric_statement: str,
) -> None:
    positive = _material("english", "positive")
    validate_steam_user_review_extraction(
        FactExtractionResult(
            facts=(
                _fact(
                    "strength_signal",
                    "Within the recent English Steam review sample, "
                    + sample_centric_statement,
                    (_reference(positive, 0), _reference(positive, 1)),
                ),
            )
        ),
        (positive,),
        research_title="Synthetic Quest",
        support_modes={0: "positive"},
    )


@pytest.mark.parametrize(
    "sample_subject",
    [
        "the cited player comments",
        "the cited players in this sample",
        "the cited reviewer comments",
        "the cited reviewers in this sample",
        "the cited user comments",
        "the cited users in this sample",
    ],
)
def test_individual_actor_words_are_not_broadly_prohibited(
    sample_subject: str,
) -> None:
    positive = _material("english", "positive")
    fact = _fact(
        "strength_signal",
        "Within the recent English Steam review sample, "
        + sample_subject
        + " support a bounded synthetic theme.",
        (_reference(positive, 0), _reference(positive, 1)),
    )
    validate_steam_user_review_extraction(
        FactExtractionResult(facts=(fact,)),
        (positive,),
        research_title="Synthetic Quest",
        support_modes={0: "positive"},
    )


@pytest.mark.parametrize(
    "identity_text",
    [
        "test@example.com",
        "https://example.com/profile",
        "@private_handle",
        "76561198000000000",
        "+1 (555) 123-4567",
        "review #01",
        "ｔｅｓｔ＠ｅｘａｍｐｌｅ．ｃｏｍ",
    ],
)
def test_original_and_nfkc_identity_patterns_are_rejected(identity_text: str) -> None:
    positive = _material("english", "positive")
    fact = _fact(
        "strength_signal",
        "Within the recent English Steam review sample, aggregate support mentions "
        + identity_text,
        (_reference(positive, 0), _reference(positive, 1)),
    )
    with pytest.raises(FactProjectionValidationError):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            (positive,),
            research_title="Synthetic Quest",
            support_modes={0: "positive"},
        )


def test_quotation_overlap_policy_is_exact_json_safe_and_immutable() -> None:
    policy = STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY
    assert policy.comparison_unit == "contiguous_unicode_scalars"
    assert policy.checked_fields == (
        "subject",
        "statement",
        "limitation",
        "conflict_group",
    )
    assert policy.rejection_thresholds == (("english", 20), ("schinese", 12))
    assert policy.cited_reviews_only
    assert policy.research_title_exception
    assert policy.empty_slot_when_no_compliant_paraphrase
    assert steam_user_review_quotation_overlap_threshold("english") == 20
    assert steam_user_review_quotation_overlap_threshold("schinese") == 12
    assert steam_user_review_quotation_overlap_metadata() == {
        "comparison_unit": "contiguous_unicode_scalars",
        "checked_fields": [
            "subject",
            "statement",
            "limitation",
            "conflict_group",
        ],
        "rejection_thresholds": {"english": 20, "schinese": 12},
        "cited_reviews_only": True,
        "research_title_exception": True,
        "empty_slot_when_no_compliant_paraphrase": True,
    }
    with pytest.raises(FrozenInstanceError):
        policy.comparison_unit = "contiguous_unicode_scalars"  # type: ignore[misc]


def _synthetic_overlap_material(
    language: SteamReviewLanguage,
    shared_fragment: str,
    *,
    first_text: str | None = None,
) -> ValidatedSteamUserReviewProjectedSourceMaterial:
    if language == "english":
        texts = (
            first_text
            or f"Synthetic alpha carries#{shared_fragment} after its marker.",
            "Synthetic beta contains a distinct bounded observation.",
            "Synthetic gamma contains an uncited isolated observation.",
            "Synthetic delta contains another unrelated observation.",
        )
    else:
        texts = (
            first_text or f"虚构甲在标记后包含井号{shared_fragment}并保持足够长度",
            "虚构乙包含完全不同的有界观察内容并且保持足够长度",
            "虚构丙包含未引用的独立观察内容并且保持足够长度",
            "虚构丁包含另一个不相关观察内容并且保持足够长度",
        )
    return _material(language, "positive", texts=texts)


def _validate_overlap_fact(
    material: ValidatedSteamUserReviewProjectedSourceMaterial,
    *,
    shared_text: str,
    field_name: str = "statement",
    research_title: str = "Synthetic Quest",
    cited_indexes: tuple[int, int] = (0, 1),
) -> None:
    language = material.structured_projection.language_code
    prefix = (
        "Within the recent English Steam review sample, "
        if language == "english"
        else "Within the recent Simplified Chinese Steam review sample, "
    )
    subject = "Bounded synthetic aggregate"
    statement = prefix + "the cited items support an abstract theme."
    limitation = None
    if field_name == "subject":
        subject = shared_text
    elif field_name == "statement":
        statement = prefix + shared_text
    elif field_name == "limitation":
        limitation = shared_text
    else:
        raise AssertionError("Unsupported synthetic overlap field.")
    fact = _fact(
        "strength_signal",
        statement,
        tuple(_reference(material, index) for index in cited_indexes),
        subject=subject,
        limitation=limitation,
    )
    validate_steam_user_review_extraction(
        FactExtractionResult(facts=(fact,)),
        (material,),
        research_title=research_title,
        support_modes={0: "positive"},
    )


@pytest.mark.parametrize(
    ("language", "fragment", "lawful_length", "threshold"),
    [
        ("english", "ABCDEFGHIJKLMNOPQRSTU", 19, 20),
        ("schinese", "甲乙丙丁戊己庚辛壬癸子丑寅", 11, 12),
    ],
)
def test_overlap_exact_boundaries_and_longer_runs_fail_closed(
    language: SteamReviewLanguage,
    fragment: str,
    lawful_length: int,
    threshold: int,
) -> None:
    material = _synthetic_overlap_material(language, fragment)
    _validate_overlap_fact(material, shared_text=fragment[:lawful_length])
    for rejected_length in (threshold, threshold + 1):
        with pytest.raises(
            FactProjectionValidationError,
            match="overlaps cited review text beyond its quotation bound",
        ):
            _validate_overlap_fact(
                material,
                shared_text=fragment[:rejected_length],
            )


@pytest.mark.parametrize("language", ["english", "schinese"])
@pytest.mark.parametrize("field_name", ["subject", "statement", "limitation"])
def test_overlap_checks_every_lawful_non_null_review_text_field(
    language: SteamReviewLanguage,
    field_name: str,
) -> None:
    threshold = steam_user_review_quotation_overlap_threshold(language)
    fragment = (
        "ABCDEFGHIJKLMNOPQRSTUV"
        if language == "english"
        else "甲乙丙丁戊己庚辛壬癸子丑寅卯"
    )
    material = _synthetic_overlap_material(language, fragment)
    with pytest.raises(
        FactProjectionValidationError,
        match="overlaps cited review text beyond its quotation bound",
    ):
        _validate_overlap_fact(
            material,
            shared_text=fragment[:threshold],
            field_name=field_name,
        )


@pytest.mark.parametrize(
    ("language", "fragment"),
    [
        ("english", "ABCDEFGHIJKLMNOPQRSTUV"),
        ("schinese", "甲乙丙丁戊己庚辛壬癸子丑寅卯"),
    ],
)
def test_overlap_scope_is_cited_reviews_only_and_title_exception_is_unchanged(
    language: SteamReviewLanguage,
    fragment: str,
) -> None:
    threshold = steam_user_review_quotation_overlap_threshold(language)
    material = _synthetic_overlap_material(language, fragment)
    collision = fragment[:threshold]
    _validate_overlap_fact(
        material,
        shared_text=collision,
        research_title=collision,
        field_name="subject",
    )

    uncited_texts = (
        "Synthetic alpha contains a safe bounded observation.",
        "Synthetic beta contains a separate bounded observation.",
        f"Synthetic uncited item carries {fragment}. ",
        "Synthetic delta contains an unrelated bounded observation.",
    )
    if language == "schinese":
        uncited_texts = (
            "虚构甲包含安全的有界观察内容并且保持足够长度",
            "虚构乙包含另一个有界观察内容并且保持足够长度",
            f"虚构未引用项包含{fragment}并且保持足够长度",
            "虚构丁包含不相关的有界观察内容并且保持足够长度",
        )
    uncited_material = _material(language, "positive", texts=uncited_texts)
    _validate_overlap_fact(
        uncited_material,
        shared_text=collision,
        cited_indexes=(0, 1),
    )


def test_overlap_preserves_crlf_case_and_nfkc_behavior() -> None:
    with pytest.raises(
        FactProjectionValidationError,
        match="overlaps cited review text beyond its quotation bound",
    ):
        _validate_overlap(
            "ABCDEFGHIJ\nKLMNOPQRS",
            "ABCDEFGHIJ\r\nKLMNOPQRSTU",
            20,
            "Synthetic Quest",
        )

    uppercase = "ABCDEFGHIJKLMNOPQRSTUV"
    uppercase_material = _synthetic_overlap_material("english", uppercase)
    _validate_overlap_fact(
        uppercase_material,
        shared_text=uppercase[:20].lower(),
    )

    fullwidth = "ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶ"
    fullwidth_material = _synthetic_overlap_material("english", fullwidth)
    _validate_overlap_fact(
        fullwidth_material,
        shared_text="ABCDEFGHIJKLMNOPQRST",
    )


def test_validator_thresholds_follow_the_canonical_policy_authority(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.research_reports import steam_user_review_trust

    original = STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY
    monkeypatch.setattr(
        steam_user_review_trust,
        "STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY",
        replace(original, rejection_thresholds=(("english", 21), ("schinese", 12))),
    )
    material = _synthetic_overlap_material("english", "ABCDEFGHIJKLMNOPQRSTU")
    _validate_overlap_fact(
        material,
        shared_text="ABCDEFGHIJKLMNOPQRST",
        field_name="subject",
    )


def test_cross_language_support_requires_both_atomic_language_pairs() -> None:
    english_positive = _material("english", "positive")
    english_negative = _material("english", "negative")
    schinese_positive = _material("schinese", "positive")
    fact = _fact(
        "player_feedback_signal",
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, the bounded fake aggregates note a shared interaction theme.",
        (
            _reference(english_positive, 0),
            _reference(english_positive, 1),
            _reference(schinese_positive, 0),
            _reference(schinese_positive, 1),
        ),
    )
    with pytest.raises(
        FactProjectionValidationError,
        match="requires both language pairs",
    ):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            (english_positive, english_negative, schinese_positive),
            research_title="Synthetic Quest",
            support_modes={0: "positive"},
        )


def test_cross_language_duplicate_hashes_and_wrong_support_mode_fail_closed() -> None:
    shared = (
        "Fake shared sample one has meaningful words and bounded synthetic detail.",
        "Fake shared sample two has meaningful words and bounded synthetic detail.",
        "Fake shared sample three has meaningful words and bounded synthetic detail.",
        "Fake shared sample four has meaningful words and bounded synthetic detail.",
    )
    english = _material("english", "positive", texts=shared)
    english_negative = _material("english", "negative")
    schinese = _material("schinese", "positive", texts=shared)
    schinese_negative = _material("schinese", "negative")
    fact = _fact(
        "player_feedback_signal",
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, the bounded aggregate notes one fake theme.",
        (
            _reference(english, 0),
            _reference(english, 1),
            _reference(schinese, 0),
            _reference(schinese, 1),
        ),
    )
    with pytest.raises(
        FactProjectionValidationError,
        match="requires four distinct review hashes",
    ):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            (english, english_negative, schinese, schinese_negative),
            research_title="Synthetic Quest",
            support_modes={0: "positive"},
        )

    valid_english = _material("english", "positive")
    negative_fact = _fact(
        "strength_signal",
        "Within the recent English Steam review sample, the bounded aggregate notes "
        "one fake theme.",
        (_reference(valid_english, 0), _reference(valid_english, 1)),
    )
    with pytest.raises(FactProjectionValidationError):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(negative_fact,)),
            (valid_english,),
            research_title="Synthetic Quest",
            support_modes={0: "negative"},
        )


def test_cross_language_positive_support_rejects_a_negative_locator() -> None:
    english_positive = _material("english", "positive")
    english_negative = _material("english", "negative")
    schinese_positive = _material("schinese", "positive")
    schinese_negative = _material("schinese", "negative")
    fact = _fact(
        "player_feedback_signal",
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, the bounded fake aggregates note a shared interaction theme.",
        (
            _reference(english_positive, 0),
            _reference(english_positive, 1),
            _reference(schinese_positive, 0),
            _reference(schinese_negative, 2),
        ),
    )
    with pytest.raises(
        FactProjectionValidationError,
        match="Positive support mode contains a non-positive locator",
    ):
        validate_steam_user_review_extraction(
            FactExtractionResult(facts=(fact,)),
            (
                english_positive,
                english_negative,
                schinese_positive,
                schinese_negative,
            ),
            research_title="Synthetic Quest",
            support_modes={0: "positive"},
        )


def test_deterministic_review_limitations_are_exactly_two_and_count_only() -> None:
    positive = _material("english", "positive")
    negative = _material("english", "negative")
    collection = SteamUserReviewsCollection(
        1145360,
        (
            SteamUserReviewPairResult(
                "english",
                "collected",
                (
                    positive.structured_projection,
                    negative.structured_projection,
                ),
            ),
            SteamUserReviewPairResult(
                "schinese",
                "source_unavailable",
                (),
                SteamUserReviewPairFailure.for_response_contract(
                    "schinese", "positive", "json_syntax"
                ),
            ),
        ),
    )
    facts = SteamUserReviewLimitationProjector().project(
        collection, (positive, negative)
    )
    assert [fact.owner_key for fact in facts] == [
        "review.sampling_limitation",
        "review.language_privacy_limitation",
    ]
    serialized = json.dumps(
        [fact.draft.model_dump(mode="json") for fact in facts], ensure_ascii=False
    )
    assert "translated or semantically equivalent reviews" in serialized
    assert "Simplified Chinese was source unavailable" in serialized
    assert not any(text in serialized for text in _ENGLISH_TEXTS)
    assert (
        SteamUserReviewLimitationProjector().project(
            SteamUserReviewsCollection(
                1145360,
                (
                    SteamUserReviewPairResult(
                        "english",
                        "source_unavailable",
                        (),
                        SteamUserReviewPairFailure(
                            "english", "positive", "request_timeout"
                        ),
                    ),
                    SteamUserReviewPairResult(
                        "schinese",
                        "source_unavailable",
                        (),
                        SteamUserReviewPairFailure(
                            "schinese", "positive", "request_transport"
                        ),
                    ),
                ),
            ),
            (),
        )
        == ()
    )
