"""Matched 1/2-process performance experiment in an exclusively owned task PG."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from time import monotonic, sleep

from sqlalchemy import text

from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.password_capacity_postgresql import verify
from tools.verification.password_revalidation_http import configured_values
from tools.verification.render_performance_windows import Job

BACKEND = Path(__file__).resolve().parents[2]


def quantile(values, p):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * p))] if ordered else 0


class Worker:
    def __init__(self, job, values):
        self.process = subprocess.Popen(
            [sys.executable, "-m", "tools.verification.render_performance_worker"],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
        )
        job.assign(self.process)
        self.send({"operation": "start", "values": values})
        self.ready = self.read()
        assert self.ready.get("ready") is True, self.ready

    def send(self, command):
        self.process.stdin.write(json.dumps(command) + "\n")
        self.process.stdin.flush()

    def read(self):
        with ThreadPoolExecutor(max_workers=1) as reader:
            try:
                raw = reader.submit(self.process.stdout.readline).result(timeout=75)
            except TimeoutError:
                self.process.kill()
                self.process.wait(timeout=10)
                raise
        if not raw:
            raise RuntimeError("Worker exited before protocol reply")
        result = json.loads(raw)
        assert "failure" not in result, result
        return result

    def stop(self):
        before = monotonic()
        self.send({"operation": "stop"})
        assert self.read() == {"stopped": True}
        assert self.process.wait(timeout=10) == 0
        self.process.stdin.close()
        self.process.stdout.close()
        return monotonic() - before


def exercise(
    admin,
    runtime,
    url,
    roles,
    receiver,
    checker,
    owners,
    output,
    *,
    discover=False,
    pacing_only=False,
):
    from tests.unit.test_web_bundle import write_bundle
    from tools.verification.token_pacing_acceptance import migrate_and_verify

    migrate_and_verify(admin, runtime, url, roles, receiver, checker, output, discover)
    if discover:
        return
    from tools.verification.token_pacing_boundaries import verify_boundaries

    verify_boundaries(admin, url, roles, checker, owners)
    if pacing_only:
        return
    bundle = output / "synthetic-bundle"
    write_bundle(bundle)
    values = configured_values(url, roles, receiver, checker)
    values["GMI_WEB_BUNDLE_ROOT"] = str(bundle)
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.external_identities SET subject=replace(subject,"
                "'auth0|capacity-','auth0|independent-') WHERE issuer=:i"
            ),
            {"i": values["GMI_BFF_ISSUER"]},
        )
        rows = connection.execute(
            text(
                "SELECT user_id,external_identity_id,subject "
                "FROM gmi.external_identities WHERE issuer=:i ORDER BY subject"
            ),
            {"i": values["GMI_BFF_ISSUER"]},
        ).all()
    people = [
        {
            "operation": "login",
            "owner": str(row[0]),
            "identity": str(row[1]),
            "seed": int(row[2].split("-")[-1]),
        }
        for row in rows
    ]
    assert len(people) == 100

    def reset(*, budget=True):
        with admin.begin() as connection:
            connection.execute(
                text("DELETE FROM gmi.password_revalidation_observations")
            )
            connection.execute(text("DELETE FROM gmi.password_revalidation_requests"))
            if budget:
                connection.execute(text("DELETE FROM gmi.password_revalidation_budget"))
            else:
                connection.execute(
                    text(
                        "UPDATE gmi.password_revalidation_budget SET "
                        "next_user_at=clock_timestamp(),next_token_at=clock_timestamp()"
                    )
                )

    def expire():
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_requests SET "
                    "started_at=started_at-interval '601 seconds',"
                    "deadline=deadline-interval '601 seconds',"
                    "valid_until=valid_until-interval '601 seconds',"
                    "confirmed_at=confirmed_at-interval '601 seconds'"
                )
            )
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_observations "
                    "SET valid_until=valid_until-interval '601 seconds'"
                )
            )

    def state():
        with admin.connect() as connection:
            return connection.scalar(text("SELECT gmi.password_revalidation_state()"))

    all_results = []
    for trial, count in [(1, 1), (1, 2), (2, 2), (2, 1)]:
        reset()
        job, workers = Job(), []
        record = {"trial": trial, "workers": count, "scenarios": []}
        try:
            for _ in range(count):
                workers.append(Worker(job, values))
            record["startup_seconds"] = [w.ready["startup_seconds"] for w in workers]

            def batch(name, items, *, status=200, concurrency=8):
                stop_monitor = threading.Event()
                connections = []
                waits = []

                def monitor():
                    with admin.connect() as connection:
                        while not stop_monitor.wait(0.05):
                            stats = connection.execute(
                                text(
                                    "SELECT count(*), count(*) FILTER "
                                    "(WHERE wait_event_type='Lock') "
                                    "FROM pg_stat_activity "
                                    "WHERE datname=current_database() "
                                    "AND pid<>pg_backend_pid()"
                                )
                            ).one()
                            connections.append(stats[0])
                            waits.append(stats[1])
                            connection.rollback()

                observer = threading.Thread(target=monitor)
                observer.start()
                before_cpu = job.sample()["cpu_seconds"]
                start = monotonic() + 0.2
                for index, worker in enumerate(workers):
                    worker.send(
                        {
                            "operation": "batch",
                            "items": items[index::count],
                            "provider_status": status,
                            "start_at": start,
                            "concurrency": max(1, concurrency // count),
                        }
                    )
                try:
                    with ThreadPoolExecutor(max_workers=count) as readers:
                        responses = list(readers.map(lambda w: w.read(), workers))
                finally:
                    stop_monitor.set()
                    observer.join(5)
                elapsed = monotonic() - start
                merged = []
                for index in range(len(items)):
                    merged.append(responses[index % count]["results"][index // count])
                calls = sorted(c for response in responses for c in response["calls"])
                timings = [r["service_seconds"] for r in merged]
                end_to_end = [r["seconds"] for r in merged]
                errors = [r for r in merged if r["status"] != 200]
                sampled = job.sample()
                metric = {
                    "scenario": name,
                    "requests": len(items),
                    "elapsed_s": elapsed,
                    "throughput": len(items) / elapsed,
                    "p50_s": quantile(timings, 0.5),
                    "p95_s": quantile(timings, 0.95),
                    "client_queue_inclusive_p95_s": quantile(end_to_end, 0.95),
                    "error_types": sorted(
                        {r.get("error_type", "http") for r in errors}
                    ),
                    "failures": len(errors),
                    "timeouts": sum(r["status"] == 598 for r in merged),
                    "status_counts": {
                        str(s): sum(r["status"] == s for r in merged)
                        for s in sorted({r["status"] for r in merged})
                    },
                    "mock_get": sum(c[0] == "GET" for c in calls),
                    "mock_token": sum(c[0] == "POST" for c in calls),
                    "cpu_core_mean": (sampled["cpu_seconds"] - before_cpu) / elapsed,
                    "peak_commit_mib": sampled["peak_commit_mib"],
                    "peak_db_connections_with_fixture": max(connections, default=0),
                    "peak_lock_waiters": max(waits, default=0),
                    "pool_connections": [r["pool_connections"] for r in responses],
                }
                for source in ("pool_seconds", "connect_seconds", "query_seconds"):
                    collected = [x for r in responses for x in r[source]]
                    metric[source + "_p95"] = quantile(collected, 0.95)
                    metric[source + "_max"] = max(collected, default=0)
                record["scenarios"].append(metric)
                (output / "performance.json").write_text(
                    json.dumps(all_results + [record], indent=2) + "\n",
                    encoding="utf-8",
                )
                print(
                    json.dumps({"trial": trial, "workers": count, **metric}), flush=True
                )
                return merged, calls

            def warm_tokens():
                # Separate preparation, never an automatic failed-request retry.
                # Each worker gets a distinct identity after the durable token wait.
                for index, worker in enumerate(workers):
                    with admin.connect() as connection:
                        delay = connection.scalar(
                            text(
                                "SELECT greatest(0,extract(epoch FROM "
                                "max(next_token_at)-clock_timestamp())) "
                                "FROM gmi.password_revalidation_budget"
                            )
                        )
                    delay = float(delay or 0)
                    assert delay <= 16
                    sleep(delay + 0.05)
                    worker.send(
                        {
                            "operation": "batch",
                            "items": [people[90 + index]],
                            "start_at": monotonic(),
                            "concurrency": 1,
                        }
                    )
                    warmed = worker.read()
                    assert warmed["results"][0]["status"] == 200

            # Cold concurrent local sign-in with synthetic verified OIDC claims.
            logged, calls = batch("concentrated_login_cold_tokens", people[:8])
            assert all(r["status"] == 200 for r in logged)
            assert sum(c[0] == "GET" for c in calls) == 8
            assert sum(c[0] == "POST" for c in calls) == count
            warm_tokens()
            reset(budget=False)
            logged, calls = batch("concentrated_login_warm_tokens", people[:8])
            assert all(r["status"] == 200 for r in logged)
            assert sum(c[0] == "GET" for c in calls) == 8
            gets = sorted(c[1] for c in calls if c[0] == "GET")
            assert all(b - a >= 0.85 for a, b in zip(gets, gets[1:]))

            def requests(n, *, same=False):
                return [
                    {
                        "operation": "http",
                        "path": "/api/v1/reports",
                        "cookie": logged[0 if same else i % 8]["cookie"],
                    }
                    for i in range(n)
                ]

            for name in ("normal_first", "normal_repeat"):
                result, calls = batch(name, requests(160))
                assert all(r["status"] == 200 for r in result) and not calls
            expire()
            result, calls = batch(
                "cache_expiry_same_user", requests(16, same=True), concurrency=16
            )
            assert all(r["status"] == 200 for r in result)
            assert sum(c[0] == "GET" for c in calls) == 1
            reset(budget=False)
            result, calls = batch("cache_expiry_distinct", requests(8))
            assert all(r["status"] == 200 for r in result)
            assert sum(c[0] == "GET" for c in calls) == 8

            record["restart_stop_seconds"] = [w.stop() for w in workers]
            workers.clear()
            for _ in range(count):
                workers.append(Worker(job, values))
            result, calls = batch("process_restart_fresh_cache", requests(16))
            assert all(r["status"] == 200 for r in result) and not calls
            expire()
            result, calls = batch("process_restart_expired_cache", requests(8))
            assert all(r["status"] == 200 for r in result)
            assert sum(c[0] == "POST" for c in calls) == count
            warm_tokens()

            # One real logout on worker 0; both processes must reject its cookie.
            result, calls = batch(
                "logout",
                [
                    {
                        "operation": "logout",
                        "cookie": logged[0]["cookie"],
                    }
                ],
            )
            assert result[0]["status"] == 200 and not calls
            result, calls = batch("cross_process_revocation", requests(8, same=True))
            assert all(r["status"] == 401 for r in result) and not calls
            reset(budget=False)
            result, calls = batch("upstream_429", requests(4)[1:3], status=429)
            assert all(r["status"] == 503 for r in result)
            assert sum(c[0] == "GET" for c in calls) == 2
            reset(budget=False)
            with admin.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE gmi.password_revalidation_budget SET "
                        "user_count=3000,token_count=24,user_alert_70=true,"
                        "user_alert_90=true,token_alert_70=true,token_alert_90=true"
                    )
                )
            result, calls = batch("budget_exhausted", requests(4)[1:3])
            assert all(r["status"] == 503 for r in result) and not calls
            assert state()["usage"]["user_count"] == 3000
            record["resource_limit"] = job.sample()
            record["shutdown_seconds"] = [w.stop() for w in workers]
            workers.clear()
            all_results.append(record)
            (output / "performance.json").write_text(
                json.dumps(all_results, indent=2) + "\n", encoding="utf-8"
            )
        finally:
            job.close()
            for worker in workers:
                worker.process.wait(timeout=10)
    print("PASS: matched_workers_cache_revocation_budget_rate_restart", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--discover-pacing", action="store_true")
    parser.add_argument("--pacing-only", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.verification.render_performance_postgresql",
                "--child",
                "--container",
                args.container,
                "--output",
                str(args.output),
            ]
            + (["--discover-pacing"] if args.discover_pacing else [])
            + (["--pacing-only"] if args.pacing_only else []),
            env=build_offline_child_environment(BACKEND),
            cwd=BACKEND,
            timeout=1200,
            check=False,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    try:
        with installed_offline_cli_guards():
            attest_offline_cli_guards()
            verify(
                args.container,
                args.output,
                False,
                exercise=partial(
                    exercise,
                    discover=args.discover_pacing,
                    pacing_only=args.pacing_only,
                ),
            )
    except Exception as error:
        while error:
            print("FAIL: " + type(error).__name__, flush=True)
            for f in traceback.extract_tb(error.__traceback__):
                if Path(f.filename).is_relative_to(BACKEND):
                    print(f"{Path(f.filename).name}:{f.lineno}", flush=True)
            error = error.__context__
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
