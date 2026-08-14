"""Private fact ownership, extraction-result, merge, and budget contracts."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from pydantic import ConfigDict, Field

from game_market_intel.models import ContractModel
from game_market_intel.research_reports.ids import canonical_payload
from game_market_intel.research_reports.models import (
    EvidenceClassification,
    FactDraft,
    FactExtractionContent,
    FactType,
)
from game_market_intel.research_reports.source_projection import (
    IGDB_PROJECTION_SCHEMA,
    IGDB_STORYLINE_LOCATOR,
    IGDB_SUMMARY_LOCATOR,
    STEAM_ABOUT_TEXT_LOCATOR,
    STEAM_LIMITATIONS_LOCATOR,
    STEAM_REVIEW_COUNTS_LOCATOR,
    STEAM_SHORT_DESCRIPTION_LOCATOR,
    WIKIDATA_DESCRIPTION_LOCATOR,
    SourceProjectionValidationError,
    ValidatedProjectedSourceMaterial,
    resolve_structured_locator,
    validate_declared_segment_locator,
)
from game_market_intel.research_reports.synthesis import (
    CONTENT_SECTION_IDS,
    FACT_TYPE_SECTION_MATRIX,
    ContentSectionId,
    ReportCoveragePlan,
    ReportFactSelectionPlan,
    collected_report_coverage,
    selected_igdb_profile_coverage,
    selected_igdb_steam_player_feedback_coverage,
    selected_igdb_steam_store_coverage,
    selected_wikidata_profile_coverage,
)
from game_market_intel.sources.steam_store_html import (
    STEAM_STORE_PROJECTION_SCHEMA,
)
from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_PROJECTION_SCHEMA,
    SteamUserReviewStratumProjectionV1,
)
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_PROJECTION_SCHEMA,
)

FactOwner = Literal[
    "structured_projector",
    "unstructured_extractor",
    "checked_in_fixture",
]

GENERAL_SECTION_CAPS: tuple[tuple[ContentSectionId, int], ...] = (
    ("game_profile", 8),
    ("product_positioning", 4),
    ("core_experience_and_differentiation", 5),
    ("strengths", 4),
    ("weaknesses_and_player_pain_points", 4),
    ("player_feedback_themes", 4),
    ("competitor_comparison", 5),
    ("recent_developments", 3),
    ("opportunities_and_risks", 3),
    ("agent_summary_and_next_checks", 1),
    ("evidence_and_limitations", 2),
)
_SELECTED_SECTION_CAPS: tuple[tuple[ContentSectionId, int], ...] = (
    ("game_profile", 7),
    ("product_positioning", 1),
    ("core_experience_and_differentiation", 5),
    ("strengths", 0),
    ("weaknesses_and_player_pain_points", 0),
    ("player_feedback_themes", 0),
    ("competitor_comparison", 0),
    ("recent_developments", 0),
    ("opportunities_and_risks", 0),
    ("agent_summary_and_next_checks", 0),
    ("evidence_and_limitations", 2),
)
_SELECTED_IGDB_STEAM_SECTION_CAPS: tuple[tuple[ContentSectionId, int], ...] = (
    ("game_profile", 7),
    ("product_positioning", 4),
    ("core_experience_and_differentiation", 5),
    ("strengths", 0),
    ("weaknesses_and_player_pain_points", 0),
    ("player_feedback_themes", 0),
    ("competitor_comparison", 0),
    ("recent_developments", 0),
    ("opportunities_and_risks", 0),
    ("agent_summary_and_next_checks", 0),
    ("evidence_and_limitations", 2),
)
_SELECTED_WIKIDATA_SECTION_CAPS: tuple[tuple[ContentSectionId, int], ...] = (
    ("game_profile", 7),
    ("product_positioning", 1),
    ("core_experience_and_differentiation", 1),
    ("strengths", 0),
    ("weaknesses_and_player_pain_points", 0),
    ("player_feedback_themes", 0),
    ("competitor_comparison", 0),
    ("recent_developments", 0),
    ("opportunities_and_risks", 0),
    ("agent_summary_and_next_checks", 0),
    ("evidence_and_limitations", 2),
)
_SELECTED_IGDB_WIKIDATA_SECTION_CAPS: tuple[tuple[ContentSectionId, int], ...] = (
    ("game_profile", 14),
    ("product_positioning", 2),
    ("core_experience_and_differentiation", 6),
    ("strengths", 0),
    ("weaknesses_and_player_pain_points", 0),
    ("player_feedback_themes", 0),
    ("competitor_comparison", 0),
    ("recent_developments", 0),
    ("opportunities_and_risks", 0),
    ("agent_summary_and_next_checks", 0),
    ("evidence_and_limitations", 4),
)
_SELECTED_PLAYER_FEEDBACK_SECTION_CAPS: tuple[tuple[ContentSectionId, int], ...] = (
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


class FactProjectionValidationError(ValueError):
    """A private owner, locator, merge, or budget contract failed closed."""


class FactExtractionResult(ContractModel):
    """Private extractor output; zero facts is valid before deterministic merge."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        str_strip_whitespace=False,
    )
    facts: tuple[FactDraft, ...] = Field(default=(), max_length=64)


@dataclass(frozen=True)
class OwnedFactDraft:
    owner: FactOwner
    owner_key: str
    draft: FactDraft


@dataclass(frozen=True)
class OwnerSlotBudget:
    owner_key: str
    fact_type: FactType
    classification: EvidenceClassification
    maximum: int
    allowed_locators: tuple[str, ...]


@dataclass(frozen=True)
class SourceSlotBudget:
    slot_key: str
    source_family: str
    source_type: str
    projection_schema: str
    exact_required_count: Literal[1] = 1


@dataclass(frozen=True)
class ResearchFactBudgetPlanV1:
    preset_id: Literal[
        "checked_in_fixture_v1",
        "selected_igdb_profile_v1",
        "selected_wikidata_profile_v1",
        "selected_igdb_wikidata_profile_v1",
        "selected_igdb_steam_store_v1",
        "selected_igdb_steam_store_player_feedback_v1",
    ]
    source_slots: tuple[SourceSlotBudget, ...]
    owner_slots: tuple[OwnerSlotBudget, ...]
    section_caps: tuple[tuple[ContentSectionId, int], ...]
    total_draft_cap: int
    publishable_ordinary_fact_cap: int
    checked_in_fixture_cap: int
    coverage: ReportCoveragePlan

    def __post_init__(self) -> None:
        source_keys = [
            (
                slot.slot_key,
                slot.source_family,
                slot.source_type,
                slot.projection_schema,
                slot.exact_required_count,
            )
            for slot in self.source_slots
        ]
        if len(source_keys) != len(set(source_keys)) or len(
            {slot.slot_key for slot in self.source_slots}
        ) != len(self.source_slots):
            raise FactProjectionValidationError("Source slot keys must be unique.")
        if any(slot.exact_required_count != 1 for slot in self.source_slots):
            raise FactProjectionValidationError(
                "Every selected source slot must require exactly one source."
            )
        slot_keys = [slot.owner_key for slot in self.owner_slots]
        if len(slot_keys) != len(set(slot_keys)):
            raise FactProjectionValidationError("Owner slot keys must be unique.")
        if any(slot.maximum < 1 for slot in self.owner_slots):
            raise FactProjectionValidationError("Owner slot maxima must be positive.")
        if tuple(section for section, _ in self.section_caps) != CONTENT_SECTION_IDS:
            raise FactProjectionValidationError("Fact-budget section order is invalid.")
        maximums = dict(
            _SELECTED_PLAYER_FEEDBACK_SECTION_CAPS
            if self.preset_id == "selected_igdb_steam_store_player_feedback_v1"
            else _SELECTED_IGDB_WIKIDATA_SECTION_CAPS
            if self.preset_id == "selected_igdb_wikidata_profile_v1"
            else GENERAL_SECTION_CAPS
        )
        if any(
            cap < 0 or cap > maximums[section] for section, cap in self.section_caps
        ):
            raise FactProjectionValidationError("A section cap exceeds its maximum.")
        if not 1 <= self.total_draft_cap <= 64:
            raise FactProjectionValidationError("Total draft cap is invalid.")
        if not 1 <= self.publishable_ordinary_fact_cap <= 43:
            raise FactProjectionValidationError("Publishable fact cap is invalid.")
        if not 1 <= self.checked_in_fixture_cap <= 64:
            raise FactProjectionValidationError("Fixture owner cap is invalid.")


def _json_locator(pointer: str) -> str:
    return f"json:{IGDB_PROJECTION_SCHEMA}#{pointer}"


SELECTED_OWNER_SLOTS: tuple[OwnerSlotBudget, ...] = (
    OwnerSlotBudget(
        "igdb.identity",
        "game_profile",
        "observation",
        1,
        (_json_locator("/canonical_title"), _json_locator("/source_game_id")),
    ),
    OwnerSlotBudget(
        "igdb.version_relationship",
        "game_profile",
        "observation",
        1,
        (
            _json_locator("/version_title"),
            _json_locator("/version_parent"),
            _json_locator("/parent_game"),
        ),
    ),
    OwnerSlotBudget(
        "igdb.organizations",
        "game_profile",
        "observation",
        1,
        (_json_locator("/developers"), _json_locator("/publishers")),
    ),
    OwnerSlotBudget(
        "igdb.first_release",
        "game_profile",
        "observation",
        1,
        (_json_locator("/first_release_date"),),
    ),
    OwnerSlotBudget(
        "igdb.release_context",
        "game_profile",
        "observation",
        1,
        (_json_locator("/release_dates"),),
    ),
    OwnerSlotBudget(
        "igdb.platforms",
        "game_profile",
        "observation",
        1,
        (_json_locator("/platforms"),),
    ),
    OwnerSlotBudget(
        "igdb.taxonomy",
        "game_profile",
        "observation",
        1,
        (
            _json_locator("/genres"),
            _json_locator("/game_type"),
            _json_locator("/game_status"),
        ),
    ),
    OwnerSlotBudget(
        "igdb.game_modes",
        "core_experience",
        "observation",
        1,
        (_json_locator("/game_modes"),),
    ),
    OwnerSlotBudget(
        "igdb.themes", "core_experience", "observation", 1, (_json_locator("/themes"),)
    ),
    OwnerSlotBudget(
        "igdb.player_perspectives",
        "core_experience",
        "observation",
        1,
        (_json_locator("/player_perspectives"),),
    ),
    OwnerSlotBudget(
        "igdb.source_scope_limitation",
        "limitation",
        "observation",
        1,
        (_json_locator("/projection_limitations/0"),),
    ),
    OwnerSlotBudget(
        "igdb.projection_bound_limitation",
        "limitation",
        "observation",
        1,
        (_json_locator("/projection_limitations"),),
    ),
    OwnerSlotBudget(
        "summary.product_positioning",
        "product_positioning",
        "quotation_summary",
        1,
        (IGDB_SUMMARY_LOCATOR,),
    ),
    OwnerSlotBudget(
        "summary.core_experience",
        "core_experience",
        "quotation_summary",
        1,
        (IGDB_SUMMARY_LOCATOR,),
    ),
    OwnerSlotBudget(
        "storyline.core_experience",
        "core_experience",
        "quotation_summary",
        1,
        (IGDB_STORYLINE_LOCATOR,),
    ),
)


def _wikidata_locator(pointer: str) -> str:
    return f"json:{WIKIDATA_PROJECTION_SCHEMA}#{pointer}"


SELECTED_WIKIDATA_OWNER_SLOTS: tuple[OwnerSlotBudget, ...] = (
    OwnerSlotBudget(
        "wikidata.identity",
        "game_profile",
        "observation",
        1,
        (
            _wikidata_locator("/qid"),
            _wikidata_locator("/canonical_title"),
            _wikidata_locator("/canonical_title_language"),
        ),
    ),
    OwnerSlotBudget(
        "wikidata.instance",
        "game_profile",
        "observation",
        1,
        (_wikidata_locator("/instance_of"),),
    ),
    OwnerSlotBudget(
        "wikidata.publication",
        "game_profile",
        "observation",
        1,
        (_wikidata_locator("/publication_dates"),),
    ),
    OwnerSlotBudget(
        "wikidata.organizations",
        "game_profile",
        "observation",
        1,
        (_wikidata_locator("/developers"), _wikidata_locator("/publishers")),
    ),
    OwnerSlotBudget(
        "wikidata.platforms",
        "game_profile",
        "observation",
        1,
        (_wikidata_locator("/platforms"),),
    ),
    OwnerSlotBudget(
        "wikidata.taxonomy_series",
        "game_profile",
        "observation",
        1,
        (_wikidata_locator("/genres"), _wikidata_locator("/series")),
    ),
    OwnerSlotBudget(
        "wikidata.official_external",
        "game_profile",
        "observation",
        1,
        (
            _wikidata_locator("/official_websites"),
            _wikidata_locator("/steam_application_ids"),
            _wikidata_locator("/igdb_game_ids"),
        ),
    ),
    OwnerSlotBudget(
        "wikidata.game_modes",
        "core_experience",
        "observation",
        1,
        (_wikidata_locator("/game_modes"),),
    ),
    OwnerSlotBudget(
        "wikidata.source_scope_limitation",
        "limitation",
        "observation",
        1,
        (_wikidata_locator("/qid"), _wikidata_locator("/canonical_url")),
    ),
    OwnerSlotBudget(
        "wikidata.projection_limitation",
        "limitation",
        "observation",
        1,
        (_wikidata_locator("/projection_limitations"),),
    ),
    OwnerSlotBudget(
        "wikidata.description.product_positioning",
        "product_positioning",
        "quotation_summary",
        1,
        (WIKIDATA_DESCRIPTION_LOCATOR,),
    ),
)


def _replace_owner_slot(
    slots: tuple[OwnerSlotBudget, ...],
    owner_key: str,
    replacement: OwnerSlotBudget,
) -> tuple[OwnerSlotBudget, ...]:
    if sum(slot.owner_key == owner_key for slot in slots) != 1:
        raise FactProjectionValidationError("Owner slot replacement is ambiguous.")
    return tuple(replacement if slot.owner_key == owner_key else slot for slot in slots)


G11C_IGDB_OWNER_SLOTS: tuple[OwnerSlotBudget, ...] = _replace_owner_slot(
    SELECTED_OWNER_SLOTS,
    "igdb.source_scope_limitation",
    OwnerSlotBudget(
        "igdb.g11c_source_scope_limitation",
        "limitation",
        "observation",
        1,
        (_json_locator("/source_game_id"), _json_locator("/canonical_url")),
    ),
)
G11C_WIKIDATA_OWNER_SLOTS: tuple[OwnerSlotBudget, ...] = _replace_owner_slot(
    SELECTED_WIKIDATA_OWNER_SLOTS,
    "wikidata.source_scope_limitation",
    OwnerSlotBudget(
        "wikidata.g11c_source_scope_limitation",
        "limitation",
        "observation",
        1,
        (_wikidata_locator("/qid"), _wikidata_locator("/canonical_url")),
    ),
)
G11cPublicationMode = Literal["combined", "igdb_partial", "wikidata_partial"]


SELECTED_IGDB_STEAM_OWNER_SLOTS: tuple[OwnerSlotBudget, ...] = (
    *SELECTED_OWNER_SLOTS[:10],
    OwnerSlotBudget(
        "igdb.combined_projection_limitation",
        "limitation",
        "observation",
        1,
        (
            _json_locator("/projection_limitations/0"),
            _json_locator("/projection_limitations"),
        ),
    ),
    SELECTED_OWNER_SLOTS[12],
    SELECTED_OWNER_SLOTS[14],
    OwnerSlotBudget(
        "steam.short.product_positioning",
        "product_positioning",
        "quotation_summary",
        1,
        (STEAM_SHORT_DESCRIPTION_LOCATOR,),
    ),
    OwnerSlotBudget(
        "steam.about.product_positioning",
        "product_positioning",
        "quotation_summary",
        2,
        (STEAM_ABOUT_TEXT_LOCATOR,),
    ),
    OwnerSlotBudget(
        "steam.about.core_experience",
        "core_experience",
        "quotation_summary",
        1,
        (STEAM_ABOUT_TEXT_LOCATOR,),
    ),
    OwnerSlotBudget(
        "steam.projection_bound_limitation",
        "limitation",
        "observation",
        1,
        (STEAM_LIMITATIONS_LOCATOR,),
    ),
)


def selected_igdb_profile_budget() -> ResearchFactBudgetPlanV1:
    return ResearchFactBudgetPlanV1(
        preset_id="selected_igdb_profile_v1",
        source_slots=(
            SourceSlotBudget(
                "igdb_game_profile",
                "identity_official_metadata",
                "igdb_game_profile",
                IGDB_PROJECTION_SCHEMA,
            ),
        ),
        owner_slots=SELECTED_OWNER_SLOTS,
        section_caps=_SELECTED_SECTION_CAPS,
        total_draft_cap=15,
        publishable_ordinary_fact_cap=15,
        checked_in_fixture_cap=64,
        coverage=selected_igdb_profile_coverage(),
    )


def selected_wikidata_profile_budget() -> ResearchFactBudgetPlanV1:
    return ResearchFactBudgetPlanV1(
        preset_id="selected_wikidata_profile_v1",
        source_slots=(
            SourceSlotBudget(
                "wikidata_game_profile",
                "identity_official_metadata",
                "wikidata_game_profile",
                WIKIDATA_PROJECTION_SCHEMA,
            ),
        ),
        owner_slots=SELECTED_WIKIDATA_OWNER_SLOTS,
        section_caps=_SELECTED_WIKIDATA_SECTION_CAPS,
        total_draft_cap=11,
        publishable_ordinary_fact_cap=11,
        checked_in_fixture_cap=64,
        coverage=selected_wikidata_profile_coverage(),
    )


def selected_igdb_wikidata_profile_budget(
    publication_mode: G11cPublicationMode = "combined",
) -> ResearchFactBudgetPlanV1:
    source_slots: tuple[SourceSlotBudget, ...]
    owner_slots: tuple[OwnerSlotBudget, ...]
    section_caps: tuple[tuple[ContentSectionId, int], ...]
    coverage: ReportCoveragePlan
    if publication_mode == "combined":
        source_slots = (
            SourceSlotBudget(
                "igdb_game_profile",
                "identity_official_metadata",
                "igdb_game_profile",
                IGDB_PROJECTION_SCHEMA,
            ),
            SourceSlotBudget(
                "wikidata_game_profile",
                "identity_official_metadata",
                "wikidata_game_profile",
                WIKIDATA_PROJECTION_SCHEMA,
            ),
        )
        owner_slots = (*G11C_IGDB_OWNER_SLOTS, *G11C_WIKIDATA_OWNER_SLOTS)
        section_caps = _SELECTED_IGDB_WIKIDATA_SECTION_CAPS
        total_cap = publishable_cap = 26
        coverage = selected_igdb_profile_coverage()
    elif publication_mode == "igdb_partial":
        source_slots = (
            SourceSlotBudget(
                "igdb_game_profile",
                "identity_official_metadata",
                "igdb_game_profile",
                IGDB_PROJECTION_SCHEMA,
            ),
        )
        owner_slots = G11C_IGDB_OWNER_SLOTS
        section_caps = _SELECTED_SECTION_CAPS
        total_cap = publishable_cap = 15
        coverage = selected_igdb_profile_coverage()
    else:
        source_slots = (
            SourceSlotBudget(
                "wikidata_game_profile",
                "identity_official_metadata",
                "wikidata_game_profile",
                WIKIDATA_PROJECTION_SCHEMA,
            ),
        )
        owner_slots = G11C_WIKIDATA_OWNER_SLOTS
        section_caps = _SELECTED_WIKIDATA_SECTION_CAPS
        total_cap = publishable_cap = 11
        coverage = selected_wikidata_profile_coverage()
    return ResearchFactBudgetPlanV1(
        preset_id="selected_igdb_wikidata_profile_v1",
        source_slots=source_slots,
        owner_slots=owner_slots,
        section_caps=section_caps,
        total_draft_cap=total_cap,
        publishable_ordinary_fact_cap=publishable_cap,
        checked_in_fixture_cap=64,
        coverage=coverage,
    )


def selected_igdb_steam_store_budget() -> ResearchFactBudgetPlanV1:
    return ResearchFactBudgetPlanV1(
        preset_id="selected_igdb_steam_store_v1",
        source_slots=(
            SourceSlotBudget(
                "igdb_game_profile",
                "identity_official_metadata",
                "igdb_game_profile",
                IGDB_PROJECTION_SCHEMA,
            ),
            SourceSlotBudget(
                "steam_store_product_page",
                "official_product_page",
                "steam_store_app_page",
                STEAM_STORE_PROJECTION_SCHEMA,
            ),
        ),
        owner_slots=SELECTED_IGDB_STEAM_OWNER_SLOTS,
        section_caps=_SELECTED_IGDB_STEAM_SECTION_CAPS,
        total_draft_cap=18,
        publishable_ordinary_fact_cap=18,
        checked_in_fixture_cap=64,
        coverage=selected_igdb_steam_store_coverage(),
    )


def selected_igdb_steam_player_feedback_budget(
    review_sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> ResearchFactBudgetPlanV1:
    """Build exact ordered 2/4/6 source and owner slots for collected pairs."""

    review_source_slots: list[SourceSlotBudget] = []
    locators: dict[str, list[str]] = {
        "english_positive": [],
        "english_negative": [],
        "schinese_positive": [],
        "schinese_negative": [],
    }
    expected_types = {
        ("english", "positive"): "steam_user_reviews_recent_english_positive",
        ("english", "negative"): "steam_user_reviews_recent_english_negative",
        (
            "schinese",
            "positive",
        ): "steam_user_reviews_recent_simplified_chinese_positive",
        (
            "schinese",
            "negative",
        ): "steam_user_reviews_recent_simplified_chinese_negative",
    }
    for source in review_sources:
        projection = source.structured_projection
        if not isinstance(projection, SteamUserReviewStratumProjectionV1):
            raise FactProjectionValidationError(
                "Player-feedback budget requires typed review projections."
            )
        key = f"{projection.language_code}_{projection.polarity}"
        source_type = expected_types[(projection.language_code, projection.polarity)]
        if source.material.source_record.source_type != source_type:
            raise FactProjectionValidationError(
                "Player-feedback source type is outside its ordered budget."
            )
        review_source_slots.append(
            SourceSlotBudget(
                key,
                "player_feedback",
                source_type,
                STEAM_REVIEWS_PROJECTION_SCHEMA,
            )
        )
        locators[key].extend(
            segment.locator for segment in source.unstructured_segments
        )
    all_review_locators = tuple(
        value for values in locators.values() for value in values
    )
    review_owner_slots = (
        OwnerSlotBudget(
            "english_strength_signals",
            "strength_signal",
            "quotation_summary",
            2,
            tuple(locators["english_positive"]),
        ),
        OwnerSlotBudget(
            "schinese_strength_signals",
            "strength_signal",
            "quotation_summary",
            2,
            tuple(locators["schinese_positive"]),
        ),
        OwnerSlotBudget(
            "english_weakness_signals",
            "weakness_signal",
            "quotation_summary",
            2,
            tuple(locators["english_negative"]),
        ),
        OwnerSlotBudget(
            "schinese_weakness_signals",
            "weakness_signal",
            "quotation_summary",
            2,
            tuple(locators["schinese_negative"]),
        ),
        OwnerSlotBudget(
            "english_player_feedback_signals",
            "player_feedback_signal",
            "quotation_summary",
            1,
            tuple(locators["english_positive"] + locators["english_negative"]),
        ),
        OwnerSlotBudget(
            "schinese_player_feedback_signals",
            "player_feedback_signal",
            "quotation_summary",
            1,
            tuple(locators["schinese_positive"] + locators["schinese_negative"]),
        ),
        OwnerSlotBudget(
            "cross_language_player_feedback_signals",
            "player_feedback_signal",
            "quotation_summary",
            2,
            all_review_locators,
        ),
        OwnerSlotBudget(
            "review.sampling_limitation",
            "limitation",
            "observation",
            1,
            (STEAM_REVIEW_COUNTS_LOCATOR,),
        ),
        OwnerSlotBudget(
            "review.language_privacy_limitation",
            "limitation",
            "observation",
            1,
            (STEAM_REVIEW_COUNTS_LOCATOR,),
        ),
    )
    return ResearchFactBudgetPlanV1(
        preset_id="selected_igdb_steam_store_player_feedback_v1",
        source_slots=(
            *selected_igdb_steam_store_budget().source_slots,
            *review_source_slots,
        ),
        owner_slots=(*SELECTED_IGDB_STEAM_OWNER_SLOTS, *review_owner_slots),
        section_caps=_SELECTED_PLAYER_FEEDBACK_SECTION_CAPS,
        total_draft_cap=32,
        publishable_ordinary_fact_cap=32,
        checked_in_fixture_cap=64,
        coverage=selected_igdb_steam_player_feedback_coverage(
            any_review_pair_collected=bool(review_sources)
        ),
    )


def checked_in_fixture_budget() -> ResearchFactBudgetPlanV1:
    return ResearchFactBudgetPlanV1(
        preset_id="checked_in_fixture_v1",
        source_slots=(),
        owner_slots=(),
        section_caps=GENERAL_SECTION_CAPS,
        total_draft_cap=64,
        publishable_ordinary_fact_cap=43,
        checked_in_fixture_cap=64,
        coverage=collected_report_coverage(),
    )


def bind_extracted_drafts(
    extraction: FactExtractionResult,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    plan: ResearchFactBudgetPlanV1,
    *,
    fixture_owner: bool,
) -> tuple[OwnedFactDraft, ...]:
    if fixture_owner:
        return tuple(
            OwnedFactDraft("checked_in_fixture", f"fixture.{ordinal}", draft)
            for ordinal, draft in enumerate(extraction.facts, start=1)
        )
    if plan.preset_id in {
        "selected_igdb_profile_v1",
        "selected_wikidata_profile_v1",
        "selected_igdb_wikidata_profile_v1",
        "selected_igdb_steam_store_v1",
        "selected_igdb_steam_store_player_feedback_v1",
    }:
        return tuple(
            _bind_selected_draft(draft, sources, plan) for draft in extraction.facts
        )
    return tuple(
        OwnedFactDraft("unstructured_extractor", f"generic.{ordinal}", draft)
        for ordinal, draft in enumerate(extraction.facts, start=1)
    )


def _bind_selected_draft(
    draft: FactDraft,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    plan: ResearchFactBudgetPlanV1,
) -> OwnedFactDraft:
    player_feedback = plan.preset_id == "selected_igdb_steam_store_player_feedback_v1"
    if len(draft.source_references) != 1 and not player_feedback:
        raise FactProjectionValidationError(
            "Selected extracted facts require one segment reference."
        )
    if player_feedback and draft.fact_type in {
        "strength_signal",
        "weakness_signal",
        "player_feedback_signal",
    }:
        return _bind_player_feedback_draft(draft, sources)
    reference = draft.source_references[0]
    source = next(
        (
            item
            for item in sources
            if item.material.source_record.source_id == reference.source_id
        ),
        None,
    )
    if source is None:
        raise FactProjectionValidationError("Extracted fact source is unknown.")
    try:
        segment = validate_declared_segment_locator(
            reference.locator, source.unstructured_segments
        )
    except SourceProjectionValidationError as exc:
        raise FactProjectionValidationError(
            "Unstructured locator is not one declared segment."
        ) from exc

    two_source = plan.preset_id in {
        "selected_igdb_steam_store_v1",
        "selected_igdb_steam_store_player_feedback_v1",
    }
    if segment.segment_kind == "summary":
        allowed_types = (
            {"product_positioning"}
            if two_source
            else {
                "product_positioning",
                "core_experience",
            }
        )
        if draft.fact_type not in allowed_types:
            raise FactProjectionValidationError("Summary fact type is forbidden.")
        owner_key = f"summary.{draft.fact_type}"
    elif segment.segment_kind == "storyline" and draft.fact_type == "core_experience":
        owner_key = "storyline.core_experience"
    elif (
        segment.segment_kind == "steam_short_description"
        and draft.fact_type == "product_positioning"
    ):
        owner_key = "steam.short.product_positioning"
    elif segment.segment_kind == "steam_about" and draft.fact_type in {
        "product_positioning",
        "core_experience",
    }:
        owner_key = f"steam.about.{draft.fact_type}"
    elif (
        segment.segment_kind == "wikidata_description"
        and draft.fact_type == "product_positioning"
    ):
        owner_key = "wikidata.description.product_positioning"
    else:
        raise FactProjectionValidationError("Selected segment fact type is forbidden.")
    return OwnedFactDraft("unstructured_extractor", owner_key, draft)


def _bind_player_feedback_draft(
    draft: FactDraft,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> OwnedFactDraft:
    projections: list[SteamUserReviewStratumProjectionV1] = []
    for reference in draft.source_references:
        source = next(
            (
                item
                for item in sources
                if item.material.source_record.source_id == reference.source_id
            ),
            None,
        )
        if source is None or not isinstance(
            source.structured_projection, SteamUserReviewStratumProjectionV1
        ):
            raise FactProjectionValidationError(
                "Player-feedback fact source is outside its review projection."
            )
        try:
            validate_declared_segment_locator(
                reference.locator, source.unstructured_segments
            )
        except SourceProjectionValidationError as exc:
            raise FactProjectionValidationError(
                "Player-feedback locator is not one declared review segment."
            ) from exc
        projections.append(source.structured_projection)
    languages = {projection.language_code for projection in projections}
    polarities = {projection.polarity for projection in projections}
    if (
        draft.fact_type == "strength_signal"
        and polarities == {"positive"}
        and len(languages) == 1
    ):
        owner_key = f"{next(iter(languages))}_strength_signals"
    elif (
        draft.fact_type == "weakness_signal"
        and polarities == {"negative"}
        and len(languages) == 1
    ):
        owner_key = f"{next(iter(languages))}_weakness_signals"
    elif draft.fact_type == "player_feedback_signal" and len(languages) == 1:
        owner_key = f"{next(iter(languages))}_player_feedback_signals"
    elif draft.fact_type == "player_feedback_signal" and languages == {
        "english",
        "schinese",
    }:
        owner_key = "cross_language_player_feedback_signals"
    else:
        raise FactProjectionValidationError(
            "Player-feedback slot ownership is invalid."
        )
    return OwnedFactDraft("unstructured_extractor", owner_key, draft)


def _publishable(draft: FactDraft) -> bool:
    if draft.conflict_group is not None:
        return False
    if draft.classification != "analysis_inference":
        return True
    return len({reference.source_id for reference in draft.source_references}) >= 2


def validate_owned_drafts(
    research_object_id: str,
    research_object_revision: int,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    drafts: tuple[OwnedFactDraft, ...],
    plan: ResearchFactBudgetPlanV1,
) -> None:
    expected_coverage = {
        "checked_in_fixture_v1": collected_report_coverage,
        "selected_igdb_profile_v1": selected_igdb_profile_coverage,
        "selected_wikidata_profile_v1": selected_wikidata_profile_coverage,
        "selected_igdb_steam_store_v1": selected_igdb_steam_store_coverage,
    }.get(plan.preset_id)
    if plan.preset_id == "selected_igdb_wikidata_profile_v1":
        source_types = tuple(slot.source_type for slot in plan.source_slots)
        resolved_coverage = (
            selected_wikidata_profile_coverage()
            if source_types == ("wikidata_game_profile",)
            else selected_igdb_profile_coverage()
        )
    else:
        resolved_coverage = (
            selected_igdb_steam_player_feedback_coverage(
                any_review_pair_collected=any(
                    slot.source_family == "player_feedback"
                    for slot in plan.source_slots
                )
            )
            if expected_coverage is None
            else expected_coverage()
        )
    if plan.coverage != resolved_coverage:
        raise FactProjectionValidationError("Budget coverage binding is invalid.")
    source_by_id = {
        source.material.source_record.source_id: source for source in sources
    }
    if len(source_by_id) != len(sources):
        raise FactProjectionValidationError("Projected source IDs must be unique.")
    if plan.source_slots and len(sources) != len(plan.source_slots):
        raise FactProjectionValidationError(
            "Projected source count is outside the budget."
        )
    for ordinal, source in enumerate(sources):
        record = source.material.source_record
        if (
            record.research_object_id != research_object_id
            or record.research_object_revision != research_object_revision
        ):
            raise FactProjectionValidationError(
                "Projected source belongs to another object or revision."
            )
        if plan.source_slots:
            slot = plan.source_slots[ordinal]
            if (
                record.source_family != slot.source_family
                or record.source_type != slot.source_type
            ):
                raise FactProjectionValidationError(
                    "Source family or type is outside the ordered budget."
                )
            if (
                source.structured_projection is None
                or source.structured_projection.schema_version != slot.projection_schema
            ):
                raise FactProjectionValidationError(
                    "Projection schema is outside the ordered budget."
                )
    if len(drafts) > plan.total_draft_cap:
        raise FactProjectionValidationError("Total draft budget was exceeded.")

    slot_by_key = {slot.owner_key: slot for slot in plan.owner_slots}
    slot_counts: Counter[str] = Counter()
    segment_counts: Counter[tuple[str, str]] = Counter()
    fixture_count = 0
    canonical_drafts: set[str] = set()
    conflict_owners: dict[str, list[str]] = {}
    for owned in drafts:
        signature = canonical_payload(owned.draft.model_dump(mode="json"))
        if signature in canonical_drafts:
            raise FactProjectionValidationError("Canonical draft is duplicated.")
        canonical_drafts.add(signature)
        if owned.owner == "checked_in_fixture":
            fixture_count += 1
            continue
        if owned.owner == "structured_projector":
            _validate_structured_draft(
                owned,
                source_by_id,
                slot_by_key,
                slot_counts,
                plan,
                conflict_owners,
            )
            continue
        _validate_unstructured_draft(
            owned, sources, source_by_id, slot_by_key, slot_counts, segment_counts, plan
        )
    if fixture_count > plan.checked_in_fixture_cap:
        raise FactProjectionValidationError("Fixture owner cap was exceeded.")
    for key, count in slot_counts.items():
        if count > slot_by_key[key].maximum:
            raise FactProjectionValidationError("Owner slot budget was exceeded.")
    allowed_conflict_owner_pairs = {
        frozenset(("igdb.first_release", "wikidata.publication")),
        frozenset(("igdb.platforms", "wikidata.platforms")),
        frozenset(("igdb.game_modes", "wikidata.game_modes")),
    }
    if any(
        len(owners) != 2
        or len(set(owners)) != 2
        or frozenset(owners) not in allowed_conflict_owner_pairs
        for owners in conflict_owners.values()
    ):
        raise FactProjectionValidationError("Conflict-group owner pairing is invalid.")
    _validate_section_budgets(drafts, source_by_id, plan)


def _validate_structured_draft(
    owned: OwnedFactDraft,
    source_by_id: dict[str, ValidatedProjectedSourceMaterial],
    slot_by_key: dict[str, OwnerSlotBudget],
    slot_counts: Counter[str],
    plan: ResearchFactBudgetPlanV1,
    conflict_owners: dict[str, list[str]],
) -> None:
    slot = slot_by_key.get(owned.owner_key)
    if slot is None:
        raise FactProjectionValidationError("Structured owner slot is unknown.")
    slot_counts[owned.owner_key] += 1
    draft = owned.draft
    if draft.fact_type != slot.fact_type or draft.classification != slot.classification:
        raise FactProjectionValidationError("Structured owner contract is invalid.")
    if draft.conflict_group is not None:
        if (
            plan.preset_id != "selected_igdb_wikidata_profile_v1"
            or re.fullmatch(r"cfg-[0-9a-f]{12}", draft.conflict_group) is None
        ):
            raise FactProjectionValidationError("Structured conflict group is invalid.")
        conflict_owners.setdefault(draft.conflict_group, []).append(owned.owner_key)
    for reference in draft.source_references:
        source = source_by_id.get(reference.source_id)
        if source is None or reference.locator not in slot.allowed_locators:
            raise FactProjectionValidationError("Structured locator is forbidden.")
        projection = source.structured_projection
        if projection is None:
            raise FactProjectionValidationError("Typed projection is missing.")
        try:
            resolve_structured_locator(reference.locator, projection)
        except SourceProjectionValidationError as exc:
            raise FactProjectionValidationError(
                "Structured locator does not resolve."
            ) from exc


def _validate_unstructured_draft(
    owned: OwnedFactDraft,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    source_by_id: dict[str, ValidatedProjectedSourceMaterial],
    slot_by_key: dict[str, OwnerSlotBudget],
    slot_counts: Counter[str],
    segment_counts: Counter[tuple[str, str]],
    plan: ResearchFactBudgetPlanV1,
) -> None:
    draft = owned.draft
    if plan.preset_id in {
        "selected_igdb_profile_v1",
        "selected_wikidata_profile_v1",
        "selected_igdb_wikidata_profile_v1",
        "selected_igdb_steam_store_v1",
        "selected_igdb_steam_store_player_feedback_v1",
    }:
        slot = slot_by_key.get(owned.owner_key)
        if slot is None or (
            draft.fact_type != slot.fact_type
            or draft.classification != slot.classification
            or draft.conflict_group is not None
            or (
                len(draft.source_references) != 1
                and plan.preset_id != "selected_igdb_steam_store_player_feedback_v1"
            )
        ):
            raise FactProjectionValidationError(
                "Selected unstructured owner contract is invalid."
            )
        if any(
            reference.locator not in slot.allowed_locators
            for reference in draft.source_references
        ):
            raise FactProjectionValidationError(
                "Selected unstructured owner locator is forbidden."
            )
        slot_counts[owned.owner_key] += 1
        if len(sources) != len(plan.source_slots):
            raise FactProjectionValidationError(
                "Selected plan requires its exact source slots."
            )
    for reference in draft.source_references:
        source = source_by_id.get(reference.source_id)
        if source is None:
            raise FactProjectionValidationError("Unstructured source is unknown.")
        try:
            segment = validate_declared_segment_locator(
                reference.locator, source.unstructured_segments
            )
        except SourceProjectionValidationError as exc:
            raise FactProjectionValidationError(
                "Unstructured locator is not one declared segment."
            ) from exc
        if (
            draft.fact_type not in segment.allowed_fact_types
            or draft.classification not in segment.allowed_classifications
        ):
            raise FactProjectionValidationError("Segment allowlist was violated.")
        key = (reference.source_id, reference.locator)
        segment_counts[key] += 1
        if segment_counts[key] > segment.maximum_facts:
            raise FactProjectionValidationError("Segment maximum was exceeded.")


def _validate_section_budgets(
    drafts: tuple[OwnedFactDraft, ...],
    source_by_id: dict[str, ValidatedProjectedSourceMaterial],
    plan: ResearchFactBudgetPlanV1,
) -> None:
    section_counts: Counter[ContentSectionId] = Counter()
    publishable_count = 0
    for owned in drafts:
        if not _publishable(owned.draft):
            continue
        publishable_count += 1
        section_counts[FACT_TYPE_SECTION_MATRIX[owned.draft.fact_type]] += 1
    if not 1 <= publishable_count <= plan.publishable_ordinary_fact_cap:
        raise FactProjectionValidationError("Publishable fact budget is invalid.")
    caps = dict(plan.section_caps)
    if any(count > caps[section] for section, count in section_counts.items()):
        raise FactProjectionValidationError("Per-section fact budget was exceeded.")
    if plan.preset_id in {
        "selected_igdb_steam_store_v1",
        "selected_igdb_steam_store_player_feedback_v1",
    }:
        igdb_profile = False
        steam_product_or_core = False
        for owned in drafts:
            if not _publishable(owned.draft):
                continue
            referenced_types = {
                source_by_id[reference.source_id].material.source_record.source_type
                for reference in owned.draft.source_references
            }
            if (
                owned.draft.fact_type == "game_profile"
                and "igdb_game_profile" in referenced_types
            ):
                igdb_profile = True
            if (
                owned.draft.fact_type in {"product_positioning", "core_experience"}
                and "steam_store_app_page" in referenced_types
            ):
                steam_product_or_core = True
        if not igdb_profile or not steam_product_or_core:
            raise FactProjectionValidationError(
                "Two-source required publishable fact coverage is missing."
            )


def merge_owned_drafts(
    deterministic: tuple[OwnedFactDraft, ...],
    extracted: tuple[OwnedFactDraft, ...],
    *,
    research_object_id: str,
    research_object_revision: int,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    plan: ResearchFactBudgetPlanV1,
) -> FactExtractionContent:
    merged = (*deterministic, *extracted)
    validate_owned_drafts(
        research_object_id, research_object_revision, sources, merged, plan
    )
    return FactExtractionContent(facts=tuple(owned.draft for owned in merged))


def validate_primary_selection_budget(selection: ReportFactSelectionPlan) -> None:
    if not 1 <= len(selection.primary_fact_ids) <= 5:
        raise FactProjectionValidationError(
            "The report-synthesis plan did not satisfy the required structured "
            "contract."
        )
