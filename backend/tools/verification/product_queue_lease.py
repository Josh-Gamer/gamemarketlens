"""Actual PostgreSQL renewal contention and finite-lease fencing, offline only.

Two normal HTTP reports prove independent cost-lock renewal and recovery from
owner-row contention. An unused claim crosses its real 30-second lease and proves
stale denial and fenced takeover. No timeout, retry or production setting changes.
"""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Event, Thread
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_job_claim_cases import CLAIM, RENEW
from tools.verification.product_job_execution_cases import APPLICATION, denied
from tools.verification.product_queue_linux import event_records
from tools.verification.product_queue_load import LoadFixture
from tools.verification.product_queue_readback import record as record_readback

JOB = text(
    "SELECT clock_timestamp() stamp,request_id,state,revision,fence,worker_id,"
    "claimed_at,lease_expires_at,execution_started_at,closed_at,report_id "
    "FROM gmi.product_jobs WHERE request_id=:request"
)
BLOCKERS = text(
    "SELECT a.pid,a.state,a.wait_event_type,a.wait_event,"
    "pg_blocking_pids(a.pid) blockers,"
    "left(split_part(a.query,'(',1),100) command,"
    "extract(epoch FROM clock_timestamp()-a.xact_start) age,"
    "(SELECT jsonb_agg(jsonb_build_object('kind',l.locktype,'mode',l.mode,"
    "'granted',l.granted,'class',l.classid,'object',l.objid,"
    "'relation',l.relation::regclass::text)) FROM pg_locks l "
    "WHERE l.pid=a.pid AND (NOT l.granted OR l.locktype='advisory')) locks "
    "FROM pg_stat_activity a WHERE a.datname=current_database() "
    "AND (a.wait_event_type='Lock' OR a.pid=:blocker)"
)


class LeaseFixture(LoadFixture):
    def __init__(self, suffix, directory):
        super().__init__(suffix, directory, "load_baseline")
        self.observations = []
        self.requests = []
        self.lock_groups = []

    def job(self, request):
        with self.admin.connect() as connection:
            return dict(connection.execute(JOB, dict(request=request)).mappings().one())

    def enqueue(self, owner):
        self.control(False)
        session = self.request("GET", "/api/v1/session", owner=owner)
        assert session.status_code == 200
        self.headers[owner]["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
        body, request = self.select(owner), uuid4()
        body["report_language"] = "zh-CN"
        before = self.counts()
        accepted = self.request(
            "POST", GENERATE, owner=owner, body=body, request=request
        )
        assert accepted.status_code == 202, accepted.status_code
        assert accepted.json()["data"]["state"] == "queued"
        assert self.counts() == before
        return request, before

    def short_block(self, owner, mode):
        request, before = self.enqueue(owner)
        self.requests.append(request)
        if mode == "owner":
            (self.directory / ("renewal-gate-" + str(request))).touch(exist_ok=False)
        self.control(True)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            job = self.job(request)
            if job["execution_started_at"] is not None:
                break
            time.sleep(0.05)
        assert job["state"] == "processing"
        # Owner contention starts after password verification, at the SQL gate.
        if mode == "owner":
            self.wait_event("renewal_gate")
        else:
            time.sleep(max(0, 4 - (job["stamp"] - job["claimed_at"]).total_seconds()))
        samples = []
        observation = dict(
            request=str(request), mode=mode, original_lease=job, lock_samples=samples
        )
        self.observations.append(observation)
        with (
            self.admin.connect() as blocker,
            self.admin.connect().execution_options(
                isolation_level="AUTOCOMMIT"
            ) as observer,
        ):
            blocker.exec_driver_sql("SET LOCAL lock_timeout='2s'")
            pid = blocker.scalar(text("SELECT pg_backend_pid()"))
            if mode == "advisory":
                blocker.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
                blocker.exec_driver_sql(
                    "SELECT singleton FROM gmi.research_cost_control FOR UPDATE"
                )
            else:
                assert mode == "owner"
                blocker.execute(
                    text(
                        "SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"
                    ),
                    dict(owner=self.owners[owner]),
                )
                (self.directory / ("renewal-release-" + str(request))).touch(
                    exist_ok=False
                )
            observation["blocker_pid"] = pid
            try:
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    rows = [
                        dict(row)
                        for row in observer.execute(
                            BLOCKERS, dict(blocker=pid)
                        ).mappings()
                    ]
                    samples.append(dict(at=time.monotonic(), rows=rows))
                    renewals = [
                        row
                        for row in rows
                        if "gmi.renew_product_job" in row["command"]
                        and pid in row["blockers"]
                    ]
                    if mode == "advisory":
                        current = self.job(request)
                        if current["lease_expires_at"] > job["lease_expires_at"]:
                            observation["independent_renewal"] = current
                            break
                    elif renewals:
                        break
                    time.sleep(0.02)
                if mode == "advisory":
                    assert observation.get("independent_renewal"), (
                        "Unrelated cost transaction blocked renewal."
                    )
                else:
                    assert renewals, "The controlled blocker did not intercept renewal."
                    # Keep250ms; force one timeout and release before lease expiry.
                    time.sleep(0.4)
            finally:
                blocker.rollback()
        self.complete(request, owner, before)
        final = self.job(request)
        assert final["fence"] == job["fence"] + 1
        with self.admin.connect() as connection:
            events = list(
                connection.execute(
                    text(
                        "SELECT action,state,reason FROM gmi.product_job_events "
                        "WHERE request_id=:request ORDER BY occurred_at,event_id"
                    ),
                    dict(request=request),
                )
            )
        assert sum(row[0] == "claimed" for row in events) == 1
        assert not any(row[1] in {"recovering", "expired"} for row in events)
        self.results.append(
            dict(
                mode=mode,
                completed=True,
                takeover=False,
                lease_lost=False,
                request=str(request),
            )
        )

    def concurrent_group(self, count, first):
        """Only affected lease paths; these are not throughput comparisons."""
        assert count in (6, 8)
        self.configure(maximum_progress=count, claiming=False)
        requests = [self.enqueue(owner)[0] for owner in range(first, first + count)]
        self.requests.extend(requests)
        before = self.counts()
        self.load_case = "load_timing"
        stop, ready = Event(), Event()
        observer = Thread(target=self.observe_locks, args=(stop, ready), daemon=True)
        start_sample = len(self.lock_samples)
        peak = 0
        observer.start()
        try:
            assert ready.wait(5)
            self.control(True)
            # Eight slow synthetic products require up to four model waves.
            # This verifier bound changes no product or SQL timeout.
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                jobs = [self.job(request) for request in requests]
                peak = max(peak, sum(row["state"] == "processing" for row in jobs))
                if all(row["closed_at"] is not None for row in jobs):
                    break
                time.sleep(0.25)
        finally:
            stop.set()
            observer.join(timeout=5)
        assert not observer.is_alive() and not self.lock_observer_errors
        assert all(row["state"] == "completed" and row["fence"] == 2 for row in jobs)
        after = self.counts()
        assert after[1:3] == (0, 0)
        assert after[3:5] == (before[3] + count, before[4] + count)
        assert peak == count
        self.lock_groups.append(
            dict(
                progress=count,
                peak=peak,
                requests=[str(value) for value in requests],
                sample_start=start_sample,
                sample_end=len(self.lock_samples),
            )
        )
        with self.admin.connect() as connection:
            for request in requests:
                actions = list(
                    connection.scalars(
                        text(
                            "SELECT action FROM gmi.product_job_events "
                            "WHERE request_id=:request ORDER BY occurred_at,event_id"
                        ),
                        dict(request=request),
                    )
                )
                assert actions.count("claimed") == 1
                assert not set(actions) & {"recovering", "expired"}
                self.results.append(
                    dict(
                        mode="concurrent_" + str(count),
                        request=str(request),
                        completed=True,
                    )
                )
        self.load_case = "load_baseline"

    @staticmethod
    def bind_old(connection, claim):
        connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        connection.execute(
            text(
                "SELECT set_config('app.current_user_id',:owner,true),"
                "set_config('app.password_session_id',:session,true),"
                "set_config('app.password_credential_digest',:digest,true),"
                "set_config('app.password_policy_version',:policy,true),"
                "set_config('app.password_deadline',:deadline,true),"
                "set_config('app.product_job_worker',:worker,true),"
                "set_config('app.product_job_fence',:fence,true)"
            ),
            dict(
                owner=claim["owner_user_id"],
                session=claim["session_id"],
                digest=claim["credential_digest"],
                policy=claim["session_policy"],
                deadline=claim["session_deadline"],
                worker=claim["worker_id"],
                fence=str(claim["fence"]),
            ),
        )

    def expired_unused(self):
        request, before = self.enqueue(3)
        self.stop()
        self.control(True)
        with self.admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            original = connection.scalar(text(CLAIM), dict(worker=uuid4()))
        assert original["request_id"] == str(request)
        args = dict(
            owner=self.owners[3],
            request=request,
            worker=original["worker_id"],
            fence=original["fence"],
        )
        with self.admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert connection.scalar(text(RENEW), args) is not None
        observed = self.job(request)

        def blocked_renewal():
            with self.admin.begin() as connection:
                connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                connection.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
                connection.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                try:
                    connection.scalar(text(RENEW), args)
                except DBAPIError as error:
                    assert error.orig.sqlstate == "55P03"
                    connection.rollback()
                    return "lock_timeout"
                raise AssertionError("Blocked renewal unexpectedly succeeded.")

        with self.admin.connect() as blocker:
            blocker.execute(
                text("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"),
                dict(owner=self.owners[3]),
            )
            with ThreadPoolExecutor(max_workers=1) as pool:
                assert pool.submit(blocked_renewal).result(timeout=3) == "lock_timeout"
            remaining = (
                observed["lease_expires_at"] - observed["stamp"]
            ).total_seconds()
            assert 0 < remaining <= 30
            time.sleep(remaining + 0.1)
            blocker.rollback()
        with self.admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert connection.scalar(text(RENEW), args) is None
        with self.admin.connect() as connection:
            self.bind_old(connection, original)
            denied(connection, APPLICATION, args)
            connection.rollback()
        with self.admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            connection.scalar(text("SELECT gmi.reconcile_product_jobs()"))
            successor = connection.scalar(text(CLAIM), dict(worker=uuid4()))
        assert successor["request_id"] == str(request)
        assert successor["worker_id"] != original["worker_id"]
        assert successor["fence"] > original["fence"]
        with self.admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert connection.scalar(text(RENEW), args) is None
            renewed = connection.scalar(
                text(RENEW),
                args | dict(worker=successor["worker_id"], fence=successor["fence"]),
            )
            assert renewed is not None
        with self.admin.connect() as connection:
            self.bind_old(connection, original)
            denied(connection, APPLICATION, args)
            connection.rollback()
        with self.admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            ended = connection.scalar(
                text(
                    "SELECT gmi.reject_unstarted_product_job("
                    ":owner,:request,:worker,:fence,'input_unavailable')"
                ),
                args | dict(worker=successor["worker_id"], fence=successor["fence"]),
            )
            assert ended["state"] == "failed"
        assert self.counts() == before
        self.results.append(
            dict(
                mode="expired_unused",
                original_fence=original["fence"],
                successor_fence=successor["fence"],
                expired_renewal_rejected=True,
                old_renewal_rejected_after_takeover=True,
                successor_renewal_accepted=True,
                unused_write_rejected_before_and_after_takeover=True,
                new_attempts=0,
                new_spending=0,
                new_reports=0,
            )
        )

    def claim_blockers(self):
        """Empty polls bypass shared gates without writes or execution authority.

        Pending-claim rollback/fencing remains covered separately by
        product_job_claim_lock_cases.verify_claim_poll(pending=True).
        """
        from hashlib import sha256

        tables = (
            "product_jobs",
            "product_job_events",
            "model_queue",
            "model_recovery_jobs",
            "model_recovery_checks",
            "model_executions",
            "research_cost_control",
            "research_cost_operations",
            "daily_product_attempts",
            "daily_product_days",
        )

        def snapshot():
            values = {}
            with self.admin.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                for table in tables:
                    rows = connection.scalars(
                        text(
                            "SELECT to_jsonb(t)::text FROM gmi."
                            + table
                            + " t ORDER BY to_jsonb(t)::text"
                        )
                    )
                    values[table] = sha256("\n".join(rows).encode()).hexdigest()
            return values

        def claim(statement):
            with self.admin.begin() as connection:
                connection.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                connection.exec_driver_sql("SET LOCAL lock_timeout='250ms'")
                connection.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                return connection.scalar(text(statement), dict(worker=uuid4()))

        before = snapshot()
        with self.admin.connect() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.product_jobs WHERE closed_at IS NULL"
                    )
                )
                == 0
            )
        rows = []
        for name, lock, statement in (
            ("product_claim", "SELECT pg_advisory_xact_lock(18413,14)", CLAIM),
            (
                "model_recovery_claim",
                "SELECT singleton FROM gmi.research_cost_control FOR UPDATE",
                "SELECT gmi.claim_model_recovery(:worker)",
            ),
        ):
            assert claim(statement) is None
            with self.admin.connect() as blocker:
                blocker.exec_driver_sql(lock)
                pid = blocker.scalar(text("SELECT pg_backend_pid()"))
                try:
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        assert pool.submit(claim, statement).result(timeout=3) is None
                finally:
                    blocker.rollback()
            assert snapshot() == before
            # This is a separate explicit probe, not a new application retry.
            assert claim(statement) is None
            assert snapshot() == before
            rows.append(
                dict(
                    mode=name,
                    blocker_pid=pid,
                    empty_while_blocked=True,
                    table_snapshot_unchanged=True,
                    after_release_empty=True,
                )
            )
        assert self.counts()[1:3] == (0, 0)
        return dict(
            passed=True,
            results=rows,
            table_hashes=before,
            scope="empty claims only; no provider lookup or replay",
            production_operations=0,
            live_provider_calls=0,
        )

    def run(self):
        self.configure(maximum_progress=6, claiming=False)
        self.start("lease_contention", startup_wait=180)
        for owner, mode in ((1, "advisory"), (2, "owner")):
            self.short_block(owner, mode)
        self.concurrent_group(6, 4)
        self.concurrent_group(8, 10)
        self.expired_unused()
        self.results.append(dict(mode="background_claims", **self.claim_blockers()))
        events = []
        for receipt in self.receipts:
            content = (self.directory / (receipt["container"] + ".log")).read_text()
            events.extend(event_records(content))
        for observation in self.observations:
            selected = [
                row for row in events if row.get("request_id") == observation["request"]
            ]
            failed = [row for row in selected if row["event"] == "renewal_unavailable"]
            if observation["mode"] == "advisory":
                assert not failed
                original_worker = observation["original_lease"]["worker_id"]
                assert (
                    observation["independent_renewal"]["worker_id"] == original_worker
                )
                observation["renewal_events"] = selected
                continue
            assert failed and all(
                row["category"] == "PersistenceUnavailableError" for row in failed
            )
            later = [
                row
                for row in selected
                if row["event"] == "renewal_finished"
                and row["accepted"]
                and row["at"] > failed[0]["at"]
            ]
            assert later
            lease = observation["original_lease"]
            assert datetime.fromisoformat(later[0]["at"]) < lease["lease_expires_at"]
            assert all(
                row["worker_id"] == str(lease["worker_id"])
                and row["fence"] == lease["fence"]
                for row in selected
            )
            observation["renewal_events"] = selected
        assert len(self.observed_stages()) == 80
        record_readback(
            self.admin,
            self.requests,
            self.suffix,
            self.directory / "lease-success-readback.json",
        )
        return self.results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--suffix", required=True)
    parser.add_argument("--cases", choices=("lease_contention",), required=True)
    args = parser.parse_args()
    fixture = LeaseFixture(args.suffix, args.fixture)
    passed = False
    try:
        fixture.run()
        passed = True
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()
        (args.fixture / "linux-lease.json").write_text(
            json.dumps(
                dict(
                    passed=passed,
                    results=fixture.results,
                    observations=fixture.observations,
                    natural_lock_samples=fixture.lock_samples,
                    lock_groups=fixture.lock_groups,
                    lock_observer_errors=fixture.lock_observer_errors,
                    production_operations=0,
                    live_provider_calls=0,
                    original_comparison_blocker_identity="not retained",
                ),
                indent=2,
                default=str,
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
