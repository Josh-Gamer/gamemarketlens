"""One shared execution attempt, session isolation and truthful paid settlement."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
)

if TYPE_CHECKING:
    from test_itad_saved_parent_acceptance import intent, seed
    from test_itad_saved_parent_acceptance import key as key
    from test_itad_saved_parent_api import ORIGIN, base, boot, bootstrap, login
else:
    from tests.integration.test_itad_saved_parent_acceptance import intent, seed
    from tests.integration.test_itad_saved_parent_acceptance import key as key
    from tests.integration.test_itad_saved_parent_api import (
        ORIGIN,
        base,
        boot,
        bootstrap,
        login,
    )


async def second_session(
    app: Any, provider: Any, *, other: bool = False
) -> dict[str, str]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url=ORIGIN
    ) as auth:
        response = await login(
            auth,
            provider,
            path="sign-up" if other else "sign-in",
            subject="synthetic-b" if other else "synthetic-a",
            email="synthetic-b@example.test" if other else "synthetic-a@example.test",
        )
        assert response.status_code == 303
        current = await bootstrap(auth)
        return {
            **base.SAME_ORIGIN,
            "X-GMI-CSRF": current["csrf_token"],
            "Cookie": "; ".join(f"{k}={v}" for k, v in auth.cookies.items()),
        }


def test_two_sessions_compete_and_losing_intent_cannot_spend_later(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, owner, gate, fixture, model, probe, app, provider = values
            entry_now = [100.0]
            assert memory.direct is not None
            memory.direct.admission._clock = lambda: entry_now[0]
            root = parent.report.report_id
            first = await intent(client, root)
            headers = await second_session(app, provider)
            wrong_session = await client.post(base.RUN, headers=headers, json=first)
            assert wrong_session.status_code == 409
            other = await second_session(app, provider, other=True)
            denied = await client.post(
                base.CREATE.replace("{report_id}", root), headers=other, json={}
            )
            assert denied.status_code != 200
            assert not fixture.requests and not probe.calls
            response = await client.post(
                base.CREATE.replace("{report_id}", root), headers=headers, json={}
            )
            assert response.status_code == 200, response.text
            second = {
                "regeneration_intent_id": response.json()["data"][
                    "regeneration_intent_id"
                ]
            }
            results = await asyncio.gather(
                client.post(base.RUN, json=first),
                client.post(base.RUN, headers=headers, json=second),
            )
            assert sorted(r.status_code for r in results) in ([200, 409], [200, 429])
            assert probe.calls.count("reserve") == 1 and len(model.requests) == 2
            assert len(fixture.requests) == 3 and len(memory.saved) == 2
            assert memory.saved[(owner, root)] == parent and not gate._parents
            # Let only the entry-rate window expire, not the intent/session clocks.
            # The consumed permission must still reject both issued intents.
            entry_now[0] += 60.0
            for body, selected_headers in (
                (first, dict(client.headers)),
                (second, headers),
            ):
                denied = await client.post(
                    base.RUN, headers=selected_headers, json=body
                )
                assert denied.status_code == 409
            assert probe.calls.count("reserve") == 1 and len(model.requests) == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "point,status,durable",
    [
        ("none", "saved", True),
        ("operation", "save_unavailable", False),
        ("commit", "commit_uncertain", False),
        ("commit_after", "commit_uncertain", True),
        ("close", "committed_response_unavailable", True),
        ("late_full", "conflict", False),
    ],
)
def test_all_history_capture_outcomes_preserve_cost_and_single_attempt(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    point: str,
    status: str,
    durable: bool,
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, owner, _, fixture, model, probe = values[:6]
            root = parent.report.report_id
            body = await intent(client, root)
            if point == "late_full":
                memory.publication_error = AutomaticReportCapacityFullError()
            elif point != "none":
                memory.fault = ("report_publish", point)
            response = await client.post(base.RUN, json=body)
            if point == "operation":
                assert response.status_code == 503, response.text
                assert response.json()["data"] is None
                assert (
                    response.json()["errors"][0]["code"] == "report_result_unavailable"
                )
            else:
                assert response.status_code == 200, response.text
                capture = response.json()["data"]["history_capture"]
                assert capture["status"] == status
            assert len(memory.saved) == 1 + int(durable)
            assert memory.saved[(owner, root)] == parent
            assert probe.calls.count("settle") == 2
            assert probe.calls[-2:] == ["close", "commit"]
            assert len(model.requests) == 2 and len(fixture.requests) == 3
            assert (await client.post(base.RUN, json=body)).status_code == 409
            denied = await client.post(
                base.CREATE.replace("{report_id}", root), json={}
            )
            assert denied.status_code == 409
            assert probe.calls.count("reserve") == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault",
    [
        "intent_expiry",
        "revoke_before",
        "revoke_during",
        "window_during",
        "unknown_usage",
    ],
)
def test_session_time_and_usage_failures_do_not_restore_or_release_private_results(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, _, _, fixture, model, probe = values[:6]
            body = await intent(client, parent.report.report_id)
            row = list(memory.rows.values())[-1]
            if fault == "intent_expiry":
                memory.monotonic += 601
                memory.now += timedelta(seconds=601)
            elif fault == "revoke_before":
                row.projection = replace(row.projection, revoked_at=memory.now)
            elif fault == "revoke_during":
                model.on_call = lambda: setattr(
                    row, "projection", replace(row.projection, revoked_at=memory.now)
                )
            elif fault == "window_during":
                model.on_call = lambda: setattr(
                    memory, "now", memory.now + timedelta(hours=1)
                )
            else:
                original = model.create

                def unknown(**kwargs: Any) -> dict[str, Any]:
                    result: dict[str, Any] = original(**kwargs)
                    result["usage"] = None
                    return result

                monkeypatch.setattr(model, "create", unknown)
            response = await client.post(base.RUN, json=body)
            assert response.status_code in (401, 409, 503), response.text
            assert response.json()["data"] is None and len(memory.saved) == 1
            before = list(probe.calls), len(model.requests), len(fixture.requests)
            assert (await client.post(base.RUN, json=body)).status_code != 200
            assert before == (
                list(probe.calls),
                len(model.requests),
                len(fixture.requests),
            )
            if fault in ("intent_expiry", "revoke_before"):
                assert not probe.calls and not fixture.requests
            else:
                assert probe.calls[-2:] == ["close", "commit"]
                expected = {"unknown_usage": 0, "window_during": 1}
                assert probe.calls.count("settle") == expected.get(fault, 2)

    asyncio.run(run())


def test_cancellation_after_dispatch_consumes_permission_and_settles_known_usage(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, _, _, fixture, model, probe = values[:6]
            body = await intent(client, parent.report.report_id)
            reached, release = asyncio.Event(), Event()
            loop = asyncio.get_running_loop()

            def block() -> None:
                base.assert_closed(memory)
                loop.call_soon_threadsafe(reached.set)
                assert release.wait(10)

            model.on_call = block
            task = asyncio.create_task(client.post(base.RUN, json=body))
            try:
                await asyncio.wait_for(reached.wait(), 5)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
                assert "close" not in probe.calls
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert (
                memory.continuation is not None
                and memory.continuation._saved_parent_consumed
            )
            # The owned synchronous analysis drains both model stages before
            # cancellation returns; every known dispatch must settle.
            assert len(model.requests) == probe.calls.count("dispatch") == 2
            assert probe.calls.count("settle") == 2
            assert probe.calls[-2:] == ["close", "commit"]
            assert len(memory.saved) == 1 and len(fixture.requests) == 3
            denied = await client.post(
                base.CREATE.replace("{report_id}", parent.report.report_id), json={}
            )
            assert denied.status_code == 409

    asyncio.run(run())
