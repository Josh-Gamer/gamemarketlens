"""Disconnected task-PG rehearsal through the real Render application factory.

Only the test bootstrap creates roles. No production URLs or provider inputs.
The calling verifier still owns the protected-data, ACL and recovery checks.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch
from uuid import UUID

import httpx
from sqlalchemy import URL, Engine, event, make_url
from sqlalchemy.pool import QueuePool

from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.render_entry import CA_BUNDLE, prepare_render_app
from game_market_intel.authentication.research_session_policy import V3
from tools.database_diagnostics import Stage, capture
from tools.database_lifecycle import CHECKS, Startup
from tools.database_plan import digest
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_startup import startup_inputs
from tools.verification.itad_fixtures import KEY
from tools.verification.migration_rehearsal import _target
from tools.verification.offline_isolation import attest_offline_cli_guards
from tools.verification.product_queue_linux_boundary import namespace_suffix

PROFILE = (
    "render-auth0-administration-v1",
    "password-recovery-and-revalidation",
    "joint_trial",
    "durable",
    "closed-experiment",
    V3,
)
HOST = "fixture.neon.tech"


def _local(engine: Engine, db: str, principal: str) -> None:
    uri = engine.url
    assert (uri.host, uri.database, uri.username) == ("127.0.0.1", db, principal)
    with engine.connect() as c:
        info = c.connection.driver_connection.info
        assert (info.hostaddr, info.dbname, info.user) == ("127.0.0.1", db, principal)
        assert c.exec_driver_sql(
            "SELECT current_user=session_user AND session_user=%s", (principal,)
        ).scalar_one()


def _settings(resources, root: Path, web: URL):
    from tests.unit.test_web_bundle import write_bundle

    admin = resources[0]
    values, factories, outbound = startup_inputs(resources, V3)
    with admin.connect() as c:
        trial, subject = c.exec_driver_sql(
            "SELECT trial_id,owner_user_id FROM gmi.research_trials WHERE NOT closed"
        ).one()
        assert c.exec_driver_sql(
            "SELECT NOT EXISTS (SELECT FROM gmi.product_jobs) "
            "AND NOT EXISTS (SELECT FROM gmi.model_queue)"
        ).scalar_one()
    write_bundle(root)
    values.update(
        RENDER="true",
        RENDER_EXTERNAL_HOSTNAME="synthetic.onrender.com",
        GMI_RENDER_INGRESS="tls-only-free-custom-origin",
        PGSSLROOTCERT=CA_BUNDLE,
        GMI_WEB_BUNDLE_ROOT=str(root),
        GMI_BFF_ADMINISTRATION_MODE="candidate",
        GMI_BFF_ADMINISTRATION_DATABASE_URL=web.render_as_string(hide_password=False),
        GMI_BFF_RESEARCH_MODE="joint_trial",
        GMI_BFF_PRODUCT_QUEUE_ENABLED="true",
        GMI_BFF_ITAD_API_KEY=KEY,
        GMI_BFF_IGDB_CLIENT_ID="offline",
        GMI_BFF_IGDB_CLIENT_SECRET="synthetic-secret",
        GMI_BFF_RESEARCH_TRIAL=json.dumps(
            dict(
                version="private-research-v2",
                trial_id=str(trial),
                owner_user_id=str(subject),
            )
        ),
    )
    names = set()
    for key in tuple(values):
        if key.endswith("_DATABASE_URL"):
            url = make_url(values[key])
            assert url.host == "127.0.0.1" and url.database == web.database
            names.add(url.username)
            values[key] = (
                url.set(host=HOST)
                .update_query_dict({"sslmode": "verify-full", "connect_timeout": "5"})
                .render_as_string(hide_password=False)
            )
    assert len(names) == 6 and None not in names
    return values, factories, outbound, names


async def _exercise(resources, root: Path, web: URL, contract: str):
    values, factories, outbound, principals = _settings(resources, root, web)
    opened: dict[str, QueuePool] = {}
    disposed: list[str] = []
    workers: list[BffProductJobWorker] = []
    observed: list[tuple[str, bool]] = []

    def engine(url: URL) -> Engine:
        login = url.username
        assert login and login in principals and login not in opened
        assert url.host == HOST and url.database == web.database
        assert url.query["sslmode"] == "verify-full"
        instance = factories.engine(
            url.update_query_dict({"hostaddr": "127.0.0.1", "sslrootcert": CA_BUNDLE})
        )
        assert isinstance(instance.pool, QueuePool)
        opened[login] = instance.pool

        @event.listens_for(instance, "engine_disposed")
        def record(_engine):
            disposed.append(login)

        return instance

    start = BffProductJobWorker.start
    report = BffResearchObservation.comparison_adapter

    def worker(self):
        start(self)
        workers.append(self)

    def boundary(self, *, catalog, configured):
        report(self, catalog=catalog, configured=configured)
        observed.append((catalog, configured))

    app = prepare_render_app(values, factories=replace(factories, engine=engine))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test.invalid"
    ) as client:
        cold = (await client.get("/health/ready")).status_code
        assert cold == 503
        with (
            patch.object(BffProductJobWorker, "start", worker),
            patch.object(BffResearchObservation, "comparison_adapter", boundary),
        ):
            async with app.router.lifespan_context(app):
                hot = (await client.get("/health/ready")).status_code
                assert hot == 204
                assert observed == [(contract, False)]
                assert opened.keys() == principals
                assert len(workers) == 1 and not disposed
                task = workers[0]._runner
                assert task is not None and not task.done()
        closed = (await client.get("/health/ready")).status_code
        assert closed == 503
        assert task.done() and not task.cancelled() and task.exception() is None
        assert workers[0]._stopping and not workers[0]._active
    assert not outbound and sorted(disposed) == sorted(opened)
    assert all(p.checkedin() == p.checkedout() == 0 for p in opened.values())
    return (cold, hot, closed), len(disposed)


def script_pin() -> str:
    """Bind migration entry points, Alembic versions and imported catalog code."""
    base = Path(__file__).resolve().parents[2]
    paths = [base / "alembic.ini"]
    for folder in ("alembic", "src/game_market_intel/storage/postgresql"):
        files = [p for p in (base / folder).rglob("*") if p.suffix in {".py", ".sql"}]
        assert files
        paths.extend(files)
    return digest(
        {
            p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths
        }
    )


def rehearse(
    resources,
    migration: Engine,
    task: UUID,
    before: ModuleType,
    after: ModuleType,
    *,
    commit: str,
    closeout_seal: str | None = None,
) -> tuple[Startup, Startup]:
    """Upgrade a disposable labelled fixture only. Never called by a live adapter."""
    from tools.verification.catalog_measurement import measure
    from tools.verification.evaluation_postgresql import (
        LEGACY_PAIRS,
        _check,
        _closeout_upgrade,
    )
    from tools.verification.evaluation_postgresql import _exercise as rollback

    with capture(Stage.SETUP):
        attest_offline_cli_guards()
        assert re.fullmatch("[0-9a-f]{40}", commit) and len(set(commit)) > 1
        scripts = script_pin()
        db, login = _target(migration)
        suffix = namespace_suffix("gmi-r6-" + task.hex[:12], task)
        assert db == "gmi_g16w_" + suffix
        admin = resources[0]
        _local(migration, db, login)
        _local(admin, db, "gmi_g16w_admin_" + suffix)
        assert resources[2] == admin.url
        web_login = "gmi_web_" + suffix
        password = "synthetic-web-" + suffix
        web = admin.url.set(username=web_login, password=password)
        with admin.begin() as c:
            server = int(c.exec_driver_sql("SHOW server_version_num").scalar_one())
            c.exec_driver_sql(
                f"CREATE ROLE {web_login} LOGIN PASSWORD '{password}' "
                "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
            c.exec_driver_sql(
                f"GRANT gmi_administration_runtime TO {web_login} "
                "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
            )

    rollback(migration, before, after, closeout_seal=closeout_seal)
    results: list[Startup] = []
    for contract in (before, after):
        if contract is after:
            with capture(Stage.UPGRADE), migration.connect() as c:
                if closeout_seal is None:
                    pg._run_alembic(c, "upgrade", after.REVISION)
                else:
                    with c.begin():
                        _closeout_upgrade(c, before, after, closeout_seal)
        with capture(Stage.READBACK), migration.connect() as c:
            _check(c, contract)
            contract.verify_upgrade(c)
            if contract is after and (before, after) not in LEGACY_PAIRS:
                measure(c, task, contract).verify(contract)
        with capture(Stage.PREFLIGHT), TemporaryDirectory() as scratch:
            statuses, released = asyncio.run(
                _exercise(resources, Path(scratch), web, contract.CONTRACT)
            )
        with capture(Stage.READBACK), migration.connect() as c:
            _check(c, contract)
            assert scripts == script_pin()
            pins = (
                contract.REVISION,
                contract.CONTRACT,
                contract.FULL_SHA256,
                contract.COMPACT_SHA256,
            )
            results.append(
                Startup(
                    commit,
                    scripts,
                    digest(PROFILE),
                    server,
                    digest(pins),
                    statuses,
                    released,
                    CHECKS,
                )
            )
    return results[0], results[1]
