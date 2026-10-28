"""SC45 normal durable refusal: persisted reason, no paid dispatch or result."""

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
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.storage.postgresql import product_outcome_catalog as target
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pipeline_setup import (
    configure_local_cost,
    mock_source_sockets,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.product_queue_pipeline import prepare_queue
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH


def verify(resources, output):
    admin, runtime, url, roles, *_, owners = resources
    app, headers, fixtures, observations, clients, control, configure, counts = (
        prepare_queue(resources, output / "foundation", news_product=True)
    )

    def cost(enabled):
        with Session(runtime.operator_engine) as session:
            configure_local_cost(
                session,
                calibrated_cost_policy(),
                limit=10_000_000_000,
                concurrent=2,
                enabled=enabled,
            )
            session.commit()

    control.update(revision=3, accepting=False, claiming=False)
    configure()
    cost(False)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        # The normal Alembic path passes SC44 before adopting its successor.
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r6af0075")
        before_upgrade = snapshot_data(admin)
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", target.REVISION)
            target.admit_product_outcome_catalog(connection)
            assert catalog_fingerprint(target.product_outcome_snapshot(connection)) == (
                target.PRODUCT_OUTCOME_SHA256
            )
        assert snapshot_data(admin) == before_upgrade
    finally:
        migration.dispose()
    cost(True)
    control.update(revision=4, accepting=True)
    configure()
    fail_sources = False
    requests_after_prepare = []
    base_transport = fixtures.transport

    def transport(stream):
        original = base_transport(stream)

        async def wire(request):
            if fail_sources:
                requests_after_prepare.append(
                    (stream, request.method, request.url.path)
                )
                return httpx.Response(503, json={"error": "synthetic unavailable"})
            return await original.handle_async_request(request)

        return httpx.MockTransport(wire)

    receipt = {}

    async def run():
        nonlocal fail_sources
        async with diagnostic_lifespan(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for owner_headers in headers:
                    response = await client.get(
                        "/api/v1/session", headers=owner_headers
                    )
                    assert response.status_code == 200
                    owner_headers["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
                with admin.connect() as connection:
                    seeded = tuple(
                        connection.scalars(
                            text(
                                "SELECT report_id FROM gmi.automatic_reports "
                                "WHERE owner_user_id=:o AND lifecycle_state='active'"
                            ),
                            dict(o=owners[1]),
                        )
                    )
                for report in seeded:
                    deleted = await client.request(
                        "DELETE",
                        "/api/v1/reports/" + report,
                        headers=headers[1],
                        json={},
                    )
                    assert deleted.status_code == 200
                found = await client.post(
                    SEARCH,
                    headers=headers[1],
                    json=dict(game_name="Clockwork Orchard", language="en"),
                )
                assert found.status_code == 200
                prepared = await client.post(
                    PREPARE,
                    headers=headers[1],
                    json=dict(
                        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                    ),
                )
                assert prepared.status_code == 200
                body = dict(
                    selection=prepared.json()["data"]["selection"], report_language="en"
                )
                identity = uuid4()
                owned = dict(headers[1], **{"Idempotency-Key": str(identity)})
                path = "/api/v1/research-products/" + str(identity)
                before = counts()
                with admin.connect() as c:
                    saved_before = c.scalar(
                        text("SELECT count(*) FROM gmi.automatic_reports")
                    )
                accepted = await client.post(GENERATE, headers=owned, json=body)
                assert accepted.status_code == 202, accepted.json().get("errors")
                assert accepted.json()["data"]["state"] == "queued"
                assert counts() == before
                replay = await client.post(GENERATE, headers=owned, json=body)
                assert replay.status_code == 202
                assert replay.json()["data"] == accepted.json()["data"]
                assert (await client.get(path, headers=headers[0])).status_code == 404
            # Source failures occur after reliable identity and durable acceptance.
            # The submitting HTTP client is already closed.
            fail_sources = True
            control.update(revision=5, claiming=True)
            configure()
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as reopened:
                seen = []
                async with asyncio.timeout(60):
                    while True:
                        response = await reopened.get(path, headers=headers[1])
                        assert response.status_code in (200, 202)
                        job = response.json()["data"]
                        seen.append((job["state"], job["phase"]))
                        if response.status_code == 200:
                            break
                        await asyncio.sleep(1)
                assert job["state"] == "failed", (job, seen, observations)
                assert job["report_id"] is None
                refusal = job["evidence_refusal"]
                assert refusal["reason"] == "insufficient_evidence"
                assert len(refusal["sources"]) == 6
                with admin.connect() as c:
                    raw = c.scalar(
                        text(
                            "SELECT state FROM gmi.daily_product_attempts "
                            "WHERE owner_user_id=:o AND attempt_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    )
                    assert isinstance(raw, dict) and "stages" in raw
                    attempt = ProductAttempt.model_validate_json(json.dumps(raw))
                    terminal = c.execute(
                        text(
                            "SELECT command_content IS NULL,quote_content IS NULL,"
                            "credential_digest IS NULL,reservation_pending,"
                            "worker_id IS NULL FROM gmi.product_jobs "
                            "WHERE owner_user_id=:o AND request_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    ).one()
                    assert (
                        c.scalar(text("SELECT count(*) FROM gmi.automatic_reports"))
                        == saved_before
                    )
                    assert (
                        c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.daily_product_events "
                                "WHERE owner_user_id=:o AND attempt_id=:a "
                                "AND action='evidence_refusal'"
                            ),
                            dict(o=owners[1], a=identity),
                        )
                        == 1
                    )
                    assert (
                        c.scalar(text("SELECT gmi.security_contract_version()"))
                        == target.CONTRACT
                    )
                assert attempt.closed_at is not None and not attempt.successful_report
                assert attempt.original is None and attempt.result is None
                assert attempt.evidence_refusal is not None
                assert attempt.evidence_refusal.public() == refusal
                assert not attempt.dispatched and not observations
                assert attempt.held_units == attempt.spent_units == 0
                assert tuple(terminal) == (True, True, True, False, True)
                assert counts()[:3] == before[:3]
                assert counts()[3:5] == (before[3] + 1, before[4] + 1)
                listing = await reopened.get(
                    "/api/v1/research-products", headers=headers[1]
                )
                assert listing.status_code == 200
                assert (
                    str(identity) in listing.text
                    and "insufficient_evidence" in listing.text
                )
                foreign = await reopened.get(
                    "/api/v1/research-products", headers=headers[0]
                )
                assert foreign.status_code == 200 and str(identity) not in foreign.text
                finished = counts()
                source_count = len(requests_after_prepare)
                replay = await reopened.post(GENERATE, headers=owned, json=body)
                assert replay.status_code == 200 and replay.json()["data"] == job
                assert (
                    counts() == finished and len(requests_after_prepare) == source_count
                )
                (output / "stored-attempt.json").write_text(
                    json.dumps(raw, indent=2) + "\n", encoding="utf-8"
                )
                (output / "public-result.json").write_text(
                    json.dumps(job, indent=2) + "\n", encoding="utf-8"
                )
                receipt.update(
                    request_id=str(identity),
                    schema=target.CONTRACT,
                    alembic_revision=target.REVISION,
                    state=job["state"],
                    evidence_refusal=refusal,
                    model_calls=len(observations),
                    source_requests=requests_after_prepare,
                    original_client_disconnected=True,
                    replay_without_dispatch=True,
                    owner_isolation=True,
                    persisted_refusal_events=1,
                    full_success=False,
                    dispatched_product_attempts=0,
                    new_reports=0,
                    spent_units=attempt.spent_units,
                    held_units=attempt.held_units,
                    execution_inputs_purged=True,
                    worker_released=True,
                    migration_existing_rows_conserved=True,
                    production=False,
                    live_provider_calls=0,
                )

    with (
        patch.object(fixtures, "transport", side_effect=transport),
        mock_source_sockets(fixtures),
    ):
        asyncio.run(run())
    assert all(client.closed for client in clients)
    (output / "result.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.product_evidence_refusal_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
