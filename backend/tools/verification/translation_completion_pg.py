"""Isolated SC29 completion diagnosis with synthetic queued model responses."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.authentication.research_session_policy import V3
from tools.verification import daily_product_pipeline_setup as setup
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


class QueuedWire(ProductWire):
    identity_fault = False
    rollback_resources = None

    def create(self, **request):
        self.completed = super().create(**request)
        return dict(self.completed, status="queued", usage=None, output=[])

    def retrieve(self, response_id):
        assert response_id == self.completed["id"]
        if QueuedWire.rollback_resources is not None:
            from tools.verification.bound_completion_atomic import verify as atomic

            resources = QueuedWire.rollback_resources
            QueuedWire.rollback_resources = None
            atomic(resources, self)
        if self.fault in {"expire_revalidation", "identity_unavailable", "revoked"}:
            with self.admin.begin() as c:
                c.exec_driver_sql(
                    "UPDATE gmi.password_revalidation_requests SET "
                    "started_at=started_at-interval '601 seconds',"
                    "deadline=deadline-interval '601 seconds',"
                    "valid_until=valid_until-interval '601 seconds',"
                    "received_at=received_at-interval '601 seconds',"
                    "decision_at=decision_at-interval '601 seconds',"
                    "confirmed_at=confirmed_at-interval '601 seconds'"
                )
                c.exec_driver_sql(
                    "UPDATE gmi.password_revalidation_observations "
                    "SET valid_until=valid_until-interval '601 seconds'"
                )
                if self.fault == "revoked":
                    c.exec_driver_sql(
                        "UPDATE gmi.application_sessions "
                        "SET revoked_at=clock_timestamp(),"
                        "revocation_reason='user_logout' WHERE session_id=("
                        "SELECT session_id FROM gmi.report_translation_attempts "
                        "ORDER BY created_at DESC LIMIT 1)"
                    )
            if self.fault == "identity_unavailable":
                QueuedWire.identity_fault = True
        return self.completed


def protected_setup(resources):
    original = setup.gateway_for

    def gateway(*args, wire_sink, **kwargs):
        def receive(real):
            def handler(request):
                if QueuedWire.identity_fault:
                    return httpx.Response(503)
                return real(request)

            wire_sink(handler)

        return original(*args, wire_sink=receive, **kwargs)

    with patch.object(setup, "gateway_for", gateway):
        return prepare(
            resources,
            capacity_wire=QueuedWire,
            session_policy=V3,
            browser_revalidation=True,
        )


def verify(resources, output, mode):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.exec_driver_sql(
                "CREATE ROLE gmi_administration_runtime NOLOGIN NOSUPERUSER "
                "NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6an0060")
        if mode != "original":
            from tools.verification.bound_completion_preparation import (
                prepare as upgrade,
            )

            upgrade(admin, migration, output, capture=mode == "prepare")
            if mode == "prepare":
                return
    finally:
        migration.dispose()
    app, headers, fixtures, observations, clients, faults = protected_setup(resources)
    if mode == "acceptance":
        QueuedWire.rollback_resources = resources
    with admin.connect() as c:
        report = c.scalar(
            text(
                "SELECT report_id FROM gmi.automatic_reports "
                "WHERE owner_user_id=:owner "
                "AND report_family='joint_game_evidence' ORDER BY saved_at DESC LIMIT 1"
            ),
            {"owner": owners[0]},
        )
    assert report
    path = "/api/v1/reports/" + report + "/translation?language=zh-CN"

    async def run():
        async with diagnostic_lifespan(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                auth = await client.get("/api/v1/session", headers=headers[0])
                assert auth.status_code == 200, auth.text
                headers[0]["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]
                if mode == "acceptance":
                    from tools.verification.bound_completion_pipeline import (
                        verify as pipeline,
                    )

                    # The atomic probe is translation-specific, after this root flow.
                    QueuedWire.rollback_resources = None
                    await pipeline(client, headers[0], resources, faults, observations)
                    QueuedWire.rollback_resources = resources
                results = []
                prior = None
                next_mode = "add"
                cases = ["", "expire_revalidation"]
                if mode == "acceptance":
                    cases += ["identity_unavailable", "revoked"]
                for fault in cases:
                    faults[0] = fault
                    QueuedWire.identity_fault = False
                    with admin.connect() as c:
                        saved_before = c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.report_translation_artifacts"
                            )
                        )
                    result = await client.post(
                        path,
                        headers=dict(headers[0], **{"Idempotency-Key": str(uuid4())}),
                        json={"mode": next_mode, "prior_attempt": prior},
                    )
                    print(
                        json.dumps(
                            {
                                "case": fault or "baseline",
                                "status": result.status_code,
                                "error_code": result.json()
                                .get("error", {})
                                .get("code"),
                            }
                        ),
                        flush=True,
                    )
                    results.append(result.status_code)
                    if mode == "acceptance":
                        from tools.verification.bound_completion_cases import (
                            verify_result,
                        )

                        verify_result(
                            resources,
                            clients[-1],
                            fault,
                            saved_before,
                            result.status_code,
                        )
                    if fault == "identity_unavailable":
                        QueuedWire.identity_fault = False
                        # A failed provider request keeps its finite uncertainty fence.
                        # Restore the wire, then wait for that recorded fence; never
                        # delete its receipt or invent a fresh password observation.
                        with admin.connect() as c:
                            remaining = c.scalar(
                                text(
                                    "SELECT greatest(0,extract(epoch FROM "
                                    "max(deadline)+interval '5 seconds'"
                                    "-clock_timestamp())) "
                                    "FROM gmi.password_revalidation_requests "
                                    "WHERE outcome='unknown'"
                                )
                            )
                        assert remaining is not None and 0 <= remaining <= 15
                        await asyncio.sleep(float(remaining) + 0.05)
                        saved = await client.get(
                            path + "&revision=" + prior, headers=headers[0]
                        )
                        assert (
                            saved.status_code == 200 and saved.json()["data"]["report"]
                        )
                        view = await client.get(path, headers=headers[0])
                        assert view.status_code == 200, view.text
                        prior = view.json()["data"]["attempt_id"]
                        next_mode = "retry"
                    if result.status_code == 200:
                        view = await client.get(path, headers=headers[0])
                        assert view.status_code == 200, view.text
                        prior = view.json()["data"]["attempt_id"]
                        next_mode = "retranslate"
                    elif mode == "original":
                        break
                return results

    with mock_source_sockets(fixtures):
        result = asyncio.run(run())
    if mode == "original":
        assert result == [200, 503], result
    else:
        assert result[:2] == [200, 200] and len(result) == 4, result
        assert all(code in {401, 403, 503} for code in result[2:]), result
        assert len(observations) == 9
        from tools.verification.bound_completion_cases import verify as cases

        cases(resources, output)
    print(
        json.dumps(
            {
                "statuses": result,
                "synthetic_calls": len(observations),
                "live_provider_calls": 0,
            }
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument(
        "--mode", choices=("original", "prepare", "acceptance"), required=True
    )
    args = parser.parse_args()
    if not args.child:
        completed = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.translation_completion_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                "--mode",
                args.mode,
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(completed.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert args.output.is_absolute() and not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output, args.mode)


if __name__ == "__main__":
    main()
