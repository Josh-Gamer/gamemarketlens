"""An observed socket loss cannot discard an already-paid, authorized report."""

from __future__ import annotations

import asyncio
from collections.abc import MutableMapping
from threading import Event
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import PATHS, DirectMemory
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from test_bff_report_history_api import ORIGIN, SAME_ORIGIN, signed_in
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_direct_research_api import PATHS, DirectMemory
    from tests.integration.test_bff_report_history_api import (
        ORIGIN,
        SAME_ORIGIN,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )


@pytest.mark.parametrize("action", ["disconnect", "logout", "rotate"])
def test_socket_loss_after_dispatch_preserves_save_and_reopen_with_auth_guard(
    key: rsa.RSAPrivateKey, action: str
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        app = memory.direct_app(provider, sources, model)
        loop = asyncio.get_running_loop()
        started, disconnected, release = asyncio.Event(), asyncio.Event(), Event()

        def block_model() -> None:
            loop.call_soon_threadsafe(started.set)
            assert release.wait(10)

        model.on_call = block_model
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                owner, csrf = await signed_in(client, provider)
                headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
                outgoing = client.build_request(
                    "POST",
                    PATHS["igdb"],
                    headers=headers,
                    json=selected_request("igdb"),
                )
                sent_body = False
                statuses: list[int] = []

                async def receive() -> dict[str, object]:
                    nonlocal sent_body
                    if not sent_body:
                        sent_body = True
                        return {
                            "type": "http.request",
                            "body": outgoing.content,
                            "more_body": False,
                        }
                    await started.wait()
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
                    "path": PATHS["igdb"],
                    "raw_path": PATHS["igdb"].encode(),
                    "query_string": b"",
                    "root_path": "",
                    "headers": outgoing.headers.raw,
                }
                task = asyncio.create_task(app(scope, receive, send))
                try:
                    await asyncio.wait_for(disconnected.wait(), 5)
                    await asyncio.sleep(0)
                    assert not task.done()
                    if action != "disconnect":
                        endpoint = (
                            "/api/v1/auth/logout"
                            if action == "logout"
                            else "/api/v1/session/rotate"
                        )
                        changed = await client.post(endpoint, headers=headers, json={})
                        assert changed.status_code == 200
                finally:
                    release.set()
                await asyncio.wait_for(task, 5)
                assert model.calls == ["extraction", "selection"]
                assert model.costs.held == 0 and model.costs.spent > 0
                assert memory.active == 0
                assert memory.direct is not None
                assert memory.direct.admission._active["generation"] == 0
                if action != "disconnect":
                    assert statuses[0] in (401, 403)
                    assert not memory.publications and not memory.saved
                    return
                assert statuses == [200]
                assert len(memory.publications) == len(memory.saved) == 1
                identifier = memory.publications[0].report_id
                assert (owner, identifier) in memory.saved
                listing = await client.get("/api/v1/reports", headers=SAME_ORIGIN)
                assert listing.status_code == 200
                assert len(listing.json()["data"]["reports"]) == 1
                reopened = await client.get(
                    f"/api/v1/reports/{identifier}", headers=SAME_ORIGIN
                )
                assert reopened.status_code == 200
                assert identifier in reopened.text
                assert model.calls == ["extraction", "selection"]

    asyncio.run(run())
