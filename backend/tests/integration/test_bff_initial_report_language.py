"""Initial language completes through the protected route after socket loss."""

from __future__ import annotations

import asyncio
from collections.abc import MutableMapping
from dataclasses import replace
from functools import partial
from threading import Event
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Request

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    PreparedDirectReport,
)
from game_market_intel.api.bff_report_languages import LanguageSelection
from game_market_intel.api.bff_report_translation import _translation
from game_market_intel.api.bff_research_http_common import _authorization, _metadata
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_dispatch_scope import (
    mark_model_dispatched,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import DirectMemory
    from test_bff_direct_research_runtime import SyntheticModel, SyntheticSources
    from test_bff_report_history_api import ORIGIN, SAME_ORIGIN, signed_in
    from test_bff_report_history_api import key as key
    from test_bff_report_language_versions import LanguageMemory
    from test_bff_report_translation import declared_report as declared_report
    from test_report_language_generation import runtime as joint_runtime
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_direct_research_api import DirectMemory
    from tests.integration.test_bff_report_history_api import (
        ORIGIN,
        SAME_ORIGIN,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.integration.test_bff_report_language_versions import LanguageMemory
    from tests.integration.test_bff_report_translation import (
        declared_report as declared_report,
    )
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
    )
    from tests.unit.test_report_language_generation import runtime as joint_runtime

PATH = "/api/v1/research-reports/available-sources"


class InitialLanguageMemory(DirectMemory, LanguageMemory):
    """Real auth/publication with existing explicit synthetic model/storage seams."""


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    "scenario", ["disconnect", "language_failure", "logout", "rotate", "save_failure"]
)
def test_initial_language_is_owned_by_generation(
    key: rsa.RSAPrivateKey,
    declared_report: JointReportExport,
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage,
    scenario: str,
) -> None:
    async def run() -> None:
        memory = InitialLanguageMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        app = memory.direct_app(provider, sources, model)
        generated, disconnected, release = (
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
        )
        adapter, _ = joint_runtime(declared_report)
        if scenario == "language_failure":
            memory.languages.fail = True
        if scenario == "save_failure":
            memory.publication_error = RuntimeError("synthetic publication failure")
        generations = 0

        async def generate(
            runtime: BffDirectResearchRuntime, *args: Any, **kwargs: Any
        ) -> PreparedDirectReport:
            nonlocal generations
            generations += 1
            # Synthetic paid dispatch only; real provider/network is test-blocked.
            mark_model_dispatched()
            generated.set()
            await release.wait()
            operation = ResearchCostOperation(
                UUID(int=173), kwargs["owner"], model.costs.policy
            )
            prepared = await adapter.prepare(
                operation,
                cast(OpenAIClient, object()),
                "synthetic-model",
                report_language=kwargs["report_language"],
            )
            assert isinstance(prepared, PreparedDirectReport)
            return prepared

        monkeypatch.setattr(BffDirectResearchRuntime, "generate", generate)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                owner, csrf = await signed_in(client, provider)
                assert memory.direct is not None
                headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
                outgoing = client.build_request(
                    "POST",
                    PATH,
                    headers=headers,
                    json={
                        "selection": {
                            "canonical_source": "Steam",
                            "canonical_source_id": "123",
                            "selected_title": "Synthetic fixture selection",
                            "research_object_revision": 1,
                        },
                        "report_language": language,
                    },
                )
                sent = False
                statuses: list[int] = []

                async def receive() -> dict[str, object]:
                    nonlocal sent
                    if not sent:
                        sent = True
                        return {
                            "type": "http.request",
                            "body": outgoing.content,
                            "more_body": False,
                        }
                    await generated.wait()
                    disconnected.set()
                    return {"type": "http.disconnect"}

                async def send(message: MutableMapping[str, Any]) -> None:
                    if message["type"] == "http.response.start":
                        statuses.append(message["status"])

                scope = {
                    "type": "http",
                    "asgi": {"version": "3.0"},
                    "http_version": "1.1",
                    "method": "POST",
                    "scheme": "https",
                    "path": PATH,
                    "raw_path": PATH.encode(),
                    "query_string": b"",
                    "root_path": "",
                    "headers": outgoing.headers.raw,
                }
                task = asyncio.create_task(app(scope, receive, send))
                try:
                    await asyncio.wait_for(disconnected.wait(), 5)
                    assert not task.done()
                    if scenario in ("logout", "rotate"):
                        endpoint = (
                            "/api/v1/auth/logout"
                            if scenario == "logout"
                            else "/api/v1/session/rotate"
                        )
                        changed = await client.post(endpoint, headers=headers, json={})
                        assert changed.status_code == 200
                finally:
                    release.set()
                await asyncio.wait_for(task, 5)
                assert generations == 1
                if scenario in ("logout", "rotate", "save_failure"):
                    assert statuses[0] in (401, 403, 503)
                    assert not memory.saved and not memory.languages.calls
                    assert memory.clients == 0
                    return
                assert statuses == [200]
                assert len(memory.publications) == len(memory.saved) == 1
                identifier = memory.publications[0].report_id
                canonical = memory.saved[(owner, identifier)].report_json_bytes
                assert memory.languages.calls == [(language, "add", None)]
                assert memory.clients == memory.closed == 1
                listing = await client.get("/api/v1/reports", headers=SAME_ORIGIN)
                assert len(listing.json()["data"]["reports"]) == 1
                reopened = await client.get(
                    f"/api/v1/reports/{identifier}/translation?language={language}",
                    headers=SAME_ORIGIN,
                )
                assert reopened.status_code == 200
                data = reopened.json()["data"]
                if scenario == "language_failure":
                    assert data["state"] == "failed_after_settlement"
                    assert data["report"] is None and data["retry_allowed"]
                else:
                    assert data["state"] == "completed"
                    assert data["report"]["presentation"]["language"] == language
                assert memory.saved[(owner, identifier)].report_json_bytes == canonical
                metadata = _metadata(Request(scope), memory.direct, PATH).metadata
                proof = await common.await_worker(
                    partial(_authorization, memory.direct, metadata)
                )
                assert isinstance(proof, SafeAuthenticatedSessionContext)
                for expected, status in (
                    (proof, 200),
                    (replace(proof, session_id=UUID(int=123456)), 401),
                ):
                    repeated = await common.await_worker(
                        partial(
                            _translation,
                            memory.direct.history,
                            metadata,
                            identifier,
                            "execute",
                            None,
                            Event(),
                            LanguageSelection(language),
                            "add",
                            initial_context=expected,
                        )
                    )
                    assert repeated.status_code == status
                # Neither replaying the first stage nor another session may
                # repeat a saved version or retry a settled failure.
                assert memory.languages.calls == [(language, "add", None)]
                assert memory.clients == memory.closed == 1
                assert memory.direct.admission._active["generation"] == 0

    asyncio.run(run())
