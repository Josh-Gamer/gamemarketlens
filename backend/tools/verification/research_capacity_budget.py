"""One/two execution capacity under the existing Windows 0.5 CPU/512 MiB job."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil

from tools.verification.offline_isolation import build_offline_child_environment
from tools.verification.render_performance_windows import Job

BACKEND = Path(__file__).resolve().parents[2]


def child(args):
    from sqlalchemy import text

    from tools.verification.model_queue_capacity import verify as capacity
    from tools.verification.model_queue_cases import verify as prepare
    from tools.verification.model_risk_cases import CONFIGURE
    from tools.verification.offline_isolation import (
        assert_canonical_offline_child_environment,
        installed_offline_cli_guards,
    )
    from tools.verification.private_visual_schedule_pg import verify as bootstrap
    from tools.verification.r6_browser_database import database

    assert_canonical_offline_child_environment(os.environ, BACKEND)
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        if args.product:
            from tools.verification.daily_product_capacity import (
                prepare_capacity,
            )
            from tools.verification.daily_product_capacity import (
                verify as product_capacity,
            )

            assert args.active_limit == 2
            prepared_product = prepare_capacity(
                resources, args.output, source_schedule=args.source_schedule
            )
            print('{"capacity_ready_for_limits":true}', flush=True)
            assert sys.stdin.readline().strip() == "limits-applied"
            product_capacity(
                resources,
                args.output,
                prepared_product,
                source_schedule=args.source_schedule,
            )
            print('{"capacity_finished":true}', flush=True)
            assert sys.stdin.readline().strip() == "metrics-read"
            return
        bootstrap(resources, output=args.output / "schema", catalog_only=True)
        prepared = prepare(resources, args.output)
        admin, runtime, *_ = resources
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
        with runtime.operator_engine.begin() as c:
            digest = c.scalar(
                text(
                    "SELECT encode(sha256(convert_to(coalesce("
                    "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                    "WHERE singleton=1),'null'),'UTF8')),'hex')"
                )
            )
            c.scalar(
                CONFIGURE,
                dict(
                    digest=digest,
                    active=args.active_limit,
                    unresolved=3,
                    held=2_000_000_000,
                ),
            )
        with admin.begin() as c:
            c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
        print('{"capacity_ready_for_limits":true}', flush=True)
        assert sys.stdin.readline().strip() == "limits-applied"
        capacity(
            resources,
            args.output,
            prepared,
            active_limit=args.active_limit,
            read_batches=4,
            response_delay=3.0,
            trace_allocations=False,
        )
        print('{"capacity_finished":true}', flush=True)
        assert sys.stdin.readline().strip() == "metrics-read"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--active-limit", type=int, choices=(1, 2), required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--product", action="store_true")
    parser.add_argument("--source-schedule", action="store_true")
    args = parser.parse_args()
    if args.source_schedule and not args.product:
        parser.error("Source scheduling requires the full product workload.")
    if args.product and args.active_limit != 2:
        parser.error("The SC21 product case preserves the adopted two-slot limit.")
    if args.child:
        child(args)
        return
    assert os.name == "nt" and not args.output.exists()
    args.output.mkdir(parents=True)
    command = [
        sys.executable,
        "-X",
        "utf8",
        "-m",
        "tools.verification.research_capacity_budget",
        "--container",
        args.container,
        "--output",
        str(args.output),
        "--active-limit",
        str(args.active_limit),
        "--child",
    ]
    if args.product:
        command.append("--product")
    if args.source_schedule:
        command.append("--source-schedule")
    job = Job()
    with (args.output / "child.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            command,
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log,
            text=True,
            encoding="utf-8",
            creationflags=4,  # Assign while suspended, before child creation.
        )
        try:
            job.assign(process)
            api = ctypes.WinDLL("kernel32", use_last_error=True)
            api.OpenThread.argtypes = [ctypes.c_ulong, ctypes.c_bool, ctypes.c_ulong]
            api.OpenThread.restype = ctypes.c_void_p
            api.ResumeThread.argtypes = [ctypes.c_void_p]
            api.ResumeThread.restype = ctypes.c_ulong
            api.CloseHandle.argtypes = [ctypes.c_void_p]
            (thread,) = psutil.Process(process.pid).threads()
            handle = api.OpenThread(2, False, thread.id)
            assert handle
            try:
                assert api.ResumeThread(handle) == 1
            finally:
                assert api.CloseHandle(handle)
            with ThreadPoolExecutor(max_workers=1) as reader:

                def read_until(marker):
                    while True:
                        raw = process.stdout.readline()
                        if not raw:
                            raise RuntimeError("Capacity child ended before " + marker)
                        log.write(raw)
                        log.flush()
                        if raw.strip() == marker:
                            return

                def bounded_read(marker, timeout):
                    nonlocal job
                    try:
                        reader.submit(read_until, marker).result(timeout=timeout)
                    except BaseException:
                        # Close the entire owned job before joining the pipe reader.
                        # Launcher-only termination leaves child stdout open.
                        job.close()
                        job = None
                        process.wait(timeout=10)
                        raise

                bounded_read('{"capacity_ready_for_limits":true}', 240)
                descendants = psutil.Process(process.pid).children(recursive=True)
                before = job.sample()
                assert before["active_processes"] == 1 + len(descendants)
                assert len(descendants) == 1  # Prepared Windows venv launcher + worker.
                process.stdin.write("limits-applied\n")
                process.stdin.flush()
                bounded_read('{"capacity_finished":true}', 240 if args.product else 120)
                metrics = job.sample()
                metrics["measured_cpu_seconds"] = (
                    metrics["cpu_seconds"] - before["cpu_seconds"]
                )
                process.stdin.write("metrics-read\n")
                process.stdin.flush()
                assert process.wait(timeout=15) == 0
            result = json.loads((args.output / "capacity-results.json").read_text())
            reads = sorted(result["concurrent_saved_read_ms"])
            result["budget"] = metrics
            expected_reads = 36 if args.product else 12
            assert len(reads) == expected_reads
            result["saved_read_p50_ms"] = reads[(expected_reads + 1) // 2 - 1]
            # Nearest-rank ceil(0.95 * n), with integer arithmetic.
            result["saved_read_p95_ms"] = reads[(95 * expected_reads + 99) // 100 - 1]
            result["limits"] = {"cpu_cores": 0.5, "aggregate_commit_mib": 512}
            result["measurement_scope"] = (
                "One application plus ASGI driver/fixture engines in a Windows job; "
                "limits apply before launcher start and are inherited by the worker. "
                "Peak commit includes schema/fixture preparation and imports; "
                "PostgreSQL and parent are outside. Not Linux RSS, hosted TLS, "
                "remote Neon, real model latency or a production SLA."
            )
            result["acceptance_targets"] = {
                "peak_commit_mib_max": 384,
                "read_p95_ms_max": 2000,
                "read_during_pdf_ms_max": 2000,
                "pdf_ms_max": 10000,
                "scenario_seconds_max": 180 if args.product else 60,
            }
            if args.product:
                waves = result["waves"]
                idle = [wave["private_commit_mib_after_idle"] for wave in waves]
                result["idle_commit_growth_mib"] = max(idle[1:]) - idle[0]
                result["acceptance_targets"].update(
                    wave_seconds_max=60, idle_commit_growth_mib_max=32
                )
            result["targets_passed"] = (
                len(reads) == expected_reads
                and metrics["peak_commit_mib"] <= 384
                and result["saved_read_p95_ms"] <= 2000
                and result["read_during_pdf_ms"] <= 2000
                and result["pdf_during_saturation_ms"] <= 10000
                and result["wall_seconds"] <= (180 if args.product else 60)
                and (
                    not args.product
                    or (
                        len(result["waves"]) == 3
                        and all(wave["wall_seconds"] <= 60 for wave in result["waves"])
                        and result["idle_commit_growth_mib"] <= 32
                    )
                )
            )
            (args.output / "budget-results.json").write_text(
                json.dumps(result, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(result), flush=True)
            assert result["targets_passed"], "Recorded capacity target failed"
        finally:
            if job is not None:
                job.close()
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            process.stdin.close()
            process.stdout.close()


if __name__ == "__main__":
    main()
