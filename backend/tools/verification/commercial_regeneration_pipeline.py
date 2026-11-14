"""Normal saved-parent C child through HTTP, worker, fees and protected reopening."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from tools.verification.commercial_product_pipeline import save, verify
from tools.verification.event_product_accounting_fixture import AccountedEventSources
from tools.verification.event_semantic_pipeline import SemanticWire
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import RUN
from tools.verification.r6_browser_database import database


class RegenerationSources(AccountedEventSources):
    """Fictional independent Logs for both real background accounting handoffs."""

    def __init__(self):
        super().__init__()
        self.log_queries = 0

    async def read(self, journal, *, check):
        raise AssertionError("SC54 must use the actual background log read.")

    def transport(self, stream):
        original = super().transport(stream)
        if stream != "official_web":
            return original

        async def response(request):
            if request.url.path != "/logs":
                return await original.handle_async_request(request)
            self.log_queries += 1
            assert self.log_queries <= 2
            assert request.method == "POST"
            query = json.loads(request.content)
            assert query["filter_by_api_key"] is True and query["limit"] == 100
            assert set(query["endpoints"]) == {"search", "extract"}
            return httpx.Response(
                200,
                json=dict(
                    request_id="fictional-parent-child-log-query",
                    count=len(self.invoices),
                    logs=[
                        dict(
                            request_id=row["request_id"],
                            endpoint=row["endpoint"],
                            depth="basic",
                            timestamp=row["timestamp"],
                            credits=row["charged_credits"],
                            api_key="synthetic-masked",
                        )
                        for row in self.invoices.values()
                    ],
                ),
            )

        return httpx.MockTransport(response)


def workflow(resources, output, *, root_wait=False):
    admin, _runtime, *_rest, owners = resources

    def parent_artifacts(report):
        with admin.connect() as connection:
            return list(
                connection.execute(
                    text(
                        "SELECT artifact_kind,sha256,byte_count,content FROM "
                        "gmi.automatic_report_artifacts "
                        "WHERE owner_user_id=:o AND report_id=:r ORDER BY artifact_kind"
                    ),
                    dict(o=owners[1], r=report),
                ).all()
            )

    async def child(browser, headers, fixtures, parent_job, counts, observations):
        parent = parent_job["report_id"]
        original = parent_artifacts(parent)
        assert original
        before, model_start = counts(), len(observations)
        source_start = len(fixtures.commercial_calls)
        intent_path = "/api/v1/reports/" + parent + "/regeneration-intents"
        denied = await browser.post(intent_path, headers=headers[0], json={})
        save(output, "child-foreign-intent.json", denied.json())
        assert denied.status_code == 409, denied.json()
        assert denied.json()["errors"][0]["code"] == "continuation_unavailable"
        assert counts() == before
        intent = await browser.post(intent_path, headers=headers[1], json={})
        assert intent.status_code == 200, intent.json()
        body = dict(
            regeneration_intent_id=intent.json()["data"]["regeneration_intent_id"]
        )
        request = uuid4()
        own = dict(headers[1], **{"Idempotency-Key": str(request)})
        accepted = await browser.post(RUN, headers=own, json=body)
        save(output, "child-admission.json", accepted.json())
        assert accepted.status_code == 202, accepted.json()
        path = "/api/v1/research-products/" + str(request)
        seen = []
        async with asyncio.timeout(180):
            while True:
                response = await browser.get(path, headers=headers[1])
                assert response.status_code in (200, 202), response.json()
                job = response.json()["data"]
                seen.append((job["state"], job["phase"]))
                if response.status_code == 200:
                    break
                await asyncio.sleep(5)
        save(output, "child-status.json", dict(job=job, seen=seen))
        assert job["state"] == "completed", job
        assert job["report_id"] != parent
        with admin.connect() as connection:
            args = dict(o=owners[1], a=request)
            raw = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                args,
            )
            terminal = connection.execute(
                text(
                    "SELECT command_content IS NULL,quote_content IS NULL,"
                    "credential_digest IS NULL,reservation_pending,worker_id IS NULL "
                    "FROM gmi.product_jobs "
                    "WHERE owner_user_id=:o AND request_id=:a"
                ),
                args,
            ).one()
            phases = connection.execute(
                text(
                    "SELECT phase,result_content,result_sha256 FROM "
                    "gmi.gamalytic_collection_phases "
                    "WHERE owner_user_id=:o AND attempt_id=:a ORDER BY phase"
                ),
                args,
            ).all()
            quota = connection.execute(
                text(
                    "SELECT state,count(*) FROM gmi.gamalytic_allowance_requests "
                    "WHERE owner_user_id=:o AND attempt_id=:a GROUP BY state"
                ),
                args,
            ).all()
            events = connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.saved_news_outcomes "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                args,
            )
        assert raw is not None
        attempt = ProductAttempt.model_validate_json(json.dumps(raw))
        save(
            output,
            "child-independent.json",
            dict(
                attempt=raw,
                terminal=list(terminal),
                phases=[
                    dict(phase=p, content=bytes(c).hex(), sha256=h)
                    for p, c, h in phases
                ],
                quota=[list(row) for row in quota],
                saved_events=events,
                model_stages=observations[model_start:],
            ),
        )
        assert attempt.successful_report and attempt.held_units == 0
        assert (
            attempt.closed_at is not None
            and attempt.original.report_id == job["report_id"]
        )
        assert all(stage.state == "settled" for stage in attempt.stages)
        assert tuple(terminal) == (True, True, True, False, True)
        assert {p for p, _, _ in phases} == {
            "commercial_target",
            "commercial_comparisons",
        }
        assert dict(quota) == {"finished": 2} and events == 1
        assert len(fixtures.commercial_calls) - source_start == 2
        assert counts()[2] == 0 and counts()[3:5] == (before[3] + 1, before[4] + 1)
        assert parent_artifacts(parent) == original
        for endpoint in ("", "/strategy", "/news", "/commercial", "/artifacts/json"):
            url = "/api/v1/reports/" + job["report_id"] + endpoint
            own_report = await browser.get(url, headers=headers[1])
            assert own_report.status_code == 200, own_report.json()
            assert own_report.headers["cache-control"] == "no-store"
            assert (await browser.get(url, headers=headers[0])).status_code == 404
        assert (await browser.get(path, headers=headers[0])).status_code == 404
        settled = counts()
        source_calls = tuple(fixtures.commercial_calls)
        replay = await browser.post(RUN, headers=own, json=body)
        assert (
            replay.status_code == 200
            and replay.json()["data"]["report_id"] == job["report_id"]
        )
        assert counts() == settled and tuple(fixtures.commercial_calls) == source_calls
        assert parent_artifacts(parent) == original
        save(
            output,
            "child-result.json",
            dict(
                passed=True,
                new_request=str(request),
                own_parent_preserved=True,
                full_success=True,
                source_phases=2,
                terminal_inputs_cleared=True,
                independent_fees_and_counts=True,
                replay_no_dispatch=True,
                protected_reopen=True,
                live_calls=0,
                production_changes=0,
                pdf="not affected; prior evidence separate",
            ),
        )

    SemanticWire.named_requests = []
    with (
        patch("tools.verification.commercial_product_pipeline.NewsWire", SemanticWire),
        patch(
            "tools.verification.event_product_accounting_fixture.AccountedEventSources",
            RegenerationSources,
        ),
    ):
        verify(
            resources,
            output,
            ["normal"],
            official_web=True,
            verified_web_receipts=True,
            assessed_web_budget=True,
            continuing_web=True,
            accounting_wait=True,
            wait_verification=True,
            news_recovery=True,
            strategic_wait=True,
            event_semantics=True,
            commercial_regeneration=True,
            root_wait=root_wait,
            saved_report_check=child,
        )
    assert [r["role"] for r in SemanticWire.named_requests] == [
        "NewsEventDraft",
        "NewsSemanticReview",
    ] * 2


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.child:
        command = [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "tools.verification.commercial_regeneration_pipeline",
            "--container",
            args.container,
            "--output",
            str(args.output),
            "--child",
        ]
        result = subprocess.run(
            command, cwd=root, env=build_offline_child_environment(root), timeout=420
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, root)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        workflow(resources, args.output)


if __name__ == "__main__":
    main()
