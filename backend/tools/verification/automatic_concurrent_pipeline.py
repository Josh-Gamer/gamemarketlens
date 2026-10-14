"""SC34 concurrent automatic products with real task SQL and simulated IO only."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from threading import Event, Lock
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_contract import fingerprint
from tools.verification.automatic_pipeline_fixture import (
    Sources,
    activate,
    qualify_ordinary,
)
from tools.verification.competition_pipeline_fixture import install
from tools.verification.daily_product_pipeline import STAGES
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_trial_http import PREPARE, SEARCH


class ConcurrentSources(Sources):
    def transport(self, stream):
        original = super().transport(stream)

        async def wire(request):
            response = await original.handle_async_request(request)
            if (
                stream == "igdb"
                and request.url.host == "api.igdb.com"
                and b"summary" in request.content
            ):
                rows = response.json()
                # The shared alternate-title discovery fixture includes slug;
                # full profile queries do not request that identity-only field.
                for row in rows:
                    row.pop("slug", None)
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(wire)


def verify(resources, output):
    install(resources, output)
    admin, *_, owners = resources
    release, lock, calls = Event(), Lock(), []
    occupancy = {"active": 0, "peak": 0}
    sources = ConcurrentSources()

    class HeldWire(ProductWire):
        def create(self, **request):
            name = request["text"]["format"]["name"]
            operation = request["metadata"]["gml_operation_id"]
            with lock:
                occupancy["active"] += 1
                occupancy["peak"] = max(occupancy["peak"], occupancy["active"])
                calls.append((operation, name))
                assert occupancy["active"] <= 2 and len(calls) <= 15
            try:
                if not release.wait(timeout=60):
                    raise TimeoutError("Concurrent fixture did not release the model.")
                return super().create(**request)
            finally:
                with lock:
                    occupancy["active"] -= 1

    def counters():
        with admin.connect() as connection:
            return tuple(
                connection.execute(
                    text(
                        "SELECT spent_units,held_units,active_count,"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting'),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='ready') "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    def bound(index, identity):
        with admin.connect() as connection:
            args = dict(o=owners[index], a=identity)
            state = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                args,
            )
            content = bytes(
                connection.scalar(
                    text(
                        "SELECT content FROM gmi.automatic_research_plans "
                        "WHERE owner_user_id=:o AND attempt_id=:a"
                    ),
                    args,
                )
            )
        attempt = ProductAttempt.model_validate_json(json.dumps(state))
        plan = AutomaticResearchPlan.model_validate_json(content)
        assert plan.owner_user_id == attempt.owner_user_id == owners[index]
        assert plan.attempt_id == attempt.attempt_id == identity
        assert plan.request_sha256 == attempt.request_sha256
        assert plan.policy == policy and plan.policy.continuing
        assert attempt.execution_budget == plan.budget
        return attempt, plan, hashlib.sha256(content).hexdigest()

    def usage(index):
        with admin.connect() as connection:
            return connection.scalar(
                text(
                    "SELECT usage FROM gmi.daily_product_days "
                    "WHERE owner_user_id=:o AND day="
                    "(clock_timestamp() AT TIME ZONE 'UTC')::date"
                ),
                dict(o=owners[index]),
            )

    def io_counts():
        return (
            len(calls),
            len(sources.requests),
            len(sources.profile_requests),
            len(sources.history_requests),
        )

    async def run(app, headers):
        async with diagnostic_lifespan(app):
            with admin.connect() as connection:
                assert connection.scalar(
                    text("SELECT gmi.security_contract_version()")
                ) == ("gml-security-v34-report-custody")
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                bodies = []
                games = (
                    (1950, "Clockwork Orchard"),
                    (1951, "Silver Meadow"),
                    (1950, "Clockwork Orchard"),
                )
                for index, ((game_id, title), item) in enumerate(
                    zip(games, headers, strict=True)
                ):
                    session = await client.get("/api/v1/session", headers=item)
                    assert session.status_code == 200, session.text
                    item["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
                    # Only fictional reports seeded in this fresh database.
                    with admin.connect() as connection:
                        seeded = tuple(
                            connection.scalars(
                                text(
                                    "SELECT report_id FROM gmi.automatic_reports "
                                    "WHERE owner_user_id=:o "
                                    "AND lifecycle_state='active'"
                                ),
                                dict(o=owners[index]),
                            )
                        )
                    for report in seeded:
                        retired = await client.request(
                            "DELETE", "/api/v1/reports/" + report, headers=item, json={}
                        )
                        assert retired.status_code == 200, retired.text
                    found = await client.post(
                        SEARCH, headers=item, json=dict(game_name=title, language="en")
                    )
                    assert found.status_code == 200, found.text
                    selected = await client.post(
                        PREPARE,
                        headers=item,
                        json=dict(igdb_id=game_id, selected_title=title, language="en"),
                    )
                    assert selected.status_code == 200, selected.text
                    bodies.append(
                        dict(
                            selection=selected.json()["data"]["selection"],
                            report_language="zh-CN",
                        )
                    )
                identities = [uuid4() for _ in owners]
                owned = [
                    dict(item, **{"Idempotency-Key": str(identity)})
                    for item, identity in zip(headers, identities, strict=True)
                ]
                pending = [
                    asyncio.create_task(
                        client.post(GENERATE, headers=owned[i], json=bodies[i])
                    )
                    for i in range(2)
                ]

                async def wait_state(active, waiting, count):
                    deadline = time.monotonic() + 20
                    while counters()[2:4] != (active, waiting) or len(calls) != count:
                        assert time.monotonic() < deadline, (counters(), calls)
                        assert not any(task.done() for task in pending), [
                            (task.result().status_code, task.result().text[:300])
                            for task in pending
                            if task.done()
                        ]
                        await asyncio.sleep(0.1)

                try:
                    await wait_state(2, 0, 2)
                    pending.append(
                        asyncio.create_task(
                            client.post(GENERATE, headers=owned[2], json=bodies[2])
                        )
                    )
                    await wait_state(2, 1, 2)
                    frozen = [
                        bound(i, identity) for i, identity in enumerate(identities)
                    ]
                    assert len({item[2] for item in frozen}) == 3
                    assert (
                        frozen[0][1].selected_object_sha256
                        != frozen[1][1].selected_object_sha256
                    )
                    # The same game in separate preparations can have distinct
                    # research_object_id values; verify each exact saved object
                    # against its own plan below, not cross-owner hash equality.
                    assert all(item[0].closed_at is None for item in frozen)
                    assert not frozen[2][0].dispatched and frozen[2][0].spent_units == 0
                    before = (io_counts(), counters())
                    for index, identity in enumerate(identities):
                        path = "/api/v1/research-products/" + str(identity)
                        status = await client.get(path, headers=headers[index])
                        replay = await client.post(
                            GENERATE, headers=owned[index], json=bodies[index]
                        )
                        assert status.status_code == replay.status_code == 202
                        assert status.json()["data"] == replay.json()["data"]
                        denied = await client.get(
                            path, headers=headers[(index + 1) % 3]
                        )
                        assert denied.status_code == 404, denied.text
                    assert before == (io_counts(), counters())
                    assert [
                        bound(i, identity) for i, identity in enumerate(identities)
                    ] == frozen

                    pending[2].cancel()
                    cancelled = await asyncio.wait_for(
                        asyncio.gather(pending[2], return_exceptions=True), timeout=20
                    )
                    assert isinstance(cancelled[0], asyncio.CancelledError), cancelled
                    stopped, _, original_plan_sha = bound(2, identities[2])
                    assert original_plan_sha == frozen[2][2]
                    assert stopped.closed_at is not None and not stopped.dispatched
                    assert stopped.original is None and not stopped.successful_report
                    assert stopped.held_units == stopped.spent_units == 0
                    assert all(stage.state == "cancelled" for stage in stopped.stages)
                    assert counters()[2:4] == (2, 0)
                    assert len(calls) == 2 and io_counts() == before[0]
                    assert [bound(i, identities[i]) for i in range(2)] == frozen[:2]
                    assert all(
                        usage(2)[key] == 0
                        for key in (
                            "paid_attempts",
                            "successful_reports",
                            "held_units",
                            "spent_units",
                            "reserved_reports",
                            "reserved_attempts",
                        )
                    )
                    replay = await client.post(
                        GENERATE, headers=owned[2], json=bodies[2]
                    )
                    assert (
                        replay.status_code == 200
                        and replay.json()["data"]["state"] == "failed"
                    )
                    assert io_counts() == before[0]

                    # A new user request may queue again; the cancelled identity
                    # remains terminal and cannot renew its original plan/lease.
                    cancelled_id = identities[2]
                    identities[2] = uuid4()
                    owned[2] = dict(
                        headers[2], **{"Idempotency-Key": str(identities[2])}
                    )
                    pending.append(
                        asyncio.create_task(
                            client.post(GENERATE, headers=owned[2], json=bodies[2])
                        )
                    )
                    active_pending = (pending[0], pending[1], pending[3])
                    deadline = time.monotonic() + 20
                    while counters()[3] != 1:
                        assert time.monotonic() < deadline
                        assert not any(task.done() for task in active_pending)
                        await asyncio.sleep(0.1)
                    assert counters()[2:4] == (2, 1) and len(calls) == 2
                    replacement = bound(2, identities[2])
                    assert replacement[1].attempt_id != stopped.attempt_id
                    assert replacement[2] != original_plan_sha
                    release.set()
                    replies = await asyncio.wait_for(
                        asyncio.gather(*active_pending), timeout=90
                    )
                    assert [reply.status_code for reply in replies] == [200] * 3, [
                        (reply.status_code, reply.text[:500]) for reply in replies
                    ]
                finally:
                    release.set()
                    await asyncio.wait_for(
                        asyncio.gather(*pending, return_exceptions=True), timeout=90
                    )

                results = []
                before = (io_counts(), counters())
                for index, identity in enumerate(identities):
                    attempt, plan, plan_sha = bound(index, identity)
                    assert attempt.successful_report and attempt.closed_at is not None
                    assert attempt.original is not None and attempt.held_units == 0
                    assert all(stage.state == "settled" for stage in attempt.stages)
                    expected = [
                        (str(stage.execution.request.operation_id), name)
                        for stage, name in zip(attempt.stages, STAGES, strict=True)
                    ]
                    assert all(calls.count(pair) == 1 for pair in expected)
                    path = "/api/v1/reports/" + attempt.original.report_id
                    reopened = await client.get(
                        path + "/artifacts/json", headers=headers[index]
                    )
                    assert reopened.status_code == 200, reopened.text
                    original = JointReportExport.model_validate_json(reopened.content)
                    assert plan.selected_object_sha256 == fingerprint(
                        original.descriptor.scope.research_object.model_dump(
                            mode="json"
                        )
                    )
                    assert (
                        original.descriptor.scope.research_object.canonical_source_id
                        == str(games[index][0])
                    )
                    strategy = await client.get(
                        path + "/strategy", headers=headers[index]
                    )
                    assert strategy.status_code == 200, strategy.text
                    assert strategy.json()["data"]["state"] == "completed"
                    denied = await client.get(path, headers=headers[(index + 1) % 3])
                    assert denied.status_code == 404
                    replay = await client.post(
                        GENERATE, headers=owned[index], json=bodies[index]
                    )
                    assert (
                        replay.status_code == 200
                        and replay.json()["data"]["state"] == "completed"
                    )
                    daily = usage(index)
                    assert daily["paid_attempts"] == daily["successful_reports"] == 1
                    assert (
                        daily["reserved_reports"]
                        == daily["reserved_attempts"]
                        == daily["held_units"]
                        == 0
                    )
                    assert daily["spent_units"] == attempt.spent_units
                    assert plan_sha == (
                        frozen[index][2] if index < 2 else replacement[2]
                    )
                    results.append(
                        dict(
                            owner=str(owners[index]),
                            request=str(identity),
                            selected_igdb_id=games[index][0],
                            plan_sha256=plan_sha,
                            model_calls=len(expected),
                            spent_units=attempt.spent_units,
                        )
                    )
                assert before == (io_counts(), counters())
                assert bound(2, cancelled_id)[0] == stopped
                assert counters()[1:] == (0, 0, 0, 0)
                assert counters()[0] == sum(row["spent_units"] for row in results)
                return results

    # Replace only simulated model transport, not the production queue, policy,
    # per-owner plan generation, execution, settlement or publication services.
    with patch("tools.verification.daily_product_pipeline_setup.ProductWire", HeldWire):
        app, headers, fixtures, observations, clients, _ = prepare(
            resources,
            source_fixture=sources,
            discovery_wikidata=True,
            session_policy=V3,
            all_accounts=True,
        )
        policy = activate(resources, continuing=True)
        qualify_ordinary(resources, enabled=True, admission_enabled=True)
        with (
            mock_source_sockets(fixtures),
            patch(
                "httpx._client.AsyncHTTPTransport",
                side_effect=lambda **kwargs: httpx.AsyncHTTPTransport(**kwargs),
            ),
        ):
            results = asyncio.run(run(app, headers))
    assert all(client.closed for client in clients)
    assert len(calls) == len(set(calls)) == len(observations) == 15
    assert occupancy == {"active": 0, "peak": 2}
    result = dict(
        scope="SC34 protected HTTP, isolated PostgreSQL, simulated providers",
        cases=results,
        maximum_model_overlap=occupancy["peak"],
        queued_request_cancelled_before_dispatch=True,
        cancelled_replay_terminal_without_dispatch=True,
        replacement_request_queued_then_completed=True,
        immutable_owner_game_plan_binding=True,
        saved_reopen_and_replay_no_io=True,
        cross_owner_denied=True,
        live_provider_calls=0,
        production_sql=0,
        hosted_capacity="NOT_TESTED",
        browser_acceptance=False,
    )
    (output / "automatic-concurrent-pipeline.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
