"""Private fact ownership, extraction-result, merge, and budget contracts."""

from __future__ import annotations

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
class ResearchFactBudgetPlanV1:
    preset_id: Literal["checked_in_fixture_v1", "selected_igdb_profile_v1"]
    source_family: str | None
    source_type: str | None
    projection_schema: str | None
    owner_slots: tuple[OwnerSlotBudget, ...]
    section_caps: tuple[tuple[ContentSectionId, int], ...]
    total_draft_cap: int
    publishable_ordinary_fact_cap: int
    checked_in_fixture_cap: int
    coverage: ReportCoveragePlan

    def __post_init__(self) -> None:
        slot_keys = [slot.owner_key for slot in self.owner_slots]
        if len(slot_keys) != len(set(slot_keys)):
            raise FactProjectionValidationError("Owner slot keys must be unique.")
        if any(slot.maximum < 1 for slot in self.owner_slots):
            raise FactProjectionValidationError("Owner slot maxima must be positive.")
        if tuple(section for section, _ in self.section_caps) != CONTENT_SECTION_IDS:
            raise FactProjectionValidationError("Fact-budget section order is invalid.")
        general = dict(GENERAL_SECTION_CAPS)
        if any(cap < 0 or cap > general[section] for section, cap in self.section_caps):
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


def selected_igdb_profile_budget() -> ResearchFactBudgetPlanV1:
    return ResearchFactBudgetPlanV1(
        preset_id="selected_igdb_profile_v1",
        source_family="identity_official_metadata",
        source_type="igdb_game_profile",
        projection_schema=IGDB_PROJECTION_SCHEMA,
        owner_slots=SELECTED_OWNER_SLOTS,
        section_caps=_SELECTED_SECTION_CAPS,
        total_draft_cap=15,
        publishable_ordinary_fact_cap=15,
        checked_in_fixture_cap=64,
        coverage=selected_igdb_profile_coverage(),
    )


def checked_in_fixture_budget() -> ResearchFactBudgetPlanV1:
    return ResearchFactBudgetPlanV1(
        preset_id="checked_in_fixture_v1",
        source_family=None,
        source_type=None,
        projection_schema=None,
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
    if plan.preset_id == "selected_igdb_profile_v1":
        return tuple(_bind_selected_draft(draft, sources) for draft in extraction.facts)
    return tuple(
        OwnedFactDraft("unstructured_extractor", f"generic.{ordinal}", draft)
        for ordinal, draft in enumerate(extraction.facts, start=1)
    )


def _bind_selected_draft(
    draft: FactDraft,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> OwnedFactDraft:
    if len(draft.source_references) != 1:
        raise FactProjectionValidationError(
            "Selected extracted facts require one segment reference."
        )
    reference = draft.source_references[0]
    source = next(
        (
            item
            for item in sources
            if (item.material.source_record.source_id == reference.source_id)
        ),
        None,
    )
    if source is None:
        raise FactProjectionValidationError("Extracted fact source is unknown.")
    try:
        try:
            segment = validate_declared_segment_locator(
                reference.locator, source.unstructured_segments
            )
        except SourceProjectionValidationError as exc:
            raise FactProjectionValidationError(
                "Unstructured locator is not one declared segment."
            ) from exc
    except SourceProjectionValidationError as exc:
        raise FactProjectionValidationError(
            "Extracted fact locator is not one declared segment."
        ) from exc
    if segment.segment_kind == "summary":
        if draft.fact_type not in {"product_positioning", "core_experience"}:
            raise FactProjectionValidationError("Summary fact type is forbidden.")
        owner_key = f"summary.{draft.fact_type}"
    elif segment.segment_kind == "storyline" and draft.fact_type == "core_experience":
        owner_key = "storyline.core_experience"
    else:
        raise FactProjectionValidationError("Storyline fact type is forbidden.")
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
    expected_coverage = (
        selected_igdb_profile_coverage()
        if plan.preset_id == "selected_igdb_profile_v1"
        else collected_report_coverage()
    )
    if plan.coverage != expected_coverage:
        raise FactProjectionValidationError("Budget coverage binding is invalid.")
    source_by_id = {
        source.material.source_record.source_id: source for source in sources
    }
    if len(source_by_id) != len(sources):
        raise FactProjectionValidationError("Projected source IDs must be unique.")
    for source in sources:
        record = source.material.source_record
        if (
            record.research_object_id != research_object_id
            or record.research_object_revision != research_object_revision
        ):
            raise FactProjectionValidationError(
                "Projected source belongs to another object or revision."
            )
        if (
            plan.source_family is not None
            and record.source_family != plan.source_family
        ):
            raise FactProjectionValidationError("Source family is outside the budget.")
        if plan.source_type is not None and record.source_type != plan.source_type:
            raise FactProjectionValidationError("Source type is outside the budget.")
        if plan.projection_schema is not None and (
            source.structured_projection is None
            or source.structured_projection.schema_version != plan.projection_schema
        ):
            raise FactProjectionValidationError(
                "Projection schema is outside the budget."
            )
    if len(drafts) > plan.total_draft_cap:
        raise FactProjectionValidationError("Total draft budget was exceeded.")

    slot_by_key = {slot.owner_key: slot for slot in plan.owner_slots}
    slot_counts: Counter[str] = Counter()
    segment_counts: Counter[tuple[str, str]] = Counter()
    fixture_count = 0
    canonical_drafts: set[str] = set()
    for owned in drafts:
        signature = canonical_payload(owned.draft.model_dump(mode="json"))
        if signature in canonical_drafts:
            raise FactProjectionValidationError("Canonical draft is duplicated.")
        canonical_drafts.add(signature)
        if owned.owner == "checked_in_fixture":
            fixture_count += 1
            continue
        if owned.owner == "structured_projector":
            _validate_structured_draft(owned, source_by_id, slot_by_key, slot_counts)
            continue
        _validate_unstructured_draft(
            owned, sources, source_by_id, slot_by_key, slot_counts, segment_counts, plan
        )
    if fixture_count > plan.checked_in_fixture_cap:
        raise FactProjectionValidationError("Fixture owner cap was exceeded.")
    for key, count in slot_counts.items():
        if count > slot_by_key[key].maximum:
            raise FactProjectionValidationError("Owner slot budget was exceeded.")
    _validate_section_budgets(drafts, plan)


def _validate_structured_draft(
    owned: OwnedFactDraft,
    source_by_id: dict[str, ValidatedProjectedSourceMaterial],
    slot_by_key: dict[str, OwnerSlotBudget],
    slot_counts: Counter[str],
) -> None:
    slot = slot_by_key.get(owned.owner_key)
    if slot is None:
        raise FactProjectionValidationError("Structured owner slot is unknown.")
    slot_counts[owned.owner_key] += 1
    draft = owned.draft
    if (
        draft.fact_type != slot.fact_type
        or draft.classification != slot.classification
        or draft.conflict_group is not None
    ):
        raise FactProjectionValidationError("Structured owner contract is invalid.")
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
    if plan.preset_id == "selected_igdb_profile_v1":
        slot = slot_by_key.get(owned.owner_key)
        if slot is None or (
            draft.fact_type != slot.fact_type
            or draft.classification != slot.classification
            or draft.conflict_group is not None
            or len(draft.source_references) != 1
        ):
            raise FactProjectionValidationError(
                "Selected unstructured owner contract is invalid."
            )
        slot_counts[owned.owner_key] += 1
        if len(sources) != 1:
            raise FactProjectionValidationError("Selected plan requires one source.")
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
