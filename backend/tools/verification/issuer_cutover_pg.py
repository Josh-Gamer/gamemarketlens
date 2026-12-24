"""Isolated PostgreSQL issuer cutover with real session and report boundaries."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import traceback
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import sleep
from unittest.mock import patch
from urllib.parse import parse_qs
from uuid import UUID, uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.issuer_cutover import (
    PLAN_ATTRIBUTE,
    IssuerCutoverPlan,
    IssuerInventory,
    migrate_issuer,
    review_issuer_inventory,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from game_market_intel.storage.postgresql.private_research_catalog import (
    admit_private_catalog,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.postgresql.visual_cache_schema import (
    upgrade_visual_cache_schema,
)
from game_market_intel.storage.postgresql.visual_schema import install_visual_schema
from tools.verification import password_absence_oidc as oidc
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_revalidation_cases import (
    CONFIG,
    ISSUER,
    MANAGEMENT,
    issue,
)
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as verify_profiles

BACKEND = Path(__file__).resolve().parents[2]
NEW = "https://login.synthetic-gmi.example.invalid/"


def gateway_for(resources, issuer, *, absent_first=True, wire_sink=None):
    admin, _, _, _, _, checker, owners = resources
    shared = admit_revalidation_principal(checker)
    cfg = replace(MANAGEMENT, issuer=issuer, tenant_issuer=ISSUER)
    reset = (
        (datetime.now(UTC) - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    )

    def respond(request):
        assert request.url.host == "synthetic-r5.us.auth0.com"
        assert "cookie" not in request.headers
        if request.method == "POST":
            assert json.loads(request.content)["audience"] == ISSUER + "api/v2/"
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-cutover-token",
                    token_type="Bearer",
                    expires_in=600,
                    scope="read:users",
                ),
            )
        subject = request.url.path.removeprefix("/api/v2/users/")
        assert subject in {
            "auth0|independent-" + str(931 + index) for index in range(len(owners))
        }
        return httpx.Response(
            200,
            json={
                "user_id": subject,
                "identities": [
                    dict(
                        connection=cfg.connection,
                        provider="auth0",
                        user_id=subject.removeprefix("auth0|"),
                        isSocial=False,
                    )
                ],
                **(
                    {"last_password_reset": reset}
                    if not absent_first or subject.endswith("932")
                    else {}
                ),
            },
        )

    if wire_sink is not None:
        wire_sink(respond)

    class TaskClient(ManagementPasswordClient):
        async def observe(self, *args, **kwargs):
            result = await super().observe(*args, **kwargs)
            with admin.connect() as c:
                now = c.scalar(text("SELECT clock_timestamp()"))
            delay = max(0, (result.received_at - now).total_seconds())
            assert delay < 0.5
            if delay:
                await asyncio.sleep(delay + 0.02)
            return result

    return PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        cfg,
        TaskClient(cfg, transport=httpx.MockTransport(respond)),
        shared_probe=shared,
    )


def readmit_gateway(resources, previous):
    """After a fixture migration, keep the same synthetic reset and client.

    Recreating the simulated account would change its password-reset time.
    The admitted checker must still be the original task-local principal.
    """
    checker = resources[5]
    if previous._closed or checker.url.host != "127.0.0.1":
        raise ValueError("Inactive or nonlocal checker.")
    url = SecretStr(checker.url.render_as_string(hide_password=False))
    # Constructor validates the URL without opening a connection. Never probe
    # another task, including on a reused loopback endpoint.
    candidate = PasswordRevalidationGateway(
        url, previous._configuration, previous._client
    )
    if candidate._parameters != previous._parameters:
        raise ValueError("Different checker identity.")
    shared = admit_revalidation_principal(checker)
    current = PasswordRevalidationGateway(
        url,
        previous._configuration,
        previous._client,
        shared_probe=shared,
    )
    if current._parameters != previous._parameters:
        raise ValueError("Different checker identity.")
    return current


def unchanged_rows(admin):
    with admin.connect() as c:
        return {
            table: c.execute(
                text(
                    f"SELECT to_jsonb(t) FROM gmi.{table} t ORDER BY to_jsonb(t)::text"
                )
            )
            .scalars()
            .all()
            for table in (
                "users",
                "automatic_reports",
                "automatic_report_artifacts",
                "owner_password_security",
                "password_change_receipts",
                "password_revalidation_budget",
            )
        }


def prepare(resources):
    admin, runtime, _, _, _, _, owners = resources
    with runtime.operator_engine.begin() as c:
        assert c.scalar(text("SELECT gmi.adopt_password_absence(:r)"), {"r": uuid4()})
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.authentication_control_state "
                "SET registration_enabled=false,"
                "version=2,changed_by=:owner,changed_at=clock_timestamp(),"
                "change_reason='synthetic issuer cutover'"
            ),
            {"owner": owners[0]},
        )
        for seed, owner in zip((931, 932), owners, strict=True):
            c.execute(
                text("UPDATE gmi.external_identities SET subject=:s WHERE user_id=:o"),
                {"s": f"auth0|independent-{seed}", "o": owner},
            )
        c.execute(
            text(
                "INSERT INTO gmi.password_first_bindings "
                "SELECT user_id,external_identity_id,:attempt,:digest,:session,"
                "clock_timestamp(),sha256(convert_to(issuer||chr(10)||subject,'UTF8')) "
                "FROM gmi.external_identities WHERE user_id=:owner"
            ),
            dict(attempt=uuid4(), digest=b"b" * 32, session=uuid4(), owner=owners[0]),
        )
    for index, owner in enumerate(owners, start=1):
        fixture = pg._report_fixture(
            owner, f"report-{index:012x}", pg._PUBLICATION_OPERATION
        )
        with Session(admin) as session, session.begin():
            pg._report_insert(session, fixture)
    gateway = gateway_for(resources, ISSUER)
    issued = []
    for seed, owner in zip((931, 932), owners, strict=True):
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:o"
                ),
                {"o": owner},
            )
        request, result = issue(
            runtime, owner, identity, seed, V2, revalidate=gateway.ensure
        )
        issued.append((request, result))
    gateway.close()
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.password_change_signals "
                "SELECT sha256(convert_to(issuer||chr(10)||subject,'UTF8')),"
                "clock_timestamp() FROM gmi.external_identities WHERE user_id=:o"
            ),
            {"o": owners[1]},
        )
        c.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp(),"
                "revocation_reason='synthetic-prior-revocation' WHERE session_id=:s"
            ),
            {"s": issued[1][0].session_id},
        )
    return issued


def check_owned_reports(resources, gateway, owner, sid, index):
    admin, runtime, *_ = resources
    with admin.connect() as c:
        row = (
            c.execute(
                text("SELECT * FROM gmi.application_sessions WHERE session_id=:s"),
                {"s": sid},
            )
            .mappings()
            .one()
        )
    assert row["user_id"] == owner
    proof = BusinessSessionAuthorization(
        owner,
        sid,
        bytes(row["session_token_hash"]),
        row["absolute_expires_at"],
        V2,
        row["idle_expires_at"],
    )
    with (
        authorization_scope(proof),
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated,
            owner_user_id=owner,
            revalidate=gateway.ensure,
        ) as unit,
    ):
        own = unit.automatic_reports.read_active(f"report-{index:012x}")
        assert own.report.report_id == f"report-{index:012x}"
        try:
            unit.automatic_reports.read_active(f"report-{3 - index:012x}")
        except PersistenceNotFoundError:
            pass
        else:
            raise AssertionError("Cross-owner report read accepted.")


async def after_login(resources):
    admin, runtime, _, _, _, _, owners = resources
    gateway = gateway_for(resources, NEW)
    original_config = oidc.config
    same = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
    with (
        patch.object(oidc, "ISSUER", NEW),
        patch.object(oidc, "ORIGIN", ORIGIN),
        patch.object(
            oidc,
            "config",
            lambda: replace(original_config(), public_sign_up_enabled=False),
        ),
    ):
        provider = oidc.SignedProvider()
        app = oidc.make_app(runtime, provider, gateway.ensure)
        async with app.router.lifespan_context(app):
            for index, (seed, owner) in enumerate(
                zip((931, 932), owners, strict=True), 1
            ):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app),
                    base_url=ORIGIN,
                    follow_redirects=False,
                ) as browser:
                    for wrong in (True, False):
                        started = await browser.post(
                            "/api/v1/auth/sign-in", headers=same, json={}
                        )
                        query = provider.authorize(started, seed=seed)
                        code = parse_qs(query)["code"][0]
                        provider.codes[code]["claims"]["sub"] = (
                            f"auth0|independent-{seed}"
                        )
                        if wrong:
                            provider.codes[code]["claims"]["iss"] = ISSUER
                        returned = await browser.get(
                            "/api/v1/auth/callback?" + query, headers=oidc.NAV
                        )
                        assert returned.status_code == (401 if wrong else 303), (
                            "callback",
                            wrong,
                            returned.status_code,
                        )
                        session = (
                            await browser.get("/api/v1/session", headers=same)
                        ).json()["data"]
                        assert session["authenticated"] is not wrong
                    sid = UUID(session["session"]["session_id"])
                    await asyncio.to_thread(
                        check_owned_reports, resources, gateway, owner, sid, index
                    )
    gateway.close()
    print("Signed new-domain OIDC, old-issuer rejection and same-owner reports: PASS")


def verify_failed_write_rollback(resources, migration, plan):
    from game_market_intel.storage.postgresql import issuer_cutover as cutover

    admin, runtime, *_ = resources
    tables = cutover._TABLES

    def snapshot():
        with admin.connect() as c:
            return {
                t: c.execute(
                    text(
                        f"SELECT to_jsonb(r) FROM gmi.{t} r ORDER BY to_jsonb(r)::text"
                    )
                )
                .scalars()
                .all()
                for t in tables
            }

    before = snapshot()
    for engine in (runtime.authenticated_engine, runtime.auth_engine):
        with engine.begin() as c:
            try:
                migrate_issuer(c, plan)
            except ValueError as error:
                assert "migration principal" in str(error) or "membership" in str(error)
            else:
                raise AssertionError("Application principal admitted for migration.")
    original = cutover._change

    def abort_after_changes(connection, selected):
        original(connection, selected)
        raise ValueError("synthetic abort after all writes")

    with patch.object(cutover, "_change", abort_after_changes), migration.begin() as c:
        try:
            migrate_issuer(c, plan)
        except ValueError as error:
            assert str(error) == "synthetic abort after all writes"
        else:
            raise AssertionError("Injected abort was not raised.")
    assert snapshot() == before
    with admin.connect() as c:
        admit_private_catalog(c)
    print("Runtime migration denial and rollback after all writes: PASS")


def verify(resources, output):
    admin, _, url, roles, _, _, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.begin() as c:
            install_visual_schema(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4tr0029")
        with migration.begin() as c:
            upgrade_visual_cache_schema(c)
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4pa0030")
        issued = prepare(resources)
        before = unchanged_rows(admin)
        with migration.connect() as c:
            inventory = review_issuer_inventory(c, ISSUER)
            c.rollback()
        plan = IssuerCutoverPlan(
            ISSUER, NEW, CONFIG.tenant, CONFIG.connection_id, ORIGIN, inventory, True
        )
        # Committing a caught rejection must preserve both policies and data.
        for candidate, reason in (
            (None, "explicit plan required"),
            (
                replace(plan, inventory=IssuerInventory(1, "a" * 64)),
                "inventory changed",
            ),
            (plan, "work not drained"),
        ):
            with migration.begin() as c:
                try:
                    migrate_issuer(c, candidate)
                except ValueError as error:
                    assert reason in str(error)
                else:
                    raise AssertionError(
                        "Missing/changed inventory or inflight work accepted."
                    )
            assert unchanged_rows(admin) == before
            with admin.connect() as c:
                admit_private_catalog(c)
        sleep(16)  # Real request drain interval, never rewrite recorded deadlines.
        verify_failed_write_rollback(resources, migration, plan)
        with admin.begin() as c:
            c.execute(
                text(
                    "INSERT INTO gmi.password_change_signals "
                    "VALUES(:h,clock_timestamp())"
                ),
                {"h": hashlib.sha256(b"unknown synthetic identity").digest()},
            )
        with migration.begin() as c:
            try:
                migrate_issuer(c, plan)
            except ValueError as error:
                assert "unmapped password history" in str(error)
            else:
                raise AssertionError("Unknown password signal was discarded.")
        with admin.begin() as c:
            c.execute(
                text("DELETE FROM gmi.password_change_signals WHERE identity_key=:h"),
                {"h": hashlib.sha256(b"unknown synthetic identity").digest()},
            )
        with migration.connect() as c:
            config = pg._alembic_config(c)
            config.attributes[PLAN_ATTRIBUTE] = plan
            command.upgrade(config, "r5ic0031")
        assert unchanged_rows(admin) == before
        with admin.connect() as c:
            admit_private_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r5ic0031"
            )
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.external_identities WHERE issuer=:i"
                    ),
                    {"i": NEW},
                )
                == 2
            )
            assert (
                c.scalar(text("SELECT count(*) FROM gmi.password_change_signals")) == 2
            )
            for index, (request, _) in enumerate(issued):
                reason = c.scalar(
                    text(
                        "SELECT revocation_reason FROM gmi.application_sessions "
                        "WHERE session_id=:s"
                    ),
                    {"s": request.session_id},
                )
                assert reason == (
                    "issuer_domain_cutover"
                    if index == 0
                    else "synthetic-prior-revocation"
                )
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM pg_policies "
                        "WHERE policyname='issuer_cutover_transaction'"
                    )
                )
                == 0
            )
        verify_profiles(resources, "gml-security-v3-private")
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(after_login(resources))
        output.mkdir(parents=True)
        (output / "result.json").write_text(
            json.dumps(
                dict(
                    migration="r5ic0031",
                    identities=2,
                    reports=2,
                    same_owner_preserved=True,
                    strict_issuer=True,
                    sc3_unchanged=True,
                    provider_calls=0,
                    model_calls=0,
                    production_sql=0,
                ),
                indent=2,
            ),
            encoding="utf-8",
        )
        print("Issuer data migration, password history, rollback and SC3: PASS")
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.verification.issuer_cutover_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    try:
        with installed_offline_cli_guards(), database(args.container) as resources:
            verify(resources, args.output)
    except Exception as error:
        # The BFF intentionally redacts lifecycle errors; this is synthetic-only.
        cause = error
        while cause.__context__ is not None:
            cause = cause.__context__
        traceback.print_exception(type(cause), cause, cause.__traceback__)
        raise


if __name__ == "__main__":
    main()
