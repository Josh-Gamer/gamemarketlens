"""One bounded slow three-owner SC25 product run, with real elapsed waits.

Root extraction/synthesis and language delays approximate the dated October7
sanitized observations (40.951/69.621/63.917 seconds). Strategic 35/25-second and
source 6-second delays are explicit boundary fixtures, not measured distributions.
No production IO, paid requests, clock acceleration or global deadline changes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from threading import Lock
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_recovery_pg import verify as bootstrap
from tools.verification.daily_product_pipeline import STAGES
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_failures import PrivateFixtures
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE

BACKEND = Path(__file__).resolve().parents[2]
DELAYS = dict(zip(STAGES, (40.951, 69.621, 35.0, 25.0, 63.917), strict=True))


class SlowSources(PrivateFixtures):
    def __init__(self):
        super().__init__()
        self.delays = []
        self.enabled = False

    def transport(self, stream):
        original = super().transport(stream)

        async def wire(request):
            if (
                self.enabled
                and stream == "igdb"
                and request.url.host == "api.igdb.com"
                and b"summary" in request.content
            ):
                tick = time.monotonic()
                completed = False
                try:
                    await asyncio.sleep(6)
                    completed = True
                finally:
                    self.delays.append(
                        {"seconds": time.monotonic() - tick, "completed": completed}
                    )
            return await original.handle_async_request(request)

        return httpx.MockTransport(wire)


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
    finally:
        migration.dispose()
    lock, events, live = Lock(), [], {}
    overlap = {"active": 0, "peak": 0}
    signal = {}

    class SlowModel(ProductWire):
        def create(self, **request):
            response = super().create(**request)
            name = request["text"]["format"]["name"]
            tick = time.monotonic()
            with lock:
                overlap["active"] += 1
                overlap["peak"] = max(overlap["peak"], overlap["active"])
                assert overlap["active"] <= 2
                row = {
                    "response": response,
                    "start": tick,
                    "name": name,
                    "polls": 0,
                    "completed": False,
                }
                assert response["id"] not in live
                live[response["id"]] = row
                events.append({"stage": name, "started": tick})
            signal["loop"].call_soon_threadsafe(signal["started"].set)
            return dict(response, status="in_progress", usage=None, output=[])

        def retrieve(self, response_id):
            with lock:
                row = live[response_id]
                row["polls"] += 1
                if time.monotonic() - row["start"] < DELAYS[row["name"]]:
                    return dict(
                        row["response"], status="in_progress", usage=None, output=[]
                    )
                assert not row["completed"]
                row["completed"] = True
                overlap["active"] -= 1
                events.append(
                    {
                        "stage": row["name"],
                        "elapsed": time.monotonic() - row["start"],
                        "polls": row["polls"],
                    }
                )
                return row["response"]

    sources = SlowSources()
    app, headers, fixtures, observations, clients, _ = prepare(
        resources,
        capacity_wire=SlowModel,
        source_fixture=sources,
        session_policy=V3,
    )

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT (SELECT spent_units FROM gmi.research_cost_control),"
                        "(SELECT held_units FROM gmi.research_cost_control),"
                        "(SELECT active_count FROM gmi.research_cost_control),"
                        "(SELECT count(*) FROM gmi.model_queue "
                        "WHERE state IN ('ready','waiting','running','recovering')),"
                        "(SELECT count(*) FROM gmi.daily_product_events)"
                    )
                ).one()
            )

    def attempt(identifier):
        with admin.connect() as c:
            raw = c.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts WHERE attempt_id=:a"
                ),
                {"a": identifier},
            )
        return ProductAttempt.model_validate_json(json.dumps(raw))

    async def run():
        signal.update(loop=asyncio.get_running_loop(), started=asyncio.Event())
        async with diagnostic_lifespan(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                bodies = []
                for item in headers:
                    auth = await client.get("/api/v1/session", headers=item)
                    assert auth.status_code == 200, auth.text
                    item["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]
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
                            "report_language": "en",
                        }
                    )
                identities = [uuid4() for _ in headers]
                owned = [
                    dict(item, **{"Idempotency-Key": str(identity)})
                    for item, identity in zip(headers, identities, strict=True)
                ]
                outgoing = client.build_request(
                    "POST", GENERATE, headers=owned[0], json=bodies[0]
                )
                sent, statuses, disconnected = False, [], asyncio.Event()

                async def receive():
                    nonlocal sent
                    if not sent:
                        sent = True
                        return {
                            "type": "http.request",
                            "body": outgoing.content,
                            "more_body": False,
                        }
                    await signal["started"].wait()
                    disconnected.set()
                    return {"type": "http.disconnect"}

                async def send(message):
                    if message["type"] == "http.response.start":
                        statuses.append(message["status"])

                scope = {
                    "type": "http",
                    "asgi": {"version": "3.0"},
                    "http_version": "1.1",
                    "method": "POST",
                    "scheme": "https",
                    "path": GENERATE,
                    "raw_path": GENERATE.encode(),
                    "query_string": b"",
                    "root_path": "",
                    "headers": outgoing.headers.raw,
                }
                sources.enabled = True
                started = time.monotonic()
                first = asyncio.create_task(app(scope, receive, send))
                await asyncio.wait_for(disconnected.wait(), 40)
                pending = [first] + [
                    asyncio.create_task(client.post(GENERATE, headers=h, json=b))
                    for h, b in zip(owned[1:], bodies[1:], strict=True)
                ]
                occupied, longest_wait, notice = False, 0.0, started
                while not all(task.done() for task in pending):
                    assert time.monotonic() - started < 650
                    with admin.connect() as c:
                        slots = c.scalar(
                            text("SELECT active_count FROM gmi.research_cost_control")
                        )
                        waits = (
                            c.execute(
                                text(
                                    "SELECT extract(epoch FROM "
                                    "(clock_timestamp()-created_at)) "
                                    "FROM gmi.model_queue WHERE state='waiting'"
                                )
                            )
                            .scalars()
                            .all()
                        )
                    assert slots <= 2
                    occupied = occupied or (slots == 2 and bool(waits))
                    longest_wait = max(longest_wait, *map(float, waits), 0.0)
                    if time.monotonic() - notice >= 60:
                        print(
                            json.dumps(
                                {
                                    "slow_run_elapsed": time.monotonic() - started,
                                    "dispatched_stages": len(observations),
                                    "maximum_observed_queue_wait": longest_wait,
                                }
                            ),
                            flush=True,
                        )
                        notice = time.monotonic()
                    await asyncio.sleep(1)
                replies = await asyncio.gather(*pending)
                checkpoint = {
                    "model_stages": observations,
                    "model_events": events,
                    "source_waits": sources.delays,
                    "counters": counters(),
                    "maximum_observed_queue_wait_seconds": longest_wait,
                    "products": [
                        {
                            "request_id": str(identity),
                            "successful_report": attempt(identity).successful_report,
                            "stages": [
                                {"stage": row.stage, "state": row.state}
                                for row in attempt(identity).stages
                            ],
                        }
                        for identity in identities
                    ],
                }
                (output / "slow-observations.json").write_text(
                    json.dumps(checkpoint, indent=2) + "\n", encoding="utf-8"
                )
                assert statuses == [200], statuses
                assert [reply.status_code for reply in replies[1:]] == [200, 200], [
                    (reply.status_code, reply.text[:300]) for reply in replies[1:]
                ]
                assert occupied and longest_wait > 60, longest_wait
                assert len(observations) == len(live) == 15
                before = (counters(), len(observations), len(sources.requests))
                saved = []
                for index, identity in enumerate(identities):
                    state = attempt(identity)
                    assert state.successful_report and len(state.stages) == 5
                    assert all(stage.state == "settled" for stage in state.stages)
                    assert state.original is not None
                    assert state.closed_at <= state.expires_at
                    path = "/api/v1/reports/" + state.original.report_id
                    for suffix in ("", "/artifacts/json", "/strategy"):
                        reply = await client.get(path + suffix, headers=headers[index])
                        assert reply.status_code == 200, reply.text[:300]
                        if suffix == "/artifacts/json":
                            exported = JointReportExport.model_validate_json(
                                reply.content
                            )
                            igdb = next(
                                row for row in exported.outcomes if row.stream == "igdb"
                            )
                            assert (
                                igdb.disposition == "acquired"
                                and igdb.reason == "substantive_evidence"
                            )
                    reply = await client.get(
                        path + "/translation?language=en", headers=headers[index]
                    )
                    assert reply.status_code == 200
                    assert reply.json()["data"]["state"] == "completed"
                    replay = await client.post(
                        GENERATE, headers=owned[index], json=bodies[index]
                    )
                    assert replay.status_code == 200
                    assert replay.json()["data"]["state"] == "completed"
                    foreign = await client.get(path, headers=headers[(index + 1) % 3])
                    assert foreign.status_code == 404
                    saved.append(
                        {
                            "request_id": str(identity),
                            "report_id": state.original.report_id,
                            "spent_units": state.spent_units,
                            "elapsed_seconds": (
                                state.closed_at - state.created_at
                            ).total_seconds(),
                        }
                    )
                assert before == (counters(), len(observations), len(sources.requests))
                assert counters()[1:4] == (0, 0, 0)
                assert counters()[0] == sum(item["spent_units"] for item in saved)
                assert len(sources.delays) == 3
                assert all(
                    row["seconds"] >= 6 and row["completed"] for row in sources.delays
                )
                return {
                    "products": saved,
                    "wall_seconds": time.monotonic() - started,
                    "maximum_observed_queue_wait_seconds": longest_wait,
                    "two_slots_with_third_waiting": occupied,
                    "disconnected_paid_request_saved": True,
                    "reopen_replay_no_source_model_or_fee_change": True,
                    "source_delays_seconds": sources.delays,
                }

    with mock_source_sockets(fixtures):
        result = asyncio.run(run())
    assert all(client.closed for client in clients)
    assert overlap == {"active": 0, "peak": 2}
    assert all(row["completed"] for row in live.values())
    result.update(
        {
            "scope": "isolated PostgreSQL + protected ASGI + elapsed synthetic IO",
            "model_delay_seconds": DELAYS,
            "model_events": events,
            "live_provider_requests": 0,
            "production_operations": 0,
            "render_performance_proof": False,
            "synthetic_boundaries": ["strategy 35/25 seconds", "source 6 seconds"],
        }
    )
    (output / "slow-product.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.session_idle60_slow",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            # Migration setup plus <=650s measured product scenario and cleanup.
            timeout=900,
            check=False,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert args.output.is_absolute() and not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output)


if __name__ == "__main__":
    main()
