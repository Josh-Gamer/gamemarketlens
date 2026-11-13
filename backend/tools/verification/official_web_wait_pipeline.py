"""Normal SC49 HTTP worker pause, independent Logs, fresh claim and save.

All source/model responses are fictional transports beneath production admission.
No database guard, clock, timeout, fee rule or worker permission is replaced.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from unittest.mock import patch

import httpx
from sqlalchemy import text

from tools.verification.commercial_product_pipeline import save, verify
from tools.verification.event_product_accounting_fixture import AccountedEventSources
from tools.verification.official_web_wait_reliability import verify_handoff_lease
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.strategy_capacity_lease import observe_renewals


def workflow(
    resources,
    output,
    *,
    renewal_conflict=False,
    before_log_reply=None,
    wait_verification=False,
    news_recovery=False,
    strategic_wait=False,
    event_semantics=False,
    expect_verification_refresh=False,
    before_status_read=None,
    status_request=None,
):
    admin, _runtime, *_rest, owners = resources
    observed = []
    instances = []
    statuses = []
    status_context = None

    async def read_status(browser, path, headers):
        nonlocal status_context
        status_context = (browser, path, headers)
        if before_status_read is not None:
            await before_status_read()
        response = (
            await browser.get(path, headers=headers)
            if status_request is None
            else await status_request(browser, path, headers)
        )
        if response.status_code in (200, 202):
            status = response.json()["data"]
            if "waiting_for" in status:
                assert status["state"] == "recovering"
                assert status["waiting_for"] == "source_accounting"
                statuses.append(status)
        return response

    class DeferredSources(AccountedEventSources):
        def __init__(self):
            super().__init__()
            self.log_requests = 0
            instances.append(self)

        async def read(self, journal, *, check):
            raise AssertionError("Opted workflow must not read immediate receipts.")

        def transport(self, stream):
            original = super().transport(stream)
            if stream != "official_web":
                return original

            async def response(request):
                if request.url.path != "/logs":
                    return await original.handle_async_request(request)
                self.log_requests += 1
                assert self.log_requests == 1
                assert request.method == "POST"
                assert request.headers["authorization"] == "Bearer synthetic-web-key"
                query = json.loads(request.content)
                assert query["filter_by_api_key"] is True and query["limit"] == 100
                assert set(query["endpoints"]) == {"search", "extract"}
                with admin.connect() as connection:
                    waiting = connection.execute(
                        text(
                            "SELECT j.state,j.worker_id,j.fence,w.original_fence,"
                            "w.closed_at,l.ordinal,l.finished_at,"
                            "(SELECT active_count FROM gmi.research_cost_control "
                            "WHERE singleton=1) FROM gmi.product_jobs j "
                            "JOIN gmi.official_web_accounting_waits w "
                            "USING(owner_user_id,request_id) "
                            "JOIN gmi.official_web_accounting_lookups l "
                            "USING(owner_user_id,request_id) "
                            "WHERE j.owner_user_id=:owner"
                        ),
                        dict(owner=owners[1]),
                    ).one()
                observed.append(list(waiting))
                save(output, "wait-before-independent-logs.json", observed)
                assert waiting[0] == "recovering" and waiting[1] is None
                assert waiting[2] == waiting[3] + 1
                assert waiting[4] is None and waiting[5] == 1
                assert waiting[6] is None and waiting[7] == 0
                assert len(self.invoices) == 2
                if news_recovery:
                    # Read the real owner endpoint while Logs is still pending.
                    # A 30-second poll may legitimately miss this short state.
                    assert status_context is not None
                    count = len(statuses)
                    status_response = await read_status(*status_context)
                    assert status_response.status_code == 202
                    assert len(statuses) == count + 1
                if before_log_reply is not None:
                    before_log_reply(self.invoices)
                # Independent credit facts only. Actual USD remains unknown.
                return httpx.Response(
                    200,
                    json=dict(
                        request_id="fictional-joint-log-query",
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
                            for row in self.invoices.values()
                        ],
                    ),
                )

            return httpx.MockTransport(response)

    with (
        patch(
            "tools.verification.event_product_accounting_fixture.AccountedEventSources",
            DeferredSources,
        ),
        observe_renewals(
            admin, output, inject=renewal_conflict, minimum_fence=3
        ) as renewals,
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
            wait_verification=wait_verification,
            news_recovery=news_recovery,
            strategic_wait=strategic_wait,
            event_semantics=event_semantics,
            status_reader=read_status,
        )
    save(output, "owned-wait-statuses.json", statuses)
    assert statuses
    assert len(instances) == len(observed) == 1
    assert instances[0].log_requests == 1 and not instances[0].receipt_reads
    with admin.connect() as connection:
        row = connection.execute(
            text(
                "SELECT j.state,j.fence,w.original_fence,w.close_reason,"
                "w.closed_at<w.deadline_at,l.ordinal,l.outcome,"
                "cardinality(l.matched_operations),l.finished_at<=w.closed_at,"
                "j.report_id FROM gmi.product_jobs j "
                "JOIN gmi.official_web_accounting_waits w "
                "USING(owner_user_id,request_id) "
                "JOIN gmi.official_web_accounting_lookups l "
                "USING(owner_user_id,request_id) "
                "WHERE j.owner_user_id=:owner"
            ),
            dict(owner=owners[1]),
        ).one()
    save(output, "wait-final-independent.json", list(row))
    assert row[0] == "completed" and row[1] > row[2]
    assert tuple(row[3:9]) == ("ready", True, 1, "matched", 2, True)
    assert row[9] is not None
    verify_handoff_lease(
        admin,
        owners[1],
        output,
        renewals,
        injected=renewal_conflict,
        verification_refresh=expect_verification_refresh,
    )
    save(
        output,
        "wait-workflow-result.json",
        dict(
            passed=True,
            native_schema=(
                "gml-security-v53-event-semantics"
                if event_semantics
                else "gml-security-v52-strategic-wait"
                if strategic_wait
                else "gml-security-v51-news-recovery"
                if news_recovery
                else "gml-security-v50-wait-verification"
                if wait_verification
                else "gml-security-v49-web-wait"
            ),
            pause_without_model_permission=True,
            receipts_before_resume=True,
            fresh_worker_fence=True,
            complete_save_reopen_and_isolation=True,
            actual_usd_unknown_preserved=True,
            paid_collection_repeated=False,
            logs_requests=1,
            production_changes=0,
            live_provider_calls=0,
            process_restart="not covered by this normal workflow",
        ),
    )


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--renewal-conflict", action="store_true")
    parser.add_argument("--news-recovery", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, root)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        workflow(
            resources,
            args.output,
            renewal_conflict=args.renewal_conflict,
            wait_verification=args.news_recovery,
            news_recovery=args.news_recovery,
        )


if __name__ == "__main__":
    main()
