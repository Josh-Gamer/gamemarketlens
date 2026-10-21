"""Open-loop arrivals with saved reads and real PDF rendering on isolated Linux.

The fixed workload is sensitivity evidence, never a hosted throughput estimate.
Provider responses are synthetic. Model candidates match risk controls at two,
three or four; product-only cases retain two. Production controls never change.
Declared product-progress candidates are isolated database measurements only.
"""

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from threading import Event, Thread
from uuid import uuid4

import httpx
from sqlalchemy import text

from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_queue_load import LoadFixture, percentiles
from tools.verification.product_queue_load_fixture import configure_model_candidate
from tools.verification.product_queue_load_observation import (
    observe_readable_result,
    observe_submission,
)
from tools.verification.product_queue_readback import record as record_readback
from tools.verification.product_queue_source_observation import observe_interaction
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_trial_http import PREPARE, SEARCH

CASES = {
    "source_overlap": (6, 8),
    "sustained": (2, 2),
    "sustained_2": (2, 8),
    "sustained_4": (4, 8),
    "sustained_6": (6, 8),
    "sustained_8": (8, 8),
    "model_2": (6, 8),
    "model_3": (6, 8),
    "model_3_locks": (6, 8),
    "model_4": (6, 8),
    "model_4_locks": (6, 8),
}


class SustainedFixture(LoadFixture):
    def __init__(self, suffix, directory, cases):
        super().__init__(suffix, directory, "load_baseline")
        self.case = cases
        self.maximum_progress, self.arrival_interval = CASES[cases]
        self.model_slots = (
            4
            if cases in {"model_4", "model_4_locks"}
            else 3
            if cases in {"model_3", "model_3_locks", "source_overlap"}
            else 2
        )
        self.model_comparison = cases in {
            "source_overlap",
            "model_2",
            "model_3",
            "model_3_locks",
            "model_4",
            "model_4_locks",
        }
        self.model_control = None
        self.model_waits = []
        assert len(self.owners) == 20
        self.reads, self.pdfs, self.connections, self.readable = [], [], [], []
        self.pdf_in_progress = None
        self.interactions, self.source_samples = [], []
        self.source_catalog = None
        self.source_final, self.source_readback_error = None, None

    def configure_model_candidate(self):
        """Use the shared guarded candidate adoption, including native cases."""
        assert self.model_comparison
        self.model_control = configure_model_candidate(
            self.admin, self.operator, self.suffix, self.model_slots
        )

    def prepare(self):
        self.configure(
            claiming=False,
            maximum_nonterminal=20,
            maximum_progress=self.maximum_progress,
            accepted_per_minute=100,
            accepted_per_owner_minute=3,
        )
        if self.model_comparison:
            self.configure_model_candidate()
        self.start(
            "capacity_locks"
            if self.case == "model_4_locks"
            else "capacity"
            if self.model_comparison
            else "sustained",
            startup_wait=180,
        )
        commands = []
        for owner in range(20):
            session = self.request("GET", "/api/v1/session", owner=owner)
            assert session.status_code == 200
            self.headers[owner]["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
            selected = self.request(
                "POST",
                PREPARE,
                owner=owner,
                body=dict(
                    igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                ),
            )
            assert selected.status_code == 200
            commands.append(
                dict(
                    selection=selected.json()["data"]["selection"],
                    report_language=("en", "zh-CN", "zh-TW")[owner % 3],
                )
            )
        self.capacity_precondition(commands[0])
        if self.case == "source_overlap":
            with self.admin.connect() as c:
                c.exec_driver_sql("SET TRANSACTION READ ONLY")
                self.source_catalog = dict(
                    contract=c.scalar(text("SELECT gmi.security_contract_version()")),
                    provider_index=c.scalar(
                        text(
                            "SELECT pg_get_indexdef("
                            "'gmi.source_one_provider'::regclass)"
                        )
                    ),
                    function_sha256=c.scalar(
                        text(
                            "SELECT encode(sha256(convert_to(pg_get_functiondef("
                            "'gmi.source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)'"
                            "::regprocedure),'UTF8')),'hex')"
                        )
                    ),
                )
        return commands

    def model_wait_snapshot(self):
        with self.admin.connect() as c:
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
            rows = [
                dict(row)
                for row in c.execute(
                    text(
                        "SELECT q.kind,q.operation_id,q.state,q.created_at,q.deadline,"
                        "(a.eligible AND a.active_count=0 AND NOT EXISTS("
                        "SELECT 1 FROM gmi.model_risk_isolations i "
                        "WHERE i.owner_user_id=q.owner_user_id "
                        "AND i.resolved_at IS NULL)) AS account_capacity_eligible "
                        "FROM gmi.model_queue q JOIN gmi.research_cost_owners a "
                        "ON a.owner_user_id=q.owner_user_id "
                        "WHERE q.state IN ('waiting','ready','running','recovering') "
                        "ORDER BY q.created_at,q.operation_id"
                    )
                ).mappings()
            ]
            control = (
                c.execute(
                    text(
                        "SELECT c.active_count,c.held_units,c.max_active,"
                        "r.max_unresolved,r.max_held_units,"
                        "(SELECT count(*) FROM gmi.model_risk_isolations "
                        "WHERE resolved_at IS NULL) AS unresolved "
                        "FROM gmi.research_cost_control c "
                        "JOIN gmi.model_risk_control r USING(singleton)"
                    )
                )
                .mappings()
                .one()
            )
        return dict(at=time.monotonic(), tickets=rows, control=dict(control))

    def observe_terminal_results(self, jobs):
        seen = {row["request_id"] for row in self.readable}
        receipts = {row["request_id"]: row for row in self.acceptance}
        for job in jobs:
            identity = str(job["request_id"])
            if job["closed_at"] is None or identity in seen or identity not in receipts:
                continue
            receipt = receipts[identity]
            observed = observe_readable_result(
                self.request,
                owner=receipt["owner"],
                request=job["request_id"],
                expected_state=job["state"],
                report_id=job["report_id"],
                submitted_at=receipt["started"],
            )
            observed["database_accepted_to_closed_seconds"] = (
                job["closed_at"] - job["accepted_at"]
            ).total_seconds()
            self.readable.append(observed)
            assert "observation_error" not in observed, observed
            assert observed["terminal_verified"], observed
            if job["state"] in {"completed", "partial"}:
                assert observed["report_readable"], observed

    def source_snapshot(self, *, include_finished=False):
        with self.admin.connect() as c:
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
            rows = [
                dict(row)
                for row in c.execute(
                    text(
                        "SELECT request_id,owner_user_id,operation_id,provider,purpose,"
                        "step,state,arrived_at,granted_at,lease_until,finished_at "
                        "FROM gmi.source_turns "
                        "WHERE :all_rows OR state IN ('waiting','running') "
                        "ORDER BY arrived_at,request_id"
                    ),
                    dict(all_rows=include_finished),
                ).mappings()
            ]
        active = [row for row in rows if row["state"] == "running"]
        assert len(active) <= 2
        assert len({row["provider"] for row in active}) == len(active)
        assert sum(row["state"] == "waiting" for row in rows) <= 12
        return dict(at=time.monotonic(), turns=rows)

    def interactive_overlap(self, stop):
        # Twelve fixed open-loop HTTP arrivals, not a faster retry loop. Search
        # and preparation remain separate observations and create no research.
        schedule = (
            [(20 + 8 * i, 17 + i, "search") for i in range(3)]
            + [(60 + 8 * i, 17 + i, "prepare") for i in range(3)]
            + [(100 + 8 * i, 17 + i, "search") for i in range(3)]
            + [(140 + 8 * i, 17 + i, "prepare") for i in range(3)]
        )
        epoch = time.monotonic()

        def request(offset, owner, kind):
            scheduled = epoch + offset
            if stop.wait(max(0.0, scheduled - time.monotonic())):
                self.interactions.append(
                    dict(
                        owner=owner,
                        kind=kind,
                        scheduled=scheduled,
                        outcome="unattempted",
                    )
                )
                return
            path = SEARCH if kind == "search" else PREPARE
            command = (
                dict(game_name="Clockwork Orchard", language="en")
                if kind == "search"
                else dict(
                    igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                )
            )
            # Observe the existing 120s/300s route budgets, with bounded transport
            # cleanup; never extend any application, source or session deadline.
            with httpx.Client(
                base_url=self.base,
                trust_env=False,
                timeout=150 if kind == "search" else 330,
            ) as client:
                row = observe_interaction(
                    partial(self.request, client=client),
                    path,
                    owner=owner,
                    kind=kind,
                    command=command,
                    scheduled=scheduled,
                )
                self.interactions.append(row)

        with ThreadPoolExecutor(max_workers=len(schedule)) as pool:
            futures = [pool.submit(request, *item) for item in schedule]
            for future in futures:
                future.result()

    def overlap(self, stop):
        if self.case != "source_overlap":
            return self.read_overlap(stop)
        with ThreadPoolExecutor(max_workers=1) as pool:
            interactive = pool.submit(self.interactive_overlap, stop)
            try:
                return self.read_overlap(stop)
            finally:
                stop.set()
                interactive.result(timeout=335)

    def read_overlap(self, stop):
        seen = set()
        with httpx.Client(base_url=self.base, trust_env=False, timeout=15) as client:
            while not stop.is_set():
                with self.admin.connect() as connection:
                    rows = (
                        connection.execute(
                            text(
                                "SELECT request_id,owner_user_id,report_id "
                                "FROM gmi.product_jobs "
                                "WHERE state='completed' ORDER BY accepted_at"
                            )
                        )
                        .mappings()
                        .all()
                    )
                for row in rows[:3]:
                    owner = self.owners.index(row["owner_user_id"])
                    path = "/api/v1/reports/" + row["report_id"]
                    for route in (
                        "/api/v1/reports",
                        path,
                        "/api/v1/research-products/" + str(row["request_id"]),
                    ):
                        began = time.monotonic()
                        response = self.request(
                            "GET", route, owner=owner, client=client
                        )
                        observation = dict(
                            route=route,
                            owner=owner,
                            elapsed=time.monotonic() - began,
                            status=response.status_code,
                        )
                        self.reads.append(observation)
                        assert response.status_code == 200, observation
                        assert response.headers["cache-control"] == "no-store"
                    language = ("en", "zh-CN", "zh-TW")[owner % 3]
                    if language in seen:
                        continue
                    strategy = self.request(
                        "GET", path + "/strategy", owner=owner, client=client
                    )
                    assert strategy.status_code == 200
                    headers = dict(
                        self.headers[owner], Host=ORIGIN.removeprefix("https://")
                    )
                    analysis = strategy.json()["data"]["analysis"]
                    if analysis is not None:
                        headers["X-GML-Strategy-SHA256"] = analysis["analysis_sha256"]
                    began = time.monotonic()
                    observation = dict(
                        owner=owner, language=language, began=began, status=None
                    )
                    self.pdfs.append(observation)
                    self.pdf_in_progress = (owner, path)
                    try:
                        response = client.post(
                            path + "/pdf?language=" + language,
                            headers=headers,
                            json={},
                            timeout=30,
                        )
                        observation.update(
                            status=response.status_code, bytes=len(response.content)
                        )
                    except httpx.TransportError as error:
                        observation["transport_error"] = type(error).__name__
                        raise
                    finally:
                        ended = time.monotonic()
                        observation.update(ended=ended, elapsed=ended - began)
                        self.pdf_in_progress = None
                    assert response.status_code == 200, observation
                    assert response.headers["cache-control"] == "no-store"
                    assert response.content.startswith(b"%PDF-")
                    observation["sha256"] = hashlib.sha256(response.content).hexdigest()
                    (self.directory / ("overlap-" + language + ".pdf")).write_bytes(
                        response.content
                    )
                    seen.add(language)
                stop.wait(4)

    def run(self):
        commands = self.prepare()
        before = self.counts()
        assert before[3:5] == (0, 0)
        requests = [uuid4() for _ in self.owners]
        stop, start = Event(), Event()
        epoch = [0.0]

        def submit(owner):
            assert start.wait(10)
            scheduled = epoch[0] + self.arrival_interval * owner
            if stop.wait(max(0, scheduled - time.monotonic())):
                raise AssertionError("Arrival sequence interrupted.")
            started = time.monotonic()
            result = observe_submission(
                partial(self.request, client=clients[owner]),
                GENERATE,
                owner=owner,
                command=commands[owner],
                request=requests[owner],
            )
            result.update(scheduled=scheduled, started=started, lag=started - scheduled)
            self.acceptance.append(result)
            assert result["status"] == 202, result
            return result

        with ExitStack() as stack:
            clients = [
                stack.enter_context(
                    httpx.Client(base_url=self.base, trust_env=False, timeout=15)
                )
                for _ in self.owners
            ]
            with ThreadPoolExecutor(max_workers=21) as pool:
                readers = pool.submit(self.overlap, stop)
                pending = [pool.submit(submit, owner) for owner in range(20)]
                self.control(True)
                epoch[0] = time.monotonic()
                start.set()
                deadline = epoch[0] + 600
                try:
                    while time.monotonic() < deadline:
                        jobs = self.sample(
                            maximum_progress=self.maximum_progress,
                            maximum_models=self.model_slots,
                        )
                        if self.model_comparison:
                            self.model_waits.append(self.model_wait_snapshot())
                        if self.case == "source_overlap":
                            self.source_samples.append(self.source_snapshot())
                        with self.admin.connect() as connection:
                            self.connections.append(
                                dict(
                                    at=time.monotonic(),
                                    count=connection.scalar(
                                        text(
                                            "SELECT count(*) FROM pg_stat_activity "
                                            "WHERE datname=current_database()"
                                        )
                                    ),
                                )
                            )
                        reading = self.pdf_in_progress
                        if reading is not None:
                            owner, path = reading
                            tick = time.monotonic()
                            response = self.request("GET", path, owner=owner)
                            observed = dict(
                                route=path,
                                owner=owner,
                                began=tick,
                                ended=time.monotonic(),
                                elapsed=time.monotonic() - tick,
                                status=response.status_code,
                                during_pdf=True,
                            )
                            self.reads.append(observed)
                            assert response.status_code == 200, observed
                            assert response.headers["cache-control"] == "no-store"
                        if readers.done():
                            readers.result()
                        for future in pending:
                            if future.done():
                                future.result()
                        self.observe_terminal_results(jobs)
                        if len(jobs) == 20 and all(
                            row["closed_at"] is not None for row in jobs
                        ):
                            break
                        time.sleep(0.5)
                    assert len(jobs) == 20 and all(
                        row["state"] == "completed" for row in jobs
                    ), [(str(row["request_id"]), row["state"]) for row in jobs]
                    for future in pending:
                        future.result(timeout=1)
                finally:
                    stop.set()
                    start.set()
                    readers.result(timeout=335 if self.case == "source_overlap" else 35)
        assert len(self.acceptance) == len(self.readable) == 20
        assert max(row["lag"] for row in self.acceptance) < 1
        assert any(
            0 < row["terminal"] < 20 and row["waiting"] > 0 for row in self.samples
        )
        if self.case != "sustained":
            last_arrival = max(row["started"] for row in self.acceptance)
            assert any(
                row["terminal"] > 0 and row["at"] < last_arrival for row in self.samples
            ), "The arrival stream did not overlap completed products."
        # Actual accepted order, not driver thread order, owns fairness.
        with self.admin.connect() as connection:
            claimed = list(
                connection.scalars(
                    text(
                        "SELECT request_id FROM gmi.product_job_events "
                        "WHERE action='claimed' ORDER BY occurred_at,event_id"
                    )
                )
            )
        assert claimed == [row["request_id"] for row in jobs]
        assert all(row["execution_started_at"] < row["wait_deadline"] for row in jobs)
        readback = record_readback(
            self.admin,
            requests,
            self.suffix,
            self.directory / "independent-success-readback.json",
        )
        assert readback["complete_report_successes"] == 20
        assert readback["partial"] == readback["failed"] == 0
        settled = self.counts()
        assert settled[1:3] == (0, 0) and settled[3:5] == (20, 20)
        assert {row["language"] for row in self.pdfs} == {"en", "zh-CN", "zh-TW"}
        for pdf in self.pdfs:
            during = [
                row for row in self.samples if pdf["began"] <= row["at"] <= pdf["ended"]
            ]
            assert during and any(row["progress"] > 0 for row in during)
        assert any(
            read.get("during_pdf")
            and read["began"] < pdf["ended"]
            and read["ended"] > pdf["began"]
            for read in self.reads
            for pdf in self.pdfs
        )
        self.results.append(
            dict(
                accounts=20,
                accepted=20,
                completed=20,
                arrival_interval_seconds=self.arrival_interval,
                product_progress=self.maximum_progress,
                acceptance=percentiles([row["elapsed"] for row in self.acceptance]),
                read_latency=percentiles([row["elapsed"] for row in self.reads]),
                submission_to_readable=percentiles(
                    [row["submission_to_readable_seconds"] for row in self.readable]
                ),
                database_accepted_to_closed=percentiles(
                    [
                        row["database_accepted_to_closed_seconds"]
                        for row in self.readable
                    ]
                ),
                observation_scope=(
                    "Submission start to owner status and saved report HTTP bytes; "
                    "includes polling lag, not browser paint time."
                ),
                wait=percentiles(
                    [
                        (
                            row["execution_started_at"] - row["accepted_at"]
                        ).total_seconds()
                        for row in jobs
                    ]
                ),
                completion_seconds=time.monotonic() - epoch[0],
                fifo=True,
                independent_readback=readback,
                no_starvation_in_this_workload=True,
            )
        )
        self.stop()
        assert len(self.observed_stages()) == 100
        return self.results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument("--cases", choices=tuple(CASES), required=True)
    args = parser.parse_args()
    fixture = SustainedFixture(args.suffix, args.fixture, args.cases)
    passed = False
    lock_stop, lock_ready = Event(), Event()
    lock_thread = None
    try:
        if args.cases in {"model_3_locks", "model_4_locks"}:
            # Same workload; dedicated read-only lock sampling adds overhead.
            # Diagnose reliability, not a new comparable throughput result.
            fixture.load_case = "load_timing"
            lock_thread = Thread(
                target=fixture.observe_locks,
                args=(lock_stop, lock_ready),
                kwargs=dict(maximum_samples=18000),
                daemon=True,
            )
            lock_thread.start()
            assert lock_ready.wait(10), "Lock observer did not start."
        fixture.run()
        assert not fixture.lock_observer_errors, fixture.lock_observer_errors
        if fixture.case == "source_overlap":
            assert len(fixture.interactions) == 12
            assert all(
                row.get("outcome") == "available"
                and row.get("private_no_store") is True
                and "observation_error" not in row
                for row in fixture.interactions
            ), fixture.interactions
        passed = True
    finally:
        lock_stop.set()
        if lock_thread is not None:
            lock_thread.join(timeout=10)
        fixture.stop()
        if fixture.case == "source_overlap":
            try:
                fixture.source_final = fixture.source_snapshot(include_finished=True)
                assert all(
                    row["state"] not in {"waiting", "running"}
                    for row in fixture.source_final["turns"]
                ), "Source capacity remained occupied after shutdown."
            except Exception as error:
                fixture.source_readback_error = type(error).__name__
                passed = False
        fixture.admin.dispose()
        fixture.operator.dispose()
        (args.fixture / "linux-sustained.json").write_text(
            json.dumps(
                dict(
                    passed=passed,
                    results=fixture.results,
                    acceptance=fixture.acceptance,
                    samples=fixture.samples,
                    reads=fixture.reads,
                    readable_results=fixture.readable,
                    pdfs=fixture.pdfs,
                    database_connections=fixture.connections,
                    containers=fixture.receipts,
                    application_cpus=1,
                    application_memory_bytes=2 * 1024**3,
                    case=fixture.case,
                    product_progress=fixture.maximum_progress,
                    arrival_interval_seconds=fixture.arrival_interval,
                    model_slots=fixture.model_slots,
                    model_control=fixture.model_control,
                    model_waits=fixture.model_waits,
                    source_catalog=fixture.source_catalog,
                    source_samples=fixture.source_samples,
                    source_final=fixture.source_final,
                    source_readback_error=fixture.source_readback_error,
                    interactions=fixture.interactions,
                    interactive_paths_passed=(
                        len(fixture.interactions) == 12
                        and all(
                            row.get("outcome") == "available"
                            and row.get("private_no_store") is True
                            and "observation_error" not in row
                            for row in fixture.interactions
                        )
                    )
                    if fixture.case == "source_overlap"
                    else None,
                    lock_samples=fixture.lock_samples,
                    lock_observer_errors=fixture.lock_observer_errors,
                    lock_observer_stopped=(
                        lock_thread is None or not lock_thread.is_alive()
                    ),
                    live_provider_calls=0,
                    production_operations=0,
                    hosted_capacity=False,
                    large_image_pdf_acceptance=False,
                    provider_latency=(
                        "Synthetic model stages 2/1/4/1/2s; Steam store responses 0.75s"
                    ),
                ),
                indent=2,
                default=str,
            )
            + "\n",
            encoding="utf-8",
        )
    assert passed, "Independent source readback failed; inspect retained evidence."


if __name__ == "__main__":
    main()
