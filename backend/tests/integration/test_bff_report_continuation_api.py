"""Real seven-family HTTP pipelines with synthetic providers and owned UoW seams."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from game_market_intel.api.bff_direct_research_models import DirectFamily
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    build_direct_research_runtime,
)
from game_market_intel.api.bff_report_app import create_report_bff_app
from game_market_intel.api.bff_report_continuation_http import CONTINUATION_OPERATIONS
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
    build_report_continuation_runtime,
)
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.research_reports.report_history_validation import (
    parent_snapshot_json,
)
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_METHOD,
    CAPTURE_PROTOCOL,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.report_history_ports import (
    AutomaticReportPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    OwnedAutomaticReportPublicationResult,
    PreparedAutomaticReportPublication,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport as ProtocolTransport
    from test_bff_auth_api import config
    from test_bff_direct_research_api import PATHS as PATHS
    from test_bff_direct_research_api import DirectMemory, DirectUow
    from test_bff_direct_research_api import assert_closed as assert_closed
    from test_bff_direct_research_runtime import (
        FAMILIES,
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
        selected_request,
    )
    from test_bff_report_history_api import ORIGIN, secure
    from test_bff_report_history_api import SAME_ORIGIN as SAME_ORIGIN
    from test_bff_report_history_api import key as key
    from test_bff_report_history_api import signed_in as signed_in
else:
    from tests.integration.test_bff_direct_research_api import (
        PATHS,
        DirectMemory,
        DirectUow,
        assert_closed,
    )
    from tests.integration.test_bff_report_history_api import (
        ORIGIN,
        SAME_ORIGIN,
        ProtocolTransport,
        config,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        FAMILIES,
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
        selected_request,
    )

STORE, FEEDBACK, CREATE, RUN, REGEN_STORE, REGEN_FEEDBACK = (
    path for _, path in CONTINUATION_OPERATIONS
)


class ContinuationMemory(DirectMemory):
    def __init__(self) -> None:
        super().__init__()
        self.continuation: BffReportContinuationRuntime | None = None

    def report_factory(self, owner: UUID) -> AutomaticReportPersistenceUnitOfWork:
        self.uow_count += 1
        return cast(
            AutomaticReportPersistenceUnitOfWork,
            ContinuationUow(self, self.uow_count, "reports", owner),
        )

    def continuation_app(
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
            self.direct = build_direct_research_runtime(
                history, **research_dependencies(sources, model)
            )
            self.lifecycle.append("research.enter")
            try:
                yield self.direct
            finally:
                assert self.active == 0
                await self.direct.aclose()
                self.lifecycle.append("research.close")

        @asynccontextmanager
        async def continuation_resources(
            direct: BffDirectResearchRuntime,
        ) -> AsyncIterator[BffReportContinuationRuntime]:
            self.continuation = build_report_continuation_runtime(
                direct,
                monotonic_clock=lambda: self.monotonic,
                utc_clock=lambda: self.now,
            )
            self.lifecycle.append("continuation.enter")
            try:
                yield self.continuation
            finally:
                assert self.active == 0
                await self.continuation.aclose()
                self.lifecycle.append("continuation.close")

        return create_report_bff_app(
            config(),
            runtime_factory=history_resources,
            research_runtime_factory=research_resources,
            continuation_runtime_factory=continuation_resources,
        )


class ContinuationUow(DirectUow):
    def stage_publication(
        self, prepared: PreparedAutomaticReportPublication, saved_at: datetime
    ) -> OwnedAutomaticReportPublicationResult:
        outcome = super().stage_publication(prepared, saved_at)
        if prepared.parent_report_id is None:
            return outcome
        pending = self.pending_report
        assert pending is not None
        owner = pending.report.owner_user_id
        parent = self.memory.saved.get((owner, prepared.parent_report_id))
        if parent is None or (owner, prepared.parent_report_id) in self.memory.retired:
            raise PersistenceConflictError()
        assert parent.scope_sha256 == prepared.scope_sha256
        assert (
            parent.regeneration_descriptor_json == prepared.regeneration_descriptor_json
        )
        summary = replace(
            pending.report,
            root_report_id=parent.report.root_report_id,
            parent_report_id=parent.report.report_id,
            generation_number=parent.report.generation_number + 1,
        )
        self.pending_report = replace(
            pending,
            report=summary,
            refinement_kind="rerun_same_scope",
            parent_snapshot_json=parent_snapshot_json(parent),
        )
        return OwnedAutomaticReportPublicationResult("created", summary, None)


@asynccontextmanager
async def continuation_client(
    memory: ContinuationMemory,
    provider: ProtocolTransport,
    sources: SyntheticSources,
    model: SyntheticModel,
) -> AsyncIterator[httpx.AsyncClient]:
    app = memory.continuation_app(provider, sources, model)
    failure: Exception | None = None
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as client:
            try:
                yield client
            except Exception as error:
                failure = error
    if failure is not None:
        raise failure


def submit_body(issue: dict[str, Any], sources: SyntheticSources) -> dict[str, Any]:
    return dict(
        selected_request("steam"),
        handoff_stage="submit",
        **{
            name: issue[name]
            for name in ("pairing_id", "pairing_token", "bridge_nonce")
        },
        capture_method=CAPTURE_METHOD,
        capture_protocol=CAPTURE_PROTOCOL,
        page_url="https://store.steampowered.com/app/1145360/",
        page_html=sources.steam_html.replace("<!doctype html>", "<!DOCTYPE html>"),
    )


async def initial_browser(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    sources: SyntheticSources,
    family: DirectFamily,
) -> httpx.Response:
    path = STORE if family == "steam" else FEEDBACK
    begin = dict(selected_request(family), handoff_stage="begin")
    unavailable = await client.post(path, headers=headers, json=begin)
    assert unavailable.status_code == 409
    sources.age_gate = True
    gated = await client.post(
        PATHS[family], headers=headers, json=selected_request(family)
    )
    assert gated.status_code == 409, gated.text
    assert "continuation" in gated.text.lower()
    paired = await client.post(path, headers=headers, json=begin)
    assert paired.status_code == 200, paired.text
    return await client.post(
        path, headers=headers, json=submit_body(paired.json()["data"], sources)
    )


@pytest.mark.parametrize("family", FAMILIES)
def test_five_direct_same_scope_regeneration(
    key: rsa.RSAPrivateKey, family: DirectFamily
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        sources.on_source = lambda: assert_closed(memory)
        model.on_call = lambda: assert_closed(memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            initial = await client.post(
                PATHS[family], headers=headers, json=selected_request(family)
            )
            assert initial.status_code == 200, initial.text
            parent_id = initial.json()["data"]["history_capture"]["report_id"]
            intent = await client.post(
                CREATE.replace("{report_id}", parent_id), headers=headers, json={}
            )
            assert intent.status_code == 200, intent.text
            secure(intent)
            assert (
                "regeneration_descriptor" not in intent.text
                and str(owner) not in intent.text
            )
            body = {
                "regeneration_intent_id": intent.json()["data"][
                    "regeneration_intent_id"
                ]
            }
            child = await client.post(RUN, headers=headers, json=body)
            assert child.status_code == 200, child.text
            secure(child)
            child_id = child.json()["data"]["history_capture"]["report_id"]
            stored = memory.saved[(owner, child_id)]
            parent = memory.saved[(owner, parent_id)]
            assert child_id != parent_id and stored.report.parent_report_id == parent_id
            assert (
                stored.report.root_report_id == parent_id
                and stored.report.generation_number == 1
            )
            assert (
                stored.regeneration_descriptor_json
                == parent.regeneration_descriptor_json
            )
            assert (
                stored.scope_sha256 == parent.scope_sha256
                and stored.refinement_kind == "rerun_same_scope"
            )
            assert stored.refinement_note is None
            assert model.calls == ["extraction", "selection"] * 2
            repeated = await client.post(RUN, headers=headers, json=body)
            assert repeated.status_code == 409 and len(memory.publications) == 2
            detail = await client.get(
                f"/api/v1/reports/{child_id}", headers=SAME_ORIGIN
            )
            assert detail.status_code == 200, detail.text
            for kind, expected in (
                ("markdown", stored.report_markdown_bytes),
                ("json", stored.report_json_bytes),
            ):
                artifact = detail.json()["data"]["artifacts"][kind]
                download = await client.get(
                    artifact["download_path"], headers=SAME_ORIGIN
                )
                assert download.content == expected
        assert memory.lifecycle.index("continuation.close") < memory.lifecycle.index(
            "research.close"
        )
        assert memory.lifecycle.index("research.close") < memory.lifecycle.index(
            "engines.close"
        )

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["steam", "direct_regeneration"])
def test_dispatched_commit_settles_before_cancellation_releases_admission(
    key: rsa.RSAPrivateKey,
    mode: str,
) -> None:
    from threading import Event

    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        loop = asyncio.get_running_loop()
        started, release = asyncio.Event(), Event()
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            if mode == "steam":
                body, path = (
                    await begin_browser(client, headers, sources, "steam"),
                    STORE,
                )
            else:
                _, body = await direct_intent(client, headers)
                path = RUN
            before = len(memory.saved)

            def block_commit() -> None:
                loop.call_soon_threadsafe(started.set)
                assert release.wait(10)

            memory.commit_hook = block_commit
            task = asyncio.create_task(client.post(path, headers=headers, json=body))
            try:
                await asyncio.wait_for(started.wait(), 5)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
                assert (
                    memory.direct is not None
                    and memory.direct.admission._active["generation"] == 1
                )
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert len(memory.saved) == before + 1 and memory.active == 0
            attempts = len(memory.publications)
            replay = await client.post(path, headers=headers, json=body)
            assert replay.status_code == 409 and len(memory.publications) == attempts
            assert memory.direct.admission._active["generation"] == 0

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["steam", "direct_regeneration"])
def test_continuation_response_assembly_failure_preserves_single_durable_publication(
    key: rsa.RSAPrivateKey,
    mode: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.api import bff_research_http_common

    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            if mode == "steam":
                body, path = (
                    await begin_browser(client, headers, sources, "steam"),
                    STORE,
                )
            else:
                _, body = await direct_intent(client, headers)
                path = RUN
            before = len(memory.saved), len(model.calls)

            def fail(*args: Any, **kwargs: Any) -> Any:
                raise ValueError("private response material")

            monkeypatch.setattr(bff_research_http_common, "capture_envelope", fail)
            response = await client.post(path, headers=headers, json=body)
            assert response.status_code == 503
            assert (
                response.json()["errors"][0]["code"]
                == "report_publication_response_unavailable"
            )
            assert "private" not in response.text and response.json()["data"] is None
            assert (
                len(memory.saved) == before[0] + 1 and len(model.calls) == before[1] + 2
            )
            attempts = len(memory.publications)
            replay = await client.post(path, headers=headers, json=body)
            assert replay.status_code == 409 and len(memory.publications) == attempts

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["steam", "direct_regeneration"])
def test_continuation_transport_send_failure_never_reopens_or_republishes(
    key: rsa.RSAPrivateKey,
    mode: str,
) -> None:
    from collections.abc import MutableMapping

    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            if mode == "steam":
                body, path = (
                    await begin_browser(client, headers, sources, "steam"),
                    STORE,
                )
            else:
                _, body = await direct_intent(client, headers)
                path = RUN
            before = len(memory.saved), len(model.calls)
            outgoing = client.build_request("POST", path, headers=headers, json=body)
            sent_body, starts = False, 0

            async def receive() -> dict[str, Any]:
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
                    raise OSError("Synthetic disconnected transport")

            scope = {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "https",
                "path": path,
                "raw_path": path.encode(),
                "query_string": b"",
                "root_path": "",
                "headers": outgoing.headers.raw,
            }
            transport = cast(httpx.ASGITransport, client._transport)
            with pytest.raises(OSError, match="Synthetic disconnected"):
                await transport.app(scope, receive, send)
            assert starts == 1 and memory.active == 0
            assert (
                len(memory.saved) == before[0] + 1 and len(model.calls) == before[1] + 2
            )
            attempts = len(memory.publications)
            replay = await client.post(path, headers=headers, json=body)
            assert replay.status_code == 409 and len(memory.publications) == attempts

    asyncio.run(run())


async def begin_browser(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    sources: SyntheticSources,
    family: DirectFamily,
) -> dict[str, Any]:
    sources.age_gate = True
    gated = await client.post(
        PATHS[family], headers=headers, json=selected_request(family)
    )
    assert gated.status_code == 409, gated.text
    path = STORE if family == "steam" else FEEDBACK
    paired = await client.post(
        path,
        headers=headers,
        json=dict(selected_request(family), handoff_stage="begin"),
    )
    assert paired.status_code == 200, paired.text
    return submit_body(paired.json()["data"], sources)


@pytest.mark.parametrize("family", ["steam", "feedback"])
@pytest.mark.parametrize(
    "case", ["wrong_url", "title", "script", "age_gate", "revision", "page_limit"]
)
def test_browser_rejection_cost_and_token_disposition(
    key: rsa.RSAPrivateKey,
    family: DirectFamily,
    case: str,
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            original = await begin_browser(client, headers, sources, family)
            body = dict(original)
            expected = 409
            if case == "wrong_url":
                body["page_url"] = "https://store.steampowered.com/app/999/"
            elif case == "title":
                body["page_html"] = body["page_html"].replace(
                    "Synthetic Quest", "Wrong Title"
                )
            elif case == "script":
                body["page_html"] = body["page_html"].replace(
                    "</body>", "<script>private()</script></body>"
                )
            elif case == "age_gate":
                body["page_html"] = body["page_html"].replace(
                    "</body>", '<form id="agecheck_form"></form></body>'
                )
            elif case == "revision":
                body["research_object_revision"] += 1
            else:
                body["page_html"] = "x" * 32769
                expected = 400
            before = list(sources.calls)
            path = STORE if family == "steam" else FEEDBACK
            rejected = await client.post(path, headers=headers, json=body)
            assert rejected.status_code == expected, rejected.text
            assert (
                sources.calls == before and not model.calls and not memory.publications
            )
            secure(rejected)
            later = await client.post(path, headers=headers, json=original)
            assert later.status_code == (
                200 if case in ("revision", "page_limit") else 409
            ), later.text
            if case not in ("revision", "page_limit"):
                assert not model.calls and not memory.publications

    asyncio.run(run())


@pytest.mark.parametrize("case", ["success", "fake_error", "completion_revoked"])
def test_only_real_age_gate_and_same_completion_session_retain_eligibility(
    key: rsa.RSAPrivateKey,
    case: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            expected = 200
            if case == "fake_error":

                async def fabricated(*args: Any, **kwargs: Any) -> Any:
                    raise RuntimeError("source_age_gate_required")

                monkeypatch.setattr(BffDirectResearchRuntime, "generate", fabricated)
                expected = 503
            elif case == "completion_revoked":
                sources.age_gate = True
                row = next(iter(memory.rows.values()))

                def revoke() -> None:
                    row.projection = replace(row.projection, revoked_at=memory.now)

                sources.on_source = revoke
                expected = 401
            response = await client.post(
                PATHS["steam"], headers=headers, json=selected_request("steam")
            )
            assert response.status_code == expected, response.text
            assert (
                memory.continuation is not None
                and not memory.continuation.registry._records
            )
            if case != "success":
                assert not model.calls and not memory.publications
            begin = await client.post(
                STORE,
                headers=headers,
                json=dict(selected_request("steam"), handoff_stage="begin"),
            )
            assert begin.status_code == (401 if case == "completion_revoked" else 409)

    asyncio.run(run())


async def direct_intent(
    client: httpx.AsyncClient,
    headers: dict[str, str],
) -> tuple[str, dict[str, Any]]:
    parent = await client.post(
        PATHS["igdb"], headers=headers, json=selected_request("igdb")
    )
    assert parent.status_code == 200, parent.text
    parent_id = parent.json()["data"]["history_capture"]["report_id"]
    created = await client.post(
        CREATE.replace("{report_id}", parent_id), headers=headers, json={}
    )
    assert created.status_code == 200, created.text
    return parent_id, {
        "regeneration_intent_id": created.json()["data"]["regeneration_intent_id"]
    }


@pytest.mark.parametrize("mode", ["steam", "feedback", "direct_regeneration"])
@pytest.mark.parametrize("action", ["cancel", "logout", "rotate"])
def test_owned_model_completion_and_shared_generation_admission(
    key: rsa.RSAPrivateKey,
    mode: str,
    action: str,
) -> None:
    from threading import Event

    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        loop = asyncio.get_running_loop()
        started, release = asyncio.Event(), Event()
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            if mode == "direct_regeneration":
                _, body = await direct_intent(client, headers)
                path = RUN
            else:
                body = await begin_browser(
                    client, headers, sources, cast(DirectFamily, mode)
                )
                path = STORE if mode == "steam" else FEEDBACK
            before_models, before_publications = (
                len(model.calls),
                len(memory.publications),
            )

            def blocked_model() -> None:
                loop.call_soon_threadsafe(started.set)
                assert release.wait(10)

            model.on_call = blocked_model
            task = asyncio.create_task(client.post(path, headers=headers, json=body))
            try:
                await asyncio.wait_for(started.wait(), 5)
                assert memory.active == 0 and not task.done()
                duplicate = await client.post(path, headers=headers, json=body)
                assert duplicate.status_code == 409
                assert (
                    duplicate.json()["errors"][0]["code"]
                    == "research_entry_account_busy"
                )
                other_family = await client.post(
                    PATHS["wikidata"],
                    headers=headers,
                    json=selected_request("wikidata"),
                )
                assert other_family.status_code == 409
                assert (
                    other_family.json()["errors"][0]["code"]
                    == "research_entry_account_busy"
                )
                history = await asyncio.wait_for(
                    client.get("/api/v1/reports", headers=SAME_ORIGIN), 3
                )
                assert history.status_code == 200
                if action == "cancel":
                    task.cancel()
                    await asyncio.sleep(0)
                    assert not task.done()
                else:
                    changed = await client.post(
                        "/api/v1/auth/logout"
                        if action == "logout"
                        else "/api/v1/session/rotate",
                        headers=headers,
                        json={},
                    )
                    assert changed.status_code == 200
                assert (
                    memory.direct is not None
                    and memory.direct.admission._active["generation"] == 1
                )
            finally:
                release.set()
            if action == "cancel":
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                response = await task
                assert response.status_code in (401, 403), response.text
            assert len(memory.publications) == before_publications
            assert len(model.calls) == before_models + 2
            assert memory.continuation is not None
            assert all(
                flow.state == "terminal"
                for flow in memory.continuation.registry._records
            )
            assert memory.direct.admission._active["generation"] == 0

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["steam", "direct_regeneration"])
def test_source_cancellation_consumes_claim_without_model_or_capture(
    key: rsa.RSAPrivateKey,
    mode: str,
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            if mode == "steam":
                body = await begin_browser(client, headers, sources, "steam")
                path = STORE
            else:
                _, body = await direct_intent(client, headers)
                path = RUN
            before = len(model.calls), len(memory.publications)
            sources.source_wait = asyncio.Event()
            sources.source_started = asyncio.Event()
            task = asyncio.create_task(client.post(path, headers=headers, json=body))
            await asyncio.wait_for(sources.source_started.wait(), 5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert (
                sources.source_cleaned
                and (len(model.calls), len(memory.publications)) == before
            )
            replay = await client.post(path, headers=headers, json=body)
            assert replay.status_code == 409

    asyncio.run(run())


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
def test_browser_capture_failures_are_terminal_without_retry(
    key: rsa.RSAPrivateKey,
    point: str,
    status: str,
    durable: bool,
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            body = await begin_browser(client, headers, sources, "steam")
            if point == "conflict":
                memory.publication_error = PersistenceConflictError()
            else:
                memory.fault = ("report_publish", point)
            response = await client.post(STORE, headers=headers, json=body)
            if point == "operation":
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
            assert sum(call[0] == "report_publish" for call in memory.report_calls) == 1
            assert model.calls == ["extraction", "selection"]
            memory.fault = None
            replay = await client.post(STORE, headers=headers, json=body)
            assert replay.status_code == 409
            assert sum(call[0] == "report_publish" for call in memory.report_calls) == 1

    asyncio.run(run())


@pytest.mark.parametrize("family", ["steam", "feedback"])
def test_browser_initial_and_same_family_child(
    key: rsa.RSAPrivateKey, family: DirectFamily
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        sources.on_source = lambda: assert_closed(memory)
        model.on_call = lambda: assert_closed(memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            # This scenario covers several deliberately invalid submissions as
            # well as two valid reports, not a same-minute burst. Move only the
            # admission clock between phases; retain every security assertion.
            assert memory.direct is not None
            entry_now = [100.0]
            memory.direct.admission._clock = lambda: entry_now[0]
            response = await initial_browser(client, headers, sources, family)
            assert response.status_code == 200, response.text
            entry_now[0] += 60.0
            data = response.json()["data"]
            assert data["history_capture"]["status"] == "saved"
            parent_id = data["history_capture"]["report_id"]
            parent = memory.saved[(owner, parent_id)]
            assert data["result"]["source_handoff"]["method"] == CAPTURE_METHOD
            create = await client.post(
                CREATE.replace("{report_id}", parent_id), headers=headers, json={}
            )
            assert create.status_code == 200, create.text
            intent_id = create.json()["data"]["regeneration_intent_id"]
            wrong = await client.post(
                RUN, headers=headers, json={"regeneration_intent_id": intent_id}
            )
            assert wrong.status_code == 409
            path = REGEN_STORE if family == "steam" else REGEN_FEEDBACK
            paired = await client.post(
                path,
                headers=headers,
                json={"handoff_stage": "begin", "regeneration_intent_id": intent_id},
            )
            assert paired.status_code == 200, paired.text
            body = submit_body(paired.json()["data"], sources)
            wrong = await client.post(
                STORE if family == "steam" else FEEDBACK, headers=headers, json=body
            )
            assert wrong.status_code == 409
            child = await client.post(path, headers=headers, json=body)
            assert child.status_code == 200, child.text
            child_id = child.json()["data"]["history_capture"]["report_id"]
            stored = memory.saved[(owner, child_id)]
            assert stored.report.operation == parent.report.operation
            assert (
                stored.report.parent_report_id == parent_id
                and stored.scope_sha256 == parent.scope_sha256
            )
            assert (
                stored.regeneration_descriptor_json
                == parent.regeneration_descriptor_json
            )
            assert model.calls == ["extraction", "selection"] * 2
            assert sources.calls.count("steam") == 1
            assert "PRIVATE-REVIEW" not in child.text
            assert (
                json.loads(stored.report_json_bytes)
                == child.json()["data"]["result"]["json_export"]
            )
            entry_now[0] += 60.0
            replay = await client.post(path, headers=headers, json=body)
            assert replay.status_code == 409 and len(memory.publications) == 2

    asyncio.run(run())
