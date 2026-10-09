"""Three finite SC21 product waves with protected reads, PDF and real ledgers.

Synthetic sources/models only. Run through research_capacity_budget --product
to impose the existing Windows aggregate 0.5 CPU / 512 MiB job before startup.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from threading import Event, Lock
from unittest.mock import patch
from uuid import uuid4

import httpx
import psutil
from sqlalchemy import select, text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.trial_policy import ResearchTrialWindow
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_pg import install
from tools.verification.daily_product_pipeline import STAGES
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_trial_http import PREPARE, SEARCH

WAVES = 3
RESPONSE_DELAY = 1.0


def prepare_capacity(resources, output, *, source_schedule=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            install(connection)
        if source_schedule:
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", "r4qw0053")
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", "r6ss0054")
    finally:
        migration.dispose()

    release, lock, calls = Event(), Lock(), []
    occupancy = {"active": 0, "peak": 0}

    class CapacityWire(ProductWire):
        def create(self, **request):
            name = request["text"]["format"]["name"]
            operation = request["metadata"]["gml_operation_id"]
            with lock:
                occupancy["active"] += 1
                occupancy["peak"] = max(occupancy["peak"], occupancy["active"])
                assert occupancy["active"] <= 2
                calls.append((operation, name))
                assert len(calls) <= WAVES * 3 * 5
            try:
                if not release.wait(timeout=45):
                    raise TimeoutError("Synthetic product wave was not released.")
                time.sleep(RESPONSE_DELAY)
                return super().create(**request)
            finally:
                with lock:
                    occupancy["active"] -= 1

    prepared = prepare(
        resources, capacity_wire=CapacityWire, discovery_wikidata=source_schedule
    )
    return prepared, release, calls, occupancy


def verify(resources, output, prepared, *, source_schedule=False):
    admin, _, _, _, _, _, owners = resources
    (app, headers, fixtures, observations, clients, _), release, calls, occupancy = (
        prepared
    )
    waves, retained = [], {}

    def originals():
        table = AutomaticReportArtifactRow.__table__
        with admin.connect() as connection:
            rows = connection.execute(
                select(table.c.owner_user_id, table.c.report_id, table.c.content).where(
                    table.c.artifact_kind == "json"
                )
            ).all()
        return {
            (str(owner), report): hashlib.sha256(bytes(content)).hexdigest()
            for owner, report, content in rows
        }

    def counters():
        with admin.connect() as connection:
            return tuple(
                connection.execute(
                    text(
                        "SELECT (SELECT spent_units FROM gmi.research_cost_control),"
                        "(SELECT held_units FROM gmi.research_cost_control),"
                        "(SELECT active_count FROM gmi.research_cost_control),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting'),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='ready')"
                    )
                ).one()
            )

    def state(identity):
        with admin.connect() as connection:
            value = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts WHERE attempt_id=:a"
                ),
                {"a": identity},
            )
        return ProductAttempt.model_validate_json(json.dumps(value))

    async def run():
        retained.update(originals())
        table = AutomaticReportArtifactRow.__table__
        with admin.connect() as connection:
            candidates = connection.scalars(
                select(table.c.content).where(
                    table.c.owner_user_id == owners[0], table.c.artifact_kind == "json"
                )
            ).all()
        joint = [
            JointReportExport.model_validate_json(bytes(raw))
            for raw in candidates
            if json.loads(bytes(raw))["schema_version"]
            == "selected_joint_game_evidence_v1"
        ]
        assert len(joint) == 3
        seed = next(
            item.report.report_id
            for item in joint
            if item.descriptor.scope.research_object.canonical_source_id == "100"
        )
        async with diagnostic_lifespan(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                bodies = []
                for item in headers:
                    auth = await client.get("/api/v1/session", headers=item)
                    assert auth.status_code == 200, auth.text
                    item["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]
                    if source_schedule:
                        found = await client.post(
                            SEARCH,
                            headers=item,
                            json={"game_name": "Clockwork Orchard", "language": "en"},
                        )
                        assert found.status_code == 200, found.text
                        statuses = found.json()["data"]["matches"]["provider_statuses"]
                        assert any(
                            row["provider"] == "igdb" and row["status"] == "completed"
                            for row in statuses
                        ), statuses
                    selected = await client.post(
                        PREPARE,
                        headers=item,
                        json={
                            "igdb_id": 1950,
                            "selected_title": "Clockwork Orchard",
                            "language": "en",
                        },
                    )
                    assert selected.status_code == 200, selected.text
                    bodies.append(
                        {
                            "selection": selected.json()["data"]["selection"],
                            "report_language": "zh-CN",
                        }
                    )
                for wave in range(WAVES):
                    release.clear()
                    started = time.perf_counter()
                    identities = [uuid4() for _ in owners]
                    owned_headers = [
                        dict(item, **{"Idempotency-Key": str(identity)})
                        for item, identity in zip(headers, identities, strict=True)
                    ]
                    before_calls = len(calls)
                    pending = [
                        asyncio.create_task(
                            client.post(GENERATE, headers=item, json=body)
                        )
                        for item, body in zip(owned_headers, bodies, strict=True)
                    ]
                    read_times = []
                    try:
                        deadline = time.monotonic() + 20
                        while (
                            counters()[2:4] != (2, 1) or len(calls) != before_calls + 2
                        ) and time.monotonic() < deadline:
                            assert not any(task.done() for task in pending), [
                                (task.result().status_code, task.result().text[:300])
                                for task in pending
                                if task.done()
                            ]
                            await asyncio.sleep(0.1)
                        assert counters()[2:4] == (2, 1), counters()
                        assert len(calls) == before_calls + 2
                        blocked = (counters(), len(calls), len(fixtures.requests))
                        path = "/api/v1/reports/" + seed

                        async def measured_read():
                            tick = time.perf_counter()
                            response = await client.get(path, headers=headers[0])
                            elapsed = (time.perf_counter() - tick) * 1000
                            assert response.status_code == 200, response.text[:300]
                            assert response.headers["cache-control"] == "no-store"
                            read_times.append(elapsed)

                        for _ in range(4):
                            await asyncio.gather(*(measured_read() for _ in range(3)))
                        strategy = await client.get(
                            path + "/strategy", headers=headers[0]
                        )
                        assert strategy.status_code == 200, strategy.text
                        analysis = strategy.json()["data"]["analysis"]
                        pdf_headers = dict(headers[0])
                        if analysis is not None:
                            pdf_headers["X-GML-Strategy-SHA256"] = analysis[
                                "analysis_sha256"
                            ]
                        render_started = Event()
                        real_render = PdfEngine.render

                        def observed_render(*args, **kwargs):
                            render_started.set()
                            return real_render(*args, **kwargs)

                        tick = time.perf_counter()
                        pdf_path = path + "/pdf" + ("?language=zh-CN" if wave else "")
                        with patch.object(PdfEngine, "render", observed_render):
                            pdf_task = asyncio.create_task(
                                client.post(pdf_path, headers=pdf_headers, json={})
                            )
                            try:
                                began = await asyncio.to_thread(render_started.wait, 10)
                                assert began, (
                                    (
                                        pdf_task.result().status_code,
                                        pdf_task.result().text[:300],
                                    )
                                    if pdf_task.done()
                                    else "PDF render not started within 10 seconds."
                                )
                                assert not pdf_task.done()
                                read_tick = time.perf_counter()
                                during = await client.get(path, headers=headers[0])
                                during_ms = (time.perf_counter() - read_tick) * 1000
                                assert during.status_code == 200, during.text[:300]
                                assert not pdf_task.done()
                            finally:
                                pdf = await pdf_task
                        pdf_ms = (time.perf_counter() - tick) * 1000
                        assert pdf.status_code == 200, pdf.text[:300]
                        assert pdf.content.startswith(b"%PDF-")
                        if analysis is not None:
                            assert (
                                pdf.headers["x-gml-strategy-sha256"]
                                == analysis["analysis_sha256"]
                            )
                        (output / f"wave-{wave + 1}.pdf").write_bytes(pdf.content)
                        assert blocked == (
                            counters(),
                            len(calls),
                            len(fixtures.requests),
                        )
                        release.set()
                        replies = await asyncio.wait_for(
                            asyncio.gather(*pending), timeout=90
                        )
                        assert [reply.status_code for reply in replies] == [200] * 3, [
                            (reply.status_code, reply.text[:300]) for reply in replies
                        ]
                    finally:
                        release.set()
                        await asyncio.gather(*pending, return_exceptions=True)

                    assert len(calls) - before_calls == 15
                    assert len(observations) == len(calls)
                    attempts = [state(identity) for identity in identities]
                    frozen = (counters(), len(calls), len(fixtures.requests))
                    reports = []
                    for index, attempt in enumerate(attempts):
                        assert (
                            attempt.successful_report and attempt.closed_at is not None
                        )
                        assert attempt.original is not None
                        assert len(attempt.stages) == 5
                        assert all(stage.state == "settled" for stage in attempt.stages)
                        bound_calls = [
                            (
                                str(stage.execution.request.operation_id),
                                name,
                            )
                            for stage, name in zip(attempt.stages, STAGES, strict=True)
                        ]
                        assert all(pair in calls[before_calls:] for pair in bound_calls)
                        report = attempt.original.report_id
                        reports.append(report)
                        path = "/api/v1/reports/" + report
                        raw = await client.get(
                            path + "/artifacts/json", headers=headers[index]
                        )
                        assert raw.status_code == 200, raw.text[:300]
                        original = JointReportExport.model_validate_json(raw.content)
                        assert original.report.report_id == report
                        strategic = await client.get(
                            path + "/strategy", headers=headers[index]
                        )
                        language = await client.get(
                            path + "/translation?language=zh-CN", headers=headers[index]
                        )
                        assert strategic.status_code == language.status_code == 200
                        assert strategic.json()["data"]["state"] == "completed"
                        assert language.json()["data"]["state"] == "completed"
                        replay = await client.post(
                            GENERATE, headers=owned_headers[index], json=bodies[index]
                        )
                        assert replay.status_code == 200, replay.text[:300]
                        assert replay.json()["data"]["state"] == "completed"
                        denied = await client.get(
                            path, headers=headers[(index + 1) % 3]
                        )
                        assert denied.status_code == 404, denied.text[:300]
                    assert frozen == (counters(), len(calls), len(fixtures.requests))
                    assert counters()[1:] == (0, 0, 0, 0), counters()
                    after = originals()
                    assert all(after[key] == digest for key, digest in retained.items())
                    retained.update(after)
                    seed = reports[0]
                    await asyncio.sleep(2)
                    waves.append(
                        {
                            "wave": wave + 1,
                            "saved_reports": reports,
                            "synthetic_model_calls": 15,
                            "waiting_with_two_active": True,
                            "readonly_replay_no_dispatch": True,
                            "cross_owner_denied": True,
                            "originals_unchanged": True,
                            "concurrent_saved_read_ms": read_times,
                            "read_during_pdf_ms": during_ms,
                            "pdf_during_saturation_ms": pdf_ms,
                            "pdf_bytes": len(pdf.content),
                            "pdf_sha256": hashlib.sha256(pdf.content).hexdigest(),
                            "wall_seconds": time.perf_counter() - started,
                            "private_commit_mib_after_idle": (
                                psutil.Process().memory_info().private / 1024 / 1024
                            ),
                            "threads_after_idle": psutil.Process().num_threads(),
                            "counters": counters(),
                            "product_spent_units": sum(
                                item.spent_units for item in attempts
                            ),
                        }
                    )
                    (output / f"wave-{wave + 1}.json").write_text(
                        json.dumps(waves[-1], indent=2) + "\n", encoding="utf-8"
                    )

    real_window_check = ResearchTrialWindow.require_active

    def observed_window_check(window, owner, now):
        try:
            return real_window_check(window, owner, now)
        except Exception:
            print(
                json.dumps(
                    {
                        "window_failure": {
                            "owner_matches": owner == window.owner_user_id,
                            "closed": window.closed,
                            "version": window.version,
                            "start_minus_now_ms": (
                                window.starts_at - now
                            ).total_seconds()
                            * 1000,
                            "end_minus_now_seconds": (
                                window.ends_at - now
                            ).total_seconds(),
                        }
                    }
                ),
                flush=True,
            )
            raise

    from tools.verification.capacity_sql_observation import observe_sql

    started = time.perf_counter()
    with (
        observe_sql(output),
        mock_source_sockets(fixtures),
        patch.object(ResearchTrialWindow, "require_active", observed_window_check),
    ):
        asyncio.run(run())
    assert all(client.closed for client in clients)
    assert len(calls) == len(set(calls)) == WAVES * 3 * 5
    assert occupancy == {"active": 0, "peak": 2}
    assert counters()[0] == sum(wave["product_spent_units"] for wave in waves)
    source_turns = []
    with admin.connect() as connection:
        assert connection.scalar(text("SELECT gmi.security_contract_version()")) == (
            "gml-security-v23-source-schedule"
            if source_schedule
            else "gml-security-v21-daily-product"
        )
        if source_schedule:
            source_turns = connection.execute(
                text(
                    "SELECT purpose,state,count(*) FROM gmi.source_turns "
                    "GROUP BY purpose,state ORDER BY purpose,state"
                )
            ).all()
            assert all(row.state == "finished" for row in source_turns)
            assert {row.purpose for row in source_turns} == {
                "search",
                "prepare",
                "report",
            }
    result = {
        "waves": waves,
        "source_schedule": source_schedule,
        "source_turns": [list(row) for row in source_turns],
        "users": 3,
        "completed_products": 9,
        "synthetic_model_calls": len(calls),
        "maximum_model_overlap": occupancy["peak"],
        "concurrent_saved_read_ms": [
            elapsed for wave in waves for elapsed in wave["concurrent_saved_read_ms"]
        ],
        "read_during_pdf_ms": max(wave["read_during_pdf_ms"] for wave in waves),
        "pdf_during_saturation_ms": max(
            wave["pdf_during_saturation_ms"] for wave in waves
        ),
        "wall_seconds": time.perf_counter() - started,
        "synthetic_response_delay_seconds": RESPONSE_DELAY,
        "production_sql": 0,
        "real_provider_calls": 0,
        "hosted_capacity": "NOT_TESTED",
        "model_quality_evaluation": False,
    }
    (output / "capacity-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
