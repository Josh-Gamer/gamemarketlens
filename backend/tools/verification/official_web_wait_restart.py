"""Whole-process loss after a committed lookup, then same-request SC49 recovery.

Only a labelled synthetic PostgreSQL fixture and fictional source/model wires are
accepted. Real lookup due times and all runtime guards remain unchanged. The
crash phase exits without finally handlers; its synthetic-only context is kept
outside the repository for the separate resume process, never production input.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import httpx
from sqlalchemy import URL, text

from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.storage.postgresql import create_postgresql_engine
from tools.verification import commercial_product_pipeline as pipeline
from tools.verification import event_funding_fixture
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.event_budget_pipeline_readback import balances
from tools.verification.event_budget_pipeline_readback import verify as budget_verify
from tools.verification.official_web_wait_pipeline import workflow
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_cost_runtime import closed_factories


def owned_engine(container):
    raw = subprocess.check_output(
        ["docker", "inspect", "--format", "{{json .}}", container],
        encoding="utf-8",
        timeout=15,
    )
    observed = json.loads(raw)
    labels = observed["Config"]["Labels"]
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r6"
    assert labels["gmi.purpose"] == "web-accounting-wait-workflow"
    assert container == "gmi-r6-" + suffix and observed["State"]["Running"]
    bindings = observed["NetworkSettings"]["Ports"]["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    return create_postgresql_engine(
        URL.create(
            "postgresql+psycopg",
            username="gmi_g16w_admin_" + suffix,
            password="synthetic-r6-" + suffix,
            host="127.0.0.1",
            port=int(bindings[0]["HostPort"]),
            database="gmi_g16w_" + suffix,
            query={"connect_timeout": "5", "sslmode": "disable"},
        )
    )


def snapshot(admin, owner):
    with admin.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        parameters = dict(owner=owner)
        job = dict(
            connection.execute(
                text(
                    "SELECT request_id,state,phase,fence,worker_id,report_id,closed_at "
                    "FROM gmi.product_jobs WHERE owner_user_id=:owner"
                ),
                parameters,
            )
            .mappings()
            .one()
        )
        wait = dict(
            connection.execute(
                text(
                    "SELECT opened_at,deadline_at,closed_at,close_reason,"
                    "original_fence FROM gmi.official_web_accounting_waits "
                    "WHERE owner_user_id=:owner"
                ),
                parameters,
            )
            .mappings()
            .one()
        )
        lookups = [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT ordinal,lookup_id,worker_id,claimed_at,lease_expires_at,"
                    "finished_at,outcome FROM gmi.official_web_accounting_lookups "
                    "WHERE owner_user_id=:owner ORDER BY ordinal"
                ),
                parameters,
            ).mappings()
        ]
        events = [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT action,state,reason,occurred_at "
                    "FROM gmi.product_job_events WHERE owner_user_id=:owner "
                    "ORDER BY occurred_at,event_id"
                ),
                parameters,
            ).mappings()
        ]
    return dict(
        job=job,
        wait=wait,
        lookups=lookups,
        events=events,
        balances=balances(admin, owner),
    )


def crash(resources, output, *, funded=False):
    values, captured = [], {}
    original = pipeline.prepare_queue

    def prepare(*args, **kwargs):
        prepared = original(*args, **kwargs, values_sink=values)
        captured.update(headers=prepared[1], observations=prepared[3])
        return prepared

    def terminate(invoices):
        admin, _runtime, *_rest, owners = resources
        before = snapshot(admin, owners[1])
        assert before["job"]["state"] == "recovering"
        assert before["job"]["worker_id"] is None
        if funded:
            digest = event_funding_fixture.reviewed_boundary(
                admin, owners[1], before_accounting=True
            )
            assert before["balances"]["shared"] == before["balances"]["account"]
            assert before["balances"]["shared"][1:] == [16000000, 0, 0]
            assert before["balances"]["shared"][0] == 79_700
            event_funding_fixture.check_pending_guards(
                admin, owners[1], before["job"]["request_id"]
            )
            for row in invoices.values():
                row["charged_credits"] = int(row["endpoint"] == "search")
        else:
            digest = None
            assert before["balances"]["shared"] == [39700, 16000000, 0, 0]
        assert len(before["lookups"]) == 1
        assert before["lookups"][0]["finished_at"] is None
        assert captured["observations"] == [
            "JointExtractionContent",
            "JointSynthesisContent",
        ] + (["NewsEventDraft", "NewsSemanticReview"] if funded else [])
        pipeline.save(output, "before-process-loss.json", before)
        pipeline.save(
            output,
            "synthetic-restart-context.json",
            dict(
                version="synthetic-sc62-restart-v1"
                if funded
                else "synthetic-sc49-restart-v1",
                reviewed_sha256=digest,
                container=container_name,
                values=values[0],
                headers=captured["headers"],
                owner=str(owners[1]),
                invoices=list(invoices.values()),
                original_model_stages=captured["observations"],
            ),
        )
        print(
            "Synthetic committed lookup recorded; intentional process exit88.",
            flush=True,
        )
        os._exit(88)

    with (
        event_funding_fixture.funded_event_fixture() if funded else nullcontext(),
        patch.object(pipeline, "prepare_queue", prepare),
    ):
        workflow(
            resources,
            output,
            before_log_reply=terminate,
            wait_verification=funded,
            news_recovery=funded,
            strategic_wait=funded,
            event_semantics=funded,
        )
    raise AssertionError("Expected whole-process loss was not reached.")


async def resume(
    admin, context, output, *, observation_seconds=540, management_transport=None
):
    owner = UUID(context["owner"])
    funded = context["version"] == "synthetic-sc62-restart-v1"
    if funded:
        assert (
            event_funding_fixture.reviewed_boundary(
                admin, owner, before_accounting=True
            )
            == context["reviewed_sha256"]
        )
    before = snapshot(admin, owner)
    pipeline.save(output, "restart-independent-before.json", before)
    assert before["job"]["state"] == "recovering"
    assert before["job"]["fence"] == 2 and before["job"]["worker_id"] is None
    assert len(before["lookups"]) == 1
    observed, clients, logs = [], [], []

    def deny(_request):
        raise AssertionError("Restart must not repeat source collection.")

    def model(_settings):
        wire = NewsWire(admin, observed)
        clients.append(wire)
        return wire

    class Sources:
        def transport(self, stream):
            assert stream == "official_web", "Unexpected recollection after restart."

            async def response(request):
                assert request.url.path == "/logs" and request.method == "POST"
                assert request.headers["authorization"] == "Bearer synthetic-web-key"
                query = json.loads(request.content)
                assert query["filter_by_api_key"] is True and query["limit"] == 100
                assert set(query["endpoints"]) == {"search", "extract"}
                current = snapshot(admin, owner)
                pipeline.save(output, "before-second-lookup.json", current)
                first, second = current["lookups"]
                assert (first["ordinal"], second["ordinal"]) == (1, 2)
                assert first["finished_at"] is not None
                assert first["outcome"] == "abandoned"
                assert second["finished_at"] is None
                assert first["lookup_id"] != second["lookup_id"]
                assert first["worker_id"] != second["worker_id"]
                assert second["claimed_at"] >= first["lease_expires_at"]
                assert (
                    second["claimed_at"] - first["finished_at"]
                ).total_seconds() >= 300
                logs.append(datetime.now(UTC).isoformat())
                assert len(logs) == 1
                return httpx.Response(
                    200,
                    json=dict(
                        request_id="fictional-post-restart-log",
                        count=2,
                        logs=[
                            dict(
                                request_id=row["request_id"],
                                endpoint=row["endpoint"],
                                depth="basic",
                                timestamp=row["timestamp"],
                                credits=row["charged_credits"],
                                api_key="synthetic-masked",
                            )
                            for row in context["invoices"]
                        ],
                    ),
                )

            return httpx.MockTransport(response)

    factories = replace(
        closed_factories(),
        model_client=model,
        joint_synthetic=False,
        management_transport=(
            management_transport or (lambda: httpx.MockTransport(deny))
        ),
        private_visual_transport=lambda: httpx.MockTransport(deny),
    )
    app = create_protected_app(
        context["values"], factories=factories, controlled_account_activation=True
    )
    headers = context["headers"]
    path = "/api/v1/research-products/" + str(before["job"]["request_id"])
    from tools.verification.offline_source_transport import source_transports

    with source_transports(Sources()):
        async with (
            diagnostic_lifespan(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as browser,
        ):
            # Real120s abandoned-claim lease + >=300s spacing + normal processing.
            # Only the verifier observation budget changes; runtime clocks do not.
            # Keep the functional restart on the normal browser cadence. A
            # transient status read is recorded and still fails its own gate,
            # after independent execution/readback has had a chance to finish.
            unavailable_reads = []
            async with asyncio.timeout(observation_seconds):
                while True:
                    response = await browser.get(path, headers=headers[1])
                    if funded and response.status_code == 503:
                        unavailable_reads.append(datetime.now(UTC).isoformat())
                        await asyncio.sleep(30)
                        continue
                    assert response.status_code in (200, 202), response.status_code
                    job = response.json()["data"]
                    if response.status_code == 200:
                        assert job["state"] == "completed", job
                        break
                    await asyncio.sleep(30 if funded else 2)
            report = before["job"]["report_id"]
            for suffix in ("", "/news", "/strategy", "/commercial"):
                target = "/api/v1/reports/" + report + suffix
                own = await browser.get(target, headers=headers[1])
                other = await browser.get(target, headers=headers[2])
                assert own.status_code == 200, (suffix, own.status_code)
                assert other.status_code == 404, (suffix, other.status_code)
    after = snapshot(admin, owner)
    pipeline.save(output, "restart-independent-after.json", after)
    assert after["job"]["state"] == "completed" and after["job"]["fence"] == 4
    assert after["job"]["report_id"] == before["job"]["report_id"]
    assert after["wait"]["close_reason"] == "ready"
    assert len(after["lookups"]) == 2 and after["lookups"][1]["outcome"] == "matched"
    event_roles = [] if funded else ["NewsEventDraft", "NewsEventReview"]
    if funded:
        assert (
            event_funding_fixture.reviewed_boundary(
                admin, owner, before_accounting=False
            )
            == context["reviewed_sha256"]
        )
    assert observed == event_roles + [
        "DraftSynthesis",
        "DraftReview",
        "JointTranslationContent",
    ]
    assert len(logs) == 1
    budget_verify(
        admin,
        owner,
        before["job"]["request_id"],
        dict(shared=[0, 0, 0, 0], account=[0, 0, 0, 0]),
        output,
        partial=False,
    )
    if funded:
        pipeline.save(output, "restart-status-unavailable.json", unavailable_reads)
        assert not unavailable_reads, "Status reads failed during the observed recovery"
    pipeline.save(
        output,
        "restart-result.json",
        dict(
            passed=True,
            new_process=True,
            same_product_request=True,
            original_model_stages=context["original_model_stages"],
            resumed_model_stages=observed,
            original_lookup_consumed=True,
            real_schedule_unchanged=True,
            new_collection_calls=0,
            resumed_log_calls=len(logs),
            actual_supplier_usd_unknown=True,
            production_changes=0,
            live_provider_calls=0,
        ),
    )


def main():
    global container_name
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("phase", choices=("crash", "resume"))
    parser.add_argument("--container", required=True)
    parser.add_argument("--funded-events", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--context", type=Path)
    args = parser.parse_args()
    container_name = args.container
    root = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, root)
    assert not args.output.exists()
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        if args.phase == "crash":
            assert args.context is None
            with database(args.container, owner_seeds=(931, 932, 933)) as resources:
                crash(resources, args.output, funded=args.funded_events)
        else:
            assert args.context is not None
            context = json.loads(args.context.read_text(encoding="utf-8"))
            assert context["version"] == (
                "synthetic-sc62-restart-v1"
                if args.funded_events
                else "synthetic-sc49-restart-v1"
            )
            assert context["container"] == args.container
            args.output.mkdir()
            admin = owned_engine(args.container)
            try:
                asyncio.run(resume(admin, context, args.output))
            finally:
                admin.dispose()


if __name__ == "__main__":
    main()
