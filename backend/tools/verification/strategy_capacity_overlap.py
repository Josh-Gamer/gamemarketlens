"""Two large C requests through the shared worker, with concurrent read/search IO."""

import asyncio
import json
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.strategy_versions import parse_saved
from tools.verification.capacity_sql_observation import observe_sql
from tools.verification.commercial_product_pipeline import save
from tools.verification.commercial_product_pipeline_fixture import activate_commercial
from tools.verification.daily_product_pipeline_setup import mock_source_sockets
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.product_queue_load import LoadFixture
from tools.verification.product_queue_pipeline import prepare_queue
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_trial_http import PREPARE, SEARCH
from tools.verification.strategy_capacity_lease import observe_renewals
from tools.verification.strategy_capacity_pipeline import CapacitySources, CapacityWire
from tools.verification.strategy_capacity_readback import verify_completed_lease

STAGES = (
    "JointExtractionContent",
    "JointSynthesisContent",
    "NewsEventDraft",
    "NewsEventReview",
    "DraftSynthesis",
    "DraftReview",
    "JointTranslationContent",
)


def snapshot(admin, output):
    with admin.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        for name, statement in (
            (
                "jobs",
                "SELECT owner_user_id,request_id,state,fence,worker_id,"
                "lease_expires_at,execution_started_at,closed_at,report_id,"
                "reservation_pending,reserved_units FROM gmi.product_jobs",
            ),
            ("attempts", "SELECT state FROM gmi.daily_product_attempts"),
            (
                "function-timing",
                "SELECT funcname,calls,total_time,self_time "
                "FROM pg_stat_user_functions WHERE schemaname='gmi' "
                "ORDER BY total_time DESC",
            ),
            (
                "artifacts",
                "SELECT owner_user_id,run_id,sha256,octet_length(content) bytes,"
                "sha256=encode(pg_catalog.sha256(content),'hex') intact "
                "FROM gmi.strategy_artifacts",
            ),
            (
                "events",
                "SELECT request_id,action,state,phase,reason,occurred_at "
                "FROM gmi.product_job_events ORDER BY occurred_at,event_id",
            ),
        ):
            rows = connection.execute(text(statement)).mappings().all()
            save(output, "final-" + name + ".json", [dict(row) for row in rows])


@contextmanager
def observe_waits(admin, output):
    observer = SimpleNamespace(
        admin=admin, load_case="capacity", lock_samples=[], lock_observer_errors=[]
    )
    stop, ready = Event(), Event()
    thread = Thread(
        target=LoadFixture.observe_locks,
        args=(observer, stop, ready),
        kwargs=dict(maximum_samples=3000),
        daemon=True,
    )
    thread.start()
    assert ready.wait(5)
    try:
        yield
    finally:
        stop.set()
        thread.join(5)
        assert not thread.is_alive()
        save(output, "lock-samples.json", observer.lock_samples)
        save(output, "lock-errors.json", observer.lock_observer_errors)


def verify(resources, output):
    admin, _runtime, *_rest, owners = resources
    calls, requests, failures = [], [], []

    class Wire(CapacityWire):
        draft_mode = "schema"
        mode = "normal"

        def create(self, **request):
            row = dict(
                operation_id=request["metadata"]["gml_operation_id"],
                stage=request["text"]["format"]["name"],
                start=time.monotonic(),
            )
            calls.append(row)
            try:
                return super().create(**request)
            finally:
                row["end"] = time.monotonic()

    with (
        patch("tools.verification.product_queue_pipeline.Sources", CapacitySources),
        patch("tools.verification.daily_product_pipeline_setup.ProductWire", Wire),
    ):
        app, headers, fixtures, observations, clients, control, configure, counts = (
            prepare_queue(resources, output, commercial_product=True)
        )
    policy = activate_commercial(resources, countries=True, expanded=True)
    fixtures.country_data = True
    save(
        output,
        "scope.json",
        dict(
            accounts=2,
            product_concurrency=control["maximum_progress"],
            model_permits=2,
            synthetic_shared_risk_units=10_000_000_000,
            policy_sha256=policy.sha256,
            live_calls=0,
            production=False,
            pdf=False,
            observation_seconds=150,
        ),
    )

    async def run():
        async with (
            diagnostic_lifespan(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as browser,
        ):

            async def request(method, path, index, **kwargs):
                started = time.monotonic()
                response = await browser.request(
                    method, path, headers=headers[index], **kwargs
                )
                row = dict(
                    method=method,
                    path=path,
                    owner_index=index,
                    start=started,
                    end=time.monotonic(),
                    status=response.status_code,
                )
                requests.append(row)
                if response.status_code >= 500:
                    failures.append({**row, "response": response.json()})
                return response

            bodies, identities = [], [uuid4(), uuid4()]
            for index in range(2):
                session = await request("GET", "/api/v1/session", index)
                assert session.status_code == 200
                headers[index]["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
                with admin.connect() as connection:
                    seeded = tuple(
                        connection.scalars(
                            text(
                                "SELECT report_id FROM gmi.automatic_reports "
                                "WHERE owner_user_id=:o AND lifecycle_state='active'"
                            ),
                            dict(o=owners[index]),
                        )
                    )
                for report in seeded:
                    removed = await request(
                        "DELETE", "/api/v1/reports/" + report, index, json={}
                    )
                    assert removed.status_code == 200
                selected = await request(
                    "POST",
                    PREPARE,
                    index,
                    json=dict(
                        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                    ),
                )
                assert selected.status_code == 200
                bodies.append(
                    dict(
                        selection=selected.json()["data"]["selection"],
                        report_language="en",
                    )
                )
                headers[index]["Idempotency-Key"] = str(identities[index])
                accepted = await request("POST", GENERATE, index, json=bodies[index])
                assert accepted.status_code == 202, accepted.json()
                assert accepted.json()["data"]["state"] == "queued"
            control.update(revision=control["revision"] + 1, claiming=True)
            configure()
            done, reopened = {}, set()
            searched = False
            async with asyncio.timeout(150):
                while len(done) < 2:
                    processing = 0
                    for index in range(2):
                        if index in done:
                            continue
                        response = await request(
                            "GET",
                            "/api/v1/research-products/" + str(identities[index]),
                            index,
                        )
                        if response.status_code not in (200, 202):
                            # Keep this a failed acceptance. Stop new HTTP work
                            # while already accepted tasks drain within the same
                            # 150s observation deadline; no resubmission/retry.
                            while True:
                                with admin.connect() as connection:
                                    active = connection.scalar(
                                        text(
                                            "SELECT count(*) FROM gmi.product_jobs "
                                            "WHERE closed_at IS NULL"
                                        )
                                    )
                                if active == 0:
                                    break
                                await asyncio.sleep(1)
                            raise AssertionError(response.status_code)
                        job = response.json()["data"]
                        processing += job["state"] == "processing"
                        report = job.get("report_id")
                        if report and index not in reopened:
                            read = await request(
                                "GET", "/api/v1/reports/" + report, index
                            )
                            assert read.status_code == 200
                            assert read.headers["cache-control"] == "no-store"
                            reopened.add(index)
                        if response.status_code == 200:
                            done[index] = job
                    if processing == 2 and not searched:
                        search = await request(
                            "POST",
                            SEARCH,
                            0,
                            json=dict(game_name="Clockwork Orchard", language="en"),
                        )
                        assert search.status_code == 200
                        searched = True
                    if len(done) < 2:
                        await asyncio.sleep(1)
            # Keep both terminal outcomes before applying the unchanged success
            # requirement; a failed sibling must not tear down an accepted task.
            assert all(job["state"] == "completed" for job in done.values()), done
            assert searched
            final = []
            for index, identity in enumerate(identities):
                with admin.connect() as connection:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    raw = connection.scalar(
                        text(
                            "SELECT state FROM gmi.daily_product_attempts "
                            "WHERE owner_user_id=:owner AND attempt_id=:request"
                        ),
                        dict(owner=owners[index], request=identity),
                    )
                    assert raw is not None
                    attempt = ProductAttempt.model_validate_json(json.dumps(raw))
                    payload, digest = connection.execute(
                        text(
                            "SELECT a.content,a.sha256 FROM gmi.strategy_artifacts a "
                            "JOIN gmi.strategy_attempts s USING(owner_user_id,run_id) "
                            "WHERE s.owner_user_id=:owner AND s.report_id=:report"
                        ),
                        dict(owner=owners[index], report=done[index]["report_id"]),
                    ).one()
                saved = parse_saved(bytes(payload))
                assert sha256(bytes(payload)).hexdigest() == digest
                assert len(payload) > 2_000_000 and len(saved.artifact.accepted) == 16
                assert not saved.artifact.partial
                assert attempt.successful_report and attempt.closed_at is not None
                assert attempt.held_units == 0
                path = "/api/v1/reports/" + done[index]["report_id"]
                for suffix in ("", "/strategy", "/news", "/commercial"):
                    read = await request("GET", path + suffix, index)
                    assert read.status_code == 200
                    assert read.headers["cache-control"] == "no-store"
                    denied = await request("GET", path + suffix, 1 - index)
                    assert denied.status_code == 404
                before = (counts(), len(calls), len(fixtures.commercial_calls))
                replay = await request("POST", GENERATE, index, json=bodies[index])
                assert replay.status_code == 200
                assert replay.json()["data"]["report_id"] == done[index]["report_id"]
                assert before == (counts(), len(calls), len(fixtures.commercial_calls))
                final.append(
                    dict(
                        request_id=str(identity),
                        report_id=done[index]["report_id"],
                        saved_bytes=len(payload),
                        sha256=digest,
                        complete=attempt.successful_report,
                        spent=attempt.spent_units,
                        held=attempt.held_units,
                    )
                )
            assert counts()[1:3] == (0, 0)
            save(output, "readback.json", final)

    try:
        with (
            mock_source_sockets(fixtures),
            patch("tools.verification.daily_product_pipeline_setup.ProductWire", Wire),
            observe_sql(output),
            observe_waits(admin, output),
            observe_renewals(admin, output) as renewals,
        ):
            asyncio.run(run())
    finally:
        snapshot(admin, output)
        save(output, "http-timeline.json", requests)
        save(output, "http-failures.json", failures)
        save(output, "model-timeline.json", calls)
    assert all(client.closed for client in clients)
    assert Counter(observations) == Counter({stage: 2 for stage in STAGES})
    assert len(calls) == len({(r["operation_id"], r["stage"]) for r in calls}) == 14
    assert not failures
    assert not any(row["event"] == "unavailable" for row in renewals), (
        "Natural renewal failure remains a separate reliability gate."
    )
    jobs = json.loads((output / "final-jobs.json").read_text(encoding="utf-8"))
    assert len(jobs) == 2 and all(row["state"] == "completed" for row in jobs)
    start = max(datetime.fromisoformat(row["execution_started_at"]) for row in jobs)
    end = min(datetime.fromisoformat(row["closed_at"]) for row in jobs)
    assert start < end
    events = json.loads((output / "final-events.json").read_text(encoding="utf-8"))
    lease_checks = [verify_completed_lease(job, events, renewals) for job in jobs]
    save(output, "completed-lease-readback.json", lease_checks)
    save(
        output,
        "overlap-result.json",
        dict(passed=True, execution_overlap_seconds=(end - start).total_seconds()),
    )
