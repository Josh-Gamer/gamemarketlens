"""Deterministic result-level trust validation for model-owned review facts."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, NoReturn, TypedDict

from game_market_intel.research_reports.fact_budgets import (
    FactExtractionResult,
    FactProjectionValidationError,
)
from game_market_intel.research_reports.models import FactDraft
from game_market_intel.research_reports.source_projection import (
    ValidatedProjectedSourceMaterial,
    validate_declared_segment_locator,
)
from game_market_intel.sources.steam_user_reviews import (
    SteamReviewLanguage,
    SteamReviewPolarity,
    SteamUserReviewStratumProjectionV1,
)

ReviewSupportMode = Literal["positive", "negative", "contested"]
DeclaredSteamUserReviewOwnerSlot = Literal[
    "english_strength_signals",
    "schinese_strength_signals",
    "english_weakness_signals",
    "schinese_weakness_signals",
    "english_player_feedback_signals",
    "schinese_player_feedback_signals",
    "cross_language_player_feedback_signals",
]


class SteamUserReviewFactTrustValidationError(FactProjectionValidationError):
    """Uniquely attributable content/support rejection for one review fact."""


QuotationOverlapCheckedField = Literal[
    "subject",
    "statement",
    "limitation",
    "conflict_group",
]


class SteamUserReviewQuotationOverlapThresholds(TypedDict):
    """Strict JSON-safe language thresholds for provider metadata."""

    english: int
    schinese: int


class SteamUserReviewQuotationOverlapMetadata(TypedDict):
    """Strict JSON-safe projection of the canonical overlap policy."""

    comparison_unit: Literal["contiguous_unicode_scalars"]
    checked_fields: list[QuotationOverlapCheckedField]
    rejection_thresholds: SteamUserReviewQuotationOverlapThresholds
    cited_reviews_only: bool
    research_title_exception: bool
    empty_slot_when_no_compliant_paraphrase: bool


@dataclass(frozen=True)
class SteamUserReviewQuotationOverlapPolicy:
    """Canonical provider-visible and validator-enforced quotation boundary."""

    comparison_unit: Literal["contiguous_unicode_scalars"]
    checked_fields: tuple[QuotationOverlapCheckedField, ...]
    rejection_thresholds: tuple[tuple[SteamReviewLanguage, int], ...]
    cited_reviews_only: bool
    research_title_exception: bool
    empty_slot_when_no_compliant_paraphrase: bool


@dataclass(frozen=True)
class SteamUserReviewWordingPolicy:
    """Canonical provider-visible and validator-enforced review wording policy."""

    scope: Literal["bounded_sample_only"]
    prohibited_population_phrases: tuple[str, ...]
    forbidden_generalized_actor_subjects: tuple[str, ...]
    numeric_percentage_claims_forbidden: bool
    preferred_sample_centric_subjects: tuple[str, ...]
    quotation_overlap_policy: SteamUserReviewQuotationOverlapPolicy


@dataclass(frozen=True)
class SteamUserReviewCrossLanguageSupportPolicy:
    """Canonical deterministic distribution contract for bilingual review facts."""

    minimum_references_per_language: tuple[tuple[SteamReviewLanguage, int], ...]
    required_language_pairs: tuple[SteamReviewLanguage, ...]


STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY = (
    SteamUserReviewCrossLanguageSupportPolicy(
        minimum_references_per_language=(("english", 2), ("schinese", 2)),
        required_language_pairs=("english", "schinese"),
    )
)


STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY = SteamUserReviewQuotationOverlapPolicy(
    comparison_unit="contiguous_unicode_scalars",
    checked_fields=(
        "subject",
        "statement",
        "limitation",
        "conflict_group",
    ),
    rejection_thresholds=(("english", 20), ("schinese", 12)),
    cited_reviews_only=True,
    research_title_exception=True,
    empty_slot_when_no_compliant_paraphrase=True,
)


STEAM_USER_REVIEW_WORDING_POLICY = SteamUserReviewWordingPolicy(
    scope="bounded_sample_only",
    prohibited_population_phrases=(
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
    ),
    forbidden_generalized_actor_subjects=(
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
    ),
    numeric_percentage_claims_forbidden=True,
    preferred_sample_centric_subjects=(
        "the cited reviews",
        "the bounded sample",
        "the sampled feedback",
        "the cited positive items",
        "the cited negative items",
        "the cited English and Simplified Chinese items",
    ),
    quotation_overlap_policy=STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY,
)

_PREFIXES = {
    "english": "Within the recent English Steam review sample, ",
    "schinese": "Within the recent Simplified Chinese Steam review sample, ",
    "cross": (
        "Observed in both the recent English and Simplified Chinese Steam review "
        "samples, "
    ),
}
_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")
_STEAM_ID = re.compile(r"(?<!\d)7656119\d{10}(?!\d)")
_HANDLE = re.compile(r"(?<!\w)@[A-Za-z0-9_]{2,32}\b")
_PHONE = re.compile(r"(?<!\d)(?:\+?\d[\s().-]*){7,15}(?!\d)")
_EXTERNAL_ORDINAL = re.compile(r"\breview(?:er)?\s*(?:#|id\s*)?0[1-4]\b", re.IGNORECASE)
_PERCENTAGE = re.compile(r"\b\d+(?:\.\d+)?\s*%")
_GENERALIZED_ACTOR_SUBJECT = re.compile(
    r"(?:\A|[.!?;:]\s+|,\s+(?:and|but|while|whereas)\s+)"
    r"(?:"
    + "|".join(
        re.escape(subject.casefold())
        for subject in (
            STEAM_USER_REVIEW_WORDING_POLICY.forbidden_generalized_actor_subjects
        )
    )
    + r")(?=\s|[,:;.!?]|\Z)"
)


def steam_user_review_quotation_overlap_threshold(
    language: SteamReviewLanguage,
) -> int:
    """Return the sole canonical rejection threshold for one review language."""

    for (
        configured_language,
        threshold,
    ) in STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY.rejection_thresholds:
        if configured_language == language:
            return threshold
    raise AssertionError("Steam review quotation-overlap language is not configured.")


def steam_user_review_quotation_overlap_metadata() -> (
    SteamUserReviewQuotationOverlapMetadata
):
    """Serialize the canonical policy without introducing a second authority."""

    policy = STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY
    return SteamUserReviewQuotationOverlapMetadata(
        comparison_unit=policy.comparison_unit,
        checked_fields=list(policy.checked_fields),
        rejection_thresholds=SteamUserReviewQuotationOverlapThresholds(
            english=steam_user_review_quotation_overlap_threshold("english"),
            schinese=steam_user_review_quotation_overlap_threshold("schinese"),
        ),
        cited_reviews_only=policy.cited_reviews_only,
        research_title_exception=policy.research_title_exception,
        empty_slot_when_no_compliant_paraphrase=(
            policy.empty_slot_when_no_compliant_paraphrase
        ),
    )


def steam_user_review_pair_availability(
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
) -> dict[SteamReviewLanguage, bool]:
    """Derive collected pair availability only from typed projected metadata."""

    polarities_by_language: dict[SteamReviewLanguage, set[SteamReviewPolarity]] = {
        language: set()
        for language in (
            STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY.required_language_pairs
        )
    }
    for source in sources:
        projection = source.structured_projection
        if isinstance(projection, SteamUserReviewStratumProjectionV1):
            polarities_by_language[projection.language_code].add(projection.polarity)
    return {
        language: polarities == {"positive", "negative"}
        for language, polarities in polarities_by_language.items()
    }


def validate_steam_user_review_extraction(
    extraction: FactExtractionResult,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    *,
    research_title: str,
    support_modes: Mapping[int, ReviewSupportMode] | None = None,
) -> None:
    """Reject the complete extraction on any review trust-contract violation."""

    source_by_id = {
        source.material.source_record.source_id: source for source in sources
    }
    pair_availability = steam_user_review_pair_availability(sources)
    for ordinal, draft in enumerate(extraction.facts):
        review_references = []
        projections: list[SteamUserReviewStratumProjectionV1] = []
        segments = []
        for reference in draft.source_references:
            source = source_by_id.get(reference.source_id)
            if source is None or not isinstance(
                source.structured_projection, SteamUserReviewStratumProjectionV1
            ):
                continue
            segment = validate_declared_segment_locator(
                reference.locator, source.unstructured_segments
            )
            review_references.append(reference)
            projections.append(source.structured_projection)
            segments.append(segment)
        if not review_references:
            continue
        if len(review_references) != len(draft.source_references):
            _fail("Review facts cannot mix review and non-review references.")
        _validate_review_fact(
            draft,
            projections,
            tuple(segment.text for segment in segments),
            research_title=research_title,
            support_mode=support_modes.get(ordinal) if support_modes else None,
            pair_availability=pair_availability,
            declared_owner_slot=None,
        )


def validate_steam_user_review_fact(
    draft: FactDraft,
    sources: tuple[ValidatedProjectedSourceMaterial, ...],
    *,
    research_title: str,
    support_mode: ReviewSupportMode,
    declared_owner_slot: DeclaredSteamUserReviewOwnerSlot,
) -> None:
    """Validate one structurally preflighted review fact in isolation."""

    source_by_id = {
        source.material.source_record.source_id: source for source in sources
    }
    projections: list[SteamUserReviewStratumProjectionV1] = []
    review_texts: list[str] = []
    for reference in draft.source_references:
        source = source_by_id.get(reference.source_id)
        if source is None or not isinstance(
            source.structured_projection, SteamUserReviewStratumProjectionV1
        ):
            _fail("Review fact source ownership is invalid.")
        segment = validate_declared_segment_locator(
            reference.locator,
            source.unstructured_segments,
        )
        projections.append(source.structured_projection)
        review_texts.append(segment.text)
    _validate_review_fact(
        draft,
        projections,
        tuple(review_texts),
        research_title=research_title,
        support_mode=support_mode,
        pair_availability=steam_user_review_pair_availability(sources),
        declared_owner_slot=declared_owner_slot,
    )


def _validate_review_fact(
    draft: FactDraft,
    projections: list[SteamUserReviewStratumProjectionV1],
    review_texts: tuple[str, ...],
    *,
    research_title: str,
    support_mode: ReviewSupportMode | None,
    pair_availability: Mapping[SteamReviewLanguage, bool],
    declared_owner_slot: DeclaredSteamUserReviewOwnerSlot | None,
) -> None:
    references = draft.source_references
    languages = {projection.language_code for projection in projections}
    polarities = [projection.polarity for projection in projections]
    if declared_owner_slot is not None:
        expected_languages = (
            {"english", "schinese"}
            if declared_owner_slot == "cross_language_player_feedback_signals"
            else {"english"}
            if declared_owner_slot.startswith("english_")
            else {"schinese"}
        )
        if languages != expected_languages:
            _fail("Review fact language support does not match its declared slot.")
    if (
        draft.classification != "quotation_summary"
        or draft.fact_type
        not in {"strength_signal", "weakness_signal", "player_feedback_signal"}
        or draft.conflict_group is not None
        or len(references) != len(set(references))
    ):
        _fail("Review fact type, classification, or references are invalid.")
    if draft.fact_type == "strength_signal":
        if (
            len(languages) != 1
            or set(polarities) != {"positive"}
            or not 2 <= len(references) <= 4
        ):
            _fail("Review strength support is invalid.")
        if projections[0].counts.projected_count < 3:
            _fail("Review strength sample threshold is not met.")
    elif draft.fact_type == "weakness_signal":
        if (
            len(languages) != 1
            or set(polarities) != {"negative"}
            or not 2 <= len(references) <= 4
        ):
            _fail("Review weakness support is invalid.")
        if projections[0].counts.projected_count < 3:
            _fail("Review weakness sample threshold is not met.")
    elif len(languages) == 1:
        if not 2 <= len(references) <= 8:
            _fail("Language-specific review support is invalid.")
        by_polarity = _projected_counts(projections)
        if sum(by_polarity.values()) < 6:
            _fail("Language-specific review sample threshold is not met.")
    else:
        if languages != {"english", "schinese"} or not 4 <= len(references) <= 8:
            _fail("Cross-language review support is invalid.")
        if any(
            not pair_availability[language]
            for language in (
                STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY.required_language_pairs
            )
        ):
            _fail("Cross-language review support requires both language pairs.")
        language_reference_counts = Counter(
            projection.language_code for projection in projections
        )
        if any(
            language_reference_counts[language] < minimum
            for language, minimum in (
                STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY.minimum_references_per_language
            )
        ):
            _fail("Cross-language review support requires two references per language.")
        if (
            len(
                {
                    item
                    for projection in projections
                    for item in _projection_hashes(projection, references)
                }
            )
            < 4
        ):
            _fail("Cross-language review support requires four distinct review hashes.")
        for language in languages:
            language_projections = [
                projection
                for projection in projections
                if projection.language_code == language
            ]
            if sum(_projected_counts(language_projections).values()) < 3:
                _fail("Cross-language review sample threshold is not met.")
    _validate_support_mode(support_mode, projections)
    prefix_key = "cross" if len(languages) == 2 else next(iter(languages))
    if not draft.statement.startswith(_PREFIXES[prefix_key]):
        _fail("Review statement scope prefix is invalid.")
    field_values: dict[QuotationOverlapCheckedField, str | None] = {
        "subject": draft.subject,
        "statement": draft.statement,
        "limitation": draft.limitation,
        "conflict_group": draft.conflict_group,
    }
    checked_fields: list[tuple[QuotationOverlapCheckedField, str]] = []
    for field_name in STEAM_USER_REVIEW_QUOTATION_OVERLAP_POLICY.checked_fields:
        value = field_values[field_name]
        if value is not None:
            checked_fields.append((field_name, value))
    fields = tuple(checked_fields)
    for field_name, value in fields:
        statement_scope_prefix = (
            _PREFIXES[prefix_key] if field_name == "statement" else None
        )
        _validate_output_text(
            value,
            statement_scope_prefix=statement_scope_prefix,
        )
        shadow = unicodedata.normalize("NFKC", value)
        if shadow != value:
            _validate_output_text(
                shadow,
                statement_scope_prefix=statement_scope_prefix,
            )
    combined = (
        "\n".join(value for _, value in fields)
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    for projection, review_text in zip(projections, review_texts, strict=True):
        threshold = steam_user_review_quotation_overlap_threshold(
            projection.language_code
        )
        _validate_overlap(combined, review_text, threshold, research_title)


def _validate_support_mode(
    support_mode: ReviewSupportMode | None,
    projections: list[SteamUserReviewStratumProjectionV1],
) -> None:
    if support_mode is None:
        return
    polarities = [projection.polarity for projection in projections]
    languages = {projection.language_code for projection in projections}
    if support_mode == "positive" and set(polarities) != {"positive"}:
        _fail("Positive support mode contains a non-positive locator.")
    if support_mode == "negative" and set(polarities) != {"negative"}:
        _fail("Negative support mode contains a non-negative locator.")
    if support_mode == "contested":
        for language in languages:
            language_polarities = {
                projection.polarity
                for projection in projections
                if projection.language_code == language
            }
            if language_polarities != {"positive", "negative"}:
                _fail("Contested support requires both polarities in each language.")
    if len(languages) == 2 and support_mode in {"positive", "negative"}:
        counts = Counter(projection.language_code for projection in projections)
        if any(
            counts[language] < minimum
            for language, minimum in (
                STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY.minimum_references_per_language
            )
        ):
            _fail("Cross-language support requires two references per language.")


def _validate_output_text(
    value: str,
    *,
    statement_scope_prefix: str | None = None,
) -> None:
    folded = value.casefold()
    if any(
        phrase.casefold() in folded
        for phrase in STEAM_USER_REVIEW_WORDING_POLICY.prohibited_population_phrases
    ) or (
        STEAM_USER_REVIEW_WORDING_POLICY.numeric_percentage_claims_forbidden
        and _PERCENTAGE.search(value)
    ):
        _fail("Review output contains prohibited population wording.")
    if statement_scope_prefix is not None:
        if not value.startswith(statement_scope_prefix):
            _fail("Review statement scope prefix is invalid.")
        scoped_statement = value[len(statement_scope_prefix) :].casefold()
        if _GENERALIZED_ACTOR_SUBJECT.search(scoped_statement):
            _fail("Review output uses prohibited generalized actor subject framing.")
    if any(
        pattern.search(value)
        for pattern in (_URL, _EMAIL, _STEAM_ID, _HANDLE, _PHONE, _EXTERNAL_ORDINAL)
    ):
        _fail("Review output contains identity-like data.")


def _validate_overlap(
    output: str,
    source: str,
    threshold: int,
    research_title: str,
) -> None:
    normalized_source = source.replace("\r\n", "\n").replace("\r", "\n")
    for index in range(0, len(normalized_source) - threshold + 1):
        candidate = normalized_source[index : index + threshold]
        if candidate in research_title or candidate not in output:
            continue
        _fail("Review output overlaps cited review text beyond its quotation bound.")


def _projected_counts(
    projections: list[SteamUserReviewStratumProjectionV1],
) -> Counter[str]:
    unique = {
        (projection.language_code, projection.polarity): projection
        for projection in projections
    }
    return Counter(
        {
            projection.polarity: projection.counts.projected_count
            for projection in unique.values()
        }
    )


def _projection_hashes(
    projection: SteamUserReviewStratumProjectionV1,
    references: tuple[object, ...],
) -> set[str]:
    locators = {getattr(reference, "locator", None) for reference in references}
    return {
        item.normalized_text_sha256
        for item in projection.items
        if item.locator in locators
    }


def _fail(message: str) -> NoReturn:
    raise SteamUserReviewFactTrustValidationError(message)
