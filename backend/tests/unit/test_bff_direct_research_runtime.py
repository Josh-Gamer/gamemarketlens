"""Synthetic transport/provider boundaries for the real direct report services."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from threading import get_ident
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from pydantic import BaseModel

from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_direct_research_models import DirectFamily
from game_market_intel.api.bff_direct_research_runtime import (
    PreparedDirectReport,
    build_direct_research_runtime,
)
from game_market_intel.config import AppSettings
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
)
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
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
    SteamUserReviewsHttpResponse,
    SteamUserReviewsService,
)
from game_market_intel.sources.wikidata_game_profile import (
    ProjectedWikidataGameProfile,
    WikidataGameProfileSourceError,
    project_wikidata_game_profile,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import ReportMemory
    from test_research_cost_support import SyntheticCostAdmission
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import ReportMemory
    from tests.unit.test_research_cost_support import SyntheticCostAdmission

NOW = datetime(2026, 9, 11, tzinfo=UTC)
TITLE = "Synthetic Quest"
FAMILIES: tuple[DirectFamily, ...] = (
    "igdb",
    "wikidata",
    "combined",
    "steam",
    "feedback",
)


def igdb_payload() -> list[dict[str, Any]]:
    return [
        {
            "id": 1942,
            "name": TITLE,
            "url": "https://www.igdb.com/games/synthetic-quest",
            "summary": "A bounded synthetic profile.",
            "storyline": "A synthetic journey.",
            "genres": [{"id": 1, "name": "Adventure"}],
            "game_modes": [{"id": 1, "name": "Single player"}],
            "themes": [{"id": 1, "name": "Fantasy"}],
            "player_perspectives": [{"id": 1, "name": "Third person"}],
            "game_type": {"id": 0, "type": "Main Game"},
            "game_status": {"id": 0, "status": "Released"},
            "version_parent": None,
            "version_title": None,
            "parent_game": None,
            "involved_companies": [],
            "platforms": [{"id": 6, "name": "PC"}],
            "first_release_date": 1_700_000_000,
            "release_dates": [],
        }
    ]


def wikidata_payload(language: str = "en") -> dict[str, Any]:
    return {
        "entities": {
            "Q42": {
                "type": "item",
                "id": "Q42",
                "labels": {language: {"language": language, "value": TITLE}},
                "descriptions": {
                    language: {"language": language, "value": "synthetic video game"}
                },
                "aliases": {language: []},
                "claims": {},
            }
        }
    }


class SyntheticSources:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.loop: asyncio.AbstractEventLoop | None = None
        self.on_source: Callable[[], None] = lambda: None
        self.source_wait: asyncio.Event | None = None
        self.source_started = asyncio.Event()
        self.source_cleaned = False
        self.age_gate = False
        self.wikidata_unavailable = False
        self.review_failure_languages: set[str] = set()
        self.steam_html = (
            '<!doctype html><html lang="en"><head>'
            '<link rel="canonical" href="https://store.steampowered.com/app/1145360/synthetic/">'
            '<meta property="og:url" content="https://store.steampowered.com/app/1145360/">'
            '</head><body><div class="apphub_AppName">Synthetic Quest</div>'
            '<div class="game_description_snippet">'
            "A synthetic tactical adventure.</div>"
            '<div id="game_area_description"><h2>About This Game</h2>'
            "<p>Explore a bounded synthetic world with tactical choices.</p></div>"
            "</body></html>"
        )

    async def observe(self, action: str) -> None:
        loop = asyncio.get_running_loop()
        if self.loop is None:
            self.loop = loop
        assert loop is self.loop
        self.calls.append(action)
        self.on_source()
        self.source_started.set()
        try:
            if self.source_wait is not None:
                await self.source_wait.wait()
            await asyncio.sleep(0)
        finally:
            self.source_cleaned = True

    async def acquire(
        self, identifier: int | str, title_or_language: str | None = None
    ) -> Any:
        if isinstance(identifier, str):
            await self.observe("wikidata")
            if self.wikidata_unavailable:
                raise WikidataGameProfileSourceError(
                    "source_upstream", "private upstream", 503
                )
            return project_wikidata_game_profile(
                wikidata_payload(title_or_language or "en"),
                identifier,
                title_or_language or "en",
                retrieved_at=NOW,
            )
        if title_or_language is None:
            await self.observe("igdb")
            return project_igdb_game_profile(
                igdb_payload(), identifier, retrieved_at=NOW
            )
        await self.observe("steam")
        if self.age_gate:
            raise SteamStoreProductPageError(
                "source_age_gate_required", "private source", 409
            )
        return project_steam_store_html(
            self.steam_html,
            steam_app_id=identifier,
            expected_title=title_or_language,
            retrieved_at=NOW,
        )

    async def fetch_reviews(
        self,
        steam_app_id: int,
        language: SteamReviewLanguage,
        polarity: SteamReviewPolarity,
    ) -> SteamUserReviewsHttpResponse:
        await self.observe("review:" + language + ":" + polarity)
        if language in self.review_failure_languages:
            raise SteamUserReviewExpectedFailure("request_transport")
        reviews = [
            {
                "language": language,
                "review": (
                    "Synthetic sample describes clear tactical choices and progression "
                    if language == "english"
                    else "合成样本描述清晰的战术选择与成长过程，仅供离线验证 "
                )
                + str(n),
                "timestamp_created": 1_700_000_000 + n,
                "timestamp_updated": 1_700_000_100 + n,
                "voted_up": polarity == "positive",
                "steam_purchase": True,
                "received_for_free": False,
                "written_during_early_access": False,
                "author": {"steamid": "PRIVATE-REVIEW-AUTHOR"},
                "recommendationid": "PRIVATE-RECOMMENDATION-" + str(n),
            }
            for n in range(4)
        ]
        body = json.dumps(
            {
                "success": 1,
                "reviews": reviews,
                "query_summary": {"num_reviews": 4},
                "cursor": "ignored",
            }
        ).encode()
        return SteamUserReviewsHttpResponse(
            200, "application/json; charset=utf-8", "identity", str(len(body)), body
        )


class IgdbSource:
    def __init__(self, sources: SyntheticSources) -> None:
        self.sources = sources

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        return cast(ProjectedIgdbGameProfile, await self.sources.acquire(igdb_id))


class WikidataSource:
    def __init__(self, sources: SyntheticSources) -> None:
        self.sources = sources

    async def acquire(
        self, qid: str, requested_language: str
    ) -> ProjectedWikidataGameProfile:
        return cast(
            ProjectedWikidataGameProfile,
            await self.sources.acquire(qid, requested_language),
        )


class SteamSource:
    def __init__(self, sources: SyntheticSources) -> None:
        self.sources = sources

    async def acquire(
        self, steam_app_id: int, expected_title: str
    ) -> SteamStoreProductPageProjectionV1:
        return cast(
            SteamStoreProductPageProjectionV1,
            await self.sources.acquire(steam_app_id, expected_title),
        )


class SyntheticIdentityTransport:
    def __init__(self, sources: SyntheticSources) -> None:
        self.sources = sources

    async def acquire_app_token(
        self, client_id: str, client_secret: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.sources.observe("identity_token")
        return self.response(
            {
                "access_token": "synthetic-token",
                "expires_in": 3600,
                "token_type": "bearer",
            }
        )

    async def validate_app_token(
        self, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.sources.observe("identity_validate")
        return self.response(
            {"client_id": "synthetic-client", "scopes": [], "expires_in": 3600}
        )

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.sources.observe("identity_igdb")
        return self.response(igdb_payload())

    async def revoke_app_token(
        self, client_id: str, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        await self.sources.observe("identity_revoke")
        return IdentityHttpResponse(200, None, "0", b"")

    @staticmethod
    def response(value: Any) -> IdentityHttpResponse:
        body = json.dumps(value).encode()
        return IdentityHttpResponse(200, "application/json", str(len(body)), body)

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        await self.sources.observe("identity_wikidata")
        body = json.dumps(
            {
                "search": [
                    {"id": "Q42", "label": TITLE, "description": "synthetic video game"}
                ]
            }
        ).encode()
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        await self.sources.observe("identity_enrichment")
        body = json.dumps(wikidata_payload(language)).encode()
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )


class Parsed:
    def __init__(self, parsed: BaseModel) -> None:
        self.output_parsed = parsed


class SyntheticModel:
    def __init__(self) -> None:
        self.responses = self
        self.calls: list[str] = []
        self.threads: list[int] = []
        self.on_call: Callable[[], None] = lambda: None
        self.costs = SyntheticCostAdmission()
        self.requests: list[dict[str, Any]] = []

    def create(self, **request: Any) -> dict[str, Any]:
        from game_market_intel.research_reports.providers import (
            openai_provider as schemas,
        )

        self.requests.append(request)
        name = request["text"]["format"]["name"]
        schema = getattr(schemas, name)
        stage = "synthesis" if name == "ReportFactSelectionPlan" else "extraction"
        assert request["max_output_tokens"] == self.costs.policy.output_limit(stage)
        assert request["store"] is True
        parsed = self.parse(
            model=request["model"],
            instructions=request["instructions"],
            input=request["input"],
            text_format=schema,
            store=False,  # The reusable ordinary-client fixture stays no-store.
        )
        return {
            "id": "resp_synthetic",
            "created_at": 0,
            "object": "response",
            "model": request["model"],
            "status": "completed",
            "service_tier": "default",
            "parallel_tool_calls": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                {
                    "id": "msg_synthetic",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": parsed.output_parsed.model_dump_json(),
                            "annotations": [],
                        }
                    ],
                }
            ],
            "usage": {
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            },
        }

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> Parsed:
        assert store is False
        self.threads.append(get_ident())
        self.on_call()
        value: dict[str, Any]
        if "primary_fact_ids" in text_format.model_fields:
            self.calls.append("selection")
            payload = json.loads(input.split("\n", 1)[1].rsplit("\n", 1)[0])
            ids = tuple(item["fact_id"] for item in payload["primary_candidates"][:1])
            assert ids
            value = {"primary_fact_ids": ids}
        else:
            self.calls.append("extraction")
            slots = text_format.model_fields["fact_slots"].annotation
            assert isinstance(slots, type) and issubclass(slots, BaseModel)
            drafts: dict[str, Any] = {name: () for name in slots.model_fields}
            payload = json.loads(input.split("\n", 1)[1].rsplit("\n", 1)[0])
            if "steam_short_product_positioning" in drafts:
                segment = next(
                    segment
                    for source in payload["sources"]
                    if source["source_type"] == "steam_store_app_page"
                    for segment in source["segments"]
                    if "short_description" in segment["locator"]
                )
                drafts["steam_short_product_positioning"] = (
                    {
                        "fact_type": "product_positioning",
                        "subject": TITLE,
                        "statement": segment["text"],
                        "classification": "quotation_summary",
                        "source_references": (
                            {
                                "source_id": segment["source_id"],
                                "locator": segment["locator"],
                            },
                        ),
                    },
                )
            value = {"fact_slots": drafts}
        return Parsed(text_format.model_validate(value))


def research_dependencies(
    sources: SyntheticSources, model: SyntheticModel
) -> dict[str, Any]:
    transport = SyntheticIdentityTransport(sources)
    settings_values: dict[str, Any] = {
        "_env_file": None,
        "GMI_RESEARCH_REPORT_PROVIDER": "openai",
        "OPENAI_API_KEY": "synthetic-only",
        "GMI_RESEARCH_REPORT_OPENAI_MODEL": "synthetic-model",
    }
    return dict(
        settings=AppSettings(**settings_values),
        identity_service=GameIdentityMatchService(
            IdentityResolverService(
                transport, IdentityCredentials("synthetic-client", "synthetic-secret")
            ),
            WikidataIdentityService(transport),
        ),
        igdb_source_service=IgdbSource(sources),
        wikidata_source_service=WikidataSource(sources),
        steam_source_service=SteamSource(sources),
        review_source_service=SteamUserReviewsService(sources, utc_clock=lambda: NOW),
        monotonic_clock=lambda: 100.0,
        cost_admission=model.costs,
        openai_client=model,
    )


def selected_request(family: DirectFamily, *, language: str = "en") -> dict[str, Any]:
    if family == "igdb":
        return {"igdb_id": 1942, "selected_title": TITLE, "research_object_revision": 1}
    if family in ("steam", "feedback"):
        return {
            "igdb_id": 1942,
            "selected_title": TITLE,
            "research_object_revision": 1,
            "steam_app_id": 1145360,
            "steam_expected_title": TITLE,
        }
    if family == "wikidata":
        return {
            "wikidata_qid": "Q42",
            "selected_title": TITLE,
            "selected_match_id": "gim-0123456789ab",
            "aggregation_revision": "agr-0123456789ab",
            "selection_revision": 1,
            "requested_language": language,
        }
    records = ["pir-0123456789ab", "pir-abcdef012345"]
    aggregation = "agr-0123456789ab"
    payload = {
        "schema": "g11a-match-v1",
        "aggregation_revision": aggregation,
        "classification": "possible_match",
        "member_record_ids": sorted(records),
    }
    match_id = (
        "gim-"
        + hashlib.sha256(
            json.dumps(
                payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode()
        ).hexdigest()[:12]
    )
    return {
        "selected_match_id": match_id,
        "selected_title": TITLE,
        "match_classification": "possible_match",
        "aggregation_revision": aggregation,
        "selection_revision": 1,
        "requested_language": language,
        "member_source_references": [
            {
                "provider": "wikidata",
                "record_id": records[0],
                "provider_record_id": "Q42",
                "selected_record_title": TITLE,
            },
            {
                "provider": "igdb",
                "record_id": records[1],
                "provider_record_id": 1942,
                "selected_record_title": TITLE,
            },
        ],
    }


@pytest.mark.parametrize(
    ("family", "unavailable", "source_count"),
    [
        ("combined", "wikidata", 1),
        ("combined", "", 2),
        ("feedback", "", 6),
        ("feedback", "schinese", 4),
        ("feedback", "both", 2),
    ],
)
def test_partial_coverage_and_review_strata(
    family: DirectFamily, unavailable: str, source_count: int
) -> None:
    from cryptography.hazmat.primitives.asymmetric import rsa

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(
            rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
        )
        history = await memory.build(provider)
        sources, model = SyntheticSources(), SyntheticModel()
        sources.wikidata_unavailable = unavailable == "wikidata"
        sources.review_failure_languages = (
            {"english", "schinese"}
            if unavailable == "both"
            else {"schinese"}
            if unavailable == "schinese"
            else set()
        )
        runtime = build_direct_research_runtime(
            history, **research_dependencies(sources, model)
        )
        try:
            request = validate_json_body(
                json.dumps(selected_request(family, language="zh-Hans")).encode(),
                family,
            )
            assert not isinstance(request, GameIdentityMatchResolveRequest)
            prepared = await runtime.generate(family, request, owner=UUID(int=9876))
            assert isinstance(prepared, PreparedDirectReport)
            exported = prepared.result.model_dump(mode="json")["json_export"]
            report = exported["report"] if family == "combined" else exported
            assert len(report["source_records"]) == source_count
            assert model.calls == ["extraction", "selection"]
            if family == "feedback":
                expected_review_calls = 4 - len(sources.review_failure_languages)
                assert (
                    sum(action.startswith("review:") for action in sources.calls)
                    == expected_review_calls
                )
                if unavailable:
                    assert any(
                        w.code == "steam_review_pair_unavailable"
                        for w in prepared.warnings
                    )
        finally:
            await runtime.aclose()
            await history.aclose()

    asyncio.run(run())


@pytest.mark.parametrize(
    "dependency",
    [
        "settings",
        "identity_service",
        "igdb_source_service",
        "wikidata_source_service",
        "steam_source_service",
        "review_source_service",
        "openai_client",
        "monotonic_clock",
    ],
)
def test_missing_dependency_rejected_without_sources(dependency: str) -> None:
    from cryptography.hazmat.primitives.asymmetric import rsa

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(
            rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
        )
        history = await memory.build(provider)
        sources, model = SyntheticSources(), SyntheticModel()
        values = research_dependencies(sources, model)
        values[dependency] = None
        try:
            with pytest.raises(ValueError):
                build_direct_research_runtime(history, **values)
            assert not sources.calls and not model.calls
        finally:
            await history.aclose()

    asyncio.run(run())


@pytest.mark.parametrize("family", FAMILIES)
# Real full-coverage pipelines retain their own assertions.
def test_real_services_core_projection_and_preparation(family: DirectFamily) -> None:
    from cryptography.hazmat.primitives.asymmetric import rsa

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(
            rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
        )
        history = await memory.build(provider)
        sources, model = SyntheticSources(), SyntheticModel()
        runtime = build_direct_research_runtime(
            history, **research_dependencies(sources, model)
        )
        try:
            selected = validate_json_body(
                json.dumps(selected_request(family)).encode(), family
            )
            assert not isinstance(selected, GameIdentityMatchResolveRequest)
            result = await runtime.generate(family, selected, owner=UUID(int=9876))
            assert isinstance(result, PreparedDirectReport)
            assert result.save_request.lineage.refinement_kind == "initial"
            assert result.save_request.lineage.parent_report_id is None
            assert model.calls == ["extraction", "selection"]
            assert all(thread != get_ident() for thread in model.threads)
            assert result.result.run_metadata.provider_call_count == 2
            assert result.result.rendered_markdown
            assert len(memory.report_calls) == 1
            name, owner, report_id, thread = memory.report_calls[0]
            assert (name, owner, report_id) == ("report_list", UUID(int=9876), None)
            assert thread != get_ident()
        finally:
            await runtime.aclose()
            await history.aclose()

    asyncio.run(run())
