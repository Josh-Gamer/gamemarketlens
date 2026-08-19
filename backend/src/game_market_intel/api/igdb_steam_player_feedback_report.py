"""Strict public projection for bounded bilingual Steam player feedback."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Literal, cast

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, TypeAdapter

from game_market_intel.api.research_report_examples import (
    research_report_run_metadata,
    validated_research_report_export,
)
from game_market_intel.research_reports.steam_user_review_fact_filtering import (
    ALL_REVIEW_FACTS_FILTERED_WARNING,
    PARTIAL_FILTERING_WARNING,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchSource,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportResult,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchSources,
    SteamStoreResearchSource,
)
from game_market_intel.sources.steam_store_html import UINT32_MAX
from game_market_intel.sources.steam_user_reviews import (
    SteamUserReviewExpectedFailureCategory,
    SteamUserReviewPairResult,
    SteamUserReviewResponseContractSubstage,
    SteamUserReviewStratumProjectionV1,
    steam_reviews_endpoint,
)

IGDB_STEAM_PLAYER_FEEDBACK_REPORT_PATH = (
    "/api/research-reports/igdb-steam-store-player-feedback"
)
_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)
_PAIR_WARNING_REASONS: Mapping[SteamUserReviewExpectedFailureCategory, str] = {
    "request_timeout": "its {polarity} stratum request timed out",
    "request_transport": "its {polarity} stratum request did not complete safely",
    "upstream_status": "its {polarity} stratum upstream response was unsuccessful",
    "projection_contract": (
        "its {polarity} stratum response did not satisfy the bounded projection "
        "contract"
    ),
}
_RESPONSE_CONTRACT_PUBLIC_LABELS: Mapping[
    SteamUserReviewResponseContractSubstage, str
] = {
    "response_headers": "response-header requirements",
    "response_body_bounds": "response-body limits",
    "json_envelope": "JSON-envelope requirements",
    "review_item_shape": "review-item shape requirements",
    "review_language_or_polarity": "review language-or-polarity requirements",
    "review_timestamp": "review-timestamp requirements",
    "review_text_bounds": "review-text limits",
}


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class SteamUserReviewsResearchSource(_StrictModel):
    provider: Literal["steam_user_reviews"] = "steam_user_reviews"
    steam_app_id: int = Field(gt=0, le=UINT32_MAX)
    method: Literal["get_list"] = "get_list"
    endpoint: AnyHttpUrl
    filter: Literal["recent"] = "recent"
    purchase_type: Literal["all"] = "all"
    language_codes: tuple[Literal["english"], Literal["schinese"]]
    raw_review_retained: Literal[False] = False


class SelectedIgdbSteamPlayerFeedbackResearchSources(_StrictModel):
    igdb_game_profile: SelectedIgdbResearchSource
    steam_store_product_page: SteamStoreResearchSource
    steam_user_reviews: SteamUserReviewsResearchSource


class SteamReviewStratumCoverage(_StrictModel):
    source_type: str
    polarity: Literal["positive", "negative"]
    received_count: int = Field(ge=0, le=20)
    eligible_count: int = Field(ge=0, le=20)
    projected_count: int = Field(ge=0, le=4)
    duplicate_omitted_count: int = Field(ge=0, le=20)
    unsafe_omitted_count: int = Field(ge=0, le=20)
    short_omitted_count: int = Field(ge=0, le=20)
    overlong_omitted_count: int = Field(ge=0, le=20)
    segment_bound_omitted_count: int = Field(ge=0, le=20)
    steam_purchase_projected_count: int = Field(ge=0, le=4)
    received_for_free_projected_count: int = Field(ge=0, le=4)
    early_access_projected_count: int = Field(ge=0, le=4)
    oldest_projected_at: str | None
    newest_projected_at: str | None


class SteamReviewLanguagePairCoverage(_StrictModel):
    language_code: Literal["english", "schinese"]
    display_language: Literal["English", "Simplified Chinese"]
    status: Literal["collected", "source_unavailable"]
    strata: tuple[SteamReviewStratumCoverage, ...] = Field(max_length=2)


class SteamPlayerFeedbackCoverage(_StrictModel):
    method: Literal["steam_user_reviews_recent_bilingual_strata"] = (
        "steam_user_reviews_recent_bilingual_strata"
    )
    maximum_received_count: Literal[80] = 80
    maximum_projected_count: Literal[16] = 16
    representative: Literal[False] = False
    prevalence_estimate: Literal[False] = False
    language_is_market_proxy: Literal[False] = False
    raw_review_retained: Literal[False] = False
    language_pairs: tuple[SteamReviewLanguagePairCoverage, ...] = Field(
        min_length=2, max_length=2
    )


class LimitedBilingualPlayerFeedbackCoverage(_StrictModel):
    report_label: Literal["Limited bilingual player-feedback research report"] = (
        "Limited bilingual player-feedback research report"
    )
    source_count: Literal[2, 4, 6]
    collected_dimensions: tuple[str, ...] = Field(min_length=2, max_length=4)
    not_collected_dimensions: tuple[
        Literal[
            "competitor_context",
            "recent_official_developments",
            "commercial_market_context",
        ],
        ...,
    ] = Field(min_length=3, max_length=3)
    independent_triangulation: Literal[False] = False
    player_feedback: SteamPlayerFeedbackCoverage


def player_feedback_research_sources(
    sources: SelectedIgdbSteamResearchSources,
    steam_app_id: int,
) -> dict[str, Any]:
    return {
        "igdb_game_profile": sources.igdb_game_profile.model_dump(mode="json"),
        "steam_store_product_page": sources.steam_store_product_page.model_dump(
            mode="json"
        ),
        "steam_user_reviews": SteamUserReviewsResearchSource(
            steam_app_id=steam_app_id,
            endpoint=_URL_ADAPTER.validate_python(steam_reviews_endpoint(steam_app_id)),
            language_codes=("english", "schinese"),
        ).model_dump(mode="json"),
    }


def player_feedback_coverage(
    pairs: tuple[SteamUserReviewPairResult, ...],
) -> LimitedBilingualPlayerFeedbackCoverage:
    if tuple(pair.language_code for pair in pairs) != ("english", "schinese"):
        raise _invalid_export("Player-feedback language-pair order is invalid.")
    pair_models = tuple(_pair_coverage(pair) for pair in pairs)
    collected_dimensions = [
        "identity_and_profile_metadata",
        "official_product_description",
    ]
    if pairs[0].status == "collected":
        collected_dimensions.append("player_feedback_english")
    if pairs[1].status == "collected":
        collected_dimensions.append("player_feedback_simplified_chinese")
    source_count = 2 + sum(len(pair.strata) for pair in pairs)
    if source_count not in {2, 4, 6}:
        raise _invalid_export("Player-feedback source count is invalid.")
    return LimitedBilingualPlayerFeedbackCoverage(
        source_count=cast(Literal[2, 4, 6], source_count),
        collected_dimensions=tuple(collected_dimensions),
        not_collected_dimensions=(
            "competitor_context",
            "recent_official_developments",
            "commercial_market_context",
        ),
        player_feedback=SteamPlayerFeedbackCoverage(language_pairs=pair_models),
    )


def selected_igdb_steam_player_feedback_run_data(
    request: SelectedIgdbSteamResearchReportRequest,
    result: SelectedIgdbSteamPlayerFeedbackResearchReportResult,
    *,
    operation: Literal[
        "research_report_igdb_steam_store_player_feedback_run",
        "research_report_igdb_steam_store_player_feedback_browser_page_run",
    ] = "research_report_igdb_steam_store_player_feedback_run",
) -> dict[str, Any]:
    export = validated_research_report_export(result.report_result)
    sources = result.research_sources
    coverage = player_feedback_coverage(result.review_collection.language_pairs)
    if (
        sources.igdb_game_profile.source_game_id != request.igdb_id
        or sources.igdb_game_profile.title != request.selected_title
        or sources.steam_store_product_page.steam_app_id != request.steam_app_id
        or sources.steam_store_product_page.title != request.steam_expected_title
        or export.research_object.revision != request.research_object_revision
    ):
        raise _invalid_export("The player-feedback report composite is invalid.")
    expected_types = [
        "igdb_game_profile",
        "steam_store_app_page",
        *(
            projection_source_type(projection)
            for projection in result.review_collection.collected_strata
        ),
    ]
    if [record.source_type for record in export.source_records] != expected_types:
        raise _invalid_export("Player-feedback Source Record order is invalid.")
    if len(export.source_records) != coverage.source_count:
        raise _invalid_export("Player-feedback source coverage is inconsistent.")
    if (
        export.provider_metadata.provider != "openai"
        or export.provider_metadata.mode != "online"
        or export.provider_metadata.provider_call_count != 2
    ):
        raise _invalid_export("The required two-call OpenAI path was not used.")
    source_ids = {record.source_id for record in export.source_records}
    if any(
        reference.source_id not in source_ids
        for fact in export.structured_facts
        for reference in fact.source_references
    ):
        raise _invalid_export("A player-feedback fact has an unknown source.")
    return {
        "operation": operation,
        "research_sources": player_feedback_research_sources(
            sources, request.steam_app_id
        ),
        "coverage": coverage.model_dump(mode="json"),
        "rendered_markdown": result.report_result.markdown,
        "json_export": export.model_dump(mode="json"),
        "run_metadata": research_report_run_metadata(export),
    }


def player_feedback_trust_filtering_warning(
    result: SelectedIgdbSteamPlayerFeedbackResearchReportResult,
) -> tuple[str, str] | None:
    """Project only the bounded public warning category and safe message."""

    filtering = result.review_fact_filtering
    if filtering.partial_filtering:
        return "review_fact_trust_filtering", PARTIAL_FILTERING_WARNING
    if filtering.all_emitted_review_facts_filtered:
        return "review_fact_trust_filtering", ALL_REVIEW_FACTS_FILTERED_WARNING
    return None


def player_feedback_item_contract_omission_warnings(
    pairs: tuple[SteamUserReviewPairResult, ...],
) -> tuple[tuple[str, str], ...]:
    """Project ordered count-only warnings for collected stratum item omissions."""

    warnings: list[tuple[str, str]] = []
    for pair in pairs:
        for stratum in pair.strata:
            count = stratum.counts.language_or_polarity_mismatch_omitted_count
            if count == 0:
                continue
            display_language = (
                "English"
                if stratum.language_code == "english"
                else "Simplified Chinese"
            )
            item_noun = "item" if count == 1 else "items"
            pronoun = "its" if count == 1 else "their"
            warnings.append(
                (
                    "steam_review_item_contract_omission",
                    f"The {display_language} {stratum.polarity} Steam review "
                    f"stratum omitted {count} returned {item_noun} because "
                    f"{pronoun} language or recommendation polarity did not match "
                    "the requested stratum. Only matching items remained eligible "
                    "for projection.",
                )
            )
    return tuple(warnings)


def player_feedback_source_unavailability_warnings(
    pairs: tuple[SteamUserReviewPairResult, ...],
) -> tuple[tuple[str, str], ...]:
    """Project ordered current-response warnings from private pair failures."""

    warnings: list[tuple[str, str]] = []
    for pair in pairs:
        failure = pair.failure
        if failure is None:
            continue
        display_language = (
            "English" if failure.language_code == "english" else "Simplified Chinese"
        )
        if failure.category == "response_contract":
            diagnostic = failure.response_contract_diagnostic
            if diagnostic is None:
                raise ValueError("Steam Reviews response-contract warning is invalid.")
            public_label = _RESPONSE_CONTRACT_PUBLIC_LABELS[diagnostic.substage]
            reason = (
                f"its {failure.failed_polarity} stratum did not satisfy the bounded "
                f"{public_label}"
            )
        else:
            reason = _PAIR_WARNING_REASONS[failure.category].format(
                polarity=failure.failed_polarity
            )
        warnings.append(
            (
                "steam_review_pair_unavailable",
                f"The {display_language} Steam review pair was unavailable because "
                f"{reason}. The pair was omitted atomically.",
            )
        )
    return tuple(warnings)


def player_feedback_current_response_warnings(
    result: SelectedIgdbSteamPlayerFeedbackResearchReportResult,
) -> tuple[tuple[str, str], ...]:
    """Return the shared item/source/trust warning prefix for both routes."""

    pairs = result.review_collection.language_pairs
    warnings = list(player_feedback_item_contract_omission_warnings(pairs))
    warnings.extend(player_feedback_source_unavailability_warnings(pairs))
    trust_warning = player_feedback_trust_filtering_warning(result)
    if trust_warning is not None:
        warnings.append(trust_warning)
    return tuple(warnings)


def projection_source_type(projection: SteamUserReviewStratumProjectionV1) -> str:
    return {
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
    }[(projection.language_code, projection.polarity)]


def _pair_coverage(
    pair: SteamUserReviewPairResult,
) -> SteamReviewLanguagePairCoverage:
    expected_display = (
        "English" if pair.language_code == "english" else "Simplified Chinese"
    )
    if (pair.status == "collected") != (len(pair.strata) == 2):
        raise _invalid_export("Player-feedback pair atomicity is invalid.")
    if pair.strata and tuple(item.polarity for item in pair.strata) != (
        "positive",
        "negative",
    ):
        raise _invalid_export("Player-feedback stratum order is invalid.")
    return SteamReviewLanguagePairCoverage(
        language_code=pair.language_code,
        display_language=cast(
            Literal["English", "Simplified Chinese"], expected_display
        ),
        status=pair.status,
        strata=tuple(_stratum_coverage(item) for item in pair.strata),
    )


def _stratum_coverage(
    projection: SteamUserReviewStratumProjectionV1,
) -> SteamReviewStratumCoverage:
    counts = projection.counts
    return SteamReviewStratumCoverage(
        source_type=projection_source_type(projection),
        polarity=projection.polarity,
        received_count=counts.received_count,
        eligible_count=counts.eligible_count,
        projected_count=counts.projected_count,
        duplicate_omitted_count=counts.duplicate_omitted_count,
        unsafe_omitted_count=counts.unsafe_omitted_count,
        short_omitted_count=counts.short_omitted_count,
        overlong_omitted_count=counts.overlong_omitted_count,
        segment_bound_omitted_count=counts.segment_bound_omitted_count,
        steam_purchase_projected_count=counts.steam_purchase_projected_count,
        received_for_free_projected_count=(counts.received_for_free_projected_count),
        early_access_projected_count=counts.early_access_projected_count,
        oldest_projected_at=_utc_text(counts.oldest_projected_at),
        newest_projected_at=_utc_text(counts.newest_projected_at),
    )


def _utc_text(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value is not None else None


def _invalid_export(message: str) -> ResearchReportPipelineError:
    return ResearchReportPipelineError(message, kind="invalid_export")
