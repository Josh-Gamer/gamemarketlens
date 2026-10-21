"""Bounded real Linux HTTP/worker burst with synthetic provider responses.

This characterizes one declared workload, not hosted throughput or real model
latency. Database and driver resources stay outside the one-CPU/two-GiB app.
"""

import argparse
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from threading import Barrier, Event, Thread
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_job_endpoint_cases import CONFIGURE, CONTROL
from tools.verification.product_queue_linux import Fixture
from tools.verification.product_queue_load_observation import observe_submission
from tools.verification.product_queue_readback import record as record_readback
from tools.verification.research_trial_http import PREPARE


def percentiles(values):
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "p50_seconds": ordered[math.ceil(len(ordered) * 0.5) - 1],
        "p95_seconds": ordered[math.ceil(len(ordered) * 0.95) - 1],
        "maximum_seconds": ordered[-1],
    }


class LoadFixture(Fixture):
    def __init__(self, suffix, directory, cases="load"):
        super().__init__(suffix, directory)
        assert cases in ("load", "load_baseline", "load_timing")
        self.load_case = cases
        assert len(self.owners) in (20, 50, 100)
        self.acceptance, self.samples, self.terminal = [], [], []
        self.lock_samples, self.lock_observer_errors = [], []

    def configure(self, **changes):
        with self.operator.begin() as c:
            current = c.scalar(text(CONTROL), dict(request=uuid4()))
            value = dict(current, revision=current["revision"] + 1) | changes
            actual = c.scalar(
                text(CONFIGURE),
                dict(
                    request=uuid4(),
                    expected=current["revision"],
                    value=json.dumps(value),
                ),
            )
            assert actual == value

    def sample(self, *, maximum_progress=2, maximum_models=2):
        assert maximum_progress in (2, 4, 6, 8)
        assert maximum_models in (2, 3, 4)
        with self.admin.connect() as c:
            jobs = (
                c.execute(
                    text(
                        "SELECT request_id,owner_user_id,state,accepted_at,"
                        "execution_started_at,closed_at,wait_deadline,report_id "
                        "FROM gmi.product_jobs ORDER BY accepted_at,request_id"
                    )
                )
                .mappings()
                .all()
            )
            risk = c.execute(
                text(
                    "SELECT active_count,held_units,spent_units "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            models = c.scalar(
                text("SELECT count(*) FROM gmi.model_queue WHERE state='running'")
            )
        progress = sum(row["state"] == "processing" for row in jobs)
        assert (
            progress <= maximum_progress
            and risk[0] <= maximum_models
            and models <= maximum_models
        )
        self.samples.append(
            dict(
                at=time.monotonic(),
                progress=progress,
                active_models=models,
                active_risk=risk[0],
                held_units=risk[1],
                spent_units=risk[2],
                waiting=sum(row["state"] == "queued" for row in jobs),
                terminal=sum(row["closed_at"] is not None for row in jobs),
            )
        )
        return jobs

    def observe_locks(self, stop, ready, *, maximum_samples=1200):
        assert type(maximum_samples) is int and 1 <= maximum_samples <= 18000
        if self.load_case == "load_baseline":
            ready.set()
            return
        # Only this disposable synthetic database is observed. Never retain SQL
        # arguments: function names, lock keys and PID relationships suffice.
        try:
            with self.admin.connect().execution_options(
                isolation_level="AUTOCOMMIT"
            ) as c:
                ready.set()
                for _ in range(maximum_samples):
                    if stop.is_set():
                        break
                    rows = (
                        c.execute(
                            text(
                                "WITH waiting AS (SELECT pid,"
                                "pg_blocking_pids(pid) blockers "
                                "FROM pg_stat_activity "
                                "WHERE datname=current_database() "
                                "AND wait_event_type='Lock'), involved AS ("
                                "SELECT pid FROM waiting UNION SELECT unnest(blockers) "
                                "FROM waiting) SELECT a.pid,a.state,a.wait_event_type,"
                                "a.wait_event,pg_blocking_pids(a.pid) blockers,"
                                "left(split_part(a.query,'(',1),100) command,"
                                "extract(epoch FROM "
                                "clock_timestamp()-a.xact_start) age,"
                                "(SELECT jsonb_agg(jsonb_build_object("
                                "'kind',l.locktype,"
                                "'mode',l.mode,'granted',l.granted,'class',l.classid,"
                                "'object',l.objid,'transaction',l.transactionid::text,"
                                "'relation',l.relation::regclass::text)) "
                                "FROM pg_locks l "
                                "WHERE l.pid=a.pid AND (l.locktype IN ('advisory',"
                                "'transactionid') OR NOT l.granted)) locks "
                                "FROM pg_stat_activity a JOIN involved i USING(pid)"
                            )
                        )
                        .mappings()
                        .all()
                    )
                    if rows:
                        self.lock_samples.append(
                            dict(at=time.monotonic(), rows=[dict(row) for row in rows])
                        )
                    if stop.wait(0.05):
                        break
        except Exception as error:
            self.lock_observer_errors.append(type(error).__name__)
            ready.set()

    def capacity_precondition(self, command):
        # Only fictional bootstrap reports in this exact task database are used.
        before = self.counts()
        refused = self.request("POST", GENERATE, owner=0, body=command, request=uuid4())
        assert refused.status_code == 409
        assert refused.json()["data"] == dict(
            operation="research_job_rejected", accepted=False, reason="saved_capacity"
        )
        assert self.counts() == before
        with self.admin.connect() as c:
            assert c.scalar(text("SELECT count(*) FROM gmi.product_jobs")) == 0
            reports = list(
                c.scalars(
                    text(
                        "SELECT report_id FROM gmi.automatic_reports "
                        "WHERE owner_user_id=:owner AND lifecycle_state='active' "
                        "ORDER BY report_id"
                    ),
                    dict(owner=self.owners[0]),
                )
            )
        assert 5 <= len(reports) <= 16
        retired = reports[:-4]
        for report in retired:
            removed = self.request(
                "DELETE", "/api/v1/reports/" + report, owner=0, body={}
            )
            assert removed.status_code == 200
        assert self.counts() == before
        with self.admin.connect() as c:
            remaining = list(
                c.scalars(
                    text(
                        "SELECT report_id FROM gmi.automatic_reports "
                        "WHERE owner_user_id=:owner AND lifecycle_state='active' "
                        "ORDER BY report_id"
                    ),
                    dict(owner=self.owners[0]),
                )
            )
        assert remaining == reports[-4:]
        self.results.append(
            dict(
                full_capacity_refused=True,
                unaccepted_task_count=0,
                new_model_cost=0,
                fictional_reports_deleted_via_owner_api=len(retired),
            )
        )

    def run(self):
        count = len(self.owners)
        self.configure(
            claiming=False,
            maximum_nonterminal=20,
            maximum_progress=2,
            accepted_per_minute=100,
            accepted_per_owner_minute=3,
        )
        # A fresh one-CPU Linux import took 98s on the measured bind-mounted
        # source tree. This is fixture readiness, not request/queue latency.
        # Keep the 15s submission response bound and production timers intact.
        self.start(self.load_case, startup_wait=180)
        commands = []
        for owner in range(count):
            session = self.request("GET", "/api/v1/session", owner=owner)
            assert session.status_code == 200, (owner, session.status_code)
            self.headers[owner]["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
            # These are already-selected users, not a discovery-rate measurement.
            # Preparation still uses each real owner-bound HTTP identity path.
            if owner and count > 20:
                time.sleep(2.1)
            selected = self.request(
                "POST",
                PREPARE,
                owner=owner,
                body=dict(
                    igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                ),
            )
            assert selected.status_code == 200, (owner, selected.status_code)
            commands.append(
                dict(
                    selection=selected.json()["data"]["selection"],
                    report_language=("en", "zh-CN", "zh-TW")[owner % 3],
                )
            )
        self.capacity_precondition(commands[0])
        before = self.counts()
        assert before[3:5] == (0, 0)
        requests = [uuid4() for _ in self.owners]
        barrier = Barrier(count)

        def submit(owner):
            barrier.wait(timeout=20)
            return observe_submission(
                partial(self.request, client=clients[owner]),
                GENERATE,
                owner=owner,
                command=commands[owner],
                request=requests[owner],
            )

        stop, ready = Event(), Event()
        observer = Thread(target=self.observe_locks, args=(stop, ready), daemon=True)
        observer.start()
        try:
            assert ready.wait(5)
            # Construct one isolated client per owner before the timed barrier.
            # No connection/request is warmed; TLS-context setup on the driver
            # must not masquerade as server latency during this HTTP burst.
            with ExitStack() as stack:
                clients = [
                    stack.enter_context(
                        httpx.Client(base_url=self.base, trust_env=False, timeout=15)
                    )
                    for _ in range(count)
                ]
                with ThreadPoolExecutor(max_workers=count) as pool:
                    self.acceptance = list(pool.map(submit, range(count)))
        finally:
            stop.set()
            observer.join(timeout=5)
        assert not observer.is_alive() and not self.lock_observer_errors
        accepted = [row for row in self.acceptance if row["status"] == 202]
        refused = [row for row in self.acceptance if row["status"] != 202]
        assert len(accepted) == 20, self.acceptance
        assert all(row["data"]["state"] == "queued" for row in accepted)
        queue_full = dict(
            operation="research_job_rejected", accepted=False, reason="queue_full"
        )
        ingress_busy = dict(operation="research_submission_busy", processed=False)
        # Explicit ingress load shedding is distinct from a full durable queue.
        # Transport loss, generic429/503, malformed or unknown responses still fail.
        assert all(
            row["status"] == 429
            and row["warnings"] == []
            and (
                row["data"] == queue_full
                and row["errors"] == [{"code": "research_job_queue_full"}]
                or row["data"] == ingress_busy
                and row["errors"] == [{"code": "research_submission_busy"}]
            )
            for row in refused
        ), refused
        assert {str(row["request_id"]) for row in self.sample()} == {
            row["request_id"] for row in accepted
        }
        assert self.counts() == before
        first = accepted[0]["owner"]
        again = self.request(
            "POST", GENERATE, owner=first, body=commands[first], request=requests[first]
        )
        assert again.status_code == 202 and again.json()["data"] == accepted[0]["data"]
        busy = self.request(
            "POST", GENERATE, owner=first, body=commands[first], request=uuid4()
        )
        assert busy.status_code == 409 and busy.json()["data"]["reason"] == "owner_busy"
        foreign = self.request(
            "GET",
            "/api/v1/research-products/" + str(requests[first]),
            owner=(first + 1) % count,
        )
        assert foreign.status_code == 404
        # Disconnect every submission client. Only the independent worker continues.
        began = time.monotonic()
        self.control(True)
        deadline = began + 600
        while time.monotonic() < deadline:
            jobs = self.sample()
            assert len(jobs) == 20
            if all(row["closed_at"] is not None for row in jobs):
                break
            time.sleep(0.5)
        assert all(row["state"] == "completed" for row in jobs), [
            (str(row["request_id"]), row["state"]) for row in jobs
        ]
        assert all(row["execution_started_at"] < row["wait_deadline"] for row in jobs)
        accepted_order = [row["request_id"] for row in jobs]
        with self.admin.connect() as c:
            claimed_order = list(
                c.scalars(
                    text(
                        "SELECT request_id FROM gmi.product_job_events "
                        "WHERE action='claimed' ORDER BY occurred_at,event_id"
                    )
                )
            )
            attempts = [
                ProductAttempt.model_validate_json(json.dumps(raw))
                for raw in c.scalars(
                    text("SELECT state FROM gmi.daily_product_attempts")
                )
            ]
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.product_jobs "
                        "WHERE command_content IS NOT NULL "
                        "OR quote_content IS NOT NULL OR credential_digest IS NOT NULL "
                        "OR reservation_pending OR worker_id IS NOT NULL"
                    )
                )
                == 0
            )
        assert claimed_order == accepted_order
        assert len(attempts) == before[3] + 20
        assert all(
            attempt.successful_report and attempt.held_units == 0
            for attempt in attempts
        )
        settled = self.counts()
        assert settled[1:3] == (0, 0) and settled[3:5] == (
            before[3] + 20,
            before[4] + 20,
        )
        assert settled[0] == before[0] + sum(
            attempt.spent_units for attempt in attempts
        )
        for row in accepted:
            owner = row["owner"]
            state = self.state(requests[owner], owner)
            assert state["state"] == "completed"
            read = self.request(
                "GET", "/api/v1/reports/" + state["report_id"], owner=owner
            )
            assert read.status_code == 200
            self.terminal.append(dict(owner=owner, state=state["state"]))
        assert self.counts() == settled
        readback = record_readback(
            self.admin,
            [requests[row["owner"]] for row in accepted],
            self.suffix,
            self.directory / "independent-success-readback.json",
        )
        assert readback["complete_report_successes"] == 20
        assert readback["partial"] == readback["failed"] == 0
        self.results.append(
            dict(
                accounts=count,
                accepted=20,
                refused=count - 20,
                queue_full=sum(row["data"] == queue_full for row in refused),
                ingress_busy=sum(row["data"] == ingress_busy for row in refused),
                unknown_responses=0,
                acceptance=percentiles([row["elapsed"] for row in self.acceptance]),
                completion_seconds=time.monotonic() - began,
                wait=percentiles(
                    [
                        (
                            row["execution_started_at"] - row["accepted_at"]
                        ).total_seconds()
                        for row in jobs
                    ]
                ),
                fifo=True,
                duplicate_dispatch=False,
                one_attempt_per_product=True,
                independent_readback=readback,
                owner_isolation=True,
                input_purged=True,
            )
        )
        self.stop()
        assert len(self.observed_stages()) == 20 * 5
        return self.results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument(
        "--cases", choices=("load", "load_baseline", "load_timing"), required=True
    )
    args = parser.parse_args()
    fixture = LoadFixture(args.suffix, args.fixture, args.cases)
    passed = False
    try:
        fixture.run()
        passed = True
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()
        (args.fixture / "linux-load.json").write_text(
            json.dumps(
                dict(
                    passed=passed,
                    results=fixture.results,
                    acceptance=fixture.acceptance,
                    samples=fixture.samples,
                    lock_samples=fixture.lock_samples,
                    lock_observer_errors=fixture.lock_observer_errors,
                    terminal=fixture.terminal,
                    containers=fixture.receipts,
                    application_cpus=1,
                    application_memory_bytes=2 * 1024**3,
                    provider_latency="synthetic one second per model stage",
                    sql_trace_and_lock_observer=fixture.load_case == "load",
                    worker_timing=fixture.load_case == "load_timing",
                    live_provider_calls=0,
                    production_operations=0,
                    hosted_capacity=False,
                    sustained_acceptance=False,
                    overlap_acceptance=False,
                ),
                indent=2,
                default=str,
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
