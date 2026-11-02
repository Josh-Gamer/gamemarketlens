from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.types import Message, Scope

from game_market_intel.authentication.current_session import CurrentSessionService
from game_market_intel.authentication.mutation_guard import SessionMutationGuard

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        COOKIE,
        ORIGIN,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        COOKIE,
        ORIGIN,
        REPORT,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key

BASE_HEADERS = [
    (b"host", b"app.example.test"),
    (b"origin", ORIGIN.encode()),
    (b"sec-fetch-site", b"same-origin"),
]


async def raw(
    app: Any,
    *,
    method: str = "GET",
    path: str = BASE,
    headers: list[tuple[bytes, bytes]] | None = None,
    body: bytes = b"",
    **extra: Any,
) -> tuple[int, dict[bytes, bytes], bytes]:
    messages: list[Message] = []
    scope: Scope = dict(
        type="http",
        asgi={"version": "3.0"},
        http_version="1.1",
        scheme="https",
        method=method,
        path=path,
        raw_path=path.encode(),
        query_string=b"",
        root_path="",
        headers=BASE_HEADERS if headers is None else headers,
        server=("app.example.test", 443),
        client=("127.0.0.1", 1),
    )
    scope.update(extra)

    async def receive() -> Message:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: Message) -> None:
        messages.append(message)

    await app(scope, receive, send)
    start = next(m for m in messages if m["type"] == "http.response.start")
    return (
        start["status"],
        dict(start["headers"]),
        b"".join(
            m.get("body", b"") for m in messages if m["type"] == "http.response.body"
        ),
    )


@pytest.mark.parametrize(
    "changes,status",
    [
        ({"query_string": b"owner_id=ignored"}, 400),
        ({"scheme": "http"}, 400),
        ({"headers": BASE_HEADERS + [(b"authorization", b"Bearer injected")]}, 400),
        ({"headers": BASE_HEADERS + [(b"range", b"bytes=0-1")]}, 400),
        ({"headers": BASE_HEADERS + [(b"if-none-match", b"*")]}, 400),
        ({"headers": BASE_HEADERS + [(b"if-range", b"*")]}, 400),
        ({"headers": BASE_HEADERS + [(b"if-match", b"*")]}, 400),
        ({"headers": BASE_HEADERS + [(b"if-modified-since", b"today")]}, 400),
        ({"headers": BASE_HEADERS + [(b"if-unmodified-since", b"today")]}, 400),
        ({"headers": BASE_HEADERS + [(b"host", b"app.example.test")]}, 400),
        ({"headers": [(b"host", b"wrong.test")] + BASE_HEADERS[1:]}, 400),
        (
            {
                "headers": BASE_HEADERS[:1]
                + [(b"origin", b"https://evil.test"), BASE_HEADERS[2]]
            },
            403,
        ),
        ({"headers": BASE_HEADERS[:2]}, 403),
        ({"headers": BASE_HEADERS[:1] + [BASE_HEADERS[2]]}, 403),
        ({"headers": BASE_HEADERS + [(b"content-type", b"application/json")]}, 400),
        ({"headers": BASE_HEADERS + [(b"content-length", b"01")]}, 400),
        ({"headers": BASE_HEADERS + [(b"content-length", b"1025")]}, 413),
        ({"headers": BASE_HEADERS + [(b"transfer-encoding", b"chunked")]}, 400),
        ({"headers": BASE_HEADERS + [(b"content-encoding", b"gzip")]}, 400),
        ({"headers": BASE_HEADERS + [(b"x-method-override", b"DELETE")]}, 400),
        (
            {
                "headers": BASE_HEADERS
                + [(b"cookie", b"__Host-gmi_session=x; __Host-gmi_session=x")]
            },
            400,
        ),
        (
            {
                "headers": BASE_HEADERS
                + [(b"cookie", b"__Host-gmi_oidc_tx=x; __Host-gmi_oidc_tx=x")]
            },
            400,
        ),
        ({"headers": BASE_HEADERS + [(b"cookie", b"a=" + b"x" * 8192)]}, 400),
        ({"headers": BASE_HEADERS + [(b"cookie", b"; ".join([b"a=x"] * 129))]}, 400),
        ({"headers": BASE_HEADERS + [(b"x-extra", b"x" * 32768)]}, 400),
        (
            {"headers": BASE_HEADERS + [(f"x-{i}".encode(), b"x") for i in range(126)]},
            400,
        ),
        ({"body": b"{}"}, 400),
        ({"body": b"x" * 1025}, 413),
        ({"raw_path": b"/api/v1/%72eports"}, 400),
        ({"path": BASE + "/report-ABCDEF012345"}, 400),
        ({"path": BASE + "/report-0123456789ab\n"}, 400),
        ({"path": BASE + "/" + REPORT + "/artifacts/xml"}, 400),
        ({"path": BASE + "/" + REPORT + "/artifacts/JSON"}, 400),
        ({"root_path": "/untrusted"}, 400),
    ],
)
def test_raw_early_rejections_do_no_auth_report_provider_work(
    key: rsa.RSAPrivateKey, changes: dict[str, Any], status: int
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.app_for(provider)
        async with app.router.lifespan_context(app):
            actual, headers, _ = await raw(app, **changes)
            assert actual == status and b"set-cookie" not in headers
            assert not memory.calls and not memory.report_calls and not provider.calls

    asyncio.run(run())


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"null",
        b"[]",
        b"1",
        b'"x"',
        b'{"owner_id":"x"}',
        b'{"x":1,"x":1}',
        b"\xef\xbb\xbf{}",
        b"\xff",
        b"{}x",
    ],
)
def test_delete_strict_empty_body_precedes_auth(
    key: rsa.RSAPrivateKey, body: bytes
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.add(owner)
            before = len(memory.calls)
            response = await client.request(
                "DELETE",
                BASE + "/" + REPORT,
                headers={
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": csrf,
                    "Content-Type": "application/json",
                },
                content=body,
            )
            assert (
                response.status_code == 400
                and len(memory.calls) == before
                and not memory.report_calls
            )

    asyncio.run(run())


@pytest.mark.parametrize(
    "state",
    [
        "missing",
        "invalid",
        "expired",
        "revoked",
        "disabled",
        "deletion_pending",
        "deleted",
        "unavailable",
    ],
)
@pytest.mark.parametrize(
    "suffix",
    [
        "",
        "/" + REPORT,
        "/" + REPORT + "/artifacts/markdown",
        "/" + REPORT + "/artifacts/json",
        "/" + REPORT + "/commercial",
        "delete",
    ],
)
def test_every_operation_reauthenticates_without_artifact_or_existence_leak(
    key: rsa.RSAPrivateKey, state: str, suffix: str
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.add(owner)
            if state == "missing":
                client.cookies.clear()
            elif state == "invalid":
                client.cookies.clear()
                client.cookies.set(COOKIE, "invalid")
            elif state == "unavailable":
                memory.fault = ("pre", "operation")
            else:
                for row in memory.rows.values():
                    changes: dict[str, Any]
                    if state == "expired":
                        changes = {"idle_expires_at": memory.now}
                    elif state == "revoked":
                        changes = {"revoked_at": memory.now}
                    else:
                        changes = {
                            "user_status": state,
                            "user_deleted_at": memory.now
                            if state == "deleted"
                            else None,
                        }
                    row.projection = replace(row.projection, **changes)
            count = len(provider.calls)
            response = (
                await client.request(
                    "DELETE",
                    BASE + "/" + REPORT,
                    headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                    json={},
                )
                if suffix == "delete"
                else await client.get(BASE + suffix, headers=SAME_ORIGIN)
            )
            assert response.status_code == (503 if state == "unavailable" else 401)
            assert bool(response.headers.get("set-cookie")) == (
                state not in ("missing", "unavailable")
            )
            assert not memory.report_calls and len(provider.calls) == count
            assert "markdown" not in response.text and "sha256" not in response.text
            secure(response)

    asyncio.run(run())


def test_one_resolve_or_authorize_and_nonoverlapping_uow_order(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.add(owner)
            counts = {"resolve": 0, "authorize": 0}
            resolve = CurrentSessionService.resolve
            authorize = SessionMutationGuard.authorize

            def tracked_resolve(
                self: CurrentSessionService, *args: Any, **kwargs: Any
            ) -> Any:
                counts["resolve"] += 1
                return resolve(self, *args, **kwargs)

            def tracked_authorize(
                self: SessionMutationGuard, *args: Any, **kwargs: Any
            ) -> Any:
                counts["authorize"] += 1
                return authorize(self, *args, **kwargs)

            monkeypatch.setattr(CurrentSessionService, "resolve", tracked_resolve)
            monkeypatch.setattr(SessionMutationGuard, "authorize", tracked_authorize)
            memory.calls.clear()
            assert (await client.get(BASE, headers=SAME_ORIGIN)).status_code == 200
            assert counts == {"resolve": 1, "authorize": 0}
            assert (
                await client.request(
                    "DELETE",
                    BASE + "/" + REPORT,
                    headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                    json={},
                )
            ).status_code == 200
            assert counts == {"resolve": 1, "authorize": 1}
            active = None
            for identifier, event, _ in memory.calls:
                if event.endswith(".enter"):
                    assert active is None
                    active = identifier
                else:
                    assert active == identifier
                if event.endswith(".close"):
                    active = None
            assert active is None and len(memory.report_calls) == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "path",
    [
        "/api/research-reports/history",
        "/api/projects",
        "/api/custom",
        "/api/v1/reports/publish/run",
        "/api/v1/reports/import/run",
        "/api/v1/seed",
        "/api/v1/debug",
        "/api/research-reports/igdb-game-profile",
        "/api/v1/reports/" + REPORT + "/regeneration-intents",
        "/api/research-reports/regeneration-intents/run",
    ],
)
def test_absent_routes_cannot_reach_local_storage_or_provider(
    key: rsa.RSAPrivateKey, path: str
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.app_for(provider)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                response = await client.post(path, headers=SAME_ORIGIN, json={})
                assert response.status_code == 404
                assert (
                    not memory.calls and not memory.report_calls and not provider.calls
                )

    asyncio.run(run())


@pytest.mark.parametrize(
    "case", ["missing_csrf", "wrong_csrf", "parameter", "wrong_origin"]
)
def test_mutation_metadata_rejects_before_auth(
    key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.add(owner)
            headers = {
                **SAME_ORIGIN,
                "X-GMI-CSRF": csrf,
                "Content-Type": "application/json",
            }
            if case == "missing_csrf":
                del headers["X-GMI-CSRF"]
            elif case == "wrong_csrf":
                headers["X-GMI-CSRF"] = "invalid"
            elif case == "parameter":
                headers["Content-Type"] += "; charset=utf-8"
            else:
                headers["Origin"] = "https://wrong.test"
            before = len(memory.calls), len(provider.calls)
            response = await client.request(
                "DELETE", BASE + "/" + REPORT, headers=headers, content=b"{}"
            )
            assert response.status_code == 403
            assert not response.headers.get("set-cookie")
            assert before == (len(memory.calls), len(provider.calls))
            assert not memory.report_calls

    asyncio.run(run())


@pytest.mark.parametrize("case", ["duplicate", "too_many", "wrong_owner", "bad_hash"])
def test_bad_report_result_is_atomic_private_and_does_not_logout(
    key: rsa.RSAPrivateKey, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    from uuid import UUID

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, _ = await signed_in(client, provider)
            detail = memory.add(owner)
            path = BASE
            if case == "bad_hash":
                memory.saved[owner, REPORT] = replace(detail, json_sha256="0" * 64)
                path += "/" + REPORT + "/artifacts/markdown"
            elif case == "wrong_owner":
                memory.list_result = (
                    replace(detail.report, owner_user_id=UUID(int=1)),
                )
            else:
                memory.list_result = (detail.report,) * (6 if case == "too_many" else 2)
            response = await client.get(path, headers=SAME_ORIGIN)
            assert response.status_code == 503
            assert response.json() == {
                "data": None,
                "warnings": [],
                "errors": [{"code": "service_unavailable"}],
            }
            assert "set-cookie" not in response.headers
            assert memory.active == 0 and len(memory.report_calls) == 1
            assert str(owner) not in response.text + caplog.text
            assert client.cookies[COOKIE] not in response.text + caplog.text
            assert detail.report_markdown_bytes.decode() not in caplog.text
            secure(response)

    asyncio.run(run())


def test_same_origin_referer_whitespace_body_and_untrusted_title(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner)
            memory.saved[owner, REPORT] = replace(
                detail,
                report=replace(detail.report, research_object_title="../../other.html"),
            )
            response = await client.get(
                BASE + "/" + REPORT + "/artifacts/json",
                headers={
                    "Referer": ORIGIN + "/reports",
                    "Sec-Fetch-Site": "same-origin",
                    "X-Forwarded-Host": "wrong.test",
                    "Forwarded": "host=wrong.test",
                },
            )
            assert response.status_code == 200
            assert response.content == detail.report_json_bytes
            assert (
                response.headers["content-disposition"]
                == f'attachment; filename="{REPORT}.json"'
            )
            response = await client.request(
                "DELETE",
                BASE + "/" + REPORT,
                headers={
                    **SAME_ORIGIN,
                    "X-GMI-CSRF": csrf,
                    "Content-Type": "application/json",
                },
                content=b" \r\n { \t } \n",
            )
            assert response.status_code == 200

    asyncio.run(run())


@pytest.mark.parametrize(
    "case,status", [("deadline", 408), ("disconnect", 400), ("framing", 400)]
)
def test_complete_body_deadline_disconnect_and_framing_precede_auth(
    key: rsa.RSAPrivateKey, case: str, status: int
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.app_for(provider)
        messages: list[Message] = []
        scope: Scope = dict(
            type="http",
            asgi={"version": "3.0"},
            http_version="1.1",
            scheme="https",
            method="GET",
            path=BASE,
            raw_path=BASE.encode(),
            query_string=b"",
            root_path="",
            headers=BASE_HEADERS + [(b"content-length", b"0")],
            server=("app.example.test", 443),
            client=("127.0.0.1", 1),
        )

        async def receive() -> Message:
            if case == "deadline":
                await asyncio.Event().wait()
            if case == "disconnect":
                return {"type": "http.disconnect"}
            return {"type": "http.request", "body": b"x", "more_body": False}

        async def send(message: Message) -> None:
            messages.append(message)

        async with app.router.lifespan_context(app):
            await app(scope, receive, send)
        assert messages[0]["status"] == status
        assert not memory.calls and not memory.report_calls and not provider.calls

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["assembly", "send"])
def test_committed_delete_response_failure_never_replays(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    from starlette.responses import Response

    from game_market_intel.api import bff_report_history_http as report_http

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.add(owner)
            if failure == "assembly":

                def broken(*args: Any, **kwargs: Any) -> Any:
                    raise ValueError("synthetic response assembly failure")

                monkeypatch.setattr(report_http, "_response", broken)
            else:
                original = Response.__call__

                async def broken_send(
                    self: Response, scope: Scope, receive: Any, send: Any
                ) -> None:
                    if scope["method"] == "DELETE" and self.status_code == 200:
                        assert memory.active == 0 and (owner, REPORT) in memory.retired
                        raise RuntimeError("synthetic send failure")
                    await original(self, scope, receive, send)

                monkeypatch.setattr(Response, "__call__", broken_send)

            async def delete_request() -> httpx.Response:
                return await client.request(
                    "DELETE",
                    BASE + "/" + REPORT,
                    headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                    json={},
                )

            if failure == "assembly":
                response = await delete_request()
                assert response.status_code == 503
                assert response.json()["errors"] == [
                    {"code": "report_delete_response_unavailable"}
                ]
                assert "set-cookie" not in response.headers
            else:
                with pytest.raises(RuntimeError, match="synthetic send failure"):
                    await delete_request()
            assert (owner, REPORT) in memory.retired
            assert len(memory.report_calls) == 1 and memory.active == 0

    asyncio.run(run())
