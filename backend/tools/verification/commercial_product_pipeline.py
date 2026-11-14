"""Commercial normal worker, saved reading and accounting; no live IO."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import traceback
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.commercial_product_pipeline_fixture import (
    CommercialSources,
    activate_commercial,
)
from tools.verification.daily_product_pipeline_setup import mock_source_sockets
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.product_queue_pipeline import prepare_queue
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH

BACKEND = Path(__file__).resolve().parents[2]
CASES = ("normal", "comparison-timeout", "all-failed", "native-target")


def save(output, name, value):
    (output / name).write_text(
        json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8"
    )


def verify(
    resources,
    output,
    cases,
    *,
    countries=False,
    official_web=False,
    verified_web_receipts=False,
    assessed_web_budget=False,
    web_fault=None,
    status_reader=None,
    expected_subjects=2,
    continuing_web=False,
    accounting_wait=False,
    wait_verification=False,
    news_recovery=False,
    strategic_wait=False,
    event_semantics=False,
    commercial_regeneration=False,
    root_wait=False,
    saved_report_check=None,
):
    assert not accounting_wait or (assessed_web_budget and continuing_web)
    assert expected_subjects in (2, 4)
    assert expected_subjects == 2 or (cases == ["normal"] and assessed_web_budget)
    assert not assessed_web_budget or verified_web_receipts
    assert not verified_web_receipts or official_web
    assert web_fault is None or (official_web and verified_web_receipts)
    admin, _runtime, *_rest, owners = resources
    sources = CommercialSources
    wiki = None
    if official_web:
        from tools.verification.event_product_pipeline_fixture import (
            EventSources,
            OfficialWikidata,
            activate_events,
        )

        assert not countries and cases == ["normal"]
        sources, wiki = EventSources, OfficialWikidata()
        if verified_web_receipts:
            from tools.verification.event_product_accounting_fixture import (
                AccountedEventSources,
            )

            if assessed_web_budget:

                class AssessedEventSources(AccountedEventSources):
                    assessed_budget = True

                sources = AssessedEventSources
            else:
                sources = AccountedEventSources
    with (
        patch("tools.verification.product_queue_pipeline.Sources", sources),
        patch("tools.verification.daily_product_pipeline_setup.ProductWire", NewsWire),
    ):
        app, headers, fixtures, observations, clients, control, configure, counts = (
            prepare_queue(
                resources,
                output,
                commercial_product=True,
                official_web=official_web,
                verified_web_receipts=verified_web_receipts,
                continuing_web=continuing_web,
                accounting_wait=accounting_wait,
                wait_verification=wait_verification,
                news_recovery=news_recovery,
                strategic_wait=strategic_wait,
                event_semantics=event_semantics,
                commercial_regeneration=commercial_regeneration,
                root_wait=root_wait,
                wikidata_fixture=wiki,
            )
        )
    if official_web:
        activate_events(
            resources,
            assessed_budget=assessed_web_budget,
            continuing_web=continuing_web,
            accounting_wait=accounting_wait,
            expanded_input=strategic_wait,
            strategic_wait=strategic_wait,
            root_wait=root_wait,
        )
    else:
        activate_commercial(resources, countries=countries)
    fixtures.country_data = countries
    probe = None
    if web_fault is not None:
        from tools.verification.event_worker_faults import EventWorkerFault

        probe = EventWorkerFault(web_fault, admin, output)
    results = []
    worker_errors = []
    original_operation = BffProductJobOperation.__call__

    async def diagnostic_operation(self, claim, product, cancelled):
        try:
            return await original_operation(self, claim, product, cancelled)
        except BaseException as error:
            receipt = dict(
                worker_error=type(error).__name__,
                frames=[
                    (Path(f.filename).name, f.lineno, f.name)
                    for f in traceback.extract_tb(error.__traceback__)
                ],
            )
            if commercial_regeneration:
                chain = []
                nested = error.__context__
                for _ in range(8):
                    if nested is None:
                        break
                    chain.append(
                        dict(
                            error=type(nested).__name__,
                            message=str(nested)[:500],
                            frames=[
                                (Path(f.filename).name, f.lineno, f.name)
                                for f in traceback.extract_tb(nested.__traceback__)
                            ],
                        )
                    )
                    nested = nested.__context__
                # This verifier only contains synthetic identities and responses.
                receipt["synthetic_causes"] = chain
            if official_web and verified_web_receipts:
                # Only fictional local binding metadata; never source payloads,
                # connection credentials or parameters from other statements.
                cause = error
                for _ in range(8):
                    params = getattr(cause, "params", None)
                    statement = getattr(cause, "statement", "")
                    if (
                        isinstance(statement, str)
                        and "SELECT gmi.reserve_news_models(" in statement
                        and isinstance(params, dict)
                        and set(params) == {"owner", "operation", "binding"}
                    ):
                        save(
                            output,
                            "rejected-event-binding.json",
                            json.loads(bytes(params["binding"])),
                        )
                        break
                    cause = cause.__context__
                    if cause is None:
                        break
            if probe is not None and probe.expected_failure(error):
                save(output, "injected-worker-failure.json", receipt)
            else:
                worker_errors.append(receipt)
                save(output, "worker-errors.json", worker_errors)
            print(json.dumps(receipt), flush=True)
            raise

    async def run():
        async with (
            diagnostic_lifespan(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as browser,
        ):
            for owned in headers:
                session = await browser.get("/api/v1/session", headers=owned)
                assert session.status_code == 200
                owned["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
            with admin.connect() as c:
                prior = tuple(
                    c.scalars(
                        text(
                            "SELECT report_id FROM gmi.automatic_reports "
                            "WHERE owner_user_id=:o AND lifecycle_state='active'"
                        ),
                        dict(o=owners[1]),
                    )
                )
            for report in prior:
                deleted = await browser.request(
                    "DELETE", "/api/v1/reports/" + report, headers=headers[1], json={}
                )
                assert deleted.status_code == 200
            found = await browser.post(
                SEARCH,
                headers=headers[1],
                json=dict(game_name="Clockwork Orchard", language="en"),
            )
            assert found.status_code == 200
            prepared = await browser.post(
                PREPARE,
                headers=headers[1],
                json=dict(
                    igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                ),
            )
            assert prepared.status_code == 200
            body = dict(
                selection=prepared.json()["data"]["selection"], report_language="en"
            )
            for mode in cases:
                fixtures.mode = NewsWire.mode = mode
                if mode == "native-target":
                    native = await browser.post(
                        PREPARE,
                        headers=headers[1],
                        json=dict(
                            canonical_source="Steam",
                            canonical_source_id=str(fixtures.itad.app_id),
                            selected_title="Clockwork Orchard",
                            language="en",
                        ),
                    )
                    assert native.status_code == 200, native.json()
                    body = dict(
                        selection=native.json()["data"]["selection"],
                        report_language="en",
                    )
                identity = uuid4()
                owned = dict(headers[1], **{"Idempotency-Key": str(identity)})
                path = "/api/v1/research-products/" + str(identity)
                control.update(revision=control["revision"] + 1, claiming=False)
                configure()
                before, stage_start = counts(), len(observations)
                if assessed_web_budget:
                    from tools.verification.event_budget_pipeline_readback import (
                        balances,
                    )

                    budget_before = balances(admin, owners[1])
                accepted = await browser.post(GENERATE, headers=owned, json=body)
                save(output, mode + "-admission.json", accepted.json())
                assert accepted.status_code == 202, accepted.json()
                assert accepted.json()["data"]["state"] == "queued"
                assert counts() == before
                replay = await browser.post(GENERATE, headers=owned, json=body)
                assert replay.json()["data"] == accepted.json()["data"]
                control.update(revision=control["revision"] + 1, claiming=True)
                configure()
                seen = []
                # SC50 includes background verification plus the real 30-second
                # accounting worker cycle. Match the normal browser
                # startProductPolling base cadence instead of making this
                # functional recovery proof a 0.5-second status-read load test.
                completion_wait = 180 if wait_verification else 75
                status_interval = 30 if wait_verification else 0.5
                async with asyncio.timeout(completion_wait):
                    while True:
                        assert not worker_errors, worker_errors
                        response = (
                            await browser.get(path, headers=headers[1])
                            if status_reader is None
                            else await status_reader(browser, path, headers[1])
                        )
                        if response.status_code not in (200, 202):
                            save(
                                output,
                                mode + "-poll-failure.json",
                                dict(status=response.status_code, body=response.json()),
                            )
                        assert response.status_code in (200, 202), response.status_code
                        job = response.json()["data"]
                        seen.append((job["state"], job["phase"]))
                        if response.status_code == 200:
                            break
                        await asyncio.sleep(status_interval)
                with admin.connect() as c:
                    raw = c.scalar(
                        text(
                            "SELECT state FROM gmi.daily_product_attempts "
                            "WHERE owner_user_id=:o AND attempt_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    )
                    attempt = ProductAttempt.model_validate_json(json.dumps(raw))
                    phase_rows = c.execute(
                        text(
                            "SELECT phase,result_content,result_sha256 "
                            "FROM gmi.gamalytic_collection_phases "
                            "WHERE owner_user_id=:o AND attempt_id=:a ORDER BY phase"
                        ),
                        dict(o=owners[1], a=identity),
                    ).all()
                    quota = c.execute(
                        text(
                            "SELECT state,count(*) "
                            "FROM gmi.gamalytic_allowance_requests "
                            "WHERE owner_user_id=:o AND attempt_id=:a GROUP BY state"
                        ),
                        dict(o=owners[1], a=identity),
                    ).all()
                    terminal = c.execute(
                        text(
                            "SELECT command_content IS NULL,quote_content IS NULL,"
                            "credential_digest IS NULL,reservation_pending,"
                            "worker_id IS NULL FROM gmi.product_jobs "
                            "WHERE owner_user_id=:o AND request_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    ).one()
                receipt = dict(
                    mode=mode,
                    task=job,
                    phases=seen,
                    attempt=raw,
                    model_stages=observations[stage_start:],
                    terminal=list(terminal),
                    quota=[list(row) for row in quota],
                    commercial_calls=[
                        a for m, a in fixtures.commercial_calls if m == mode
                    ],
                    phase_seals=[
                        dict(phase=p, sha256=h, present=b is not None)
                        for p, b, h in phase_rows
                    ],
                )
                save(output, mode + "-result.json", receipt)
                if assessed_web_budget:
                    from tools.verification.event_budget_pipeline_readback import (
                        verify as verify_assessed,
                    )

                    verify_assessed(
                        admin,
                        owners[1],
                        identity,
                        budget_before,
                        output,
                        partial=probe is not None,
                    )
                if probe is not None:
                    from tools.verification.event_worker_fault_readback import (
                        check_saved,
                    )
                    from tools.verification.event_worker_fault_readback import (
                        readback as fault_readback,
                    )

                    fault_readback(
                        admin, owners[1], identity, fixtures, receipt, probe, output
                    )
                    assert counts()[2] == 0
                    await check_saved(
                        browser,
                        headers,
                        job,
                        path,
                        GENERATE,
                        owned,
                        body,
                        counts,
                        fixtures,
                        output,
                    )
                    results.append(receipt)
                    continue
                elif official_web:
                    from tools.verification.event_pipeline_readback import readback

                    readback(admin, owners[1], identity, fixtures, output)
                assert job["state"] == "completed", receipt
                assert attempt.closed_at is not None and attempt.held_units == 0
                assert attempt.successful_report and attempt.original is not None
                assert tuple(terminal) == (True, True, True, False, True)
                assert counts()[2] == 0 and counts()[3:5] == (
                    before[3] + 1,
                    before[4] + 1,
                )
                expected_apps = [fixtures.itad.app_id]
                if mode != "native-target":
                    expected_apps.extend(
                        fixtures.itad.app_id + index
                        for index in range(1, expected_subjects)
                    )
                assert receipt["commercial_calls"] == expected_apps
                assert dict(quota) == {"finished": len(expected_apps)}
                assert {p for p, _, _ in phase_rows} == {
                    "commercial_target",
                    "commercial_comparisons",
                }
                phases = []
                for phase, content, digest in phase_rows:
                    assert content is not None
                    result = GamalyticPhaseResult.model_validate_json(bytes(content))
                    assert result.sha256 == digest
                    assert result.binding.attempt_id == identity
                    phases.append(result)
                target = next(
                    p
                    for p in phases
                    if p.binding.preview.phase.phase == "commercial_target"
                )
                assert target.binding.preview.omission is None
                assert target.binding.preview.collection is not None
                assert (
                    target.binding.preview.collection.request.steam_app_id
                    == fixtures.itad.app_id
                )
                expected = {
                    "normal": expected_subjects,
                    "comparison-timeout": 1,
                    "all-failed": 0,
                    "native-target": 1,
                }
                assert sum(len(p.snapshots) for p in phases) == expected[mode]
                if mode == "comparison-timeout":
                    assert fixtures.commercial_timeouts == [fixtures.itad.app_id + 1]
                if countries:
                    for phase in phases:
                        for record in phase.records:
                            assert (
                                record.binding.request.version
                                == "gamalytic-detail-request-v2"
                            )
                        for snapshot in phase.snapshots:
                            assert snapshot.version == "gamalytic-detail-snapshot-v2"
                            assert snapshot.countries is not None
                            if snapshot.request.steam_app_id == fixtures.itad.app_id:
                                assert snapshot.countries.state == "available"
                                assert [
                                    (row.source_code, str(row.percentage))
                                    for row in snapshot.countries.rows
                                ] == [("US", "25.125"), ("CN", "0")]
                            else:
                                assert snapshot.countries.state == "unavailable"
                                assert not snapshot.countries.rows
                report = "/api/v1/reports/" + job["report_id"]
                for endpoint in (
                    report,
                    report + "/strategy",
                    report + "/news",
                    report + "/commercial",
                ):
                    own = await browser.get(endpoint, headers=headers[1])
                    assert own.status_code == 200, own.json()
                    assert own.headers["cache-control"] == "no-store"
                    save(
                        output,
                        mode + "-" + endpoint.rsplit("/", 1)[-1] + ".json",
                        own.json(),
                    )
                    if endpoint.endswith("/strategy"):
                        assert own.json()["data"]["analysis"] is not None
                    if endpoint.endswith("/commercial"):
                        material = own.json()["data"]["commercial"]
                        assert material is not None
                        assert (
                            material["original_sha256"]
                            == attempt.original.content_sha256
                        )
                        assert [slot["phase"] for slot in material["phases"]] == [
                            "commercial_target",
                            "commercial_comparisons",
                        ]
                        assert all(
                            slot["state"] == "saved" for slot in material["phases"]
                        )
                        assert all(
                            slot["material"] is not None for slot in material["phases"]
                        )
                        if countries and mode == "normal":
                            subjects = [
                                subject
                                for slot in material["phases"]
                                for subject in slot["material"]["subjects"]
                            ]
                            assert len(subjects) == 2
                            assert all(s["state"] == "available" for s in subjects)
                            assert all(len(s["metrics"]) == 4 for s in subjects)
                            assert [
                                s["countries"]["outcome"]["state"] for s in subjects
                            ] == ["available", "unavailable"]
                    assert (
                        await browser.get(endpoint, headers=headers[0])
                    ).status_code == 404
                assert (await browser.get(path, headers=headers[0])).status_code == 404
                final_counts = counts()
                calls = tuple(fixtures.commercial_calls)
                replay = await browser.post(GENERATE, headers=owned, json=body)
                assert replay.status_code == 200
                assert replay.json()["data"] == {
                    k: v for k, v in job.items() if k != "reading_outcome"
                }
                assert (
                    counts() == final_counts
                    and tuple(fixtures.commercial_calls) == calls
                )
                results.append(receipt)
                if saved_report_check is not None:
                    await saved_report_check(
                        browser, headers, fixtures, job, counts, observations
                    )

    with (
        mock_source_sockets(fixtures),
        patch("tools.verification.daily_product_pipeline_setup.ProductWire", NewsWire),
        patch.object(BffProductJobOperation, "__call__", diagnostic_operation),
        probe.installed() if probe is not None else nullcontext(),
    ):
        asyncio.run(run())
    assert all(client.closed for client in clients)
    save(
        output,
        "result.json",
        dict(
            passed=[r["mode"] for r in results],
            country_contract=countries,
            mixed_event_contract=official_web,
            verified_web_receipts=verified_web_receipts,
            assessed_web_budget=assessed_web_budget,
            web_fault=web_fault,
            live_calls=0,
            production_changes=0,
            browser_pdf=False,
            os_restart=False,
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--countries", action="store_true")
    parser.add_argument("--official-web", action="store_true")
    parser.add_argument("--verified-web-receipts", action="store_true")
    parser.add_argument("--assessed-web-budget", action="store_true")
    parser.add_argument(
        "--web-fault", choices=("registration-cancel", "publication-lock")
    )
    args = parser.parse_args()
    cases = args.case or list(CASES)
    assert len(cases) == len(set(cases))
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.commercial_product_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--countries"] if args.countries else []),
                *(["--official-web"] if args.official_web else []),
                *(["--verified-web-receipts"] if args.verified_web_receipts else []),
                *(["--assessed-web-budget"] if args.assessed_web_budget else []),
                *(["--web-fault", args.web_fault] if args.web_fault else []),
                *[value for case in cases for value in ("--case", case)],
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(
            resources,
            args.output,
            cases,
            countries=args.countries,
            official_web=args.official_web,
            verified_web_receipts=args.verified_web_receipts,
            assessed_web_budget=args.assessed_web_budget,
            web_fault=args.web_fault,
        )


if __name__ == "__main__":
    main()
