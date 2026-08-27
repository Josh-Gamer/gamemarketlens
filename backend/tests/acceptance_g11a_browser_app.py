"""Loopback fake-provider app for Phase 6G-G11A through G12.5 acceptance."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections.abc import Callable
from dataclasses import replace
from importlib import import_module
from pathlib import Path
from typing import Any, cast

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.identity.models import (
    IdentityAttribution,
    IdentityCandidate,
    IdentityExternalId,
    IdentityProvenance,
    IdentityReleaseContext,
    IdentityResolveData,
    IdentityResolveRequest,
    IdentityVersionContext,
    NameIdentityRequest,
)
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceError,
    IdentityServiceResult,
)
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
)
from game_market_intel.identity.wikidata_models import (
    WikidataIdentityAttribution,
    WikidataIdentityCandidate,
    WikidataIdentityProvenance,
    WikidataIdentityResolveData,
    WikidataIdentityResolveRequest,
)
from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_browser_research_report import (
    SelectedIgdbSteamBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_browser_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportService,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportError,
    SelectedIgdbWikidataResearchReportRequest,
    SelectedIgdbWikidataResearchReportService,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
    SelectedWikidataResearchReportService,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffCoordinator,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.steam_store_browser_capsule import SteamBrowserPageError
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
)
from game_market_intel.sources.steam_user_reviews import (
    SteamUserReviewExpectedFailure,
    SteamUserReviewsError,
    SteamUserReviewsService,
)
from game_market_intel.sources.wikidata_game_profile import (
    ProjectedWikidataGameProfile,
    WikidataItemValue,
    WikidataProjectionLimitationEvent,
)

_STRONG_TITLE = (
    "Synthetic Lantern — A Deliberately Long Provider-Neutral Game Title "
    "for Responsive Review"
)

_G12_5_ACCEPTANCE_MODE = os.environ.get("GMI_G12_5_ACCEPTANCE_MODE") == "1"


def _g12_5_plan(name: str, allowed: frozenset[str], default: str) -> tuple[str, ...]:
    raw = os.environ.get(name, default)
    values = tuple(raw.split(","))
    if not values or any(value not in allowed for value in values):
        raise RuntimeError("The G12.5 acceptance outcome plan is invalid.")
    return values


_G12_5_COMBINED_PLAN = _g12_5_plan(
    "GMI_G12_5_COMBINED_PLAN",
    frozenset({"full", "igdb_partial", "wikidata_partial"}),
    "full",
)
_G12_5_FEEDBACK_PLAN = _g12_5_plan(
    "GMI_G12_5_FEEDBACK_PLAN",
    frozenset({"6", "4", "2"}),
    "6",
)


def _igdb_candidate(
    source_game_id: int,
    title: str,
    *,
    qid: str | None = None,
) -> IdentityCandidate:
    return IdentityCandidate(
        candidate_id=f"idc-{source_game_id:012x}",
        source_game_id=source_game_id,
        canonical_title=title,
        alternative_titles=(f"{title} Alternative",),
        localized_titles=(),
        entity_class="main/base game",
        entity_status="released",
        version_or_parent_context=IdentityVersionContext(),
        developer_names=("Synthetic Studio",),
        publisher_names=("Synthetic Publisher",),
        platforms=("PC", "Synthetic Console"),
        release_context=IdentityReleaseContext(
            first_release_date=1_700_000_000,
            releases=(),
        ),
        external_ids=((IdentityExternalId(source="Wikidata", uid=qid),) if qid else ()),
        identity_provenance=IdentityProvenance(
            source_game_id=source_game_id,
            entity_url=f"https://www.igdb.com/games/synthetic-{source_game_id}",
        ),
        match_reasons=(),
        ambiguity_notes=(),
    )


def _wikidata_candidate(
    qid: str,
    title: str,
    description: str,
) -> WikidataIdentityCandidate:
    numeric_id = int(qid[1:])
    return WikidataIdentityCandidate(
        candidate_id=f"wdc-{numeric_id:012x}",
        wikidata_id=qid,
        display_title=title,
        description=description,
        identity_provenance=WikidataIdentityProvenance(
            wikidata_id=qid,
            entity_url=f"https://www.wikidata.org/wiki/{qid}",
        ),
    )


def _igdb_result(*candidates: IdentityCandidate) -> IdentityServiceResult:
    return IdentityServiceResult(
        data=IdentityResolveData(
            request_mode="name",
            candidates=candidates,
            attribution=IdentityAttribution(),
        )
    )


def _wikidata_result(
    language: str,
    *candidates: WikidataIdentityCandidate,
) -> WikidataIdentityServiceResult:
    return WikidataIdentityServiceResult(
        data=WikidataIdentityResolveData(
            requested_language=language,
            candidates=candidates,
            attribution=WikidataIdentityAttribution(),
        )
    )


class _FakeIgdbIdentityService:
    def __init__(self) -> None:
        self._network_failure_latched = False
        self._token_transport_calls = 0
        self._service_calls = 0

    async def resolve(self, request: IdentityResolveRequest) -> IdentityServiceResult:
        self._service_calls += 1
        if not isinstance(request, NameIdentityRequest):
            raise AssertionError("G11A browser acceptance permits name mode only.")
        if request.game_name == "Delayed Match":
            await asyncio.sleep(60)
        else:
            await asyncio.sleep(2)
        if request.game_name == "All Provider Network Failure":
            if not self._network_failure_latched:
                self._network_failure_latched = True
                self._token_transport_calls += 1
                print(
                    "MAINT10C_IDENTITY_LEDGER scenario=network_first "
                    f"service_calls={self._service_calls} "
                    f"token_transport_calls={self._token_transport_calls}",
                    flush=True,
                )
                raise IdentityServiceError(
                    "identity_upstream",
                    (
                        "IGDB could not obtain a trusted upstream token issuance "
                        "response. No retry was attempted. Restart the backend process "
                        "before another lookup. Restart does not prove that an "
                        "uncertain upstream token was revoked or expired."
                    ),
                    503,
                )
            print(
                "MAINT10C_IDENTITY_LEDGER scenario=network_latched "
                f"service_calls={self._service_calls} "
                f"token_transport_calls={self._token_transport_calls}",
                flush=True,
            )
            raise IdentityServiceError(
                "identity_cleanup_uncertain",
                (
                    "Game identity lookup is disabled because token issuance or "
                    "cleanup could not be confirmed safely. Restart the backend "
                    "process before another lookup. Restart does not prove that an "
                    "uncertain upstream token was revoked or expired."
                ),
                503,
            )
        if request.game_name == "Trusted Auth Rejection":
            raise IdentityServiceError(
                "identity_authentication",
                "The identity provider rejected the backend authentication request.",
                502,
            )
        if request.game_name == "Partial Network Failure":
            raise IdentityServiceError(
                "identity_upstream",
                (
                    "IGDB could not obtain a trusted upstream token issuance response. "
                    "No retry was attempted. Restart the backend process before "
                    "another lookup. Restart does not prove that an uncertain upstream "
                    "token was revoked or expired."
                ),
                503,
            )
        if request.game_name == "Truthful Empty":
            return _igdb_result()
        if request.game_name in {
            "Partial Provider",
            "Delayed Report",
            "Title Mismatch",
            "All Labels Resolved",
            "Partial Labels",
            "Labels Unavailable",
            "Primary Failure",
        }:
            raise IdentityServiceError(
                "identity_configuration",
                "Synthetic IGDB configuration is intentionally absent.",
                503,
            )
        if request.game_name in {"Strong Match", "Delayed Match"}:
            return _igdb_result(_igdb_candidate(4242, _STRONG_TITLE, qid="Q4242"))
        if request.game_name == "Combined Report":
            return _igdb_result(_igdb_candidate(1942, "Synthetic Quest", qid="Q42"))
        if request.game_name == "Hard Conflict":
            return _igdb_result(_igdb_candidate(5101, "Conflict Lantern"))
        if request.game_name == "Ambiguous Match":
            return _igdb_result(
                _igdb_candidate(6101, "Ambiguous Orbit"),
                _igdb_candidate(6102, "Ambiguous Orbit"),
            )
        if request.game_name == "IGDB Only":
            return _igdb_result(_igdb_candidate(7101, "Solo IGDB Beacon"))
        raise AssertionError("Unsupported synthetic G11A browser scenario.")


class _FakeWikidataIdentityService:
    async def resolve_for_matching(
        self,
        request: WikidataIdentityResolveRequest,
    ) -> WikidataIdentityServiceResult:
        if request.game_name == "Delayed Match":
            await asyncio.sleep(60)
        else:
            await asyncio.sleep(2)
        if request.game_name == "All Provider Network Failure":
            raise WikidataIdentityServiceError(
                "identity_upstream",
                "Synthetic bounded Wikidata upstream failure.",
                503,
            )
        if request.game_name == "Trusted Auth Rejection":
            return _wikidata_result(request.language)
        if request.game_name == "Partial Network Failure":
            return _wikidata_result(
                request.language,
                _wikidata_candidate(
                    "Q9910",
                    "Synthetic Partial Network Beacon",
                    "video game",
                ),
            )
        if request.game_name == "Truthful Empty":
            return _wikidata_result(request.language)
        if request.game_name in {"Strong Match", "Delayed Match"}:
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q4242", _STRONG_TITLE, "video game"),
            )
        if request.game_name == "Combined Report":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q42", "Synthetic Quest", "video game"),
            )
        if request.game_name == "Partial Provider":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q42", "Synthetic Adventure", "video game"),
            )
        if request.game_name == "Delayed Report":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q42", "Synthetic Adventure", "video game"),
            )
        if request.game_name == "Title Mismatch":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q42", "Mismatch Selected", "video game"),
            )
        if request.game_name == "All Labels Resolved":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q42", "Synthetic Labels Complete", "video game"),
            )
        if request.game_name == "Partial Labels":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q42", "Synthetic Labels Partial", "video game"),
            )
        if request.game_name == "Labels Unavailable":
            return _wikidata_result(
                request.language,
                _wikidata_candidate(
                    "Q42", "Synthetic Labels Unavailable", "video game"
                ),
            )
        if request.game_name == "Primary Failure":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q42", "Synthetic Primary Failure", "video game"),
            )
        if request.game_name == "Hard Conflict":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q5101", "Conflict Lantern", "feature film"),
            )
        if request.game_name == "Ambiguous Match":
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q6101", "Ambiguous Orbit", "video game"),
            )
        if request.game_name == "IGDB Only":
            return _wikidata_result(request.language)
        raise AssertionError("Unsupported synthetic G11A browser scenario.")


_fake_igdb = _FakeIgdbIdentityService()
_fake_wikidata = _FakeWikidataIdentityService()
sys.modules.setdefault(
    "selected_profile_openai_test_support",
    import_module("tests.integration.selected_profile_openai_test_support"),
)
_igdb_report_test_module = import_module(
    "tests.integration.test_backend_selected_igdb_report_api"
)
_wikidata_report_test_module = import_module(
    "tests.integration.test_backend_selected_wikidata_report_api"
)
_g11c_report_test_module = import_module(
    "tests.integration.test_backend_selected_igdb_wikidata_report_api"
)
_steam_feedback_test_module = import_module(
    "tests.integration.test_backend_steam_player_feedback_report_api"
)
_steam_profile_test_module = import_module(
    "tests.integration.test_backend_igdb_steam_store_report_api"
)
_igdb_report_service = cast(
    Callable[[Any], tuple[Any, Any, Any]],
    getattr(_igdb_report_test_module, "_service"),
)
_igdb_fake_source = cast(type[Any], getattr(_igdb_report_test_module, "FakeSource"))
_wikidata_report_service = cast(
    Callable[[Any | None], tuple[Any, Any, Any]],
    getattr(_wikidata_report_test_module, "_service"),
)
_wikidata_profile = cast(
    Callable[[], ProjectedWikidataGameProfile],
    getattr(_wikidata_report_test_module, "_profile"),
)
_wikidata_fake_source = cast(
    type[Any],
    getattr(_wikidata_report_test_module, "FakeSource"),
)


def _item(qid: str, label: str | None) -> WikidataItemValue:
    return WikidataItemValue(
        qid=qid,
        entity_url=f"https://www.wikidata.org/wiki/{qid}",
        label=label,
        label_language="en" if label is not None else None,
    )


def _browser_profile(
    title_candidate: str,
    *,
    developer_label: str | None,
    platform_label: str | None,
    genre_label: str | None,
    game_mode_label: str | None,
    limitations: tuple[WikidataProjectionLimitationEvent, ...] = (),
) -> ProjectedWikidataGameProfile:
    profile = _wikidata_profile()
    projection = replace(
        profile.structured_projection,
        aliases=(*profile.structured_projection.aliases, title_candidate),
        developers=(_item("Q100", developer_label),),
        platforms=(_item("Q200", platform_label),),
        genres=(_item("Q300", genre_label),),
        game_modes=(_item("Q208850", game_mode_label),),
        projection_limitations=tuple(event.canonical_dict() for event in limitations),
    )
    content_text = json.dumps(
        projection.canonical_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return replace(
        profile,
        content_text=content_text,
        structured_projection=projection,
        limitation_events=limitations,
        title_candidates=(*profile.title_candidates, title_candidate),
    )


_all_labels_profile = _browser_profile(
    "Synthetic Labels Complete",
    developer_label="Synthetic Studio",
    platform_label="Synthetic Platform",
    genre_label="Synthetic Adventure",
    game_mode_label="Single-player",
)
_partial_labels_profile = _browser_profile(
    "Synthetic Labels Partial",
    developer_label="Synthetic Studio",
    platform_label=None,
    genre_label="Synthetic Adventure",
    game_mode_label=None,
    limitations=(
        WikidataProjectionLimitationEvent(
            "linked_item_labels_unresolved",
            "2 of 5 unique linked item QIDs remain unresolved.",
        ),
    ),
)
_labels_unavailable_profile = _browser_profile(
    "Synthetic Labels Unavailable",
    developer_label=None,
    platform_label=None,
    genre_label=None,
    game_mode_label=None,
    limitations=(
        WikidataProjectionLimitationEvent(
            "linked_item_labels_unavailable",
            "Linked-item labels were unavailable for 5 requested QIDs.",
        ),
    ),
)

_igdb_source = _igdb_fake_source("Solo IGDB Beacon")
_igdb_report, _igdb_extractor, _igdb_synthesizer = _igdb_report_service(_igdb_source)
_wikidata_report, _wikidata_source, _wikidata_openai = _wikidata_report_service(None)
_all_labels_report, _all_labels_source, _all_labels_openai = _wikidata_report_service(
    _wikidata_fake_source(_all_labels_profile)
)
_partial_labels_report, _partial_labels_source, _partial_labels_openai = (
    _wikidata_report_service(_wikidata_fake_source(_partial_labels_profile))
)
_labels_unavailable_report, _labels_unavailable_source, _labels_unavailable_openai = (
    _wikidata_report_service(_wikidata_fake_source(_labels_unavailable_profile))
)


class _AcceptanceSelectedIgdbReportService:
    def __init__(self) -> None:
        self.attempts = 0

    async def run(self, request: SelectedIgdbResearchReportRequest) -> Any:
        self.attempts += 1
        if not _G12_5_ACCEPTANCE_MODE and self.attempts == 2:
            raise ResearchReportPipelineError(
                "Synthetic IGDB report-provider failure for continuity acceptance.",
                kind="provider_execution",
            )
        result = await _igdb_report.run(request)
        print(
            "G11C1_IGDB_ACCEPTANCE_LEDGER "
            f"attempt={self.attempts} "
            f"source_calls={len(_igdb_source.calls)} "
            f"extractor_calls={_igdb_extractor.calls} "
            f"synthesizer_calls={_igdb_synthesizer.calls}",
            flush=True,
        )
        return result


class _AcceptanceSelectedWikidataReportService:
    def __init__(self) -> None:
        self.success_path_attempts = 0
        self.all_labels_attempts = 0

    async def run(self, request: SelectedWikidataResearchReportRequest) -> Any:
        if request.selected_title == "Mismatch Selected":
            return await _wikidata_report.run(request)
        if request.selected_title == "Synthetic Primary Failure":
            raise SteamStoreProductPageError(
                "source_unavailable",
                "Wikidata is temporarily unavailable.",
                502,
            )
        if request.selected_title == "Synthetic Labels Complete":
            self.all_labels_attempts += 1
            if self.all_labels_attempts == 2:
                raise ResearchReportPipelineError(
                    "Synthetic report-provider failure for continuity acceptance.",
                    kind="provider_execution",
                )
            result = await _all_labels_report.run(request)
            print(
                "G11B1_ACCEPTANCE_LEDGER "
                f"scenario=all_resolved attempt={self.all_labels_attempts} "
                "label_batch_calls=1 "
                f"source_calls={len(_all_labels_source.calls)} "
                f"openai_calls={len(_all_labels_openai.responses.calls)}",
                flush=True,
            )
            return result
        if request.selected_title == "Synthetic Labels Partial":
            result = await _partial_labels_report.run(request)
            print(
                "G11B1_ACCEPTANCE_LEDGER scenario=partial label_batch_calls=1 "
                f"source_calls={len(_partial_labels_source.calls)} "
                f"openai_calls={len(_partial_labels_openai.responses.calls)}",
                flush=True,
            )
            return result
        if request.selected_title == "Synthetic Labels Unavailable":
            result = await _labels_unavailable_report.run(request)
            print(
                "G11B1_ACCEPTANCE_LEDGER scenario=unavailable label_batch_calls=1 "
                f"source_calls={len(_labels_unavailable_source.calls)} "
                f"openai_calls={len(_labels_unavailable_openai.responses.calls)}",
                flush=True,
            )
            return result
        self.success_path_attempts += 1
        if not _G12_5_ACCEPTANCE_MODE and self.success_path_attempts == 2:
            raise ResearchReportPipelineError(
                "Synthetic report-provider failure for continuity acceptance.",
                kind="provider_execution",
            )
        if not _G12_5_ACCEPTANCE_MODE and self.success_path_attempts == 3:
            await asyncio.sleep(60)
        result = await _wikidata_report.run(request)
        print(
            "G11B_ACCEPTANCE_LEDGER "
            f"attempt={self.success_path_attempts} "
            f"source_calls={len(_wikidata_source.calls)} "
            f"openai_calls={len(_wikidata_openai.responses.calls)}",
            flush=True,
        )
        return result


_selected_igdb_report = _AcceptanceSelectedIgdbReportService()
_selected_wikidata_report = _AcceptanceSelectedWikidataReportService()
_g11c_settings = cast(
    Callable[[], AppSettings], getattr(_g11c_report_test_module, "_settings")
)()
_g11c_igdb_source_type = cast(
    type[Any], getattr(_g11c_report_test_module, "FakeIgdbSource")
)
_g11c_wikidata_source_type = cast(
    type[Any], getattr(_g11c_report_test_module, "FakeWikidataSource")
)
_g11c_openai_type = cast(
    type[Any], getattr(_g11c_report_test_module, "FakeOpenAIClient")
)
_g11c_openai = _g11c_openai_type()
_g11c_report = SelectedIgdbWikidataResearchReportService(
    _g11c_igdb_source_type(),
    _g11c_wikidata_source_type(),
    _g11c_settings,
    openai_client=_g11c_openai,
)
_g11c_partial_openai = _g11c_openai_type()
_g11c_partial_report = SelectedIgdbWikidataResearchReportService(
    _g11c_igdb_source_type(),
    _g11c_wikidata_source_type(fail=True),
    _g11c_settings,
    openai_client=_g11c_partial_openai,
)


class _G12_5UnavailableIgdbSource:
    async def acquire(self, _igdb_id: int) -> Any:
        raise IgdbGameProfileSourceError(
            "source_upstream",
            "IGDB is temporarily unavailable.",
            502,
        )


_g12_5_wikidata_partial_openai = _g11c_openai_type()
_g12_5_wikidata_partial_report = SelectedIgdbWikidataResearchReportService(
    _G12_5UnavailableIgdbSource(),
    _g11c_wikidata_source_type(),
    _g11c_settings,
    openai_client=_g12_5_wikidata_partial_openai,
)


class _AcceptanceSelectedIgdbWikidataReportService:
    def __init__(self) -> None:
        self.attempts = 0

    async def run(self, request: SelectedIgdbWikidataResearchReportRequest) -> Any:
        self.attempts += 1
        if _G12_5_ACCEPTANCE_MODE:
            outcome = _G12_5_COMBINED_PLAN[
                min(self.attempts - 1, len(_G12_5_COMBINED_PLAN) - 1)
            ]
            if outcome == "igdb_partial":
                return await _g11c_partial_report.run(request)
            if outcome == "wikidata_partial":
                return await _g12_5_wikidata_partial_report.run(request)
            return await _g11c_report.run(request)
        if self.attempts == 2:
            raise ResearchReportPipelineError(
                "Synthetic combined report-provider failure for continuity acceptance.",
                kind="provider_execution",
            )
        if self.attempts == 3:
            raise SelectedIgdbWikidataResearchReportError(
                "source_identity_mismatch",
                (
                    "The fresh exact sources contradict the selected strong relation. "
                    "Resolve and select the game again."
                ),
                409,
                "fresh_cross_source_relation",
            )
        if self.attempts == 4:
            result = await _g11c_partial_report.run(request)
            print(
                "G11C1_PARTIAL_ACCEPTANCE_LEDGER "
                f"attempt={self.attempts} "
                f"openai_calls={len(_g11c_partial_openai.responses.calls)}",
                flush=True,
            )
            return result
        result = await _g11c_report.run(request)
        print(
            "G11C_ACCEPTANCE_LEDGER "
            f"attempt={self.attempts} "
            f"openai_calls={len(_g11c_openai.responses.calls)}",
            flush=True,
        )
        return result


_selected_igdb_wikidata_report = _AcceptanceSelectedIgdbWikidataReportService()
_steam_events: list[str] = []


class _AcceptanceSteamExtractor:
    def __init__(self, events: list[str]) -> None:
        self._delegate = getattr(_steam_feedback_test_module, "_EmptyExtractor")(events)
        self._provider_source_attempts: dict[str, int] = {}

    @property
    def metadata(self) -> Any:
        return self._delegate.metadata

    @property
    def calls(self) -> int:
        return cast(int, self._delegate.calls)

    def extract_player_feedback_structural(
        self,
        research_object: Any,
        sources: tuple[Any, ...],
    ) -> Any:
        provider_source_id = sources[1].material.source_record.provider_source_id
        self._provider_source_attempts[provider_source_id] = (
            self._provider_source_attempts.get(provider_source_id, 0) + 1
        )
        attempt = self._provider_source_attempts[provider_source_id]
        if not _G12_5_ACCEPTANCE_MODE and (
            (provider_source_id == "1145368" and attempt == 2)
            or (provider_source_id == "1145360" and attempt == 2)
        ):
            raise ProviderExecutionError(
                "Synthetic report-provider failure after accepted browser access."
            )
        invalid_overlap = provider_source_id in {"1145366", "1145369"} or (
            not _G12_5_ACCEPTANCE_MODE
            and provider_source_id == "1145360"
            and attempt >= 3
        )
        partial_filtering = provider_source_id in {"1145367", "1145368"} or (
            not _G12_5_ACCEPTANCE_MODE
            and provider_source_id == "1145360"
            and attempt == 1
        )
        self._delegate.invalid_overlap = invalid_overlap
        self._delegate.partial_filtering = partial_filtering
        result = self._delegate.extract_player_feedback_structural(
            research_object,
            sources,
        )
        print(
            "G10B15_ACCEPTANCE_LEDGER "
            f"steam_app_id={provider_source_id} extraction_calls={self.calls} "
            f"selector_calls={_steam_selector.calls} "
            f"provider_source_attempt={attempt} "
            f"invalid_overlap={invalid_overlap} "
            f"partial_filtering={partial_filtering}",
            flush=True,
        )
        return result


_steam_extractor = _AcceptanceSteamExtractor(_steam_events)
_steam_selector = getattr(_steam_feedback_test_module, "_FirstSelector")(_steam_events)


def _steam_providers(_settings: AppSettings) -> tuple[Any, Any]:
    _steam_events.append("provider_preflight")
    return _steam_extractor, _steam_selector


_steam_settings = cast(
    Callable[[], AppSettings], getattr(_steam_feedback_test_module, "_settings")
)()


class _AcceptanceSteamSource:
    def __init__(self) -> None:
        self._delegate = getattr(_steam_feedback_test_module, "_SteamSource")(
            _steam_events
        )
        self._normal_attempts = 0

    async def acquire(self, steam_app_id: int, expected_title: str) -> Any:
        if os.environ.get("GMI_BROWSER_ACCEPTANCE_FORCE_AGE_GATE_APP_ID") == str(
            steam_app_id
        ):
            raise SteamStoreProductPageError(
                "source_age_gate_required",
                "The synthetic Steam Store page requires browser continuation.",
                409,
            )
        if steam_app_id == 1_145_361:
            raise SteamStoreProductPageError(
                "source_identity_mismatch",
                "The synthetic Steam AppID does not match the confirmed binding.",
                409,
                "steam_app_id",
            )
        if steam_app_id == 1_145_362:
            raise SteamStoreProductPageError(
                "source_unavailable",
                "The synthetic Steam Store source is unavailable.",
                502,
            )
        if steam_app_id == 1_145_363:
            raise SteamStoreProductPageError(
                "source_age_gate_required",
                "The synthetic Steam Store page requires browser continuation.",
                409,
            )
        if steam_app_id in {1_145_368, 1_145_369}:
            raise SteamStoreProductPageError(
                "source_age_gate_required",
                "The synthetic Steam Store page requires browser continuation.",
                409,
            )
        if steam_app_id == 1_145_360:
            self._normal_attempts += 1
            if not _G12_5_ACCEPTANCE_MODE and self._normal_attempts == 2:
                raise SteamStoreProductPageError(
                    "source_unavailable",
                    "The synthetic Steam Store source is temporarily unavailable.",
                    502,
                )
        if steam_app_id in {1_145_364, 1_145_365, 1_145_366, 1_145_367}:
            projection = await self._delegate.acquire(1_145_360, expected_title)
            return replace(
                projection,
                steam_app_id=steam_app_id,
                canonical_source_url=(
                    "https://store.steampowered.com/app/"
                    f"{steam_app_id}/synthetic_quest/"
                ),
            )
        return await self._delegate.acquire(steam_app_id, expected_title)


_profile_service_factory = cast(
    Callable[..., tuple[Any, Any, Any, Any, Any, list[str]]],
    getattr(_steam_profile_test_module, "_service"),
)
(
    _profile_provider_service,
    _profile_igdb_source,
    _unused_profile_steam_source,
    _unused_profile_extractor,
    _unused_profile_selector,
    _profile_events,
) = _profile_service_factory(igdb_title="Synthetic Quest")
_profile_handoff = SteamBrowserHandoffCoordinator()


def _profile_providers(_settings_value: AppSettings) -> tuple[Any, Any]:
    return cast(tuple[Any, Any], _profile_provider_service.preflight_providers())


_profile_report = SelectedIgdbSteamResearchReportService(
    _profile_igdb_source,
    _AcceptanceSteamSource(),
    _steam_settings,
    provider_factory=_profile_providers,
    handoff_coordinator=_profile_handoff,
)
_profile_browser_report = SelectedIgdbSteamBrowserResearchReportService(
    _profile_igdb_source,
    _profile_handoff,
    _profile_report.preflight_providers,
    _profile_report.run_guard,
    utc_clock=lambda: getattr(_steam_profile_test_module, "_NOW"),
)
_regeneration_profile_handoff = SteamBrowserHandoffCoordinator()
_regeneration_profile_browser_report = SelectedIgdbSteamBrowserResearchReportService(
    _profile_igdb_source,
    _regeneration_profile_handoff,
    _profile_report.preflight_providers,
    _profile_report.run_guard,
    utc_clock=lambda: getattr(_steam_profile_test_module, "_NOW"),
)


class _AcceptanceReviewsTransport:
    def __init__(self) -> None:
        transport_type = getattr(_steam_feedback_test_module, "_ReviewsTransport")
        self._delegate = transport_type(_steam_events, {})
        self._item_omission_delegate = transport_type(
            _steam_events,
            {},
            mismatch_counts={("english", "positive"): 1},
        )
        self._g12_5_run = -1
        self._g12_5_outcome = _G12_5_FEEDBACK_PLAN[0]

    async def fetch_reviews(
        self,
        steam_app_id: int,
        language: Any,
        polarity: Any,
    ) -> Any:
        if (
            _G12_5_ACCEPTANCE_MODE
            and steam_app_id == 1_145_360
            and language == "english"
            and polarity == "positive"
        ):
            self._g12_5_run += 1
            self._g12_5_outcome = _G12_5_FEEDBACK_PLAN[
                min(self._g12_5_run, len(_G12_5_FEEDBACK_PLAN) - 1)
            ]
        unavailable = (
            _G12_5_ACCEPTANCE_MODE
            and steam_app_id == 1_145_360
            and (
                (self._g12_5_outcome == "2" and polarity == "negative")
                or (
                    self._g12_5_outcome == "4"
                    and language == "schinese"
                    and polarity == "negative"
                )
            )
        ) or (
            not _G12_5_ACCEPTANCE_MODE
            and (
                (steam_app_id == 1_145_364 and language == "schinese")
                or steam_app_id == 1_145_365
            )
        )
        if unavailable:
            _steam_events.append(f"review:{language}:{polarity}")
            if _G12_5_ACCEPTANCE_MODE:
                raise SteamUserReviewExpectedFailure("request_transport")
            raise SteamUserReviewsError("synthetic source unavailable")
        delegate = (
            self._item_omission_delegate
            if steam_app_id == 1_145_367
            else self._delegate
        )
        return await delegate.fetch_reviews(1_145_360, language, polarity)


_steam_feedback_report = SelectedIgdbSteamPlayerFeedbackResearchReportService(
    getattr(_steam_feedback_test_module, "_IgdbSource")(_steam_events),
    _AcceptanceSteamSource(),
    SteamUserReviewsService(
        _AcceptanceReviewsTransport(),
        utc_clock=lambda: getattr(_steam_feedback_test_module, "_NOW"),
    ),
    _steam_settings,
    provider_factory=_steam_providers,
    run_guard=_profile_report.run_guard,
)


class _AcceptanceSteamFeedbackBrowserReport:
    def __init__(
        self,
        delegate: SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService,
    ) -> None:
        self._delegate = delegate

    async def run(self, *args: Any, **kwargs: Any) -> Any:
        if os.environ.get("GMI_BROWSER_ACCEPTANCE_FORCE_HANDOFF_FAILURE") == "1":
            raise SteamBrowserPageError(
                "source_structure_changed",
                "The synthetic accepted page failed bounded structure validation.",
                502,
                "page_html",
            )
        return await self._delegate.run(*args, **kwargs)


_steam_feedback_browser_report = _AcceptanceSteamFeedbackBrowserReport(
    SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService(
        getattr(_steam_feedback_test_module, "_IgdbSource")(_steam_events),
        _steam_feedback_report.handoff_coordinator,
        _steam_feedback_report,
        _steam_feedback_report.run_guard,
        utc_clock=lambda: getattr(_steam_feedback_test_module, "_NOW"),
    )
)
_regeneration_feedback_handoff = SteamBrowserHandoffCoordinator()
_regeneration_feedback_browser_report = _AcceptanceSteamFeedbackBrowserReport(
    SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService(
        getattr(_steam_feedback_test_module, "_IgdbSource")(_steam_events),
        _regeneration_feedback_handoff,
        _steam_feedback_report,
        _steam_feedback_report.run_guard,
        utc_clock=lambda: getattr(_steam_feedback_test_module, "_NOW"),
    )
)
_settings = AppSettings(  # type: ignore[call-arg]
    _env_file=None,
    provider="mock",
    openai_api_key=None,
    openai_model=None,
    research_report_provider="mock",
    research_report_openai_model=None,
    igdb_client_id=None,
    igdb_client_secret=None,
    project_storage_root=None,
    report_history_root=(
        Path(os.environ["GMI_REPORT_HISTORY_ROOT"])
        if os.environ.get("GMI_REPORT_HISTORY_ROOT")
        else None
    ),
)

app = create_app(
    settings=_settings,
    identity_service=cast(IdentityResolverService, _fake_igdb),
    wikidata_identity_service=cast(WikidataIdentityService, _fake_wikidata),
    selected_igdb_report_service=cast(
        SelectedIgdbResearchReportService,
        _selected_igdb_report,
    ),
    selected_wikidata_report_service=cast(
        SelectedWikidataResearchReportService,
        _selected_wikidata_report,
    ),
    selected_igdb_wikidata_report_service=cast(
        SelectedIgdbWikidataResearchReportService,
        _selected_igdb_wikidata_report,
    ),
    selected_igdb_steam_report_service=_profile_report,
    selected_igdb_steam_browser_report_service=_profile_browser_report,
    selected_igdb_steam_player_feedback_report_service=_steam_feedback_report,
    selected_igdb_steam_player_feedback_browser_report_service=(
        cast(
            SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService,
            _steam_feedback_browser_report,
        )
    ),
    regeneration_steam_browser_handoff_coordinator=(_regeneration_profile_handoff),
    regeneration_player_feedback_handoff_coordinator=(_regeneration_feedback_handoff),
    selected_igdb_steam_regeneration_report_service=_profile_report,
    selected_igdb_steam_regeneration_browser_report_service=(
        _regeneration_profile_browser_report
    ),
    selected_igdb_steam_player_feedback_regeneration_report_service=(
        _steam_feedback_report
    ),
    selected_igdb_steam_player_feedback_regeneration_browser_report_service=(
        cast(
            SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService,
            _regeneration_feedback_browser_report,
        )
    ),
)
