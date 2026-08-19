from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.models import (
    FactDraft,
    ProviderStageMetadata,
    ResearchObject,
    SourceReference,
)
from game_market_intel.research_reports.source_projection import (
    IGDB_SUMMARY_LOCATOR,
    STEAM_SHORT_DESCRIPTION_LOCATOR,
    ValidatedProjectedSourceMaterial,
)
from game_market_intel.research_reports.steam_user_review_fact_filtering import (
    ALL_REVIEW_FACTS_FILTERED_LIMITATION,
    ALL_REVIEW_FACTS_FILTERED_WARNING,
    PARTIAL_FILTERING_LIMITATION,
    PARTIAL_FILTERING_WARNING,
    SteamUserReviewFactCandidate,
    SteamUserReviewStructuralExtractionResult,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    ReportPrimaryFactCandidate,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_browser_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportService,
)
from game_market_intel.sources.igdb_game_profile import (
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
)
from game_market_intel.sources.steam_user_reviews import (
    SteamReviewLanguage,
    SteamReviewPolarity,
    SteamUserReviewExpectedFailure,
    SteamUserReviewExpectedFailureCategory,
    SteamUserReviewResponseContractReason,
    SteamUserReviewResponseContractSubstage,
    SteamUserReviewsCancelled,
    SteamUserReviewsHttpResponse,
    SteamUserReviewsService,
)

_NOW = datetime(2026, 8, 9, tzinfo=UTC)
_PATH = "/api/research-reports/igdb-steam-store-player-feedback"
_USER_PAGE_PATH = _PATH + "/user-page"
_OLD_USER_PAGE_PATH = "/api/research-reports/igdb-steam-store-profile/user-page"
_REQUEST = {
    "igdb_id": 1942,
    "selected_title": "Synthetic Quest",
    "steam_app_id": 1_145_360,
    "steam_expected_title": "Synthetic Quest",
    "research_object_revision": 9,
}


def _pair_warning(
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    category: SteamUserReviewExpectedFailureCategory,
    *,
    response_contract_substage: SteamUserReviewResponseContractSubstage = (
        "response_headers"
    ),
) -> dict[str, str]:
    display_language = "English" if language == "english" else "Simplified Chinese"
    if category == "response_contract":
        label = {
            "response_headers": "response-header requirements",
            "response_body_bounds": "response-body limits",
            "json_envelope": "JSON-envelope requirements",
            "review_item_shape": "review-item shape requirements",
            "review_language_or_polarity": ("review language-or-polarity requirements"),
            "review_timestamp": "review-timestamp requirements",
            "review_text_bounds": "review-text limits",
        }[response_contract_substage]
        reason = f"its {polarity} stratum did not satisfy the bounded {label}"
    else:
        reason = {
            "request_timeout": f"its {polarity} stratum request timed out",
            "request_transport": (
                f"its {polarity} stratum request did not complete safely"
            ),
            "upstream_status": (
                f"its {polarity} stratum upstream response was unsuccessful"
            ),
            "projection_contract": (
                f"its {polarity} stratum response did not satisfy the bounded "
                "projection contract"
            ),
        }[category]
    return {
        "category": "steam_review_pair_unavailable",
        "message": (
            f"The {display_language} Steam review pair was unavailable because "
            f"{reason}. The pair was omitted atomically."
        ),
    }


def _item_warning(
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    count: int,
) -> dict[str, str]:
    display_language = "English" if language == "english" else "Simplified Chinese"
    item_noun = "item" if count == 1 else "items"
    pronoun = "its" if count == 1 else "their"
    return {
        "category": "steam_review_item_contract_omission",
        "message": (
            f"The {display_language} {polarity} Steam review stratum omitted "
            f"{count} returned {item_noun} because {pronoun} language or "
            "recommendation polarity did not match the requested stratum. Only "
            "matching items remained eligible for projection."
        ),
    }


_BROWSER_CAPSULE = (
    '<!DOCTYPE html><html lang="en"><head>'
    '<link rel="canonical" '
    'href="https://store.steampowered.com/app/1145360/synthetic_quest/">'
    '<meta property="og:url" '
    'content="https://store.steampowered.com/app/1145360/synthetic_quest/">'
    '</head><body><div class="apphub_AppName">Synthetic Quest</div>'
    '<div class="game_description_snippet">A bounded fake tactical expedition.</div>'
    '<div id="game_area_description"><h2>About This Game</h2>'
    "<p>Lead a fake expedition through shifting rooms and clear encounters.</p>"
    "</div></body></html>"
)


def _settings(history_root: Path | None = None) -> AppSettings:
    payload: dict[str, object] = {
        "GMI_RESEARCH_REPORT_PROVIDER": "openai",
        "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
        "OPENAI_API_KEY": "synthetic-key",
        "GMI_IGDB_CLIENT_ID": "synthetic-client",
        "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
    }
    if history_root is not None:
        payload["GMI_REPORT_HISTORY_ROOT"] = history_root
    return AppSettings.model_validate(payload)


def _profile() -> ProjectedIgdbGameProfile:
    return project_igdb_game_profile(
        [
            {
                "id": 1942,
                "name": "Synthetic Quest",
                "url": "https://www.igdb.com/games/synthetic-quest",
                "summary": "A bounded fake profile summary for a tactical expedition.",
                "storyline": (
                    "Complete repeated fake expeditions through shifting rooms."
                ),
                "genres": [{"name": "Rogue-like"}],
                "game_modes": [{"name": "Single player"}],
                "themes": [{"name": "Action"}],
                "player_perspectives": [{"name": "Bird view"}],
                "game_type": {"type": "Main Game"},
                "game_status": {"status": "Released"},
                "version_parent": None,
                "version_title": None,
                "parent_game": None,
                "involved_companies": [
                    {
                        "developer": True,
                        "publisher": True,
                        "company": {"name": "Synthetic Studio"},
                    }
                ],
                "platforms": [{"name": "PC"}],
                "first_release_date": 1_700_000_000,
                "release_dates": [],
            }
        ],
        1942,
        retrieved_at=_NOW,
    )


def _steam_projection() -> SteamStoreProductPageProjectionV1:
    return project_steam_store_html(
        '<!DOCTYPE html><html lang="en"><head>'
        '<link rel="canonical" href="https://store.steampowered.com/app/1145360/synthetic_quest/">'
        '<meta property="og:url" content="https://store.steampowered.com/app/1145360/synthetic_quest/">'
        '</head><body><div class="apphub_AppName">Synthetic Quest</div>'
        '<div class="game_description_snippet">'
        "A bounded fake tactical expedition.</div>"
        '<div id="game_area_description"><h2>About This Game</h2>'
        "<p>Lead a fake expedition through shifting rooms and clear encounters.</p>"
        "</div></body></html>",
        steam_app_id=1_145_360,
        expected_title="Synthetic Quest",
        retrieved_at=_NOW,
    )


class _IgdbSource:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        assert igdb_id == 1942
        self.events.append("igdb")
        return _profile()


class _SteamSource:
    def __init__(
        self,
        events: list[str],
        error: SteamStoreProductPageError | None = None,
    ) -> None:
        self.events = events
        self.error = error

    async def acquire(
        self, steam_app_id: int, expected_title: str
    ) -> SteamStoreProductPageProjectionV1:
        assert (steam_app_id, expected_title) == (1_145_360, "Synthetic Quest")
        self.events.append("steam")
        if self.error is not None:
            raise self.error
        return _steam_projection()


class _ReviewsTransport:
    def __init__(
        self,
        events: list[str],
        failures: dict[
            tuple[SteamReviewLanguage, SteamReviewPolarity],
            SteamUserReviewExpectedFailureCategory,
        ],
        unexpected_error: type[Exception] | None = None,
        response_contract_reasons: dict[
            tuple[SteamReviewLanguage, SteamReviewPolarity],
            SteamUserReviewResponseContractReason,
        ]
        | None = None,
        cancelled: bool = False,
        mismatch_counts: dict[tuple[SteamReviewLanguage, SteamReviewPolarity], int]
        | None = None,
    ) -> None:
        self.events = events
        self.failures = failures
        self.unexpected_error = unexpected_error
        self.response_contract_reasons = response_contract_reasons or {}
        self.cancelled = cancelled
        self.mismatch_counts = mismatch_counts or {}

    async def fetch_reviews(
        self,
        steam_app_id: int,
        language: SteamReviewLanguage,
        polarity: SteamReviewPolarity,
    ) -> SteamUserReviewsHttpResponse:
        assert steam_app_id == 1_145_360
        self.events.append(f"review:{language}:{polarity}")
        if self.cancelled:
            raise SteamUserReviewsCancelled
        if self.unexpected_error is not None:
            raise self.unexpected_error("private internal source detail")
        failure = self.failures.get((language, polarity))
        if failure == "response_contract":
            reason = self.response_contract_reasons.get(
                (language, polarity), "content_encoding"
            )
            raise SteamUserReviewExpectedFailure.for_response_contract(reason)
        if failure is not None:
            raise SteamUserReviewExpectedFailure(failure)
        language_texts = (
            (
                "Fake alpha sample has responsive controls and readable encounter "
                "flow.",
                "Fake beta sample has coherent progression and clear tactical choices.",
                "Fake gamma sample has stable pacing and understandable interaction.",
                "Fake delta sample has varied challenges and useful visual feedback.",
            )
            if language == "english"
            else (
                "虚构样本甲描述战斗节奏清晰而且操作反馈稳定流畅",
                "虚构样本乙描述成长路线明确而且策略选择容易理解",
                "虚构样本丙描述画面信息清楚而且关卡变化保持连贯",
                "虚构样本丁描述合作体验顺畅而且挑战设计层次分明",
            )
        )
        reviews = [
            {
                "language": language,
                "review": text,
                "timestamp_created": 1_700_000_000 + index,
                "timestamp_updated": 1_700_000_100 + index,
                "voted_up": polarity == "positive",
                "steam_purchase": True,
                "received_for_free": False,
                "written_during_early_access": False,
                "author": {"steamid": "76561198000000000"},
                "recommendationid": f"PRIVATE-FAKE-{index}",
            }
            for index, text in enumerate(language_texts)
        ]
        mismatch_count = self.mismatch_counts.get((language, polarity), 0)
        mismatch_items: list[dict[str, object]] = [
            {
                "language": "schinese" if language == "english" else "english",
                "review": (
                    "Synthetic quarantined mismatch item remains private and bounded "
                    f"number {index}."
                ),
                "timestamp_created": 1_699_999_000 + index,
                "timestamp_updated": 1_699_999_100 + index,
                "voted_up": polarity != "positive",
                "steam_purchase": True,
                "received_for_free": False,
                "written_during_early_access": False,
                "author": {"steamid": "PRIVATE-MISMATCH-AUTHOR"},
                "recommendationid": f"PRIVATE-MISMATCH-{index}",
            }
            for index in range(mismatch_count)
        ]
        reviews = [*mismatch_items, *reviews]
        body = json.dumps(
            {
                "success": 1,
                "reviews": reviews,
                "query_summary": {"num_reviews": len(reviews)},
                "cursor": "ignored",
            },
            ensure_ascii=False,
        ).encode("utf-8")
        return SteamUserReviewsHttpResponse(
            status_code=200,
            content_type="application/json; charset=utf-8",
            content_encoding="identity",
            content_length=str(len(body)),
            body=body,
        )


class _EmptyExtractor:
    def __init__(
        self,
        events: list[str],
        *,
        invalid_review: bool = False,
        invalid_support_mode: bool = False,
        invalid_overlap: bool = False,
        partial_filtering: bool = False,
        structural_failure: bool = False,
        lawful_chinese_facts: bool = False,
    ) -> None:
        self.events = events
        self.invalid_review = invalid_review
        self.invalid_support_mode = invalid_support_mode
        self.invalid_overlap = invalid_overlap
        self.partial_filtering = partial_filtering
        self.structural_failure = structural_failure
        self.lawful_chinese_facts = lawful_chinese_facts
        self.calls = 0
        self.source_types: list[str] = []

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version=(
                "openai-research-selected-profile-player-feedback-fact-extractor-v6"
            ),
            mode="online",
        )

    def extract_player_feedback_structural(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> SteamUserReviewStructuralExtractionResult:
        assert research_object.title == "Synthetic Quest"
        self.events.append("extract")
        self.calls += 1
        self.source_types = [
            source.material.source_record.source_type for source in sources
        ]
        base_facts = [
            FactDraft(
                fact_type="product_positioning",
                subject="Synthetic Quest profile positioning",
                statement=(
                    "The bounded IGDB summary describes a fake tactical profile."
                ),
                classification="quotation_summary",
                source_references=(
                    SourceReference(
                        source_id=sources[0].material.source_record.source_id,
                        locator=IGDB_SUMMARY_LOCATOR,
                    ),
                ),
            ),
            FactDraft(
                fact_type="product_positioning",
                subject="Synthetic Quest Store positioning",
                statement=(
                    "The bounded Store snippet presents a fake tactical expedition."
                ),
                classification="quotation_summary",
                source_references=(
                    SourceReference(
                        source_id=sources[1].material.source_record.source_id,
                        locator=STEAM_SHORT_DESCRIPTION_LOCATOR,
                    ),
                ),
            ),
        ]
        review_candidates: list[SteamUserReviewFactCandidate] = []
        if self.invalid_review:
            english_positive = sources[2]
            schinese_positive = sources[4]
            review_candidates.append(
                SteamUserReviewFactCandidate(
                    declared_owner_slot="cross_language_player_feedback_signals",
                    within_slot_ordinal=0,
                    support_mode="positive",
                    draft=FactDraft(
                        fact_type="player_feedback_signal",
                        subject="Invalid fake cross-language concentration",
                        statement=(
                            "Observed in both the recent English and Simplified "
                            "Chinese Steam review samples, the cited items support "
                            "a shared fake interaction theme."
                        ),
                        classification="quotation_summary",
                        source_references=(
                            SourceReference(
                                source_id=(
                                    english_positive.material.source_record.source_id
                                ),
                                locator=english_positive.unstructured_segments[
                                    0
                                ].locator,
                            ),
                            *tuple(
                                SourceReference(
                                    source_id=(
                                        schinese_positive.material.source_record.source_id
                                    ),
                                    locator=segment.locator,
                                )
                                for segment in schinese_positive.unstructured_segments[
                                    :3
                                ]
                            ),
                        ),
                    ),
                )
            )
        if self.invalid_support_mode:
            english_positive = sources[2]
            schinese_positive = sources[4]
            schinese_negative = sources[5]
            review_candidates.append(
                SteamUserReviewFactCandidate(
                    declared_owner_slot="cross_language_player_feedback_signals",
                    within_slot_ordinal=0,
                    support_mode="contested",
                    draft=FactDraft(
                        fact_type="player_feedback_signal",
                        subject="Invalid fake cross-language polarity distribution",
                        statement=(
                            "Observed in both the recent English and Simplified "
                            "Chinese Steam review samples, the cited items support "
                            "a bounded synthetic mixed theme."
                        ),
                        classification="quotation_summary",
                        source_references=(
                            SourceReference(
                                source_id=(
                                    english_positive.material.source_record.source_id
                                ),
                                locator=english_positive.unstructured_segments[
                                    0
                                ].locator,
                            ),
                            SourceReference(
                                source_id=(
                                    english_positive.material.source_record.source_id
                                ),
                                locator=english_positive.unstructured_segments[
                                    1
                                ].locator,
                            ),
                            SourceReference(
                                source_id=(
                                    schinese_positive.material.source_record.source_id
                                ),
                                locator=schinese_positive.unstructured_segments[
                                    0
                                ].locator,
                            ),
                            SourceReference(
                                source_id=(
                                    schinese_negative.material.source_record.source_id
                                ),
                                locator=schinese_negative.unstructured_segments[
                                    1
                                ].locator,
                            ),
                        ),
                    ),
                )
            )
        if self.invalid_overlap:
            english_positive = sources[2]
            collision = english_positive.unstructured_segments[0].text[:20]
            review_candidates.append(
                SteamUserReviewFactCandidate(
                    declared_owner_slot="english_strength_signals",
                    within_slot_ordinal=0,
                    support_mode="positive",
                    draft=FactDraft(
                        fact_type="strength_signal",
                        subject=collision,
                        statement=(
                            "Within the recent English Steam review sample, the cited "
                            "positive items support an abstract synthetic theme."
                        ),
                        classification="quotation_summary",
                        source_references=tuple(
                            SourceReference(
                                source_id=(
                                    english_positive.material.source_record.source_id
                                ),
                                locator=segment.locator,
                            )
                            for segment in english_positive.unstructured_segments[:2]
                        ),
                    ),
                )
            )
        if self.partial_filtering:
            english_positive = sources[2]
            references = tuple(
                SourceReference(
                    source_id=english_positive.material.source_record.source_id,
                    locator=segment.locator,
                )
                for segment in english_positive.unstructured_segments[:2]
            )
            review_candidates.extend(
                (
                    SteamUserReviewFactCandidate(
                        declared_owner_slot="english_strength_signals",
                        within_slot_ordinal=0,
                        support_mode="positive",
                        draft=FactDraft(
                            fact_type="strength_signal",
                            subject="Rejected synthetic aggregate",
                            statement=(
                                "Within the recent English Steam review sample, "
                                "players generally prefer a rejected synthetic "
                                "interaction theme."
                            ),
                            classification="quotation_summary",
                            source_references=references,
                        ),
                    ),
                    SteamUserReviewFactCandidate(
                        declared_owner_slot="english_strength_signals",
                        within_slot_ordinal=1,
                        support_mode="positive",
                        draft=FactDraft(
                            fact_type="strength_signal",
                            subject="Surviving synthetic aggregate",
                            statement=(
                                "Within the recent English Steam review sample, the "
                                "cited positive items support a surviving bounded "
                                "interaction theme."
                            ),
                            classification="quotation_summary",
                            source_references=references,
                        ),
                    ),
                )
            )
        if self.lawful_chinese_facts:
            english_positive = sources[2]
            schinese_positive = sources[4]
            review_candidates.extend(
                (
                    SteamUserReviewFactCandidate(
                        declared_owner_slot="schinese_strength_signals",
                        within_slot_ordinal=0,
                        support_mode="positive",
                        draft=FactDraft(
                            fact_type="strength_signal",
                            subject="Bounded synthetic Chinese interaction evidence",
                            statement=(
                                "Within the recent Simplified Chinese Steam review "
                                "sample, the cited positive items support a bounded "
                                "synthetic interaction theme."
                            ),
                            classification="quotation_summary",
                            source_references=tuple(
                                SourceReference(
                                    source_id=(
                                        schinese_positive.material.source_record.source_id
                                    ),
                                    locator=segment.locator,
                                )
                                for segment in schinese_positive.unstructured_segments[
                                    :3
                                ]
                            ),
                        ),
                    ),
                    SteamUserReviewFactCandidate(
                        declared_owner_slot="cross_language_player_feedback_signals",
                        within_slot_ordinal=0,
                        support_mode="positive",
                        draft=FactDraft(
                            fact_type="player_feedback_signal",
                            subject="Bounded synthetic shared interaction evidence",
                            statement=(
                                "Observed in both the recent English and Simplified "
                                "Chinese Steam review samples, the cited positive "
                                "items support a bounded synthetic shared interaction "
                                "theme."
                            ),
                            classification="quotation_summary",
                            source_references=tuple(
                                SourceReference(
                                    source_id=source.material.source_record.source_id,
                                    locator=segment.locator,
                                )
                                for source in (english_positive, schinese_positive)
                                for segment in source.unstructured_segments[:2]
                            ),
                        ),
                    ),
                )
            )
        if self.structural_failure:
            review_candidates.append(
                SteamUserReviewFactCandidate(
                    declared_owner_slot="english_strength_signals",
                    within_slot_ordinal=0,
                    support_mode="positive",
                    draft=FactDraft(
                        fact_type="strength_signal",
                        subject="Structurally invalid synthetic aggregate",
                        statement=(
                            "Within the recent English Steam review sample, the "
                            "cited positive items support a bounded interaction "
                            "theme."
                        ),
                        classification="quotation_summary",
                        source_references=(
                            SourceReference(
                                source_id="src-000000000000",
                                locator="reviews[english:positive:01]",
                            ),
                            SourceReference(
                                source_id="src-000000000000",
                                locator="reviews[english:positive:02]",
                            ),
                        ),
                    ),
                )
            )
        return SteamUserReviewStructuralExtractionResult(
            base_facts=tuple(base_facts),
            review_candidates=tuple(review_candidates),
        )


class _FirstSelector:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls = 0
        self.seen_candidates: tuple[ReportPrimaryFactCandidate, ...] = ()

    @property
    def metadata(self) -> ProviderStageMetadata:
        return ProviderStageMetadata(
            provider="openai",
            model="bounded-model",
            prompt_version="openai-research-report-synthesizer-v6",
            mode="online",
        )

    def synthesize(
        self,
        research_object: ResearchObject,
        primary_candidates: tuple[ReportPrimaryFactCandidate, ...],
    ) -> ReportFactSelectionPlan:
        assert research_object.title == "Synthetic Quest"
        assert primary_candidates
        self.events.append("select")
        self.calls += 1
        self.seen_candidates = primary_candidates
        return ReportFactSelectionPlan(
            primary_fact_ids=(primary_candidates[0].fact_id,)
        )


class _CleanupPendingHistoryService:
    class _Result:
        cleanup_pending = True

    def save(self, _request: object) -> _Result:
        return self._Result()


def _runtime(
    *,
    unavailable: set[tuple[SteamReviewLanguage, SteamReviewPolarity]] | None = None,
    failure_categories: dict[
        tuple[SteamReviewLanguage, SteamReviewPolarity],
        SteamUserReviewExpectedFailureCategory,
    ]
    | None = None,
    response_contract_reasons: dict[
        tuple[SteamReviewLanguage, SteamReviewPolarity],
        SteamUserReviewResponseContractReason,
    ]
    | None = None,
    unexpected_review_error: type[Exception] | None = None,
    cancel_reviews: bool = False,
    steam_error: SteamStoreProductPageError | None = None,
    invalid_review: bool = False,
    invalid_support_mode: bool = False,
    invalid_overlap: bool = False,
    partial_filtering: bool = False,
    history_root: Path | None = None,
    history_cleanup_pending: bool = False,
    structural_failure: bool = False,
    mismatch_counts: dict[tuple[SteamReviewLanguage, SteamReviewPolarity], int]
    | None = None,
    lawful_chinese_facts: bool = False,
) -> tuple[TestClient, _EmptyExtractor, _FirstSelector, list[str]]:
    events: list[str] = []
    extractor = _EmptyExtractor(
        events,
        invalid_review=invalid_review,
        invalid_support_mode=invalid_support_mode,
        invalid_overlap=invalid_overlap,
        partial_filtering=partial_filtering,
        structural_failure=structural_failure,
        lawful_chinese_facts=lawful_chinese_facts,
    )
    selector = _FirstSelector(events)
    settings = _settings(history_root)
    failures: dict[
        tuple[SteamReviewLanguage, SteamReviewPolarity],
        SteamUserReviewExpectedFailureCategory,
    ] = {item: "response_contract" for item in (unavailable or set())}
    failures.update(failure_categories or {})

    def providers(_settings: AppSettings) -> tuple[_EmptyExtractor, _FirstSelector]:
        events.append("provider_preflight")
        return extractor, selector

    igdb = _IgdbSource(events)
    service = SelectedIgdbSteamPlayerFeedbackResearchReportService(
        igdb,
        _SteamSource(events, steam_error),
        SteamUserReviewsService(
            _ReviewsTransport(
                events,
                failures,
                unexpected_review_error,
                response_contract_reasons=response_contract_reasons,
                cancelled=cancel_reviews,
                mismatch_counts=mismatch_counts,
            ),
            utc_clock=lambda: _NOW,
        ),
        settings,
        provider_factory=cast(Any, providers),
    )
    browser_service = SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService(
        igdb,
        service.handoff_coordinator,
        service,
        service.run_guard,
        utc_clock=lambda: _NOW,
    )
    return (
        TestClient(
            create_app(
                settings=settings,
                selected_igdb_steam_player_feedback_report_service=service,
                selected_igdb_steam_player_feedback_browser_report_service=(
                    browser_service
                ),
                report_history_service=(
                    cast(Any, _CleanupPendingHistoryService())
                    if history_cleanup_pending
                    else None
                ),
            )
        ),
        extractor,
        selector,
        events,
    )


def _section_statuses(data: dict[str, object]) -> dict[str, str]:
    export = data["json_export"]
    assert isinstance(export, dict)
    sections = export["sections"]
    assert isinstance(sections, list)
    return {
        str(section["section_id"]): str(section["status"])
        for section in sections
        if isinstance(section, dict)
    }


def _complete_browser_handoff(client: TestClient) -> Any:
    assert client.post(_PATH, json=_REQUEST).status_code == 409
    pairing = client.post(
        _USER_PAGE_PATH,
        json={"handoff_stage": "begin", **_REQUEST},
    ).json()["data"]
    return client.post(
        _USER_PAGE_PATH,
        json={
            "handoff_stage": "submit",
            **_REQUEST,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "capture_method": "webextension_active_tab",
            "capture_protocol": "steam_store_browser_parser_capsule_v1",
            "page_url": ("https://store.steampowered.com/app/1145360/synthetic_quest/"),
            "page_html": _BROWSER_CAPSULE,
        },
    )


def _assert_all_filtered_success(
    response: Any,
    *,
    warning_prefix: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert payload["warnings"] == [
        *(warning_prefix or []),
        {
            "category": "review_fact_trust_filtering",
            "message": ALL_REVIEW_FACTS_FILTERED_WARNING,
        },
    ]
    data = payload["data"]
    assert isinstance(data, dict)
    assert ALL_REVIEW_FACTS_FILTERED_LIMITATION in data["rendered_markdown"]
    assert ALL_REVIEW_FACTS_FILTERED_LIMITATION in json.dumps(
        data["json_export"], ensure_ascii=False
    )
    statuses = _section_statuses(data)
    assert statuses["strengths"] == "insufficient_evidence"
    assert statuses["weaknesses_and_player_pain_points"] == ("insufficient_evidence")
    assert statuses["player_feedback_themes"] == "insufficient_evidence"
    return data


def test_direct_api_returns_exact_six_source_count_only_contract() -> None:
    client, extractor, selector, events = _runtime()
    response = client.post(_PATH, json=_REQUEST)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert len(response.content) < 1_048_576
    payload = response.json()
    assert list(payload) == ["data", "warnings", "errors"]
    assert payload["warnings"] == payload["errors"] == []
    data = payload["data"]
    assert list(data) == [
        "operation",
        "research_sources",
        "coverage",
        "rendered_markdown",
        "json_export",
        "run_metadata",
        "history_capture",
    ]
    assert data["history_capture"] == "not_configured"
    assert data["operation"] == ("research_report_igdb_steam_store_player_feedback_run")
    assert list(data["research_sources"]) == [
        "igdb_game_profile",
        "steam_store_product_page",
        "steam_user_reviews",
    ]
    assert data["coverage"]["source_count"] == 6
    assert [
        pair["status"] for pair in data["coverage"]["player_feedback"]["language_pairs"]
    ] == ["collected", "collected"]
    assert extractor.source_types == [
        "igdb_game_profile",
        "steam_store_app_page",
        "steam_user_reviews_recent_english_positive",
        "steam_user_reviews_recent_english_negative",
        "steam_user_reviews_recent_simplified_chinese_positive",
        "steam_user_reviews_recent_simplified_chinese_negative",
    ]
    assert events == [
        "provider_preflight",
        "igdb",
        "steam",
        "review:english:positive",
        "review:english:negative",
        "review:schinese:positive",
        "review:schinese:negative",
        "extract",
        "select",
    ]
    assert extractor.calls == selector.calls == 1
    assert data["run_metadata"]["provider_call_count"] == 2
    assert "PRIVATE-FAKE" not in response.text
    assert "7656119" not in response.text
    assert "Fake alpha sample" not in response.text
    assert "虚构样本甲" not in response.text


@pytest.mark.parametrize(
    ("unavailable", "expected_count", "expected_statuses", "expected_types"),
    [
        (
            {("english", "negative")},
            4,
            ["source_unavailable", "collected"],
            [
                "igdb_game_profile",
                "steam_store_app_page",
                "steam_user_reviews_recent_simplified_chinese_positive",
                "steam_user_reviews_recent_simplified_chinese_negative",
            ],
        ),
        (
            {("english", "positive"), ("schinese", "positive")},
            2,
            ["source_unavailable", "source_unavailable"],
            ["igdb_game_profile", "steam_store_app_page"],
        ),
    ],
)
def test_pair_atomicity_produces_exact_four_or_two_source_partial_report(
    unavailable: set[tuple[SteamReviewLanguage, SteamReviewPolarity]],
    expected_count: int,
    expected_statuses: list[str],
    expected_types: list[str],
) -> None:
    client, extractor, selector, _events = _runtime(unavailable=unavailable)
    response = client.post(_PATH, json=_REQUEST)
    assert response.status_code == 200
    payload = response.json()
    data = payload["data"]
    languages: tuple[SteamReviewLanguage, ...] = ("english", "schinese")
    polarities: tuple[SteamReviewPolarity, ...] = ("positive", "negative")
    expected_warnings = [
        _pair_warning(language, polarity, "response_contract")
        for language in languages
        for polarity in polarities
        if (language, polarity) in unavailable
    ]
    assert payload["warnings"] == expected_warnings
    assert data["coverage"]["source_count"] == expected_count
    assert [
        pair["status"] for pair in data["coverage"]["player_feedback"]["language_pairs"]
    ] == expected_statuses
    assert extractor.source_types == expected_types
    assert extractor.calls == selector.calls == 1
    statuses = _section_statuses(data)
    expected_review_status = (
        "source_unavailable" if expected_count == 2 else "insufficient_evidence"
    )
    assert {
        statuses["strengths"],
        statuses["weaknesses_and_player_pain_points"],
        statuses["player_feedback_themes"],
    } == {expected_review_status}


@pytest.mark.parametrize(
    "category",
    (
        "request_timeout",
        "request_transport",
        "upstream_status",
        "response_contract",
        "projection_contract",
    ),
)
def test_direct_api_projects_each_safe_pair_failure_to_one_exact_warning(
    category: SteamUserReviewExpectedFailureCategory,
) -> None:
    client, extractor, selector, events = _runtime(
        failure_categories={("schinese", "negative"): category}
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    payload = response.json()
    assert payload["warnings"] == [_pair_warning("schinese", "negative", category)]
    assert payload["data"]["coverage"]["source_count"] == 4
    assert [
        pair["status"]
        for pair in payload["data"]["coverage"]["player_feedback"]["language_pairs"]
    ] == ["collected", "source_unavailable"]
    assert extractor.calls == selector.calls == 1
    assert events.count("review:schinese:positive") == 1
    assert events.count("review:schinese:negative") == 1
    assert "private internal source detail" not in response.text
    assert "failure" not in payload["data"]["coverage"]["player_feedback"]


@pytest.mark.parametrize("unexpected_error", (RuntimeError, ValueError, TypeError))
def test_unclassified_review_source_failure_fails_direct_report_closed(
    unexpected_error: type[Exception],
    tmp_path: Path,
) -> None:
    history_root = tmp_path / "unused-history"
    client, extractor, selector, events = _runtime(
        unexpected_review_error=unexpected_error,
        history_root=history_root,
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 500
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "unexpected_internal",
                "message": "The bilingual player-feedback report failed safely.",
                "field": None,
            }
        ],
    }
    assert extractor.calls == selector.calls == 0
    assert events[-1] == "review:english:positive"
    assert not history_root.exists()
    assert "private internal source detail" not in response.text
    assert unexpected_error.__name__ not in response.text


def test_whole_review_stage_cancellation_remains_a_safe_operation_failure() -> None:
    client, extractor, selector, events = _runtime(cancel_reviews=True)

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 504
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "source_timeout",
                "message": "The bounded Steam Reviews stage was cancelled safely.",
                "field": None,
            }
        ],
    }
    assert extractor.calls == selector.calls == 0
    assert events[-1] == "review:english:positive"
    assert "steam_review_pair_unavailable" not in response.text


@pytest.mark.parametrize(
    "category",
    (
        "request_timeout",
        "request_transport",
        "upstream_status",
        "response_contract",
        "projection_contract",
    ),
)
def test_direct_and_browser_pair_warning_contracts_are_equivalent(
    category: SteamUserReviewExpectedFailureCategory,
) -> None:
    failure: dict[
        tuple[SteamReviewLanguage, SteamReviewPolarity],
        SteamUserReviewExpectedFailureCategory,
    ] = {("schinese", "negative"): category}
    direct_client, direct_extractor, direct_selector, _direct_events = _runtime(
        failure_categories=failure
    )
    direct_response = direct_client.post(_PATH, json=_REQUEST)
    assert direct_response.status_code == 200, direct_response.text

    browser_client, browser_extractor, browser_selector, _browser_events = _runtime(
        failure_categories=failure,
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        ),
    )
    browser_response = _complete_browser_handoff(browser_client)
    assert browser_response.status_code == 200

    direct_payload = direct_response.json()
    browser_payload = browser_response.json()
    assert (
        direct_payload["warnings"]
        == browser_payload["warnings"]
        == [_pair_warning("schinese", "negative", category)]
    )
    direct_data = direct_payload["data"]
    browser_data = browser_payload["data"]
    assert direct_data["coverage"] == browser_data["coverage"]
    assert _section_statuses(direct_data) == _section_statuses(browser_data)
    for key in ("structured_facts", "report_claims", "sections"):
        direct_items = direct_data["json_export"][key]
        browser_items = browser_data["json_export"][key]
        assert len(direct_items) == len(browser_items)
    assert direct_data["history_capture"] == browser_data["history_capture"]
    assert direct_extractor.source_types == browser_extractor.source_types
    assert direct_extractor.calls == direct_selector.calls == 1
    assert browser_extractor.calls == browser_selector.calls == 1


def test_direct_and_browser_item_omissions_preserve_six_source_chinese_evidence() -> (
    None
):
    mismatches: dict[tuple[SteamReviewLanguage, SteamReviewPolarity], int] = {
        ("schinese", "positive"): 1,
        ("schinese", "negative"): 2,
    }
    direct_client, direct_extractor, direct_selector, direct_events = _runtime(
        mismatch_counts=mismatches,
        lawful_chinese_facts=True,
    )
    direct_response = direct_client.post(_PATH, json=_REQUEST)
    assert direct_response.status_code == 200, direct_response.text

    browser_client, browser_extractor, browser_selector, browser_events = _runtime(
        mismatch_counts=mismatches,
        lawful_chinese_facts=True,
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        ),
    )
    browser_response = _complete_browser_handoff(browser_client)
    assert browser_response.status_code == 200

    expected_warnings = [
        _item_warning("schinese", "positive", 1),
        _item_warning("schinese", "negative", 2),
    ]
    direct_payload = direct_response.json()
    browser_payload = browser_response.json()
    assert (
        direct_payload["warnings"] == browser_payload["warnings"] == expected_warnings
    )
    for payload in (direct_payload, browser_payload):
        data = payload["data"]
        assert data["coverage"]["source_count"] == 6
        assert [
            pair["status"]
            for pair in data["coverage"]["player_feedback"]["language_pairs"]
        ] == ["collected", "collected"]
        assert "Bounded synthetic Chinese interaction evidence" in response_text(
            payload
        )
        assert "Bounded synthetic shared interaction evidence" in response_text(payload)
        assert "Synthetic quarantined mismatch" not in response_text(payload)
        assert "PRIVATE-MISMATCH" not in response_text(payload)
    direct_export = direct_payload["data"]["json_export"]
    browser_export = browser_payload["data"]["json_export"]
    assert [
        (fact["fact_type"], fact["subject"], fact["statement"], fact["classification"])
        for fact in direct_export["structured_facts"]
    ] == [
        (fact["fact_type"], fact["subject"], fact["statement"], fact["classification"])
        for fact in browser_export["structured_facts"]
    ]
    assert [
        (claim["section_id"], claim["statement"], claim["classification"])
        for claim in direct_export["report_claims"]
    ] == [
        (claim["section_id"], claim["statement"], claim["classification"])
        for claim in browser_export["report_claims"]
    ]
    assert _section_statuses(direct_payload["data"]) == _section_statuses(
        browser_payload["data"]
    )
    assert direct_extractor.source_types == browser_extractor.source_types
    assert len(direct_extractor.source_types) == 6
    assert direct_extractor.calls == direct_selector.calls == 1
    assert browser_extractor.calls == browser_selector.calls == 1
    assert sum(event.startswith("review:") for event in direct_events) == 4
    assert sum(event.startswith("review:") for event in browser_events) == 4


def response_text(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False)


def test_unavailable_pair_discards_item_omission_warning_with_its_strata() -> None:
    client, extractor, selector, _events = _runtime(
        mismatch_counts={("english", "positive"): 2},
        failure_categories={("english", "negative"): "request_timeout"},
    )
    response = client.post(_PATH, json=_REQUEST)
    assert response.status_code == 200, response.text
    assert response.json()["warnings"] == [
        _pair_warning("english", "negative", "request_timeout")
    ]
    assert extractor.calls == selector.calls == 1


@pytest.mark.parametrize(
    ("reason", "substage"),
    (
        ("content_encoding", "response_headers"),
        ("streamed_body_limit", "response_body_bounds"),
        ("json_syntax", "json_envelope"),
        ("required_fields", "review_item_shape"),
        ("language_type_or_value", "review_language_or_polarity"),
        ("created_timestamp", "review_timestamp"),
        ("review_text_type", "review_text_bounds"),
    ),
)
def test_all_response_contract_substages_share_exact_direct_and_browser_warnings(
    reason: SteamUserReviewResponseContractReason,
    substage: SteamUserReviewResponseContractSubstage,
) -> None:
    pair: tuple[SteamReviewLanguage, SteamReviewPolarity] = (
        "schinese",
        "negative",
    )
    failure: dict[
        tuple[SteamReviewLanguage, SteamReviewPolarity],
        SteamUserReviewExpectedFailureCategory,
    ] = {pair: "response_contract"}
    reasons: dict[
        tuple[SteamReviewLanguage, SteamReviewPolarity],
        SteamUserReviewResponseContractReason,
    ] = {pair: reason}
    direct_client, _, _, _ = _runtime(
        failure_categories=failure,
        response_contract_reasons=reasons,
    )
    direct_response = direct_client.post(_PATH, json=_REQUEST)
    assert direct_response.status_code == 200

    browser_client, _, _, _ = _runtime(
        failure_categories=failure,
        response_contract_reasons=reasons,
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        ),
    )
    browser_response = _complete_browser_handoff(browser_client)
    assert browser_response.status_code == 200

    expected = _pair_warning(
        "schinese",
        "negative",
        "response_contract",
        response_contract_substage=substage,
    )
    assert direct_response.json()["warnings"] == [expected]
    assert browser_response.json()["warnings"] == [expected]
    serialized = json.dumps(
        {"direct": direct_response.json(), "browser": browser_response.json()},
        ensure_ascii=False,
    )
    assert reason not in serialized
    assert substage not in serialized


def test_unclassified_review_source_failure_fails_browser_report_closed(
    tmp_path: Path,
) -> None:
    history_root = tmp_path / "unused-browser-history"
    client, extractor, selector, _events = _runtime(
        unexpected_review_error=RuntimeError,
        history_root=history_root,
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        ),
    )

    response = _complete_browser_handoff(client)

    assert response.status_code == 500
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "unexpected_internal",
                "message": (
                    "The browser-assisted bilingual player-feedback report failed "
                    "safely."
                ),
                "field": None,
            }
        ],
    }
    assert extractor.calls == selector.calls == 0
    assert not history_root.exists()
    assert "private internal source detail" not in response.text


def test_direct_api_strict_request_failures_are_no_store_and_zero_call() -> None:
    client, extractor, selector, events = _runtime()
    cases = (
        ({**_REQUEST, "unexpected": True}, None),
        ({**_REQUEST, "igdb_id": True}, None),
        (_REQUEST, "unexpected=1"),
    )
    for body, query in cases:
        path = _PATH + (f"?{query}" if query else "")
        response = client.post(path, json=body)
        assert response.status_code in {400, 422}
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["data"] is None
    response = client.post(
        _PATH,
        content=json.dumps(_REQUEST).encode("utf-8"),
        headers={"Content-Type": "text/plain"},
    )
    assert response.status_code in {400, 415, 422}
    assert response.headers["cache-control"] == "no-store"
    assert events == []
    assert extractor.calls == selector.calls == 0


def test_structural_failure_returns_safe_502_before_ids_selector_or_history(
    tmp_path: Path,
) -> None:
    client, extractor, selector, events = _runtime(
        structural_failure=True,
        history_root=tmp_path / "unused-history",
    )
    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "provider_execution",
                "message": (
                    "The fact-extraction output did not satisfy the required "
                    "structured contract."
                ),
                "field": None,
            }
        ],
    }
    assert extractor.calls == 1
    assert selector.calls == 0
    assert events[-1] == "extract"
    assert "Structurally invalid synthetic aggregate" not in response.text
    assert "src-000000000000" not in response.text
    assert "fact_id" not in response.text
    assert not (tmp_path / "unused-history").exists()


def test_cross_language_distribution_failure_filters_to_base_only_success() -> None:
    client, extractor, selector, events = _runtime(invalid_review=True)
    response = client.post(_PATH, json=_REQUEST)
    _assert_all_filtered_success(response)
    assert extractor.calls == 1
    assert selector.calls == 1
    assert events[-1] == "select"
    assert "two references per language" not in response.text
    assert "cross-language concentration" not in response.text


def test_contested_support_failure_filters_to_base_only_success() -> None:
    client, extractor, selector, events = _runtime(invalid_support_mode=True)
    response = client.post(_PATH, json=_REQUEST)
    _assert_all_filtered_success(response)
    assert extractor.calls == 1
    assert selector.calls == 1
    assert events[-1] == "select"
    assert "both polarities" not in response.text
    assert "polarity distribution" not in response.text


def test_exact_threshold_overlap_filters_to_base_only_success() -> None:
    client, extractor, selector, events = _runtime(invalid_overlap=True)
    response = client.post(_PATH, json=_REQUEST)
    _assert_all_filtered_success(response)
    assert extractor.calls == 1
    assert selector.calls == 1
    assert events[-1] == "select"
    assert "overlap" not in response.text
    assert "threshold" not in response.text
    assert "abstract synthetic theme" not in response.text
    assert "review:english:positive:01" not in response.text
    assert '"history_capture":"not_configured"' in response.text


def test_partial_filtering_publishes_only_survivor_with_safe_warning() -> None:
    client, extractor, selector, events = _runtime(partial_filtering=True)
    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    payload = response.json()
    assert payload["warnings"] == [
        {
            "category": "review_fact_trust_filtering",
            "message": PARTIAL_FILTERING_WARNING,
        }
    ]
    data = payload["data"]
    assert PARTIAL_FILTERING_LIMITATION in data["rendered_markdown"]
    serialized_export = json.dumps(data["json_export"], ensure_ascii=False)
    assert PARTIAL_FILTERING_LIMITATION in serialized_export
    assert "surviving bounded interaction theme" in response.text
    assert "Rejected synthetic aggregate" not in response.text
    assert "players generally prefer" not in response.text
    candidate_text = json.dumps(
        [candidate.model_dump(mode="json") for candidate in selector.seen_candidates],
        ensure_ascii=False,
    )
    assert "surviving bounded interaction theme" in candidate_text
    assert "Rejected synthetic aggregate" not in candidate_text
    assert extractor.calls == selector.calls == 1
    assert events[-2:] == ["extract", "select"]


@pytest.mark.parametrize("partial", [True, False])
def test_filtered_report_history_reopens_exact_final_public_artifacts(
    tmp_path: Path,
    partial: bool,
) -> None:
    client, extractor, selector, _events = _runtime(
        partial_filtering=partial,
        invalid_overlap=not partial,
        history_root=tmp_path / "synthetic-history",
    )
    response = client.post(_PATH, json=_REQUEST)
    assert response.status_code == 200
    payload = response.json()
    data = payload["data"]
    assert data["history_capture"] == "saved"
    report_id = data["json_export"]["report_id"]

    reopened = client.get(f"/api/research-reports/history/{report_id}")
    assert reopened.status_code == 200
    detail = reopened.json()["data"]
    assert detail["rendered_markdown"] == data["rendered_markdown"]
    assert detail["json_export"] == data["json_export"]
    limitation = (
        PARTIAL_FILTERING_LIMITATION
        if partial
        else ALL_REVIEW_FACTS_FILTERED_LIMITATION
    )
    serialized = json.dumps(detail, ensure_ascii=False)
    assert limitation in serialized
    assert "Rejected synthetic aggregate" not in serialized
    assert "abstract synthetic theme" not in serialized
    assert "players generally prefer" not in serialized
    assert "quotation overlap" not in serialized
    assert extractor.calls == selector.calls == 1


def test_pair_failure_reason_is_not_retained_by_history_or_regeneration_scope(
    tmp_path: Path,
) -> None:
    retained: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    for ordinal, category in enumerate(
        ("request_timeout", "response_contract", "projection_contract")
    ):
        history_root = tmp_path / f"history-{ordinal}"
        client, extractor, selector, _events = _runtime(
            failure_categories={
                ("schinese", "negative"): cast(
                    SteamUserReviewExpectedFailureCategory, category
                )
            },
            response_contract_reasons={("schinese", "negative"): "json_syntax"},
            history_root=history_root,
        )
        response = client.post(_PATH, json=_REQUEST)
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["history_capture"] == "saved"
        report_id = data["json_export"]["report_id"]
        listed = client.get("/api/research-reports/history").json()
        reopened = client.get(f"/api/research-reports/history/{report_id}").json()
        metadata_path = next(history_root.rglob("result-metadata.json"))
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        private_keys = {
            "category",
            "failure",
            "failure_category",
            "failed_polarity",
            "warning",
            "warnings",
        }

        def keys(value: object) -> set[str]:
            if isinstance(value, dict):
                return set(value) | {
                    nested for item in value.values() for nested in keys(item)
                }
            if isinstance(value, list):
                return {nested for item in value for nested in keys(item)}
            return set()

        assert not (private_keys & keys(metadata))
        assert metadata["metadata_version"] == 2
        assert metadata["lineage"]["lineage_version"] == 2
        assert metadata["operation_metadata"]["simplified_chinese_status"] == (
            "source_unavailable"
        )
        serialized_history = json.dumps(
            {"metadata": metadata, "list": listed, "read": reopened},
            ensure_ascii=False,
        )
        assert category not in serialized_history
        assert "json_syntax" not in serialized_history
        assert "json_envelope" not in serialized_history
        assert "response_contract_diagnostic" not in serialized_history
        assert "steam_review_pair_unavailable" not in serialized_history
        assert "private internal source detail" not in serialized_history
        assert extractor.calls == selector.calls == 1
        retained.append((metadata, listed, reopened))

    first_metadata = retained[0][0]
    for metadata, listed, reopened in retained:
        assert (
            metadata["regeneration_descriptor"]
            == first_metadata["regeneration_descriptor"]
        )
        assert (
            metadata["lineage"]["scope_sha256"]
            == first_metadata["lineage"]["scope_sha256"]
        )
        summary = listed["data"]["reports"][0]
        assert summary["generation_operation"] == (
            "research_report_igdb_steam_store_player_feedback_run"
        )
        assert summary["report_family"] == "igdb_steam_player_feedback"
        operation_metadata = reopened["data"]["metadata"]["operation_metadata"]
        assert operation_metadata["simplified_chinese_status"] == ("source_unavailable")


def test_item_omission_count_warning_and_private_items_are_not_retained_by_history(
    tmp_path: Path,
) -> None:
    retained: list[dict[str, Any]] = []
    for ordinal, mismatch_count in enumerate((0, 2)):
        history_root = tmp_path / f"item-omission-history-{ordinal}"
        client, extractor, selector, _events = _runtime(
            mismatch_counts=(
                {("schinese", "negative"): mismatch_count} if mismatch_count else None
            ),
            lawful_chinese_facts=True,
            history_root=history_root,
        )
        response = client.post(_PATH, json=_REQUEST)
        assert response.status_code == 200
        payload = response.json()
        expected_warnings = (
            [_item_warning("schinese", "negative", mismatch_count)]
            if mismatch_count
            else []
        )
        assert payload["warnings"] == expected_warnings
        assert payload["data"]["history_capture"] == "saved"
        report_id = payload["data"]["json_export"]["report_id"]
        reopened = client.get(f"/api/research-reports/history/{report_id}").json()
        listed = client.get("/api/research-reports/history").json()
        metadata_path = next(history_root.rglob("result-metadata.json"))
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        serialized_history = json.dumps(
            {"metadata": metadata, "list": listed, "read": reopened},
            ensure_ascii=False,
        )
        assert metadata["metadata_version"] == 2
        assert metadata["lineage"]["lineage_version"] == 2
        assert "language_or_polarity_mismatch_omitted_count" not in serialized_history
        assert "steam_review_item_contract_omission" not in serialized_history
        assert "omitted 2 returned items" not in serialized_history
        assert "Synthetic quarantined mismatch" not in serialized_history
        assert "PRIVATE-MISMATCH" not in serialized_history
        assert extractor.calls == selector.calls == 1
        retained.append(metadata)

    assert (
        retained[0]["regeneration_descriptor"] == retained[1]["regeneration_descriptor"]
    )
    assert (
        retained[0]["lineage"]["scope_sha256"] == retained[1]["lineage"]["scope_sha256"]
    )


def test_filtering_warning_precedes_history_owned_warning_and_stays_private(
    tmp_path: Path,
) -> None:
    invalid_root = tmp_path / "history-root-is-a-file"
    invalid_root.write_text("synthetic blocker", encoding="utf-8")
    client, extractor, selector, _events = _runtime(
        failure_categories={("schinese", "positive"): "request_timeout"},
        mismatch_counts={("english", "positive"): 1},
        partial_filtering=True,
        history_root=invalid_root,
    )
    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    payload = response.json()
    assert payload["data"]["history_capture"] == "save_failed"
    assert payload["warnings"] == [
        _item_warning("english", "positive", 1),
        _pair_warning("schinese", "positive", "request_timeout"),
        {
            "category": "review_fact_trust_filtering",
            "message": PARTIAL_FILTERING_WARNING,
        },
        {
            "category": "report_history_capture",
            "message": (
                "The report was generated successfully, but it could not be saved "
                "to automatic-report history."
            ),
        },
    ]
    serialized = json.dumps(payload, ensure_ascii=False)
    assert "Rejected synthetic aggregate" not in serialized
    assert "players generally prefer" not in serialized
    assert str(tmp_path) not in serialized
    assert extractor.calls == selector.calls == 1


def test_source_warning_precedes_all_filtered_warning_for_base_only_success() -> None:
    client, extractor, selector, _events = _runtime(
        failure_categories={("schinese", "positive"): "response_contract"},
        invalid_overlap=True,
    )

    response = client.post(_PATH, json=_REQUEST)

    source_warning = _pair_warning("schinese", "positive", "response_contract")
    data = _assert_all_filtered_success(response, warning_prefix=[source_warning])
    assert response.json()["warnings"] == [
        source_warning,
        {
            "category": "review_fact_trust_filtering",
            "message": ALL_REVIEW_FACTS_FILTERED_WARNING,
        },
    ]
    assert data["coverage"]["source_count"] == 4
    assert extractor.calls == selector.calls == 1


def test_source_and_trust_warnings_precede_history_cleanup_warning() -> None:
    client, extractor, selector, _events = _runtime(
        failure_categories={("schinese", "positive"): "request_transport"},
        mismatch_counts={("english", "negative"): 2},
        partial_filtering=True,
        history_cleanup_pending=True,
    )

    response = client.post(_PATH, json=_REQUEST)

    assert response.status_code == 200
    payload = response.json()
    assert payload["data"]["history_capture"] == "saved"
    assert payload["warnings"] == [
        _item_warning("english", "negative", 2),
        _pair_warning("schinese", "positive", "request_transport"),
        {
            "category": "review_fact_trust_filtering",
            "message": PARTIAL_FILTERING_WARNING,
        },
        {
            "category": "report_history_cleanup",
            "message": (
                "The report was saved, but automatic-report history cleanup remains "
                "pending."
            ),
        },
    ]
    assert extractor.calls == selector.calls == 1


def test_direct_and_browser_partial_filtering_share_one_report_contract() -> None:
    direct_client, direct_extractor, direct_selector, _direct_events = _runtime(
        partial_filtering=True
    )
    direct_response = direct_client.post(_PATH, json=_REQUEST)
    assert direct_response.status_code == 200

    browser_client, browser_extractor, browser_selector, _browser_events = _runtime(
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        ),
        partial_filtering=True,
    )
    assert browser_client.post(_PATH, json=_REQUEST).status_code == 409
    pairing = browser_client.post(
        _USER_PAGE_PATH,
        json={"handoff_stage": "begin", **_REQUEST},
    ).json()["data"]
    browser_response = browser_client.post(
        _USER_PAGE_PATH,
        json={
            "handoff_stage": "submit",
            **_REQUEST,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "capture_method": "webextension_active_tab",
            "capture_protocol": "steam_store_browser_parser_capsule_v1",
            "page_url": ("https://store.steampowered.com/app/1145360/synthetic_quest/"),
            "page_html": _BROWSER_CAPSULE,
        },
    )
    assert browser_response.status_code == 200

    direct_payload = direct_response.json()
    browser_payload = browser_response.json()
    assert direct_payload["warnings"] == browser_payload["warnings"]
    direct_data = direct_payload["data"]
    browser_data = browser_payload["data"]
    assert _section_statuses(direct_data) == _section_statuses(browser_data)
    for data in (direct_data, browser_data):
        serialized = json.dumps(data["json_export"], ensure_ascii=False)
        assert PARTIAL_FILTERING_LIMITATION in serialized
        assert "surviving bounded interaction theme" in serialized
        assert "Rejected synthetic aggregate" not in serialized
    direct_candidates = tuple(
        (candidate.section_id, candidate.statement)
        for candidate in direct_selector.seen_candidates
    )
    browser_candidates = tuple(
        (candidate.section_id, candidate.statement)
        for candidate in browser_selector.seen_candidates
    )
    assert direct_candidates == browser_candidates
    assert direct_extractor.calls == direct_selector.calls == 1
    assert browser_extractor.calls == browser_selector.calls == 1


def test_age_gate_uses_only_new_capability_grant_and_zero_reviews_or_models() -> None:
    client, extractor, selector, events = _runtime(
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        )
    )
    grant = client.post(_PATH, json=_REQUEST)
    assert grant.status_code == 409
    assert grant.headers["cache-control"] == "no-store"
    assert grant.json()["errors"][0]["category"] == "source_age_gate_required"
    assert events == ["provider_preflight", "igdb", "steam"]
    assert extractor.calls == selector.calls == 0

    old_begin = client.post(
        _OLD_USER_PAGE_PATH,
        json={"handoff_stage": "begin", **_REQUEST},
    )
    assert old_begin.status_code == 409
    assert old_begin.json()["errors"][0]["category"] == (
        "source_browser_handoff_not_eligible"
    )

    begin = client.post(
        _USER_PAGE_PATH,
        json={"handoff_stage": "begin", **_REQUEST},
    )
    assert begin.status_code == 200
    assert begin.headers["cache-control"] == "no-store"
    pairing = begin.json()["data"]
    assert pairing["operation"] == (
        "research_report_igdb_steam_store_player_feedback_browser_page_pairing"
    )
    cancel = client.post(
        _USER_PAGE_PATH,
        json={
            "handoff_stage": "cancel",
            **_REQUEST,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "cancel_reason": "user_cancelled",
        },
    )
    assert cancel.status_code == 200
    assert cancel.json()["data"]["operation"] == (
        "research_report_igdb_steam_store_player_feedback_browser_page_pairing_cancel"
    )
    assert events == ["provider_preflight", "igdb", "steam"]


def test_browser_submit_reuses_new_core_once_and_replay_fails_closed() -> None:
    client, extractor, selector, events = _runtime(
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        )
    )
    assert client.post(_PATH, json=_REQUEST).status_code == 409
    begin = client.post(
        _USER_PAGE_PATH,
        json={"handoff_stage": "begin", **_REQUEST},
    )
    pairing = begin.json()["data"]
    submit_payload = {
        "handoff_stage": "submit",
        **_REQUEST,
        "pairing_id": pairing["pairing_id"],
        "pairing_token": pairing["pairing_token"],
        "bridge_nonce": pairing["bridge_nonce"],
        "capture_method": "webextension_active_tab",
        "capture_protocol": "steam_store_browser_parser_capsule_v1",
        "page_url": ("https://store.steampowered.com/app/1145360/synthetic_quest/"),
        "page_html": _BROWSER_CAPSULE,
    }
    response = client.post(_USER_PAGE_PATH, json=submit_payload)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()["data"]
    assert data["operation"] == (
        "research_report_igdb_steam_store_player_feedback_browser_page_run"
    )
    assert data["history_capture"] == "not_configured"
    assert data["source_handoff"] == {
        "method": "webextension_active_tab",
        "capture_protocol": "steam_store_browser_parser_capsule_v1",
        "explicit_user_action": "send_current_steam_page",
        "user_completion_attestation": "manual_provider_access_outside_gmi",
        "backend_fetched_accepted_page": False,
        "challenge_automation_performed": False,
        "cookie_or_account_state_imported": False,
        "raw_capture_retained": False,
    }
    assert data["coverage"]["source_count"] == 6
    assert extractor.calls == selector.calls == 1
    assert _BROWSER_CAPSULE not in response.text
    before_replay = list(events)
    replay = client.post(_USER_PAGE_PATH, json=submit_payload)
    assert replay.status_code == 409
    assert replay.headers["cache-control"] == "no-store"
    assert replay.json()["data"] is None
    assert events == before_replay


def test_browser_submit_exact_threshold_overlap_returns_base_only_success() -> None:
    client, extractor, selector, events = _runtime(
        steam_error=SteamStoreProductPageError(
            "source_age_gate_required",
            "Steam requires user-completed age verification in a normal browser.",
            409,
        ),
        invalid_overlap=True,
    )
    grant = client.post(_PATH, json=_REQUEST)
    assert grant.status_code == 409
    begin = client.post(
        _USER_PAGE_PATH,
        json={"handoff_stage": "begin", **_REQUEST},
    )
    assert begin.status_code == 200
    pairing = begin.json()["data"]
    response = client.post(
        _USER_PAGE_PATH,
        json={
            "handoff_stage": "submit",
            **_REQUEST,
            "pairing_id": pairing["pairing_id"],
            "pairing_token": pairing["pairing_token"],
            "bridge_nonce": pairing["bridge_nonce"],
            "capture_method": "webextension_active_tab",
            "capture_protocol": "steam_store_browser_parser_capsule_v1",
            "page_url": ("https://store.steampowered.com/app/1145360/synthetic_quest/"),
            "page_html": _BROWSER_CAPSULE,
        },
    )
    _assert_all_filtered_success(response)
    assert extractor.calls == 1
    assert selector.calls == 1
    assert events[-1] == "select"
    assert "overlap" not in response.text
    assert "threshold" not in response.text
    assert "abstract synthetic theme" not in response.text
    assert '"history_capture":"not_configured"' in response.text
