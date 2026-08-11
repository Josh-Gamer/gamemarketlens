"""Loopback-only fake-provider app for Phase 6G-G11A/G11B browser acceptance."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from importlib import import_module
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
    WikidataIdentityServiceResult,
)
from game_market_intel.identity.wikidata_models import (
    WikidataIdentityAttribution,
    WikidataIdentityCandidate,
    WikidataIdentityProvenance,
    WikidataIdentityResolveData,
    WikidataIdentityResolveRequest,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
    SelectedWikidataResearchReportService,
)

_STRONG_TITLE = (
    "Synthetic Lantern — A Deliberately Long Provider-Neutral Game Title "
    "for Responsive Review"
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
    async def resolve(self, request: IdentityResolveRequest) -> IdentityServiceResult:
        if not isinstance(request, NameIdentityRequest):
            raise AssertionError("G11A browser acceptance permits name mode only.")
        if request.game_name == "Delayed Match":
            await asyncio.sleep(60)
        else:
            await asyncio.sleep(2)
        if request.game_name in {
            "Partial Provider",
            "Delayed Report",
            "Title Mismatch",
        }:
            raise IdentityServiceError(
                "identity_configuration",
                "Synthetic IGDB configuration is intentionally absent.",
                503,
            )
        if request.game_name in {"Strong Match", "Delayed Match"}:
            return _igdb_result(_igdb_candidate(4242, _STRONG_TITLE, qid="Q4242"))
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
    async def resolve(
        self,
        request: WikidataIdentityResolveRequest,
    ) -> WikidataIdentityServiceResult:
        if request.game_name == "Delayed Match":
            await asyncio.sleep(60)
        else:
            await asyncio.sleep(2)
        if request.game_name in {"Strong Match", "Delayed Match"}:
            return _wikidata_result(
                request.language,
                _wikidata_candidate("Q4242", _STRONG_TITLE, "video game"),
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
_wikidata_report_test_module = import_module(
    "tests.integration.test_backend_selected_wikidata_report_api"
)
_wikidata_report_service = cast(
    Callable[[], tuple[Any, Any, Any]],
    getattr(_wikidata_report_test_module, "_service"),
)
_wikidata_report, _wikidata_source, _wikidata_openai = _wikidata_report_service()


class _AcceptanceSelectedWikidataReportService:
    def __init__(self) -> None:
        self.success_path_attempts = 0

    async def run(self, request: SelectedWikidataResearchReportRequest) -> Any:
        if request.selected_title == "Mismatch Selected":
            return await _wikidata_report.run(request)
        self.success_path_attempts += 1
        if self.success_path_attempts == 2:
            raise ResearchReportPipelineError(
                "Synthetic report-provider failure for continuity acceptance.",
                kind="provider_execution",
            )
        if self.success_path_attempts == 3:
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


_selected_wikidata_report = _AcceptanceSelectedWikidataReportService()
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
)

app = create_app(
    settings=_settings,
    identity_service=cast(IdentityResolverService, _fake_igdb),
    wikidata_identity_service=cast(WikidataIdentityService, _fake_wikidata),
    selected_wikidata_report_service=cast(
        SelectedWikidataResearchReportService,
        _selected_wikidata_report,
    ),
)
