"""Real authentication and report services; fake transport/UoW boundaries only."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import lru_cache
from threading import get_ident
from typing import TYPE_CHECKING, Any, Literal, cast
from uuid import UUID

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from game_market_intel.api.bff_report_app import create_report_bff_app
from game_market_intel.api.bff_report_history_models import report_list
from game_market_intel.api.bff_report_history_runtime import (
    BffReportHistoryRuntime,
    build_report_history_bff_runtime,
)
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.research_reports.published_results import (
    EligibleAutomaticReportOperation,
)
from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork
from game_market_intel.storage.report_history_page import (
    OwnedReportCapacity,
    OwnedReportPage,
    ReportHistoryCursor,
)
from game_market_intel.storage.report_history_ports import (
    AutomaticReportPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    OwnedAutomaticReportDeletionResult,
    OwnedAutomaticReportDetail,
    OwnedAutomaticReportSummary,
)
from game_market_intel.storage.report_history_snapshot import (
    AutomaticReportReadSnapshot,
)
from tools.verification.postgresql_foundation import (
    LEGACY_REPORT_OPERATIONS,
    _report_fixture,
)

if TYPE_CHECKING:
    from test_bff_auth_api import (
        CLIENT,
        ISSUER,
        SECRET,
        AuthMemory,
        AuthUow,
        ProtocolTransport,
        bootstrap,
        config,
        login,
    )
    from test_bff_auth_api import (
        COOKIE as COOKIE,
    )
    from test_bff_auth_api import (
        ORIGIN as ORIGIN,
    )
    from test_bff_auth_api import (
        SAME_ORIGIN as SAME_ORIGIN,
    )
    from test_bff_auth_api import key as key
    from test_bff_session_api import NOW
else:
    from tests.integration.test_bff_auth_api import (
        CLIENT,
        ISSUER,
        NOW,
        SECRET,
        AuthMemory,
        AuthUow,
        ProtocolTransport,
        bootstrap,
        config,
        login,
    )
    from tests.integration.test_bff_auth_api import (
        COOKIE as COOKIE,
    )
    from tests.integration.test_bff_auth_api import (
        ORIGIN as ORIGIN,
    )
    from tests.integration.test_bff_auth_api import (
        SAME_ORIGIN as SAME_ORIGIN,
    )
    from tests.integration.test_bff_auth_api import key as key

REPORT = "report-0123456789ab"
OTHER = "report-abcdef012345"
BASE = "/api/v1/reports"
OWNER = UUID(int=9876)


@lru_cache(maxsize=14)
def fixture_detail(
    operation: EligibleAutomaticReportOperation = (
        "research_report_igdb_game_profile_run"
    ),
    legacy: bool = False,
) -> OwnedAutomaticReportDetail:
    fixture = _report_fixture(OWNER, REPORT, operation, legacy=legacy)
    return validate_active_report(fixture.row, fixture.artifacts, OWNER)


class ReportMemory(AuthMemory):
    def __init__(self) -> None:
        super().__init__()
        self.saved: dict[tuple[UUID, str], OwnedAutomaticReportDetail] = {}
        self.retired: set[tuple[UUID, str]] = set()
        self.report_calls: list[tuple[str, UUID, str | None, int]] = []
        self.report_hook: Callable[[], None] | None = None
        self.list_result: object | None = None
        self.product_policies: dict[UUID, AccountProductPolicy] = {}
        self.report_runtime: BffReportHistoryRuntime | None = None

    def report_factory(self, owner: UUID) -> AutomaticReportPersistenceUnitOfWork:
        self.uow_count += 1
        return cast(
            AutomaticReportPersistenceUnitOfWork,
            ReportUow(self, self.uow_count, "reports", owner),
        )

    def add(
        self, owner: UUID, detail: OwnedAutomaticReportDetail | None = None
    ) -> OwnedAutomaticReportDetail:
        original = fixture_detail() if detail is None else detail
        owned = replace(original, report=replace(original.report, owner_user_id=owner))
        self.saved[(owner, owned.report.report_id)] = owned
        return owned

    async def build(
        self, transport: ProtocolTransport, **changes: Any
    ) -> BffReportHistoryRuntime:
        values: dict[str, Any] = dict(
            token_codec=self.codec,
            csrf_keyring=self.csrf,
            transaction_hmac_keyring=OidcTransactionHmacKeyring(
                active_bundle_key_id="bundle01",
                active_handle_key_bytes=b"1" * 32,
                active_state_key_bytes=b"2" * 32,
                active_nonce_key_bytes=self.nonce_key,
            ),
            pkce_sealing_keyring=OidcPkceSealingKeyring(
                active_key_id="seal01", active_key_bytes=b"4" * 32
            ),
            auth_mutation_hmac_keyring=AuthMutationHmacKeyring(
                current_key_id="mutation01",
                current_key_bytes=b"m" * 32,
                current_effective_from=NOW - timedelta(days=1),
            ),
            pre_auth_uow_factory=lambda: cast(
                PreAuthPersistenceUnitOfWork, self.factory("pre")
            ),
            auth_uow_factory=lambda: cast(
                AuthPersistenceUnitOfWork, self.factory("auth")
            ),
            authenticated_uow_factory=self.report_factory,
            clock=lambda: self.now,
            monotonic_clock=lambda: self.monotonic,
            uuid_factory=self.uuid,
            entropy_source=lambda size: self.entropy()[-size:],
            endpoint_origin_policy=OidcEndpointOriginPolicy(frozenset({ISSUER})),
            token_client_credential=OidcTokenClientCredential(CLIENT, SECRET),
            transport=transport,
        )
        values.update(changes)
        runtime = await build_report_history_bff_runtime(config(), **values)
        self.report_runtime = runtime
        self.current_runtime = runtime.authentication
        return runtime

    def app_for(self, transport: ProtocolTransport) -> FastAPI:
        @asynccontextmanager
        async def resources() -> AsyncIterator[BffReportHistoryRuntime]:
            self.lifecycle.append("resources.enter")
            try:
                yield await self.build(transport)
            finally:
                assert self.active == 0
                self.lifecycle.append("engines.close")

        return create_report_bff_app(config(), runtime_factory=resources)


@dataclass(frozen=True)
class QuerySnapshot[T]:
    value: T

    def validate(self) -> T:
        return self.value


class ReportUow(AuthUow):
    def __init__(
        self, memory: ReportMemory, identifier: int, family: str, owner: UUID
    ) -> None:
        super().__init__(memory, identifier, family, owner)
        self.memory: ReportMemory = memory
        self.pending_delete: tuple[UUID, str] | None = None

    @property
    def automatic_reports(self) -> ReportUow:
        return self

    def record(self, action: str, report_id: str | None = None) -> UUID:
        assert type(self.owner_user_id) is UUID
        self.action = action
        self.mark("operation")
        self.memory.report_calls.append(
            (action, self.owner_user_id, report_id, get_ident())
        )
        self.fail("operation")
        if self.memory.report_hook is not None:
            self.memory.report_hook()
        return self.owner_user_id

    def list_active(self) -> tuple[OwnedAutomaticReportSummary, ...]:
        owner = self.record("report_list")
        if self.memory.list_result is not None:
            return cast(
                tuple[OwnedAutomaticReportSummary, ...], self.memory.list_result
            )
        reports = [
            value.report
            for (user, identifier), value in self.memory.saved.items()
            if user == owner and (user, identifier) not in self.memory.retired
        ]
        reports.sort(key=lambda item: item.report_id)
        reports.sort(key=lambda item: item.saved_at, reverse=True)
        return tuple(reports)

    def _capacity(
        self, reports: tuple[OwnedAutomaticReportSummary, ...]
    ) -> OwnedReportCapacity:
        assert type(self.owner_user_id) is UUID
        policy = self.memory.product_policies.get(
            self.owner_user_id, AccountProductPolicy(self.owner_user_id, False)
        )
        # Invalid repository doubles still exercise the production service boundary.
        if self.memory.list_result is not None or not policy.may_have_exempt_reports:
            report_list(reports, self.owner_user_id)
        return OwnedReportCapacity(policy, len(reports))

    def list_active_snapshot(
        self,
    ) -> QuerySnapshot[tuple[OwnedAutomaticReportSummary, ...]]:
        return QuerySnapshot(self.list_active())

    def read_capacity_snapshot(self) -> QuerySnapshot[OwnedReportCapacity]:
        return QuerySnapshot(self._capacity(self.list_active()))

    def page_active_snapshot(
        self, after: ReportHistoryCursor | None = None
    ) -> QuerySnapshot[OwnedReportPage]:
        return QuerySnapshot(self.page_active(after))

    def read_capacity(self) -> OwnedReportCapacity:
        return self.read_capacity_snapshot().validate()

    def page_active(self, after: ReportHistoryCursor | None = None) -> OwnedReportPage:
        reports = self.list_active()
        capacity = self._capacity(reports)
        if after is not None:
            reports = tuple(
                report
                for report in reports
                if report.saved_at < after.saved_at
                or (
                    report.saved_at == after.saved_at
                    and report.report_id > after.report_id
                )
            )
        page = reports[:5]
        cursor = (
            ReportHistoryCursor(page[-1].saved_at, page[-1].report_id)
            if len(reports) > 5
            else None
        )
        return OwnedReportPage(page, capacity, cursor)

    def read_active_snapshot(
        self, report_id: str, *, shared_read: bool = False
    ) -> AutomaticReportReadSnapshot:
        detail = self.read_active(report_id)

        class Snapshot:
            def validate(self) -> OwnedAutomaticReportDetail:
                return detail

        return Snapshot()

    def read_active(self, report_id: str) -> OwnedAutomaticReportDetail:
        owner = self.record("report_read", report_id)
        value = self.memory.saved.get((owner, report_id))
        if value is None or (owner, report_id) in self.memory.retired:
            raise PersistenceNotFoundError()
        return value

    def stage_user_delete(
        self, report_id: str, retired_at: datetime
    ) -> OwnedAutomaticReportDeletionResult:
        del retired_at
        owner = self.record("report_delete", report_id)
        key = owner, report_id
        outcome: Literal["deleted", "no_op"] = "no_op"
        if key in self.memory.saved and key not in self.memory.retired:
            self.pending_delete = key
            outcome = "deleted"
        return OwnedAutomaticReportDeletionResult(outcome, report_id)

    def commit(self) -> None:
        self.mark("commit")
        self.fail("commit")
        if self.pending_delete is not None:
            self.memory.retired.add(self.pending_delete)
        self.terminal = True
        self.fail("commit_after")


@asynccontextmanager
async def report_client(
    memory: ReportMemory, provider: ProtocolTransport
) -> AsyncIterator[httpx.AsyncClient]:
    app = memory.app_for(provider)
    # The test body belongs to pytest. Do not send it through ASGI sanitization.
    failure: BaseException | None = None
    try:
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=ORIGIN,
                follow_redirects=False,
            ) as client,
        ):
            try:
                yield client
            except BaseException as error:
                failure = error
    except (Exception, asyncio.CancelledError):
        if failure is None:
            raise
        BaseException.add_note(failure, "Report test cleanup also failed.")
    if failure is not None:
        raise failure


async def signed_in(
    client: httpx.AsyncClient, provider: ProtocolTransport, subject: str = "synthetic-a"
) -> tuple[UUID, str]:
    response = await login(
        client, provider, subject=subject, email=subject + "@example.test"
    )
    assert response.status_code == 303
    data = await bootstrap(client)
    session_id = UUID(data["session"]["session_id"])
    owner = provider.memory.rows[session_id].projection.user_id
    return owner, data["csrf_token"]


def secure(response: httpx.Response) -> None:
    for name, value in {
        "cache-control": "no-store",
        "pragma": "no-cache",
        "x-content-type-options": "nosniff",
        "referrer-policy": "no-referrer",
        "vary": "Cookie, Origin",
    }.items():
        assert response.headers[name] == value
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("operation", LEGACY_REPORT_OPERATIONS)
@pytest.mark.parametrize("legacy", [False, True])
def test_login_to_all_families_exact_artifacts_and_delete(
    key: rsa.RSAPrivateKey, operation: EligibleAutomaticReportOperation, legacy: bool
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            stored = memory.add(owner, fixture_detail(operation, legacy))
            provider_count = len(provider.calls)
            memory.calls.clear()
            listing = await client.get(BASE, headers=SAME_ORIGIN)
            assert listing.status_code == 200
            assert listing.json()["data"]["retention"] == {
                "policy": "per_user_five_explicit_delete",
                "retention_limit": 5,
                "secure_erase_guaranteed": False,
            }
            assert len(listing.json()["data"]["reports"]) == 1
            detail = await client.get(BASE + "/" + REPORT, headers=SAME_ORIGIN)
            assert detail.status_code == 200
            data = detail.json()["data"]
            assert set(data) == {
                "summary",
                "metadata_version",
                "lineage_version",
                "refinement_kind",
                "refinement_note",
                "parent_snapshot",
                "markdown",
                "json_export",
                "artifacts",
            }
            assert data["metadata_version"] == (1 if legacy else 2)
            assert data["markdown"].encode() == stored.report_markdown_bytes
            for kind, content in (
                ("markdown", stored.report_markdown_bytes),
                ("json", stored.report_json_bytes),
            ):
                response = await client.get(
                    data["artifacts"][kind]["download_path"], headers=SAME_ORIGIN
                )
                assert response.status_code == 200 and response.content == content
                assert response.headers["content-length"] == str(len(content))
                assert response.headers[
                    "content-disposition"
                ] == 'attachment; filename="' + REPORT + (
                    '.md"' if kind == "markdown" else '.json"'
                )
                assert response.headers["content-type"] == (
                    "text/markdown; charset=utf-8"
                    if kind == "markdown"
                    else "application/json"
                )
                secure(response)
            for _ in range(2):
                deleted = await client.request(
                    "DELETE",
                    BASE + "/" + REPORT,
                    headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                    json={},
                )
                assert deleted.status_code == 200
                assert deleted.json()["data"] == {
                    "outcome": "completed",
                    "operation": "delete",
                    "report_id": REPORT,
                }
                assert "set-cookie" not in deleted.headers
            assert (
                await client.get(BASE + "/" + REPORT, headers=SAME_ORIGIN)
            ).status_code == 404
            assert not (await client.get(BASE, headers=SAME_ORIGIN)).json()["data"][
                "reports"
            ]
            assert len(provider.calls) == provider_count
            assert memory.active == 0
            assert all(thread != get_ident() for _, _, thread in memory.calls)
            for identifier in {i for i, _, _ in memory.calls}:
                rows = [
                    (event, thread)
                    for i, event, thread in memory.calls
                    if i == identifier
                ]
                assert rows[0][0].endswith("enter") and rows[-1][0].endswith("close")
                assert len({thread for _, thread in rows}) == 1
            secure(listing)
            secure(detail)
            secure(deleted)

    asyncio.run(run())


def test_owner_is_resolved_from_each_cookie_and_admin_is_not_cross_user(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner_a, csrf_a = await signed_in(client, provider)
            cookie_a = str(client.cookies[COOKIE])
            owner_b, csrf_b = await signed_in(client, provider, "synthetic-b")
            cookie_b = str(client.cookies[COOKIE])
            a = memory.add(owner_a)
            b = memory.add(
                owner_b, fixture_detail("research_report_wikidata_game_profile_run")
            )
            for row in memory.rows.values():
                if row.projection.user_id == owner_a:
                    row.projection = replace(row.projection, user_role="operator_admin")
            for cookie, stored, owner in (
                (cookie_a, a, owner_a),
                (cookie_b, b, owner_b),
            ):
                headers = {
                    **SAME_ORIGIN,
                    "Cookie": COOKIE + "=" + cookie,
                    "X-Owner-ID": str(owner_b),
                }
                response = await client.get(BASE + "/" + REPORT, headers=headers)
                assert response.status_code == 200
                assert (
                    response.json()["data"]["summary"]["operation"]
                    == stored.report.operation
                )
                assert memory.report_calls[-1][1] == owner
                for kind, content in (
                    ("markdown", stored.report_markdown_bytes),
                    ("json", stored.report_json_bytes),
                ):
                    assert (
                        await client.get(
                            BASE + "/" + REPORT + "/artifacts/" + kind, headers=headers
                        )
                    ).content == content
                assert (await client.get(BASE, headers=headers)).json()["data"][
                    "reports"
                ][0]["operation"] == stored.report.operation
            del memory.saved[(owner_a, REPORT)]
            headers_a = {**SAME_ORIGIN, "Cookie": COOKIE + "=" + cookie_a}
            for suffix in ("", "/artifacts/markdown", "/artifacts/json"):
                response = await client.get(
                    BASE + "/" + REPORT + suffix, headers=headers_a
                )
                assert response.status_code == 404 and response.json()["errors"] == [
                    {"code": "report_not_found"}
                ]
            response = await client.request(
                "DELETE",
                BASE + "/" + REPORT,
                headers={**headers_a, "X-GMI-CSRF": csrf_a},
                json={},
            )
            assert (
                response.status_code == 200 and (owner_b, REPORT) not in memory.retired
            )
            before = len(memory.report_calls)
            wrong_csrf = await client.request(
                "DELETE",
                BASE + "/" + REPORT,
                headers={**headers_a, "X-GMI-CSRF": csrf_b},
                json={},
            )
            assert wrong_csrf.status_code == 403 and len(memory.report_calls) == before

    asyncio.run(run())


@pytest.mark.parametrize(
    "point,code,durable",
    [
        ("operation", "service_unavailable", False),
        ("commit", "report_delete_uncertain", False),
        ("commit_after", "report_delete_uncertain", True),
        ("close", "report_delete_response_unavailable", True),
    ],
)
def test_delete_failures_do_not_replay_and_preserve_durability(
    key: rsa.RSAPrivateKey, point: str, code: str, durable: bool
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            memory.add(owner)
            memory.fault = ("report_delete", point)
            response = await client.request(
                "DELETE",
                BASE + "/" + REPORT,
                headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                json={},
            )
            assert response.status_code == 503 and response.json()["errors"] == [
                {"code": code}
            ]
            assert ((owner, REPORT) in memory.retired) is durable
            assert len(memory.report_calls) == 1 and memory.active == 0
            assert "set-cookie" not in response.headers
            secure(response)

    asyncio.run(run())
