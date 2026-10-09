"""Finite attribution matrix or one corrected-runtime loaded-read regression."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch
from uuid import uuid4

import httpx
import psutil
from pypdf import PdfReader
from sqlalchemy import text

from game_market_intel.api.request_diagnostics import (
    RequestDiagnostics,
    request_reference,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.storage import report_history_snapshot
from game_market_intel.storage.postgresql import saved_image_read_catalog
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_pg import install
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH
from tools.verification.saved_visual_pg import receipt
from tools.verification.source_interactive_fixtures import InteractiveSources
from tools.verification.source_process_diagnostics import observe_process_pauses
from tools.verification.source_read_diagnostics import observe
from tools.verification.source_saved_reads import SavedReads
from tools.verification.source_wait_diagnostics import observe_database_waits

BACKEND = Path(__file__).resolve().parents[2]


def fingerprint():
    digest = hashlib.sha256()
    for folder in ("src", "tools"):
        for path in sorted((BACKEND / folder).rglob("*.py")):
            digest.update(str(path.relative_to(BACKEND)).encode("utf-8"))
            digest.update(path.read_bytes())
    return digest.hexdigest()


@contextmanager
def resources(evidence):
    stop = Event()
    process = psutil.Process()
    evidence.update(samples=[], sampler_error=None)
    started_cpu = time.process_time()
    started = time.monotonic()

    def sample():
        psutil.cpu_percent()
        try:
            while not stop.wait(1):
                memory = process.memory_info()
                evidence["samples"].append(
                    dict(
                        at=time.monotonic(),
                        host_cpu_percent=psutil.cpu_percent(),
                        available_memory=psutil.virtual_memory().available,
                        process_rss=memory.rss,
                        process_private=getattr(memory, "private", None),
                        process_threads=process.num_threads(),
                    )
                )
        except Exception as error:
            evidence["sampler_error"] = type(error).__name__

    thread = Thread(target=sample, daemon=True, name="bounded-performance-sample")
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(2)
        evidence.update(
            wall_seconds=time.monotonic() - started,
            process_cpu_seconds=time.process_time() - started_cpu,
            sampler_stopped=not thread.is_alive(),
        )


@contextmanager
def count_originals(counts):
    original = report_history_snapshot.validate_active_report

    def validate(*args):
        reference = request_reference().get("request_id")
        if reference is not None:
            counts[reference] = counts.get(reference, 0) + 1
        return original(*args)

    with patch.object(report_history_snapshot, "validate_active_report", validate):
        yield


async def reads(client, headers, saved, cell, directory):
    # Count actual canonical parsing separately from lightweight witness comparisons.
    async def one(kind, suffix):
        tick = time.monotonic()
        async with asyncio.timeout(30):
            response = await (
                client.get(saved.path, headers=headers[0])
                if kind == "body"
                else client.post(saved.path + suffix, headers=headers[0], json={})
            )
        seconds = time.monotonic() - tick
        row = dict(
            kind=kind, started=tick, seconds=seconds, status=response.status_code
        )
        cell["reads"].append(row)
        assert response.status_code == 200, (kind, response.status_code)
        assert response.headers["cache-control"] == "no-store"
        if cell["validation_counts"] is not None:
            row["canonical_validations"] = cell["validation_counts"].get(
                response.headers["x-gml-request-id"], 0
            )
            assert row["canonical_validations"] == 1
        if kind == "body":
            assert response.json() == saved.detail
        else:
            proof = receipt(response)
            assert proof["cache_reused"] and not proof["consumed"]
            assert not proof["requests"]
            row["bytes"] = len(response.content)
            row["sha256"] = hashlib.sha256(response.content).hexdigest()
            if kind == "pdf":
                document = PdfReader(io.BytesIO(response.content))
                assert document.pages and document.pages[0].images
                assert document.pages[0].extract_text()
                (directory / "saved.pdf").write_bytes(response.content)
        # Record the old threshold; diagnostics do not stop at a timing miss.
        row["within_old_target"] = seconds < (10 if kind == "pdf" else 2)

    pdf = asyncio.create_task(one("pdf", "/pdf"))
    try:
        for _ in range(3):
            await asyncio.gather(
                one("body", ""),
                one("hero", "/presentation?read=saved"),
                one("thumbnail", "/presentation?read=saved&view=thumbnail"),
            )
    finally:
        await pdf
    denied = await client.post(
        saved.path + "/presentation?read=saved", headers=headers[1], json={}
    )
    assert denied.status_code == 404
    assert saved.image_state() == saved.image_snapshot
    assert tuple(saved.visual.calls) == saved.image_calls
    cell["correctness"] = "passed"


def verify(state, output, *, focused=False):
    code = fingerprint()
    bootstrap(state, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, *_, owners = state
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            install(c)
        with migration.begin() as c:
            saved_image_read_catalog.install(c)
        for revision in ("r4qw0053", "r6ss0054"):
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", revision)
        with migration.connect() as c:
            saved_image_read_catalog.admit(c)
    finally:
        migration.dispose()
    fixtures, visual = InteractiveSources(admin), VisualScenario(game_id=100)
    app, headers, _, models, clients, _ = prepare(
        state,
        capacity_wire=ProductWire,
        source_streams=STREAMS,
        source_fixture=fixtures,
        wikidata_fixture=fixtures.wikidata,
        visual_fixture=visual,
    )
    requests = []
    app.add_middleware(
        RequestDiagnostics, sink=lambda line: requests.append(json.loads(line))
    )
    saved = SavedReads(admin, runtime, owners[0], visual, output)
    result = dict(
        mode="focused corrected-read regression"
        if focused
        else "bounded diagnosis, not acceptance",
        code_sha256=code,
        original_sha256=hashlib.sha256(
            saved.original.model_dump_json().encode("utf-8")
        ).hexdigest(),
        logical_cpus=psutil.cpu_count(),
        host_memory=psutil.virtual_memory().total,
        cells=[],
        real_provider_calls=0,
        production_sql=0,
    )
    body = dict(
        igdb_id=1950,
        selected_title="Clockwork Orchard",
        wikidata_qid="Q42",
        language="en",
    )

    def write():
        (output / "comparison.json").write_text(
            json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8"
        )

    async def run():
        async with (
            diagnostic_lifespan(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client,
        ):
            for header in headers:
                session = await client.get("/api/v1/session", headers=header)
                assert session.status_code == 200
                header["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
            await saved.prepare(client, headers[0])
            # A corrected-runtime regression uses only the predeclared loaded cell.
            cells = (
                (("load-off", True, False),)
                if focused
                else (
                    ("idle-off", False, False),
                    ("idle-on", False, True),
                    ("load-on", True, True),
                    ("load-off", True, False),
                )
            )
            for label, loaded, profiled in cells:
                directory = output / label
                directory.mkdir()
                cell = dict(
                    label=label,
                    loaded=loaded,
                    profiled=profiled,
                    reads=[],
                    validation_counts={} if focused else None,
                    resource={},
                    costs=[],
                    locks={},
                    pauses={},
                    interactive=[],
                )
                result["cells"].append(cell)
                selection = []
                if loaded:
                    for header in headers[:2]:
                        response = await client.post(PREPARE, headers=header, json=body)
                        assert response.status_code == 200, response.text[:300]
                        assert not response.json()["data"]["binding_exclusions"]
                        selection.append(response.json()["data"]["selection"])
                before_models = len(models)
                before_sources = len(fixtures.events)
                fixtures.enabled = loaded
                fixtures.started = asyncio.Event()
                fixtures.slow_turn = None
                identities = [uuid4(), uuid4()]
                pending = []

                async def interactive():
                    for _ in range(3):
                        tick = time.monotonic()
                        found = await client.post(
                            SEARCH,
                            headers=headers[2],
                            json={"game_name": "Clockwork Orchard", "language": "en"},
                        )
                        assert found.status_code == 200
                        assert all(
                            row["status"] == "completed"
                            for row in found.json()["data"]["matches"][
                                "provider_statuses"
                            ]
                        )
                        cell["interactive"].append(time.monotonic() - tick)
                    prepared = await client.post(PREPARE, headers=headers[2], json=body)
                    assert prepared.status_code == 200
                    assert not prepared.json()["data"]["binding_exclusions"]

                try:
                    with (
                        resources(cell["resource"]),
                        count_originals(cell["validation_counts"])
                        if focused
                        else nullcontext(),
                        observe(cell["costs"]) if profiled else nullcontext(),
                        observe_database_waits(admin, cell["locks"])
                        if profiled
                        else nullcontext(),
                    ):
                        pauses = (
                            observe_process_pauses(cell["pauses"])
                            if profiled
                            else nullcontext()
                        )
                        async with pauses, asyncio.timeout(100):
                            if loaded:
                                for index, selected in enumerate(selection):
                                    pending.append(
                                        asyncio.create_task(
                                            client.post(
                                                GENERATE,
                                                headers=dict(
                                                    headers[index],
                                                    **{
                                                        "Idempotency-Key": str(
                                                            identities[index]
                                                        )
                                                    },
                                                ),
                                                json={
                                                    "selection": selected,
                                                    "report_language": "zh-CN",
                                                },
                                            )
                                        )
                                    )
                                await asyncio.wait_for(fixtures.started.wait(), 20)
                                await asyncio.gather(
                                    reads(client, headers, saved, cell, directory),
                                    interactive(),
                                )
                                replies = await asyncio.gather(*pending)
                                assert [r.status_code for r in replies] == [200, 200]
                            else:
                                await reads(client, headers, saved, cell, directory)
                    if loaded:
                        for identity in identities:
                            with admin.connect() as c:
                                document = c.scalar(
                                    text(
                                        "SELECT state FROM gmi.daily_product_attempts "
                                        "WHERE attempt_id=:id"
                                    ),
                                    {"id": identity},
                                )
                            attempt = ProductAttempt.model_validate_json(
                                json.dumps(document)
                            )
                            assert attempt.successful_report
                            assert len(attempt.stages) == 5
                            assert all(s.state == "settled" for s in attempt.stages)
                        assert len(models) - before_models == 10
                    else:
                        assert len(models) == before_models
                        assert len(fixtures.events) == before_sources
                    with admin.connect() as c:
                        assert (
                            c.scalar(
                                text(
                                    "SELECT active_count FROM gmi.research_cost_control"
                                )
                            )
                            == 0
                        )
                    cell["load_completed"] = True
                    if focused:
                        assert all(row["within_old_target"] for row in cell["reads"])
                finally:
                    for task in pending:
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(*pending, return_exceptions=True)
                    cell["source_events"] = fixtures.events[before_sources:]
                    write()
        # Clients belong to the application lifespan; inspect after shutdown.
        assert all(client.closed for client in clients)
        assert fingerprint() == code
        result["fixed_code_verified"] = True
        write()

    try:
        with mock_source_sockets(fixtures):
            asyncio.run(run())
    finally:
        (output / "requests.json").write_text(
            json.dumps(requests, indent=2) + "\n", encoding="utf-8"
        )
        write()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--focused", action="store_true")
    args = parser.parse_args()
    if not args.child:
        child = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.source_read_performance",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--focused"] if args.focused else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=600,
        )
        raise SystemExit(child.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as state,
    ):
        verify(state, args.output, focused=args.focused)


if __name__ == "__main__":
    main()
