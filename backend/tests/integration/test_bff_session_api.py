"""HTTP acceptance with real services and fakes only at persistence boundaries."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from threading import Event, get_ident
from types import TracebackType
from typing import Any, Literal, NoReturn, cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from starlette.types import Message, Scope

from game_market_intel.api import bff_session_http as session_http
from game_market_intel.api.bff_session_app import create_session_bff_app
from game_market_intel.api.bff_session_runtime import (
    BffSessionHttpConfig,
    BffSessionRuntime,
    build_bff_session_runtime,
)
from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    CsrfHmacKeyring,
    SessionHmacKeyring,
)
from game_market_intel.storage.account_records import (
    AuthenticatedApplicationSessionSummary,
    ExternalIdentityRecord,
    UserStatus,
)
from game_market_intel.storage.auth import (
    AllApplicationSessionsRevocationRequest,
    AllApplicationSessionsRevocationResult,
    ApplicationSessionRotationRequest,
    ApplicationSessionRotationResult,
    AuthPersistenceUnitOfWork,
    CurrentApplicationSessionRevocationRequest,
    CurrentApplicationSessionRevocationResult,
    CurrentApplicationSessionTouchRequest,
    CurrentApplicationSessionTouchResult,
    OtherApplicationSessionRevocationRequest,
    OtherApplicationSessionRevocationResult,
)
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthPersistenceUnitOfWork,
)
from game_market_intel.storage.unit_of_work import AuthenticatedPersistenceUnitOfWork

ORIGIN = "https://app.example.test"
NOW = datetime(2026, 9, 10, 12, tzinfo=UTC)
OWNER_A, OWNER_B = UUID(int=800), UUID(int=900)
COOKIE = "__Host-gmi_session"


@dataclass
class _Row:
    digest: bytes
    projection: PreAuthApplicationSessionProjection


class _Memory:
    def __init__(self) -> None:
        self.rows: dict[UUID, _Row] = {}
        self.identities: dict[UUID, tuple[ExternalIdentityRecord, ...]] = {}
        self.calls: list[tuple[int, str, int]] = []
        self.serial = 0
        self.entropy_serial = 0
        self.fault: tuple[str, str] | None = None
        self.now = NOW
        self.codec = ApplicationSessionTokenCodec(
            SessionHmacKeyring(active_key_id="s", active_key_bytes=b"s" * 32),
            entropy=self.entropy,
        )
        self.csrf = CsrfHmacKeyring(active_key_id="c", active_key_bytes=b"c" * 32)
        self.uow_count = 0

    def entropy(self) -> bytes:
        self.entropy_serial += 1
        return self.entropy_serial.to_bytes(32, "big")

    def uuid(self) -> UUID:
        self.serial += 1
        return UUID(int=10000 + self.serial)

    def seed(self, owner: UUID, identifier: int) -> str:
        issued = self.codec.issue()
        session_id = UUID(int=identifier)
        self.rows[session_id] = _Row(
            issued.session_digest,
            PreAuthApplicationSessionProjection(
                session_id,
                owner,
                NOW - timedelta(days=1),
                NOW,
                NOW + timedelta(hours=12),
                NOW + timedelta(days=1),
                None,
                "user",
                "active",
                NOW - timedelta(days=2),
                None,
            ),
        )
        return issued.wire_token

    def factory(self, family: str, owner: UUID | None = None) -> _Uow:
        self.uow_count += 1
        return _Uow(self, self.uow_count, family, owner)

    def runtime(self) -> BffSessionRuntime:
        return build_bff_session_runtime(
            token_codec=self.codec,
            csrf_keyring=self.csrf,
            pre_auth_uow_factory=lambda: cast(
                PreAuthPersistenceUnitOfWork, self.factory("pre")
            ),
            auth_uow_factory=lambda: cast(
                AuthPersistenceUnitOfWork, self.factory("auth")
            ),
            authenticated_uow_factory=lambda owner: cast(
                AuthenticatedPersistenceUnitOfWork, self.factory("inventory", owner)
            ),
            clock=lambda: self.now,
            uuid_factory=self.uuid,
            expected_origin=ORIGIN,
        )

    def app(self) -> FastAPI:
        @asynccontextmanager
        async def resource() -> AsyncIterator[BffSessionRuntime]:
            yield self.runtime()

        return create_session_bff_app(
            BffSessionHttpConfig("auth0", ORIGIN), runtime_factory=resource
        )


class _Uow:
    def __init__(
        self, memory: _Memory, identifier: int, family: str, owner: UUID | None
    ) -> None:
        self.memory = memory
        self.identifier = identifier
        self.family = family
        self.owner_user_id = owner
        self.pending: dict[UUID, _Row] = {}
        self.action = family
        self.terminal = False

    def mark(self, event: str) -> None:
        self.memory.calls.append(
            (self.identifier, self.action + "." + event, get_ident())
        )

    def fail(self, point: str) -> None:
        if self.memory.fault == (self.action, point):
            raise RuntimeError("private SQL credential input")

    def __enter__(self) -> _Uow:
        self.mark("enter")
        self.fail("entry")
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if not self.terminal:
            self.rollback()
        self.mark("close")
        self.fail("close")
        return False

    def commit(self) -> None:
        self.mark("commit")
        self.fail("commit")
        self.memory.rows.update(self.pending)
        self.terminal = True
        self.fail("commit_after")

    def rollback(self) -> None:
        self.mark("rollback")
        self.pending.clear()
        self.terminal = True

    @property
    def resolver(self) -> _Uow:
        return self

    @property
    def gateway(self) -> _Uow:
        return self

    @property
    def application_sessions(self) -> _Uow:
        return self

    @property
    def external_identities(self) -> _Uow:
        return self

    def list_for_user(
        self, user_id: UUID, *, limit: int
    ) -> tuple[ExternalIdentityRecord, ...]:
        assert user_id == self.owner_user_id
        self.mark("identity")
        self.fail("identity")
        return self.memory.identities.get(user_id, ())[:limit]

    def resolve_application_session(
        self, digest: bytes
    ) -> PreAuthApplicationSessionProjection | None:
        self.mark("resolve")
        self.fail("operation")
        return next(
            (r.projection for r in self.memory.rows.values() if r.digest == digest),
            None,
        )

    def list_active_summaries(
        self, user_id: UUID, *, observed_at: datetime
    ) -> tuple[AuthenticatedApplicationSessionSummary, ...]:
        assert user_id == self.owner_user_id
        self.mark("list")
        self.fail("operation")
        rows = [
            r.projection
            for r in self.memory.rows.values()
            if r.projection.user_id == user_id
            and r.projection.revoked_at is None
            and observed_at < r.projection.idle_expires_at
        ]
        rows.sort(
            key=lambda r: (
                -r.last_seen_at.timestamp(),
                -r.created_at.timestamp(),
                r.session_id.int,
            )
        )
        return tuple(
            AuthenticatedApplicationSessionSummary(
                r.session_id,
                r.created_at,
                r.last_seen_at,
                r.idle_expires_at,
                r.absolute_expires_at,
                None,
                None,
            )
            for r in rows
        )

    def select(self, request: Any, action: str) -> _Row:
        self.action = action
        self.mark("operation")
        self.fail("operation")
        row = self.memory.rows[request.current_session_id]
        assert row.digest == request.current_session_token_hash
        assert row.projection.user_id == request.expected_user_id
        assert row.projection.revoked_at is None
        return row

    def touch_current_application_session(
        self, request: CurrentApplicationSessionTouchRequest
    ) -> CurrentApplicationSessionTouchResult:
        row = self.select(request, "touch")
        p = row.projection
        update = request.observed_at >= p.last_seen_at + timedelta(minutes=5)
        if update:
            p = replace(
                p,
                last_seen_at=request.observed_at,
                idle_expires_at=min(
                    request.observed_at + timedelta(hours=12), p.absolute_expires_at
                ),
            )
            self.pending[p.session_id] = _Row(row.digest, p)
        return CurrentApplicationSessionTouchResult(
            "available",
            p.user_id,
            p.session_id,
            p.last_seen_at,
            p.idle_expires_at,
            update,
        )

    def rotate_application_session(
        self, request: ApplicationSessionRotationRequest
    ) -> ApplicationSessionRotationResult:
        row = self.select(request, "rotate")
        assert dict(request.safe_client_metadata) == {"client_kind": "browser"}
        p = replace(
            row.projection,
            last_seen_at=request.observed_at,
            idle_expires_at=min(
                request.observed_at + timedelta(hours=12),
                row.projection.absolute_expires_at,
            ),
        )
        self.pending[p.session_id] = _Row(request.new_session_token_hash, p)
        return ApplicationSessionRotationResult(
            "rotated",
            p.user_id,
            p.session_id,
            p.last_seen_at,
            p.idle_expires_at,
            p.absolute_expires_at,
            1,
        )

    def revoke_current_application_session(
        self, request: CurrentApplicationSessionRevocationRequest
    ) -> CurrentApplicationSessionRevocationResult:
        row = self.select(request, "logout")
        p = replace(row.projection, revoked_at=request.observed_at)
        self.pending[p.session_id] = _Row(row.digest, p)
        return CurrentApplicationSessionRevocationResult(
            "revoked", p.user_id, p.session_id, p.revoked_at, "user_logout"
        )

    def revoke_one_other_own_application_session(
        self, request: OtherApplicationSessionRevocationRequest
    ) -> OtherApplicationSessionRevocationResult:
        self.select(request, "other")
        row = self.memory.rows.get(request.target_session_id)
        if (
            row is None
            or row.projection.user_id != request.expected_user_id
            or row.projection.revoked_at is not None
            or row.projection.idle_expires_at <= request.observed_at
        ):
            return OtherApplicationSessionRevocationResult(
                "unavailable", None, None, None, None
            )
        p = replace(row.projection, revoked_at=request.observed_at)
        self.pending[p.session_id] = _Row(row.digest, p)
        return OtherApplicationSessionRevocationResult(
            "revoked", p.user_id, p.session_id, p.revoked_at, "user_revoked_session"
        )

    def revoke_all_application_sessions(
        self, request: AllApplicationSessionsRevocationRequest
    ) -> AllApplicationSessionsRevocationResult:
        self.select(request, "all")
        for identifier, row in self.memory.rows.items():
            if (
                row.projection.user_id == request.expected_user_id
                and row.projection.revoked_at is None
            ):
                self.pending[identifier] = _Row(
                    row.digest, replace(row.projection, revoked_at=request.observed_at)
                )
        return AllApplicationSessionsRevocationResult(
            "revoked", request.expected_user_id, request.observed_at, len(self.pending)
        )


def _headers(token: str | None = None, csrf: str | None = None) -> dict[str, str]:
    headers = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
    if token is not None:
        headers["Cookie"] = COOKIE + "=" + token
    if csrf is not None:
        headers.update({"X-GMI-CSRF": csrf, "Content-Type": "application/json"})
    return headers


def _safe(response: Response, *secrets: str) -> None:
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["vary"] == "Cookie, Origin"
    assert "access-control-allow-origin" not in response.headers
    assert len(response.content) <= 16384
    assert set(response.json()) == {"data", "warnings", "errors"}
    for secret in secrets + (
        str(OWNER_A),
        str(OWNER_B),
        "private SQL",
        "session_token_hash",
    ):
        assert secret not in response.text
    for name, value in response.headers.multi_items():
        if name.lower() != "set-cookie":
            assert "s1." not in value


def _csrf(client: TestClient, token: str) -> str:
    response = client.get("/api/v1/session", headers=_headers(token))
    _safe(response, token)
    assert response.status_code == 200 and response.json()["data"]["authenticated"]
    assert "set-cookie" not in response.headers
    return cast(str, response.json()["data"]["csrf_token"])


def test_complete_http_session_chain_uses_real_services() -> None:
    memory = _Memory()
    original = memory.seed(OWNER_A, 1)
    other = memory.seed(OWNER_A, 2)
    foreign = memory.seed(OWNER_B, 3)
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        csrf = _csrf(client, original)
        assert [event for _, event, _ in memory.calls] == [
            "pre.enter",
            "pre.resolve",
            "pre.rollback",
            "pre.close",
            "auth.enter",
            "touch.operation",
            "touch.commit",
            "touch.close",
            "inventory.enter",
            "inventory.list",
            "inventory.identity",
            "inventory.rollback",
            "inventory.close",
        ]
        memory.calls.clear()
        inventory = client.get("/api/v1/sessions", headers=_headers(original))
        _safe(inventory, original, other, foreign)
        assert inventory.status_code == 200
        assert [
            (s["session_id"], s["is_current"])
            for s in inventory.json()["data"]["sessions"]
        ] == [(str(UUID(int=1)), True), (str(UUID(int=2)), False)]
        assert sum(event == "pre.resolve" for _, event, _ in memory.calls) == 1
        rotated = client.post(
            "/api/v1/session/rotate", headers=_headers(original, csrf), content=b"{}"
        )
        _safe(rotated, original)
        assert rotated.status_code == 200
        cookie_fields = rotated.headers.get_list("set-cookie")
        assert len(cookie_fields) == 1
        cookie = cookie_fields[0]
        for attribute in (
            "Secure",
            "HttpOnly",
            "Path=/",
            "SameSite=Lax",
            "Max-Age=86400",
            "Expires=Fri, 11 Sep 2026 12:00:00 GMT",
        ):
            assert attribute in cookie
        assert "Domain" not in cookie
        replacement = cookie.split(";", 1)[0].split("=", 1)[1]
        assert replacement != original and replacement not in rotated.text
        new_csrf = rotated.json()["data"]["csrf_token"]
        assert new_csrf != csrf
        assert _csrf(client, replacement) == new_csrf
        stale = client.get("/api/v1/session", headers=_headers(original))
        assert (
            stale.json()["data"]["authenticated"] is False
            and "Max-Age=0" in stale.headers["set-cookie"]
        )
        old_csrf = client.post(
            "/api/v1/session/rotate", headers=_headers(replacement, csrf), content=b"{}"
        )
        assert old_csrf.status_code == 403 and "set-cookie" not in old_csrf.headers
        cross = client.request(
            "DELETE",
            "/api/v1/sessions/" + str(UUID(int=3)),
            headers=_headers(replacement, new_csrf),
            content=b"{}",
        )
        absent = client.request(
            "DELETE",
            "/api/v1/sessions/" + str(UUID(int=99)),
            headers=_headers(replacement, new_csrf),
            content=b"{}",
        )
        assert (
            cross.status_code == absent.status_code == 503
            and cross.content == absent.content
        )
        assert "set-cookie" not in cross.headers
        same = client.request(
            "DELETE",
            "/api/v1/sessions/" + str(UUID(int=1)),
            headers=_headers(replacement, new_csrf),
            content=b"{}",
        )
        assert same.status_code == 403
        revoked = client.request(
            "DELETE",
            "/api/v1/sessions/" + str(UUID(int=2)),
            headers=_headers(replacement, new_csrf),
            content=b"{}",
        )
        assert revoked.status_code == 200 and "set-cookie" not in revoked.headers
        assert (
            client.get("/api/v1/session", headers=_headers(other)).json()["data"][
                "authenticated"
            ]
            is False
        )
        _csrf(client, foreign)
        logout = client.post(
            "/api/v1/auth/logout",
            headers=_headers(replacement, new_csrf),
            content=b"{}",
        )
        assert logout.status_code == 200 and "Max-Age=0" in logout.headers["set-cookie"]
        assert (
            client.get("/api/v1/session", headers=_headers(replacement)).json()["data"][
                "authenticated"
            ]
            is False
        )
        _safe(logout, replacement)


def test_revoke_all_is_owner_bound_and_includes_current() -> None:
    memory = _Memory()
    one, two, foreign = (
        memory.seed(OWNER_A, 1),
        memory.seed(OWNER_A, 2),
        memory.seed(OWNER_B, 3),
    )
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        csrf = _csrf(client, one)
        response = client.post(
            "/api/v1/sessions/revoke-all", headers=_headers(one, csrf), content=b" { } "
        )
        assert (
            response.status_code == 200
            and "Max-Age=0" in response.headers["set-cookie"]
        )
        for token in (one, two):
            assert not client.get("/api/v1/session", headers=_headers(token)).json()[
                "data"
            ]["authenticated"]
        _csrf(client, foreign)


@pytest.mark.parametrize(
    "state",
    ["invalid", "expired", "revoked", "disabled", "deletion_pending", "deleted"],
)
def test_bootstrap_terminal_states_are_identically_anonymous(state: str) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    row = memory.rows[UUID(int=1)]
    if state == "invalid":
        token = "not-a-token"
    elif state == "expired":
        memory.now = NOW + timedelta(days=2)
    elif state == "revoked":
        row.projection = replace(row.projection, revoked_at=NOW)
    else:
        row.projection = replace(
            row.projection,
            user_status=cast(UserStatus, state),
            user_deleted_at=NOW if state == "deleted" else None,
        )
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        response = client.get("/api/v1/session", headers=_headers(token))
        assert response.status_code == 200
        assert response.json()["data"] == {
            "authenticated": False,
            "session": None,
            "csrf_token": None,
        }
        assert "Max-Age=0" in response.headers["set-cookie"]
        _safe(response, token)


@pytest.mark.parametrize(
    "action,path",
    [
        ("touch", "/api/v1/session"),
        ("rotate", "/api/v1/session/rotate"),
        ("logout", "/api/v1/auth/logout"),
        ("other", "/api/v1/sessions/00000000-0000-0000-0000-000000000002"),
        ("all", "/api/v1/sessions/revoke-all"),
    ],
)
@pytest.mark.parametrize("point", ["operation", "commit", "commit_after", "close"])
def test_http_preserves_each_service_transaction_failure(
    action: str, path: str, point: str
) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    memory.seed(OWNER_A, 2)
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        csrf = _csrf(client, token)
        memory.calls.clear()
        memory.fault = (action, point)
        method = (
            "GET" if action == "touch" else "DELETE" if action == "other" else "POST"
        )
        response = client.request(
            method,
            path,
            headers=_headers(token, None if method == "GET" else csrf),
            content=None if method == "GET" else b"{}",
        )
        clear = action in ("rotate", "logout", "all") and point != "operation"
        assert response.status_code == (401 if clear else 503)
        assert ("set-cookie" in response.headers) is clear
        if clear:
            assert "Max-Age=0" in response.headers["set-cookie"]
        _safe(response, token)
        assert "c1." not in response.text
        assert sum(event == action + ".operation" for _, event, _ in memory.calls) == 1
        for uow in {identifier for identifier, _, _ in memory.calls}:
            assert (
                len(
                    {
                        thread
                        for identifier, _, thread in memory.calls
                        if identifier == uow
                    }
                )
                == 1
            )


@pytest.mark.parametrize("count", [1, 10, 11])
def test_inventory_limit_and_safe_current_marker(count: int) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    for identifier in range(2, count + 1):
        memory.seed(OWNER_A, identifier)
    memory.seed(OWNER_B, 100)
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        response = client.get("/api/v1/sessions", headers=_headers(token))
        assert response.status_code == (200 if count <= 10 else 503)
        if count <= 10:
            rows = response.json()["data"]["sessions"]
            assert len(rows) == count and sum(r["is_current"] for r in rows) == 1
            assert all(
                r["browser_family"] is None and r["operating_system_family"] is None
                for r in rows
            )
        _safe(response, token)


async def _raw_session_http(
    app: FastAPI,
    token: str,
    *,
    method: str = "GET",
    path: str = "/api/v1/session",
    csrf: str | None = None,
    cancel_before_service: bool = False,
    fail_send: bool = False,
    sent: list[Message] | None = None,
) -> list[Message]:
    messages = [] if sent is None else sent

    async def receive() -> Message:
        if cancel_before_service:
            task = asyncio.current_task()
            assert task is not None
            task.cancel()
        return {
            "type": "http.request",
            "body": b"" if method == "GET" else b"{}",
            "more_body": False,
        }

    async def send(message: Message) -> None:
        messages.append(message)
        if fail_send and message["type"] == "http.response.body":
            raise OSError("Synthetic response delivery failure.")

    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": path,
        "raw_path": path.encode("ascii"),
        "root_path": "",
        "query_string": b"",
        "headers": [(b"host", b"app.example.test")]
        + [
            (k.lower().encode("ascii"), v.encode("ascii"))
            for k, v in _headers(token, csrf).items()
        ],
        "client": ("127.0.0.1", 1000),
        "server": ("app.example.test", 443),
    }
    await app(scope, receive, send)
    return messages


@pytest.mark.parametrize("rotate", [False, True])
def test_projection_failure_preserves_known_rotation_disposition(
    rotate: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    original_digest = memory.rows[UUID(int=1)].digest
    with TestClient(memory.app(), base_url=ORIGIN) as client:
        csrf = _csrf(client, token)
        memory.calls.clear()

        def fail_projection(*_args: object, **_kwargs: object) -> NoReturn:
            raise RuntimeError("private projection credential detail")

        monkeypatch.setattr(session_http, "_response", fail_projection)
        response = client.request(
            "POST" if rotate else "GET",
            "/api/v1/session/rotate" if rotate else "/api/v1/session",
            headers=_headers(token, csrf if rotate else None),
            content=b"{}" if rotate else None,
        )
        assert response.status_code == (401 if rotate else 503)
        assert ("set-cookie" in response.headers) is rotate
        assert "c1." not in response.text and "private" not in response.text
        _safe(response, token)
        if rotate:
            assert "Max-Age=0" in response.headers["set-cookie"]
            assert memory.rows[UUID(int=1)].digest != original_digest
            assert sum(e == "rotate.operation" for _, e, _ in memory.calls) == 1
        else:
            assert memory.rows[UUID(int=1)].digest == original_digest


def test_cancel_before_service_has_no_uow_or_response() -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    app = memory.app()
    sent: list[Message] = []

    async def run() -> None:
        async with app.router.lifespan_context(app):
            request = asyncio.create_task(
                _raw_session_http(app, token, cancel_before_service=True, sent=sent)
            )
            with pytest.raises(asyncio.CancelledError):
                await request

    asyncio.run(run())
    assert memory.calls == [] and sent == []


def test_started_worker_drains_before_resource_shutdown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    release = Event()
    lifecycle: list[str] = []
    sent: list[Message] = []
    original_resolve = _Uow.resolve_application_session

    async def run() -> None:
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        shutdown_entered = asyncio.Event()
        loop_thread = get_ident()

        def blocking_resolve(
            self: _Uow, digest: bytes
        ) -> PreAuthApplicationSessionProjection | None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(10), "Test worker release was not signalled."
            return original_resolve(self, digest)

        monkeypatch.setattr(_Uow, "resolve_application_session", blocking_resolve)

        @asynccontextmanager
        async def resources() -> AsyncIterator[BffSessionRuntime]:
            lifecycle.append("enter")
            try:
                yield memory.runtime()
            finally:
                assert memory.calls[-1][1].endswith(".close")
                lifecycle.append("exit")

        app = create_session_bff_app(
            BffSessionHttpConfig("auth0", ORIGIN), runtime_factory=resources
        )
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        request = asyncio.create_task(_raw_session_http(app, token, sent=sent))

        async def close_resources() -> None:
            shutdown_entered.set()
            await lifespan.__aexit__(None, None, None)

        shutdown: asyncio.Task[None] | None = None
        try:
            await asyncio.wait_for(entered.wait(), 5)
            request.cancel()
            shutdown = asyncio.create_task(close_resources())
            await asyncio.wait_for(shutdown_entered.wait(), 5)
            checkpoint = asyncio.Event()
            loop.call_soon(checkpoint.set)
            await checkpoint.wait()
            assert not request.done() and not shutdown.done()
            assert lifecycle == ["enter"] and sent == []
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(request, 5)
            await asyncio.wait_for(shutdown, 5)
            assert lifecycle == ["enter", "exit"]
            assert sum(e == "pre.resolve" for _, e, _ in memory.calls) == 1
            workers = {thread for _, _, thread in memory.calls}
            assert len(workers) == 1 and loop_thread not in workers
            assert sent == []
        finally:
            release.set()
            await asyncio.gather(request, return_exceptions=True)
            if shutdown is not None:
                await asyncio.gather(shutdown, return_exceptions=True)
            else:
                await lifespan.__aexit__(None, None, None)

    asyncio.run(run())


@pytest.mark.parametrize("render", [False, True])
def test_r3_private_owner_receipt_uses_only_authenticated_server_context(
    render: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    from game_market_intel.api.render_entry import RenderFreeIngress

    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    foreign = memory.seed(OWNER_B, 2)
    app = memory.app()
    if render:
        app.add_middleware(RenderFreeIngress, host="app.example.test")
    base_url = ORIGIN.replace("https:", "http:") if render else ORIGIN
    with TestClient(app, base_url=base_url) as client:
        headers = dict(_headers(token), **{"X-GMI-R3-Owner": str(OWNER_B)})
        response = client.get("/api/v1/session", headers=headers)
        assert response.status_code == 200
        _safe(response, token)
        assert response.headers.get("x-gmi-r3-owner") == (
            str(OWNER_A) if render else None
        )
        assert set(response.json()["data"]) == {
            "authenticated",
            "session",
            "csrf_token",
            "session_policy",
            "revocation_intents_enabled",
            "account_email",
        }
        assert response.json()["data"]["session_policy"] == "r5-fresh-auth-300-v1"
        assert response.json()["data"]["revocation_intents_enabled"] is False
        other = client.get("/api/v1/session", headers=_headers(foreign))
        assert other.headers.get("x-gmi-r3-owner") == (str(OWNER_B) if render else None)
        for path, request_headers in (
            ("/api/v1/session", _headers()),
            ("/api/v1/session", dict(headers, Origin="https://wrong.example")),
            ("/api/v1/session?owner=" + str(OWNER_B), headers),
            ("/api/v1/sessions", headers),
        ):
            denied_or_inventory = client.get(path, headers=request_headers)
            assert "x-gmi-r3-owner" not in denied_or_inventory.headers
        memory.now += timedelta(days=2)
        expired = client.get("/api/v1/session", headers=headers)
        assert "x-gmi-r3-owner" not in expired.headers
    output = capsys.readouterr()
    assert str(OWNER_A) not in output.out + output.err
    assert str(OWNER_B) not in output.out + output.err


def test_send_failure_does_not_retry_or_claim_rollback() -> None:
    memory = _Memory()
    token = memory.seed(OWNER_A, 1)
    original_digest = memory.rows[UUID(int=1)].digest
    app = memory.app()
    sent: list[Message] = []

    async def run() -> None:
        async with app.router.lifespan_context(app):
            bootstrap = await _raw_session_http(app, token)
            body = b"".join(m.get("body", b"") for m in bootstrap)
            csrf = str(json.loads(body)["data"]["csrf_token"])
            memory.calls.clear()
            with pytest.raises(OSError, match="Synthetic response delivery failure"):
                await _raw_session_http(
                    app,
                    token,
                    method="POST",
                    path="/api/v1/session/rotate",
                    csrf=csrf,
                    fail_send=True,
                    sent=sent,
                )

    asyncio.run(run())
    assert memory.rows[UUID(int=1)].digest != original_digest
    assert sum(e == "rotate.operation" for _, e, _ in memory.calls) == 1
    assert sum(e == "rotate.commit" for _, e, _ in memory.calls) == 1
    assert sum(e == "rotate.close" for _, e, _ in memory.calls) == 1
    starts = [m for m in sent if m["type"] == "http.response.start"]
    assert len(starts) == 1 and starts[0]["status"] == 200
    assert len([v for k, v in starts[0]["headers"] if k == b"set-cookie"]) == 1
