"""R5 adoption path on one labelled, disposable r4it0016 task database."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import subprocess
import sys
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID

import httpx
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import URL, text
from sqlalchemy.orm import Session
from starlette.types import Receive, Scope, Send

from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
)
from tests.integration import test_bff_auth_api as auth
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    OfflineIsolationViolation,
    installed_offline_cli_guards,
)
from tools.verification.research_cost_runtime import closed_factories, inputs_for


def verify(container: str, output: Path) -> None:
    raw = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}|"
            "{{json .NetworkSettings.Ports}}",
            container,
        ],
        encoding="utf-8",
        timeout=15,
    )
    labels_raw, running, ports_raw = raw.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r5-public-signup"
    assert container == "gmi-r5-signup-" + suffix and json.loads(running) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r5-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    with admin.connect() as connection:
        pg._assert_task_cluster_ownership(connection, url, suffix)
        pg._assert_initial_database_empty(connection)
        version = pg._read_server_version(connection)
        assert version == 180006
    roles = pg._new_task_role_state(suffix)
    pg._provision_task_roles(admin, roles)
    pg._configure_schema_owner_database_create(admin, roles)
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    runtime = pg._build_role_specific_runtime(url, roles)
    gates: list[str] = []

    def passed(name: str) -> None:
        gates.append(name)
        (output / "evidence.json").write_text(
            json.dumps(
                {
                    "phase": "R5 public signup",
                    "revision": "r4it0016",
                    "server_version_num": version,
                    "gates": gates,
                    "production_sql": 0,
                    "live_provider_calls": 0,
                    "real_mail": 0,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(name + ": PASS", flush=True)

    def scalar(statement: str, **parameters: Any) -> Any:
        with admin.connect() as connection:
            return connection.execute(text(statement), parameters).scalar_one()

    def counts() -> tuple[int, ...]:
        return tuple(
            int(scalar("SELECT count(*) FROM gmi." + table))
            for table in ("users", "external_identities", "application_sessions")
        )

    memory = auth.AuthMemory()  # Provider clock only; all application UoWs are PG.
    elapsed = [0.0]
    provider = auth.ProtocolTransport(
        rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
    )
    values = inputs_for(url, roles)
    values.update(
        {
            "GMI_BFF_PUBLIC_SIGNUP_ENABLED": "true",
            "GMI_BFF_RESEARCH_MODE": "closed",
            "GMI_BFF_EXPECTED_ORIGIN": auth.ORIGIN,
            "GMI_BFF_ISSUER": auth.ISSUER,
            "GMI_BFF_CLIENT_ID": auth.CLIENT,
            "GMI_BFF_CALLBACK_URI": auth.ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_CONNECTION_ID": "synthetic-connection",
            "GMI_BFF_CONNECTION_NAME": "Synthetic-Database",
            "GMI_BFF_C1_CLAIM": auth.CLAIM,
            "GMI_BFF_LOGIN_CLIENT_SECRET": auth.SECRET,
            "GMI_BFF_OIDC_ORIGINS": json.dumps([auth.ISSUER]),
        }
    )
    factories = replace(
        closed_factories(),
        oidc_transport=lambda: provider,
        utc_clock=lambda: memory.now,
        monotonic_clock=lambda: elapsed[0],
    )
    app = create_protected_app(values, factories=factories)
    wrapped = RenderFreeIngress(app, host=auth.ORIGIN.removeprefix("https://"))

    async def ingress(scope: Scope, receive: Receive, send: Send) -> None:
        # Synthetic TLS terminator: browser sees HTTPS; Render receives HTTP.
        await wrapped({**scope, "scheme": "http"}, receive, send)

    def client() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(ingress),
            base_url=auth.ORIGIN,
            headers=auth.SAME_ORIGIN,
        )

    async def begin(
        browser: httpx.AsyncClient,
        subject: str,
        route: str = "sign-up",
        *,
        email: str | None = None,
        verified: object = True,
    ) -> str:
        elapsed[0] += 10
        memory.now += timedelta(seconds=10)
        started = await browser.post("/api/v1/auth/" + route, json={})
        auth.require(started.status_code == 200)
        pairs = dict(
            parse_qsl(urlsplit(started.json()["data"]["authorization_url"]).query)
        )
        auth.require(pairs["connection"] == "Synthetic-Database")
        auth.require(pairs["code_challenge_method"] == "S256")
        if route == "sign-up":
            auth.require(
                pairs["screen_hint"] == "signup" and pairs["prompt"] == "login"
            )
        else:
            auth.require("screen_hint" not in pairs and "prompt" not in pairs)
        query = provider.authorize(
            started, subject=subject, email=email or subject + "@example.test"
        ).decode("ascii")
        code = dict(parse_qsl(query))["code"]
        claims = provider.codes[code]["claims"]
        if verified is None:
            del claims["email_verified"]
        else:
            claims["email_verified"] = verified
        return query

    async def callback(browser: httpx.AsyncClient, query: str) -> httpx.Response:
        result = await browser.get(
            "/api/v1/auth/callback?" + query, headers=auth.NAVIGATION
        )
        auth.require(result.status_code == 303 and result.headers["location"] == "/")
        return result

    async def bootstrap(browser: httpx.AsyncClient) -> dict[str, Any]:
        result = await browser.get("/api/v1/session")
        auth.require(result.status_code == 200)
        return dict(result.json()["data"])

    async def owner(browser: httpx.AsyncClient) -> UUID:
        session = await bootstrap(browser)
        auth.require(session["authenticated"] is True)
        result = scalar(
            "SELECT user_id FROM gmi.application_sessions WHERE session_id=:id",
            id=UUID(session["session"]["session_id"]),
        )
        assert type(result) is UUID
        assert (
            scalar("SELECT role FROM gmi.users WHERE user_id=:id", id=result) == "user"
        )
        return result

    async def run() -> None:
        async with app.router.lifespan_context(app):
            async with client() as a, client() as b:
                assert (await bootstrap(a))["authenticated"] is False
                before, calls = counts(), len(provider.calls)
                capability = await a.get("/api/v1/auth/capabilities")
                assert capability.json()["data"] == {"public_sign_up_enabled": True}
                assert counts() == before and len(provider.calls) == calls
                await callback(a, await begin(a, "r5-a"))
                owner_a = await owner(a)
                history = await a.get("/api/v1/reports")
                assert history.json()["data"]["reports"] == []
                assert history.json()["data"]["retention"]["retention_limit"] == 5
                record = pg._publication_service(
                    runtime.factories.authenticated
                ).publish(owner_a, pg._publication_request(32001))
                assert record.committed
                policy = current_cost_policy(synthetic=True)
                with Session(runtime.operator_engine) as session:
                    # Global configuration and owner grant are separate commands.
                    configure_synthetic_cost(
                        session,
                        policy,
                        limit=100_000_000_000,
                        concurrent=4,
                        enabled=True,
                    )
                    configure_synthetic_cost(
                        session,
                        policy,
                        limit=100_000_000_000,
                        concurrent=4,
                        enabled=True,
                        owner=owner_a,
                        owner_limit=100_000_000_000,
                        eligible=True,
                    )
                    session.commit()
                baseline = scalar(
                    "SELECT to_jsonb(o)::text FROM gmi.research_cost_owners o "
                    "WHERE owner_user_id=:id",
                    id=owner_a,
                )
                passed("verified_signup_first_owner_empty_history_then_existing_report")

                # Sign-in, even after provider-side registration, cannot first-bind.
                before = counts()
                await callback(b, await begin(b, "r5-b", "sign-in"))
                assert (
                    counts() == before
                    and (await bootstrap(b))["authenticated"] is False
                )
                query = await begin(b, "r5-b")
                await callback(b, query)
                owner_b = await owner(b)
                assert owner_b != owner_a
                assert (await b.get("/api/v1/reports")).json()["data"]["reports"] == []
                assert (
                    await b.get("/api/v1/reports/" + record.report.report_id)
                ).status_code == 404
                assert scalar("SELECT enabled FROM gmi.research_cost_control") is True
                assert (
                    scalar(
                        "SELECT count(*) FROM gmi.research_cost_owners "
                        "WHERE owner_user_id=:id",
                        id=owner_b,
                    )
                    == 0
                )
                admission = ResearchCostAdmission(
                    lambda identity: PostgresqlAuthenticatedPersistenceUnitOfWork(
                        runtime.factories.authenticated, owner_user_id=identity
                    )
                )
                try:
                    admission.reserve(owner_b, policy.model)
                except ResearchCostUnavailable:
                    pass
                else:
                    raise AssertionError("New owner received research entitlement")
                assert scalar("SELECT count(*) FROM gmi.research_cost_operations") == 0
                assert (
                    await b.post("/api/v1/research-reports/igdb-game-profile", json={})
                ).status_code == 503
                assert baseline == scalar(
                    "SELECT to_jsonb(o)::text FROM gmi.research_cost_owners o "
                    "WHERE owner_user_id=:id",
                    id=owner_a,
                )
                assert (
                    len((await a.get("/api/v1/reports")).json()["data"]["reports"]) == 1
                )
                passed(
                    "two_owner_isolation_global_true_new_owner_no_cost_or_source_grant"
                )

                before, token_count = counts(), provider.token_count
                await callback(b, query)
                assert counts() == before and provider.token_count == token_count
                state = await bootstrap(b)
                result = await b.post(
                    "/api/v1/auth/logout",
                    json={},
                    headers={"X-GMI-CSRF": state["csrf_token"]},
                )
                assert result.status_code == 200
                assert (await bootstrap(b))["authenticated"] is False
                await callback(b, await begin(b, "r5-b", "sign-in"))
                assert await owner(b) == owner_b
                passed("callback_replay_signout_signin_reuses_same_owner")

                for index, verified in enumerate((False, None, "true", 1)):
                    async with client() as rejected:
                        before = counts()
                        await callback(
                            rejected,
                            await begin(
                                rejected,
                                "r5-unverified-" + str(index),
                                verified=verified,
                            ),
                        )
                        assert counts() == before
                        assert (await bootstrap(rejected))["authenticated"] is False
                        assert auth.COOKIE not in rejected.cookies
                passed("signed_false_missing_wrong_type_email_never_activates")

                async with client() as conflict:
                    before = counts()
                    await callback(
                        conflict,
                        await begin(
                            conflict, "r5-other-subject", email="r5-a@example.test"
                        ),
                    )
                    assert counts() == before
                    assert (await bootstrap(conflict))["authenticated"] is False
                passed("same_email_different_subject_never_merges")

                for failing_commit in (1, 2):
                    async with client() as rejected:
                        query = await begin(
                            rejected, "r5-commit-" + str(failing_commit)
                        )
                        before = counts()
                        commit = PostgresqlAuthPersistenceUnitOfWork.commit
                        commits = [0]

                        def fail(uow: PostgresqlAuthPersistenceUnitOfWork) -> None:
                            commits[0] += 1
                            if commits[0] == failing_commit:
                                raise RuntimeError("Synthetic transaction failure")
                            commit(uow)

                        with patch.object(
                            PostgresqlAuthPersistenceUnitOfWork, "commit", fail
                        ):
                            result = await callback(rejected, query)
                        assert commits[0] >= failing_commit
                        assert counts() == before
                        assert auth.COOKIE not in rejected.cookies
                        assert all(
                            not value.startswith(auth.COOKIE + "=")
                            for value in result.headers.get_list("set-cookie")
                        )
                passed("callback_and_first_binding_commit_failure_publish_no_session")

                async with client() as expired:
                    query = await begin(expired, "r5-delayed")
                    before, tokens = counts(), provider.token_count
                    memory.now += timedelta(minutes=9)
                    elapsed[0] += 540
                    await callback(expired, query)
                    assert counts() == before and provider.token_count == tokens
                    assert auth.COOKIE not in expired.cookies
                    await callback(expired, await begin(expired, "r5-delayed"))
                    await owner(expired)
                passed("expired_verified_transaction_requires_explicit_fresh_signup")

                async with client() as first, client() as second:
                    q1 = await begin(first, "r5-concurrent")
                    q2 = await begin(second, "r5-concurrent")
                    before = counts()
                    await asyncio.gather(callback(first, q1), callback(second, q2))
                    assert counts()[:2] == (before[0] + 1, before[1] + 1)
                    authenticated = []
                    for browser in (first, second):
                        if (await bootstrap(browser))["authenticated"]:
                            authenticated.append(await owner(browser))
                    assert authenticated and len(set(authenticated)) == 1
                    await callback(first, await begin(first, "r5-concurrent"))
                    assert await owner(first) == authenticated[0]
                    assert counts()[:2] == (before[0] + 1, before[1] + 1)
                passed("concurrent_first_binding_and_reentry_keep_exactly_one_owner")

                for status in ("disabled", "deletion_pending", "deleted"):
                    with admin.begin() as connection:
                        connection.execute(
                            text(
                                "UPDATE gmi.users SET status=:status, "
                                "deleted_at=:deleted WHERE user_id=:id"
                            ),
                            {
                                "status": status,
                                "id": owner_b,
                                "deleted": memory.now if status == "deleted" else None,
                            },
                        )
                    async with client() as rejected:
                        before = counts()
                        await callback(rejected, await begin(rejected, "r5-b"))
                        assert (
                            counts() == before and auth.COOKIE not in rejected.cookies
                        )
                        assert (
                            scalar(
                                "SELECT status FROM gmi.users WHERE user_id=:id",
                                id=owner_b,
                            )
                            == status
                        )
                passed("signup_does_not_restore_disabled_or_closing_identity")

    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4it0016")
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        with installed_offline_cli_guards():
            try:
                socket.create_connection(("synthetic-provider.example.invalid", 443))
            except OfflineIsolationViolation:
                pass
            else:
                raise AssertionError("Outbound guard inactive")
            asyncio.run(run())
        assert not memory.bindings and not memory.rows
        passed("real_pg_uows_only_no_memory_authentication_or_live_requests")
    finally:
        runtime.dispose()
        migration.dispose()
        admin.dispose()


if __name__ == "__main__":
    for name in tuple(os.environ):
        if name.upper().startswith(("GMI_", "OPENAI_")):
            del os.environ[name]
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    try:
        verify(arguments.container, arguments.output)
    except Exception as error:
        print("R5 PG gate failed: " + type(error).__name__, file=sys.stderr)
        raise SystemExit(1) from None
