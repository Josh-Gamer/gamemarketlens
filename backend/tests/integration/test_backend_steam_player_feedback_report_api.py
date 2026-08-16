from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.research_reports.fact_budgets import FactExtractionResult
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
from game_market_intel.research_reports.steam_user_review_trust import (
    validate_steam_user_review_extraction,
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
    SteamUserReviewsError,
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


def _settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
            "OPENAI_API_KEY": "synthetic-key",
            "GMI_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
        }
    )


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
        unavailable: set[tuple[SteamReviewLanguage, SteamReviewPolarity]],
    ) -> None:
        self.events = events
        self.unavailable = unavailable

    async def fetch_reviews(
        self,
        steam_app_id: int,
        language: SteamReviewLanguage,
        polarity: SteamReviewPolarity,
    ) -> SteamUserReviewsHttpResponse:
        assert steam_app_id == 1_145_360
        self.events.append(f"review:{language}:{polarity}")
        if (language, polarity) in self.unavailable:
            raise SteamUserReviewsError("synthetic source unavailable")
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
        body = json.dumps(
            {
                "success": 1,
                "reviews": reviews,
                "query_summary": {"num_reviews": 4},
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
    ) -> None:
        self.events = events
        self.invalid_review = invalid_review
        self.invalid_support_mode = invalid_support_mode
        self.invalid_overlap = invalid_overlap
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

    def extract(
        self,
        research_object: ResearchObject,
        sources: tuple[ValidatedProjectedSourceMaterial, ...],
    ) -> FactExtractionResult:
        assert research_object.title == "Synthetic Quest"
        self.events.append("extract")
        self.calls += 1
        self.source_types = [
            source.material.source_record.source_type for source in sources
        ]
        facts = [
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
        if self.invalid_review:
            english_positive = sources[2]
            schinese_positive = sources[4]
            facts.append(
                FactDraft(
                    fact_type="player_feedback_signal",
                    subject="Invalid fake cross-language concentration",
                    statement=(
                        "Observed in both the recent English and Simplified Chinese "
                        "Steam review samples, the cited items support a shared fake "
                        "interaction theme."
                    ),
                    classification="quotation_summary",
                    source_references=(
                        SourceReference(
                            source_id=(
                                english_positive.material.source_record.source_id
                            ),
                            locator=english_positive.unstructured_segments[0].locator,
                        ),
                        *tuple(
                            SourceReference(
                                source_id=(
                                    schinese_positive.material.source_record.source_id
                                ),
                                locator=segment.locator,
                            )
                            for segment in schinese_positive.unstructured_segments[:3]
                        ),
                    ),
                )
            )
        if self.invalid_support_mode:
            english_positive = sources[2]
            schinese_positive = sources[4]
            schinese_negative = sources[5]
            facts.append(
                FactDraft(
                    fact_type="player_feedback_signal",
                    subject="Invalid fake cross-language polarity distribution",
                    statement=(
                        "Observed in both the recent English and Simplified Chinese "
                        "Steam review samples, the cited items support a bounded "
                        "synthetic mixed theme."
                    ),
                    classification="quotation_summary",
                    source_references=(
                        SourceReference(
                            source_id=(
                                english_positive.material.source_record.source_id
                            ),
                            locator=english_positive.unstructured_segments[0].locator,
                        ),
                        SourceReference(
                            source_id=(
                                english_positive.material.source_record.source_id
                            ),
                            locator=english_positive.unstructured_segments[1].locator,
                        ),
                        SourceReference(
                            source_id=(
                                schinese_positive.material.source_record.source_id
                            ),
                            locator=schinese_positive.unstructured_segments[0].locator,
                        ),
                        SourceReference(
                            source_id=(
                                schinese_negative.material.source_record.source_id
                            ),
                            locator=schinese_negative.unstructured_segments[1].locator,
                        ),
                    ),
                )
            )
            extraction = FactExtractionResult(facts=tuple(facts))
            validate_steam_user_review_extraction(
                extraction,
                sources,
                research_title=research_object.title,
                support_modes={len(facts) - 1: "contested"},
            )
            return extraction
        if self.invalid_overlap:
            english_positive = sources[2]
            collision = english_positive.unstructured_segments[0].text[:20]
            facts.append(
                FactDraft(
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
                )
            )
        return FactExtractionResult(facts=tuple(facts))


class _FirstSelector:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls = 0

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
        return ReportFactSelectionPlan(
            primary_fact_ids=(primary_candidates[0].fact_id,)
        )


def _runtime(
    *,
    unavailable: set[tuple[SteamReviewLanguage, SteamReviewPolarity]] | None = None,
    steam_error: SteamStoreProductPageError | None = None,
    invalid_review: bool = False,
    invalid_support_mode: bool = False,
    invalid_overlap: bool = False,
) -> tuple[TestClient, _EmptyExtractor, _FirstSelector, list[str]]:
    events: list[str] = []
    extractor = _EmptyExtractor(
        events,
        invalid_review=invalid_review,
        invalid_support_mode=invalid_support_mode,
        invalid_overlap=invalid_overlap,
    )
    selector = _FirstSelector(events)

    def providers(_settings: AppSettings) -> tuple[_EmptyExtractor, _FirstSelector]:
        events.append("provider_preflight")
        return extractor, selector

    igdb = _IgdbSource(events)
    service = SelectedIgdbSteamPlayerFeedbackResearchReportService(
        igdb,
        _SteamSource(events, steam_error),
        SteamUserReviewsService(
            _ReviewsTransport(events, unavailable or set()),
            utc_clock=lambda: _NOW,
        ),
        _settings(),
        provider_factory=providers,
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
                settings=_settings(),
                selected_igdb_steam_player_feedback_report_service=service,
                selected_igdb_steam_player_feedback_browser_report_service=(
                    browser_service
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
    data = response.json()["data"]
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


def test_invalid_review_extraction_rejects_all_output_before_selector() -> None:
    client, extractor, selector, events = _runtime(invalid_review=True)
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
    assert "two references per language" not in response.text
    assert "cross-language concentration" not in response.text
    assert "fact_id" not in response.text
    assert "structured_facts" not in response.text


def test_invalid_review_support_mode_rejects_all_output_before_selector() -> None:
    client, extractor, selector, events = _runtime(invalid_support_mode=True)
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
    assert "both polarities" not in response.text
    assert "polarity distribution" not in response.text
    assert "fact_id" not in response.text
    assert "structured_facts" not in response.text


def test_exact_threshold_overlap_rejects_all_output_before_selector() -> None:
    client, extractor, selector, events = _runtime(invalid_overlap=True)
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
    assert "quotation" not in response.text
    assert "overlap" not in response.text
    assert "threshold" not in response.text
    assert "review:english:positive:01" not in response.text
    assert "history_capture" not in response.text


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


def test_browser_submit_exact_threshold_overlap_returns_same_safe_failure() -> None:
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
    assert "quotation" not in response.text
    assert "overlap" not in response.text
    assert "threshold" not in response.text
    assert "history_capture" not in response.text
