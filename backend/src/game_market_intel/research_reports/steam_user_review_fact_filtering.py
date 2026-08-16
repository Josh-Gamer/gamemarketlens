"""Private two-pass filtering for model-owned Steam review facts."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Literal, Protocol, cast, runtime_checkable

from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    FactProjectionValidationError,
    OwnedFactDraft,
    ResearchFactBudgetPlanV1,
    bind_extracted_drafts,
    selected_igdb_steam_player_feedback_budget,
)
from game_market_intel.research_reports.models import (
    FactDraft,
    ProviderStageMetadata,
    ResearchObject,
)
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
    validate_declared_segment_locator,
)
from game_market_intel.research_reports.steam_user_review_trust import (
    ReviewSupportMode,
    SteamUserReviewFactTrustValidationError,
    validate_steam_user_review_fact,
)
from game_market_intel.sources.steam_user_reviews import (
    SteamUserReviewStratumProjectionV1,
)

type SteamUserReviewOwnerSlot = Literal[
    "english_strength_signals",
    "schinese_strength_signals",
    "english_weakness_signals",
    "schinese_weakness_signals",
    "english_player_feedback_signals",
    "schinese_player_feedback_signals",
    "cross_language_player_feedback_signals",
]

STEAM_USER_REVIEW_OWNER_SLOT_ORDER: tuple[SteamUserReviewOwnerSlot, ...] = (
    "english_strength_signals",
    "schinese_strength_signals",
    "english_weakness_signals",
    "schinese_weakness_signals",
    "english_player_feedback_signals",
    "schinese_player_feedback_signals",
    "cross_language_player_feedback_signals",
)
_STEAM_USER_REVIEW_OWNER_SLOT_MAXIMUMS: dict[SteamUserReviewOwnerSlot, int] = {
    "english_strength_signals": 2,
    "schinese_strength_signals": 2,
    "english_weakness_signals": 2,
    "schinese_weakness_signals": 2,
    "english_player_feedback_signals": 1,
    "schinese_player_feedback_signals": 1,
    "cross_language_player_feedback_signals": 2,
}

PARTIAL_FILTERING_WARNING = (
    "One or more model-produced player-feedback facts were excluded by "
    "deterministic trust validation. The published report contains only "
    "surviving validated facts."
)
ALL_REVIEW_FACTS_FILTERED_WARNING = (
    "No model-produced player-feedback fact passed deterministic trust validation. "
    "The report was published from validated IGDB and Steam Store base facts only."
)
PARTIAL_FILTERING_LIMITATION = (
    "Some model-produced player-feedback facts were excluded by deterministic "
    "trust validation; published review findings include only surviving validated "
    "facts."
)
ALL_REVIEW_FACTS_FILTERED_LIMITATION = (
    "No model-produced player-feedback fact passed deterministic trust validation; "
    "this report contains validated IGDB and Steam Store base findings only, while "
    "collected review coverage remains visible without derived review claims."
)


@dataclass(frozen=True)
class SteamUserReviewFactCandidate:
    """One provider-declared private review-slot member before trust filtering."""

    declared_owner_slot: SteamUserReviewOwnerSlot
    within_slot_ordinal: int
    draft: FactDraft
    support_mode: ReviewSupportMode


@dataclass(frozen=True)
class SteamUserReviewStructuralExtractionResult:
    """Strictly parsed base facts and review candidates before Pass 1."""

    base_facts: tuple[FactDraft, ...]
    review_candidates: tuple[SteamUserReviewFactCandidate, ...]


@dataclass(frozen=True)
class SteamUserReviewFactFilteringResult:
    """Process-memory-only survivors and bounded filtering state."""

    base_facts: tuple[FactDraft, ...]
    surviving_candidates: tuple[SteamUserReviewFactCandidate, ...]
    surviving_facts: tuple[FactDraft, ...]
    surviving_support_modes: tuple[ReviewSupportMode, ...]
    emitted_review_fact_count: int
    rejected_review_fact_count: int
    partial_filtering: bool
    all_emitted_review_facts_filtered: bool


@runtime_checkable
class SteamUserReviewStructuredFactExtractor(Protocol):
    """Player-feedback-only structural extractor protocol."""

    @property
    def metadata(self) -> ProviderStageMetadata: ...

    def extract_player_feedback_structural(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> SteamUserReviewStructuralExtractionResult: ...


class SteamUserReviewFactFilteringExtractor:
    """Adapt one strict player-feedback extractor to the generic report core."""

    def __init__(self, delegate: object) -> None:
        self._delegate = cast(SteamUserReviewStructuredFactExtractor, delegate)
        self._delegate_is_structural = isinstance(
            delegate, SteamUserReviewStructuredFactExtractor
        )
        self._filtering_result: SteamUserReviewFactFilteringResult | None = None

    @property
    def metadata(self) -> ProviderStageMetadata:
        return self._delegate.metadata

    @property
    def filtering_result(self) -> SteamUserReviewFactFilteringResult:
        if self._filtering_result is None:
            raise FactProjectionValidationError(
                "Player-feedback filtering did not produce a result."
            )
        return self._filtering_result

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        if not self._delegate_is_structural:
            raise FactProjectionValidationError(
                "The player-feedback extractor lacks its private structural boundary."
            )
        if self._filtering_result is not None:
            raise FactProjectionValidationError(
                "Player-feedback extraction cannot be reused within one run."
            )
        structural = self._delegate.extract_player_feedback_structural(
            research_object,
            sources,
        )
        result = filter_steam_user_review_facts(
            structural,
            sources,
            research_title=research_object.title,
        )
        self._filtering_result = result
        return FactExtractionResult(facts=(*result.base_facts, *result.surviving_facts))


def filter_steam_user_review_facts(
    extraction: SteamUserReviewStructuralExtractionResult,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    *,
    research_title: str,
) -> SteamUserReviewFactFilteringResult:
    """Run complete structural preflight, then exclude only invalid review facts."""

    _validate_base_fact_structure(extraction.base_facts, sources)
    _validate_complete_review_structure(extraction.review_candidates, sources)
    survivors: list[SteamUserReviewFactCandidate] = []
    for candidate in extraction.review_candidates:
        try:
            validate_steam_user_review_fact(
                candidate.draft,
                sources,
                research_title=research_title,
                support_mode=candidate.support_mode,
                declared_owner_slot=candidate.declared_owner_slot,
            )
        except SteamUserReviewFactTrustValidationError:
            continue
        survivors.append(candidate)
    emitted_count = len(extraction.review_candidates)
    rejected_count = emitted_count - len(survivors)
    return SteamUserReviewFactFilteringResult(
        base_facts=extraction.base_facts,
        surviving_candidates=tuple(survivors),
        surviving_facts=tuple(candidate.draft for candidate in survivors),
        surviving_support_modes=tuple(
            candidate.support_mode for candidate in survivors
        ),
        emitted_review_fact_count=emitted_count,
        rejected_review_fact_count=rejected_count,
        partial_filtering=bool(rejected_count and survivors),
        all_emitted_review_facts_filtered=bool(
            emitted_count and rejected_count == emitted_count
        ),
    )


def bind_filtered_player_feedback_drafts(
    filtering: SteamUserReviewFactFilteringResult,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    plan: ResearchFactBudgetPlanV1,
) -> tuple[OwnedFactDraft, ...]:
    """Bind survivors to their original provider-declared owner slots."""

    base = bind_extracted_drafts(
        FactExtractionResult(facts=filtering.base_facts),
        sources,
        plan,
        fixture_owner=False,
    )
    review = tuple(
        OwnedFactDraft(
            "unstructured_extractor",
            candidate.declared_owner_slot,
            candidate.draft,
        )
        for candidate in filtering.surviving_candidates
    )
    return (*base, *review)


def _validate_complete_review_structure(
    candidates: tuple[SteamUserReviewFactCandidate, ...],
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> None:
    review_sources = tuple(
        source
        for source in sources
        if isinstance(source.structured_projection, SteamUserReviewStratumProjectionV1)
    )
    source_ids = [source.material.source_record.source_id for source in review_sources]
    if len(source_ids) != len(set(source_ids)):
        raise FactProjectionValidationError(
            "Player-feedback source ownership is ambiguous."
        )
    counts: Counter[SteamUserReviewOwnerSlot] = Counter()
    previous_order = -1
    for candidate in candidates:
        try:
            slot_order = STEAM_USER_REVIEW_OWNER_SLOT_ORDER.index(
                candidate.declared_owner_slot
            )
        except ValueError as exc:
            raise FactProjectionValidationError(
                "Player-feedback owner slot is invalid."
            ) from exc
        if slot_order < previous_order:
            raise FactProjectionValidationError(
                "Player-feedback owner-slot order is invalid."
            )
        previous_order = slot_order
        if candidate.within_slot_ordinal != counts[candidate.declared_owner_slot]:
            raise FactProjectionValidationError(
                "Player-feedback within-slot order is invalid."
            )
        counts[candidate.declared_owner_slot] += 1
        if (
            counts[candidate.declared_owner_slot]
            > _STEAM_USER_REVIEW_OWNER_SLOT_MAXIMUMS[candidate.declared_owner_slot]
        ):
            raise FactProjectionValidationError(
                "Player-feedback owner slot exceeded its maximum."
            )
        if candidate.support_mode not in {
            "positive",
            "negative",
            "contested",
        }:
            raise FactProjectionValidationError(
                "Player-feedback support mode is invalid."
            )
        _validate_candidate_reference_structure(candidate, review_sources)


def _validate_base_fact_structure(
    base_facts: tuple[FactDraft, ...],
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> None:
    source_by_id = {
        source.material.source_record.source_id: source for source in sources
    }
    for draft in base_facts:
        for reference in draft.source_references:
            source = source_by_id.get(reference.source_id)
            if source is None:
                raise FactProjectionValidationError(
                    "Player-feedback base source is unknown."
                )
            if source.material.source_record.source_family == "player_feedback":
                raise FactProjectionValidationError(
                    "Player-feedback base fact cites a review source."
                )
    plan = selected_igdb_steam_player_feedback_budget(
        tuple(
            source
            for source in sources
            if isinstance(
                source.structured_projection, SteamUserReviewStratumProjectionV1
            )
        )
    )
    bind_extracted_drafts(
        FactExtractionResult(facts=base_facts),
        sources,
        plan,
        fixture_owner=False,
    )


def _validate_candidate_reference_structure(
    candidate: SteamUserReviewFactCandidate,
    review_sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> None:
    expected_fact_type = (
        "strength_signal"
        if candidate.declared_owner_slot.endswith("strength_signals")
        else "weakness_signal"
        if candidate.declared_owner_slot.endswith("weakness_signals")
        else "player_feedback_signal"
    )
    if (
        candidate.draft.fact_type != expected_fact_type
        or candidate.draft.classification != "quotation_summary"
    ):
        raise FactProjectionValidationError(
            "Player-feedback declared owner contract is invalid."
        )
    for reference in candidate.draft.source_references:
        matching_sources = tuple(
            source
            for source in review_sources
            if source.material.source_record.source_id == reference.source_id
        )
        if len(matching_sources) != 1:
            raise FactProjectionValidationError(
                "Player-feedback source reference is unknown or ambiguous."
            )
        source = matching_sources[0]
        if source.material.source_record.source_family != "player_feedback":
            raise FactProjectionValidationError(
                "Player-feedback source family is invalid."
            )
        matching_segments = tuple(
            segment
            for segment in source.unstructured_segments
            if segment.locator == reference.locator
        )
        if len(matching_segments) != 1:
            raise FactProjectionValidationError(
                "Player-feedback locator ownership is unknown or ambiguous."
            )
        validate_declared_segment_locator(
            reference.locator,
            source.unstructured_segments,
        )
