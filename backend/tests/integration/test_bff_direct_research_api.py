"""Authenticated real direct pipelines with synthetic source/provider and UoW seams."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator, Callable, MutableMapping
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime
from threading import Event
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import httpx
import pytest
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from game_market_intel.api.bff_direct_research_http import DIRECT_RESEARCH_OPERATIONS
from game_market_intel.api.bff_direct_research_models import DirectFamily
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    build_direct_research_runtime,
)
from game_market_intel.api.bff_report_app import create_report_bff_app
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.report_history_ports import (
    AutomaticReportPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportOwnerUnavailableError,
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportPublicationResult,
    OwnedAutomaticReportSummary,
    PreparedAutomaticReportPublication,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport, config
    from test_bff_direct_research_runtime import (
        FAMILIES,
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
        selected_request,
    )
    from test_bff_report_history_api import (
        ORIGIN,
        SAME_ORIGIN,
        ReportMemory,
        ReportUow,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import (
        key as key,
    )
else:
    from tests.integration.test_bff_report_history_api import (
        ORIGIN,
        SAME_ORIGIN,
        ProtocolTransport,
        ReportMemory,
        ReportUow,
        config,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import (
        key as key,
    )
    from tests.unit.test_bff_direct_research_runtime import (
        FAMILIES,
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
        selected_request,
    )

# These fixtures exercise the five original direct families; ITAD has its own
# configured-profile/real-PG fixture. Keep the entire route set exact.
PATHS = {
    "search": "/api/v1/game-identities/matches/resolve",
    "igdb": "/api/v1/research-reports/igdb-game-profile",
    "wikidata": "/api/v1/research-reports/wikidata-game-profile",
    "combined": "/api/v1/research-reports/igdb-wikidata-game-profile",
    "steam": "/api/v1/research-reports/igdb-steam-store-profile",
    "feedback": "/api/v1/research-reports/igdb-steam-store-player-feedback",
}
assert set(PATHS) == {"search", *FAMILIES}
assert set(DIRECT_RESEARCH_OPERATIONS) == {
    *(("POST", path) for path in PATHS.values()),
    ("POST", "/api/v1/research-reports/igdb-itad-price-snapshot"),
    ("POST", "/api/v1/research-reports/available-sources"),
    ("POST", "/api/v1/game-identities/trial/prepare"),
}


class DirectMemory(ReportMemory):
    def __init__(self) -> None:
        super().__init__()
        self.publications: list[PreparedAutomaticReportPublication] = []
        self.publication_error: Exception | None = None
        self.invalid_summary = False
        self.commit_hook: Callable[[], None] = lambda: None
        self.direct: BffDirectResearchRuntime | None = None

    def report_factory(self, owner: UUID) -> AutomaticReportPersistenceUnitOfWork:
        self.uow_count += 1
        return cast(
            AutomaticReportPersistenceUnitOfWork,
            DirectUow(self, self.uow_count, "reports", owner),
        )

    def direct_app(
        self,
        provider: ProtocolTransport,
        sources: SyntheticSources,
        model: SyntheticModel,
    ) -> FastAPI:
        @asynccontextmanager
        async def history_resources() -> AsyncIterator[BffReportHistoryRuntime]:
            self.lifecycle.append("resources.enter")
            try:
                yield await self.build(provider)
            finally:
                assert self.active == 0
                self.lifecycle.append("engines.close")

        @asynccontextmanager
        async def research_resources(
            history: BffReportHistoryRuntime,
        ) -> AsyncIterator[BffDirectResearchRuntime]:
            self.lifecycle.append("research.enter")
            self.direct = build_direct_research_runtime(
                history, **research_dependencies(sources, model)
            )
            try:
                yield self.direct
            finally:
                assert self.active == 0
                await self.direct.aclose()
                self.lifecycle.append("research.close")

        return create_report_bff_app(
            config(),
            runtime_factory=history_resources,
            research_runtime_factory=research_resources,
        )


class DirectUow(ReportUow):
    memory: DirectMemory

    def __init__(
        self, memory: DirectMemory, identifier: int, family: str, owner: UUID
    ) -> None:
        super().__init__(memory, identifier, family, owner)
        self.memory = memory
        self.pending_report: OwnedAutomaticReportDetail | None = None

    def stage_publication(
        self, prepared: PreparedAutomaticReportPublication, saved_at: datetime
    ) -> OwnedAutomaticReportPublicationResult:
        owner = self.record("report_publish", prepared.report_id)
        self.memory.publications.append(prepared)
        if self.memory.publication_error is not None:
            raise self.memory.publication_error
        projection = json.loads(prepared.projection_json)
        summary = OwnedAutomaticReportSummary(
            owner,
            prepared.report_id,
            prepared.operation,
            prepared.report_family,
            saved_at,
            prepared.generated_at,
            prepared.report_id,
            None,
            0,
            projection["research_object_id"],
            projection["research_object_title"],
        )
        self.pending_report = OwnedAutomaticReportDetail(
            summary,
            2,
            2,
            "initial",
            None,
            prepared.scope_sha256,
            prepared.projection_json,
            None,
            prepared.regeneration_descriptor_json,
            prepared.report_markdown_bytes,
            prepared.report_json_bytes,
            prepared.markdown_sha256,
            prepared.json_sha256,
        )
        if self.memory.invalid_summary:
            summary = replace(summary, owner_user_id=UUID(int=999999))
        return OwnedAutomaticReportPublicationResult("created", summary, None)

    def commit(self) -> None:
        if self.pending_report is None:
            super().commit()
            return
        self.memory.commit_hook()
        self.mark("commit")
        self.fail("commit")
        detail = self.pending_report
        self.memory.saved[(detail.report.owner_user_id, detail.report.report_id)] = (
            detail
        )
        self.terminal = True
        self.fail("commit_after")


@asynccontextmanager
async def direct_client(
    memory: DirectMemory,
    provider: ProtocolTransport,
    sources: SyntheticSources,
    model: SyntheticModel,
) -> AsyncIterator[httpx.AsyncClient]:
    app = memory.direct_app(provider, sources, model)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as client:
            yield client


@pytest.mark.parametrize("family", FAMILIES)
def test_signup_search_real_generation_capture_history_bytes(
    key: rsa.RSAPrivateKey, family: DirectFamily
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        sources.on_source = lambda: assert_closed(memory)
        model.on_call = lambda: assert_closed(memory)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            search = await client.post(
                PATHS["search"], headers=headers, json={"game_name": "Synthetic Quest"}
            )
            assert search.status_code == 200, search.text
            secure(search)
            result = await client.post(
                PATHS[family], headers=headers, json=selected_request(family)
            )
            assert result.status_code == 200, result.text
            secure(result)
            assert "set-cookie" not in result.headers
            data = result.json()["data"]
            assert data["history_capture"]["status"] == "saved"
            identifier = data["history_capture"]["report_id"]
            assert len(memory.publications) == 1
            prepared = memory.publications[0]
            stored = memory.saved[(owner, identifier)]
            assert (
                data["result"]["rendered_markdown"].encode()
                == prepared.report_markdown_bytes
            )
            assert data["result"]["json_export"] == json.loads(
                prepared.report_json_bytes
            )
            assert prepared.report_markdown_bytes == stored.report_markdown_bytes
            assert model.calls == ["extraction", "selection"]
            assert sources.calls.count("identity_igdb") == 1
            assert sources.calls.count("identity_wikidata") == 1
            listing = await client.get("/api/v1/reports", headers=SAME_ORIGIN)
            assert (
                listing.status_code == 200
                and len(listing.json()["data"]["reports"]) == 1
            )
            detail = await client.get(
                data["history_capture"]["detail_path"], headers=SAME_ORIGIN
            )
            assert detail.status_code == 200, detail.text
            for kind, content in (
                ("markdown", prepared.report_markdown_bytes),
                ("json", prepared.report_json_bytes),
            ):
                artifact = detail.json()["data"]["artifacts"][kind]
                downloaded = await client.get(
                    artifact["download_path"], headers=SAME_ORIGIN
                )
                assert downloaded.content == content
                assert downloaded.headers["content-length"] == str(len(content))
                assert artifact["sha256"] == hashlib.sha256(content).hexdigest()
            assert (
                "PRIVATE-REVIEW" not in result.text
                and "regeneration_descriptor" not in result.text
            )
            deleted = await client.request(
                "DELETE",
                data["history_capture"]["detail_path"],
                headers=headers,
                json={},
            )
            assert deleted.status_code == 200
            assert model.costs.spent == 880 and model.costs.held == 0
            assert len(model.costs.operations) == 1
        assert memory.lifecycle.index("research.close") < memory.lifecycle.index(
            "engines.close"
        )

    asyncio.run(run())


def assert_closed(memory: DirectMemory) -> None:
    assert memory.active == 0


@pytest.mark.parametrize(
    ("point", "status", "durable"),
    [
        ("operation", "save_unavailable", False),
        ("commit", "commit_uncertain", False),
        ("commit_after", "commit_uncertain", True),
        ("close", "committed_response_unavailable", True),
        ("conflict", "conflict", False),
    ],
)
def test_save_failure_truthfulness_without_retry(
    key: rsa.RSAPrivateKey, point: str, status: str, durable: bool
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            if point == "conflict":
                memory.publication_error = PersistenceConflictError()
            else:
                memory.fault = ("report_publish", point)
            response = await client.post(
                PATHS["igdb"],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=selected_request("igdb"),
            )
            if point == "operation":
                # A pre-commit database failure cannot establish authorization.
                assert response.status_code == 503
                assert response.json()["data"] is None
                assert (
                    response.json()["errors"][0]["code"] == "report_result_unavailable"
                )
                assert "set-cookie" not in response.headers
            else:
                assert response.status_code == 200, response.text
                capture = response.json()["data"]["history_capture"]
                assert capture["status"] == status and capture["detail_path"] is None
            assert bool(memory.saved) is durable
            assert (
                len([c for c in memory.report_calls if c[0] == "report_publish"]) == 1
            )
            assert model.calls == ["extraction", "selection"]
            assert model.costs.spent == 880 and model.costs.held == 0
            assert "private SQL" not in response.text

    asyncio.run(run())


@pytest.mark.parametrize(
    "failure", ["disabled", "deletion_pending", "revoked", "expired", "database"]
)
@pytest.mark.parametrize("stage", ["source", "model", "search"])
def test_completion_reauth_rejects_without_result_or_publication(
    key: rsa.RSAPrivateKey, failure: str, stage: str
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)

            def invalidate() -> None:
                assert memory.active == 0
                if failure == "database":
                    memory.fault = ("pre", "operation")
                    return
                row = next(iter(memory.rows.values()))
                changes: dict[str, Any]
                if failure == "expired":
                    changes = {"idle_expires_at": memory.now}
                elif failure == "revoked":
                    changes = {"revoked_at": memory.now}
                else:
                    changes = {"user_status": failure}
                row.projection = replace(row.projection, **changes)

            if stage in ("source", "search"):
                sources.on_source = invalidate
            else:
                model.on_call = invalidate
            operation = "search" if stage == "search" else "igdb"
            response = await client.post(
                PATHS[operation],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=(
                    {"game_name": "Synthetic Quest"}
                    if stage == "search"
                    else selected_request("igdb")
                ),
            )
            assert response.status_code == (503 if failure == "database" else 401), (
                response.text
            )
            assert response.json()["data"] is None
            assert not memory.publications and not memory.saved
            assert model.calls == (
                [] if stage == "search" else ["extraction", "selection"]
            )
            assert model.costs.spent == (0 if stage == "search" else 880)
            assert model.costs.held == 0

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["owner", "binding"])
def test_post_generation_owner_and_result_binding_fail_closed(
    key: rsa.RSAPrivateKey, failure: str
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            if failure == "owner":
                memory.publication_error = AutomaticReportOwnerUnavailableError()
            else:
                memory.invalid_summary = True
            response = await client.post(
                PATHS["igdb"],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=selected_request("igdb"),
            )
            assert response.status_code == (401 if failure == "owner" else 503)
            assert response.json()["data"] is None
            assert len(memory.publications) == 1

    asyncio.run(run())


@pytest.mark.parametrize("operation", tuple(PATHS))
@pytest.mark.parametrize(
    "fault",
    [
        "anonymous",
        "csrf",
        "origin",
        "query",
        "owner",
        "content_type",
        "duplicate",
        "oversized",
    ],
)
def test_preprovider_rejections_are_zero_cost(
    key: rsa.RSAPrivateKey, operation: str, fault: str
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(
                SAME_ORIGIN, **{"X-GMI-CSRF": csrf, "Content-Type": "application/json"}
            )
            payload = (
                {"game_name": "Synthetic Quest"}
                if operation == "search"
                else selected_request(cast(DirectFamily, operation))
            )
            path = PATHS[operation]
            expected = 400
            if fault == "anonymous":
                client.cookies.clear()
                expected = 401
            elif fault == "csrf":
                headers["X-GMI-CSRF"] = "bad"
                expected = 403
            elif fault == "origin":
                headers["Origin"] = "https://attacker.invalid"
                expected = 403
            elif fault == "query":
                path += "?owner=injected"
            elif fault == "owner":
                payload["owner"] = "injected"
            elif fault == "content_type":
                headers["Content-Type"] = "application/json; charset=utf-8"
                expected = 403
            body = json.dumps(payload).encode()
            if fault == "duplicate":
                body = b'{"game_name":"x","game_name":"y"}'
            elif fault == "oversized":
                body = b" " * 65537
                expected = 413
            response = await client.post(path, headers=headers, content=body)
            assert response.status_code == expected, response.text
            assert not sources.calls and not model.calls and not memory.publications
            assert memory.direct is not None
            assert all(
                not bucket for bucket in memory.direct.admission._buckets.values()
            )
            secure(response)

    asyncio.run(run())


@pytest.mark.parametrize("family", ["steam", "feedback"])
def test_age_gate_state_is_request_local_and_has_no_continuation(
    key: rsa.RSAPrivateKey, family: DirectFamily
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            sources.age_gate = True
            for _ in range(2):
                response = await client.post(
                    PATHS[family],
                    headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                    json=selected_request(family),
                )
                assert response.status_code == 409, response.text
                assert (
                    response.json()["errors"][0]["code"] == "source_age_gate_required"
                )
                assert (
                    "pairing" not in response.text
                    and "eligibility" not in response.text
                )
                assert "browser continuation" in response.text
                assert not model.calls and not memory.publications
            sources.age_gate = False
            response = await client.post(
                PATHS[family],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=selected_request(family),
            )
            assert response.status_code == 200
            assert response.json()["data"]["history_capture"]["status"] == "saved"

    asyncio.run(run())


@pytest.mark.parametrize("action", ["logout", "rotate", "cancel"])
def test_slow_model_loop_session_history_and_cancel_settlement(
    key: rsa.RSAPrivateKey, action: str
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        loop = asyncio.get_running_loop()
        started, release = asyncio.Event(), Event()

        def block_model() -> None:
            loop.call_soon_threadsafe(started.set)
            assert release.wait(10)

        model.on_call = block_model
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            task = asyncio.create_task(
                client.post(
                    PATHS["igdb"], headers=headers, json=selected_request("igdb")
                )
            )
            try:
                await asyncio.wait_for(started.wait(), 5)
                assert not task.done() and memory.active == 0
                history = await asyncio.wait_for(
                    client.get("/api/v1/reports", headers=SAME_ORIGIN), 3
                )
                assert history.status_code == 200
                blocked = await client.post(
                    PATHS["wikidata"],
                    headers=headers,
                    json=selected_request("wikidata"),
                )
                assert blocked.status_code == 409
                assert blocked.json()["errors"][0]["code"] == (
                    "research_entry_account_busy"
                )
                if action == "cancel":
                    task.cancel()
                    await asyncio.sleep(0)
                    assert not task.done()
                else:
                    path = (
                        "/api/v1/auth/logout"
                        if action == "logout"
                        else "/api/v1/session/rotate"
                    )
                    changed = await client.post(path, headers=headers, json={})
                    assert changed.status_code == 200
                assert memory.direct is not None
                assert memory.direct.admission._active["generation"] == 1
                assert "research.close" not in memory.lifecycle
            finally:
                release.set()
            if action == "cancel":
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                response = await task
                assert response.status_code in (401, 403)
                assert response.json()["data"] is None
            assert not memory.publications
            assert memory.direct.admission._active["generation"] == 0
            assert model.calls == ["extraction", "selection"]

    asyncio.run(run())


def test_cancel_during_source_stops_before_model(key: rsa.RSAPrivateKey) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            sources.source_wait = asyncio.Event()
            task = asyncio.create_task(
                client.post(
                    PATHS["igdb"],
                    headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                    json=selected_request("igdb"),
                )
            )
            await sources.source_started.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert (
                sources.source_cleaned and not model.calls and not memory.publications
            )
            assert (
                memory.direct is not None
                and memory.direct.admission._active["generation"] == 0
            )

    asyncio.run(run())


def test_cancel_after_commit_dispatch_waits_for_durable_close(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        loop = asyncio.get_running_loop()
        started, release = asyncio.Event(), Event()

        def block_commit() -> None:
            loop.call_soon_threadsafe(started.set)
            assert release.wait(10)

        memory.commit_hook = block_commit
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            task = asyncio.create_task(
                client.post(
                    PATHS["igdb"],
                    headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                    json=selected_request("igdb"),
                )
            )
            try:
                await asyncio.wait_for(started.wait(), 5)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done() and memory.active == 1
                assert (
                    memory.direct is not None
                    and memory.direct.admission._active["generation"] == 1
                )
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert len(memory.saved) == 1 and memory.active == 0
            assert len(memory.publications) == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/research-reports/steam-user-page",
        "/api/v1/research-reports/igdb-steam-user-page-profile",
        "/api/v1/research-reports/regeneration-intents",
        "/api/v1/research-reports/regeneration-run",
        "/api/v1/reports/publish",
        "/api/v1/reports/import",
        "/api/v1/reports/upload",
        "/api/v1/projects",
        "/api/research-reports/igdb-game-profile",
        "/api/report-history",
    ],
)
def test_unwired_routes_have_no_effect(key: rsa.RSAPrivateKey, path: str) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            before = len(memory.calls)
            response = await client.post(path, json={})
            assert response.status_code == 404
            assert len(memory.calls) == before
            assert not sources.calls and not model.calls

    asyncio.run(run())


@pytest.mark.parametrize("point", ["preparation", "response"])
def test_validation_and_response_failure_no_retry(
    key: rsa.RSAPrivateKey, point: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from game_market_intel.api import bff_direct_research_runtime as direct_runtime
    from game_market_intel.api import bff_research_http_common as direct_http
    from game_market_intel.services.report_history import AutomaticReportHistoryService

    fs_calls: list[str] = []

    def forbidden_fs(*args: object, **kwargs: object) -> None:
        fs_calls.append("filesystem")
        raise AssertionError("Filesystem capture must not execute.")

    monkeypatch.setattr(AutomaticReportHistoryService, "__init__", forbidden_fs)

    def fail(*args: object, **kwargs: object) -> None:
        raise ValueError("private projection or response error")

    monkeypatch.setattr(
        direct_runtime if point == "preparation" else direct_http,
        "validate_capture_budgets" if point == "preparation" else "capture_envelope",
        fail,
    )

    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            response = await client.post(
                PATHS["igdb"],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=selected_request("igdb"),
            )
            assert response.status_code == 503 and response.json()["data"] is None
            expected = (
                "report_result_unavailable"
                if point == "preparation"
                else "report_publication_response_unavailable"
            )
            assert response.json()["errors"][0]["code"] == expected
            assert bool(memory.saved) is (point == "response")
            assert len(memory.publications) == int(point == "response")
            assert model.calls == ["extraction", "selection"] and not fs_calls

    asyncio.run(run())


def test_send_failure_after_commit_does_not_retry_or_undo(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        app = memory.direct_app(provider, sources, model)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                _, csrf = await signed_in(client, provider)
                outgoing = client.build_request(
                    "POST",
                    PATHS["igdb"],
                    headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                    json=selected_request("igdb"),
                )
                sent_body = False
                starts = 0

                async def receive() -> dict[str, object]:
                    nonlocal sent_body
                    if not sent_body:
                        sent_body = True
                        return {
                            "type": "http.request",
                            "body": outgoing.content,
                            "more_body": False,
                        }
                    await asyncio.Event().wait()
                    return {"type": "http.disconnect"}

                async def send(message: MutableMapping[str, Any]) -> None:
                    nonlocal starts
                    if message["type"] == "http.response.start":
                        starts += 1
                        assert message["status"] == 200
                        raise OSError("Synthetic disconnected response transport.")

                scope = {
                    "type": "http",
                    "asgi": {"version": "3.0"},
                    "http_version": "1.1",
                    "method": "POST",
                    "scheme": "https",
                    "path": PATHS["igdb"],
                    "raw_path": PATHS["igdb"].encode(),
                    "query_string": b"",
                    "root_path": "",
                    "headers": outgoing.headers.raw,
                }
                with pytest.raises(OSError, match="Synthetic disconnected"):
                    await app(scope, receive, send)
                assert starts == 1 and memory.active == 0
                assert len(memory.publications) == len(memory.saved) == 1
                assert model.calls == ["extraction", "selection"]

    asyncio.run(run())


def test_surface_optional_factory_and_disabled_zero_evaluation() -> None:
    # Operation inventory counts method/path pairs, including router composition.
    calls: list[str] = []

    def forbidden(*args: object) -> Any:
        calls.append("factory")
        raise AssertionError("Disabled factory execution.")

    disabled = create_report_bff_app(
        runtime_factory=forbidden, research_runtime_factory=forbidden
    )
    assert len(disabled.routes) == 0

    async def run() -> None:
        async with disabled.router.lifespan_context(disabled):
            assert not calls

    asyncio.run(run())
    original = create_report_bff_app(config(), runtime_factory=forbidden)
    extended = create_report_bff_app(
        config(), runtime_factory=forbidden, research_runtime_factory=forbidden
    )
    original_paths = {
        (method.upper(), path)
        for path, methods in original.openapi()["paths"].items()
        for method in methods
    }
    extended_paths = {
        (method.upper(), path)
        for path, methods in extended.openapi()["paths"].items()
        for method in methods
    }
    assert ("POST", "/api/v1/quality-study") in original_paths
    assert ("POST", "/api/v1/quality-study/valley-quotes") in original_paths
    assert len(original_paths) == 29 and len(extended_paths) == 43
    assert ("POST", "/api/v1/reports/{report_id}/news/review") in original_paths
    assert ("GET", "/api/v1/reports/{report_id}/commercial") in original_paths
    assert ("GET", "/api/v1/reports/{report_id}/news") in original_paths
    assert ("GET", "/api/v1/reports/{report_id}/artwork") in original_paths
    assert ("POST", "/api/v1/reports/{report_id}/artwork") in original_paths
    assert ("GET", "/api/v1/reports/{report_id}/strategy") in original_paths
    assert ("POST", "/api/v1/reports/{report_id}/strategy") in original_paths
    assert ("GET", "/api/v1/reports/{report_id}/translation") in original_paths
    assert ("POST", "/api/v1/reports/{report_id}/translation") in original_paths
    assert ("POST", "/api/v1/reports/{report_id}/pdf") in original_paths
    assert ("POST", "/api/v1/reports/{report_id}/presentation") in original_paths
    assert extended_paths - original_paths == {
        *DIRECT_RESEARCH_OPERATIONS,
        ("GET", "/api/v1/research-products"),
        ("GET", "/api/v1/research-products/{request_id}"),
        ("POST", "/api/v1/research-products/{request_id}/cancel"),
        ("POST", "/api/v1/research-products/{request_id}/reauthorize"),
        ("POST", "/api/v1/game-identities/trial/presentation"),
    }
    assert not calls


@pytest.mark.parametrize("fault", ["wrong_history", "factory_entry", "factory_exit"])
def test_research_lifecycle_failures_are_not_silent(
    key: rsa.RSAPrivateKey, fault: str
) -> None:
    async def run() -> None:
        memory, other = DirectMemory(), DirectMemory()
        provider, other_provider = (
            ProtocolTransport(key, memory),
            ProtocolTransport(key, other),
        )

        @asynccontextmanager
        async def history_resources() -> AsyncIterator[BffReportHistoryRuntime]:
            yield await memory.build(provider)

        @asynccontextmanager
        async def research_resources(
            history: BffReportHistoryRuntime,
        ) -> AsyncIterator[BffDirectResearchRuntime]:
            if fault == "factory_entry":
                raise RuntimeError("synthetic factory entry")
            selected = (
                await other.build(other_provider)
                if fault == "wrong_history"
                else history
            )
            direct = build_direct_research_runtime(
                selected, **research_dependencies(SyntheticSources(), SyntheticModel())
            )
            try:
                yield direct
            finally:
                await direct.aclose()
                if selected is not history:
                    await selected.aclose()
                if fault == "factory_exit":
                    raise RuntimeError("synthetic factory exit")

        app = create_report_bff_app(
            config(),
            runtime_factory=history_resources,
            research_runtime_factory=research_resources,
        )
        entered = False
        with pytest.raises(RuntimeError, match="resource lifecycle failed"):
            async with app.router.lifespan_context(app):
                entered = True
        assert entered is (fault == "factory_exit")
        assert memory.active == 0 and memory.report_runtime is not None
        with pytest.raises(RuntimeError):
            memory.report_runtime.require_available()

    asyncio.run(run())


@pytest.mark.parametrize("server_cancel", [False, True])
def test_shutdown_drains_model_before_resource_close(
    key: rsa.RSAPrivateKey, server_cancel: bool
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        loop = asyncio.get_running_loop()
        started, release = asyncio.Event(), Event()

        def block() -> None:
            loop.call_soon_threadsafe(started.set)
            assert release.wait(10)

        model.on_call = block
        app = memory.direct_app(provider, sources, model)
        lifetime = app.router.lifespan_context(app)
        await lifetime.__aenter__()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as client:
            _, csrf = await signed_in(client, provider)
            task = asyncio.create_task(
                client.post(
                    PATHS["igdb"],
                    headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                    json=selected_request("igdb"),
                )
            )
            await asyncio.wait_for(started.wait(), 5)
            draining = asyncio.Event()

            class Lifespan:
                async def shutdown(self) -> None:
                    draining.set()
                    await lifetime.__aexit__(None, None, None)

            lifecycle = Lifespan()
            if server_cancel:
                # Exercise the installed server's actual cancellation-to-lifespan
                # order without opening a socket or waiting 25 wall-clock seconds.
                server = uvicorn.Server(
                    uvicorn.Config(app, timeout_graceful_shutdown=0)
                )
                server.servers = []
                server.lifespan = lifecycle
                server.server_state.tasks.add(cast(asyncio.Task[None], task))
                shutdown = asyncio.create_task(server.shutdown())
            else:
                shutdown = asyncio.create_task(lifecycle.shutdown())
            try:
                await asyncio.wait_for(draining.wait(), 5)
                assert not task.done()
                denied = await client.get("/api/v1/reports", headers=SAME_ORIGIN)
                assert denied.status_code == 503 and not shutdown.done()
                assert (
                    "research.close" not in memory.lifecycle
                    and "engines.close" not in memory.lifecycle
                )
            finally:
                release.set()
            if server_cancel:
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                response = await task
                assert response.status_code == 200
            await shutdown
            assert memory.lifecycle.index("research.close") < memory.lifecycle.index(
                "engines.close"
            )
            assert memory.active == 0

    asyncio.run(run())
