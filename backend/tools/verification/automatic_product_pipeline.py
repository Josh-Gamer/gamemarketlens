"""SC33 normal selected-game HTTP acceptance on task PostgreSQL, with no live IO."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from pypdf import PdfReader
from sqlalchemy import text

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    missing_reader_translations,
)
from tools.verification.automatic_pipeline_fixture import (
    Sources,
    activate,
    qualify_ordinary,
    qualify_with_adoption,
)
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.competition_pipeline_fixture import install
from tools.verification.daily_product_pipeline import STAGES
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH

BACKEND = Path(__file__).resolve().parents[2]


def verify(
    resources, output, *, continuing=False, ordinary=False, timing=False, semantic=False
):
    assert not ordinary or continuing
    assert not timing or (ordinary and continuing)
    assert not semantic or timing
    install(resources, output)
    admin, runtime, *_, owners = resources
    sources = Sources()
    app, headers, fixtures, observations, clients, faults = prepare(
        resources,
        source_fixture=sources,
        discovery_wikidata=True,
        session_policy=V3,
        all_accounts=True,
    )
    policy = activate(
        resources,
        continuing=continuing,
        ordinary=ordinary,
        timing=timing,
        semantic=semantic,
    )
    qualify = qualify_with_adoption if ordinary else qualify_ordinary

    def counts():
        with admin.connect() as c:
            values = tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count,"
                        "(SELECT count(*) FROM gmi.daily_product_events),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting'),"
                        "(SELECT count(*) FROM gmi.automatic_research_plans) "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )
        return (
            values,
            len(observations),
            len(fixtures.requests),
            len(sources.history_requests),
            len(sources.profile_requests),
        )

    async def run():
        async with diagnostic_lifespan(app):
            with admin.connect() as c:
                assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                    "gml-security-v38-semantic-validation"
                    if semantic
                    else "gml-security-v37-strategy-timing"
                    if timing
                    else (
                        "gml-security-v35-ordinary-research"
                        if ordinary
                        else (
                            "gml-security-v34-report-custody"
                            if continuing
                            else "gml-security-v33-automatic-research"
                        )
                    )
                )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for item in headers:
                    response = await client.get("/api/v1/session", headers=item)
                    assert response.status_code == 200, response.text
                    item["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
                # Migration fixtures include saved reports; retire only those
                # fictional rows through the owner API before capacity checks.
                before_cleanup = counts()
                for index, owner in enumerate(owners):
                    with admin.connect() as c:
                        seeded = tuple(
                            c.scalars(
                                text(
                                    "SELECT report_id FROM gmi.automatic_reports "
                                    "WHERE owner_user_id=:o "
                                    "AND lifecycle_state='active'"
                                ),
                                dict(o=owner),
                            )
                        )
                    for report in seeded:
                        retired = await client.request(
                            "DELETE",
                            "/api/v1/reports/" + report,
                            headers=headers[index],
                            json={},
                        )
                        assert retired.status_code == 200, retired.text
                assert counts() == before_cleanup
                results = []
                cases = (
                    (0, "administrator", "en", ""),
                    (1, "ordinary", "zh-CN", ""),
                    (2, "long-term", "zh-TW", ""),
                    (0, "administrator-language-failure", "zh-CN", "correspondence"),
                )
                if semantic:
                    cases += (
                        (1, "ordinary-finding-failure", "zh-CN", "semantic-finding"),
                        (2, "long-term-review-failure", "zh-TW", "semantic-review"),
                    )
                attempts = [0] * len(owners)
                for index, label, language, fault in cases:
                    failure = bool(fault)
                    attempts[index] += 1
                    if index == 1 and attempts[index] == 1:
                        # Eligibility begins after the policy and the first run;
                        # no owner/game A/B row is installed for this new member.
                        qualify(resources, enabled=True, admission_enabled=True)
                    found = await client.post(
                        SEARCH,
                        headers=headers[index],
                        json=dict(game_name="Clockwork Orchard", language=language),
                    )
                    assert found.status_code == 200, found.text
                    prepared = await client.post(
                        PREPARE,
                        headers=headers[index],
                        json=dict(
                            igdb_id=1950,
                            selected_title="Clockwork Orchard",
                            language=language,
                        ),
                    )
                    assert prepared.status_code == 200, prepared.text
                    selection = prepared.json()["data"]["selection"]
                    identity = uuid4()
                    owned = dict(headers[index], **{"Idempotency-Key": str(identity)})
                    body = dict(selection=selection, report_language=language)
                    faults[0] = fault
                    before = counts()
                    response = await client.post(GENERATE, headers=owned, json=body)
                    assert response.status_code == (503 if failure else 200), (
                        label,
                        response.text,
                    )
                    # These synthetic originals have no native-language proof;
                    # each explicitly selected language requires its saved stage.
                    expected_stages = (
                        [*STAGES[:2], "DraftSynthesis", "DraftReview", STAGES[-1]]
                        if semantic
                        else STAGES
                    )
                    assert observations[before[1] :] == expected_stages, observations
                    with admin.connect() as c:
                        raw = c.scalar(
                            text(
                                "SELECT state FROM gmi.daily_product_attempts "
                                "WHERE owner_user_id=:o AND attempt_id=:a"
                            ),
                            dict(o=owners[index], a=identity),
                        )
                        plan = c.scalar(
                            text(
                                "SELECT content FROM gmi.automatic_research_plans "
                                "WHERE owner_user_id=:o AND attempt_id=:a"
                            ),
                            dict(o=owners[index], a=identity),
                        )
                    current = ProductAttempt.model_validate_json(json.dumps(raw))
                    execution = AutomaticResearchPlan.model_validate_json(bytes(plan))
                    assert execution.policy == policy
                    assert execution.owner_user_id == owners[index]
                    assert execution.attempt_id == identity
                    assert current.execution_budget == execution.budget
                    if timing:
                        assert execution.version == (
                            "automatic-research-plan-v4"
                            if semantic
                            else "automatic-research-plan-v3"
                        )
                        assert execution.budget.version == "automatic-product-v3"
                        assert execution.model_plan.version == (
                            "strategic-plan-v3" if semantic else "strategic-plan-v2"
                        )
                        assert execution.model_plan.deadline_seconds == 270
                    assert (
                        current.closed_at is not None and current.original is not None
                    )
                    assert current.successful_report is (not failure)
                    assert current.held_units == 0
                    assert all(stage.state == "settled" for stage in current.stages)
                    report = current.original.report_id
                    path = "/api/v1/reports/" + report
                    with admin.connect() as c:
                        collection = c.execute(
                            text(
                                "SELECT r.state,r.collection_receipts,r.plan,"
                                "t.attempt_id,c.binding AS candidates "
                                "FROM gmi.competition_collection_runs r "
                                "JOIN gmi.automatic_collection_targets t "
                                "USING(owner_user_id,run_id) "
                                "JOIN gmi.automatic_collection_candidates c "
                                "USING(owner_user_id,run_id) "
                                "WHERE r.owner_user_id=:o AND r.report_id=:r"
                            ),
                            dict(o=owners[index], r=report),
                        ).one()
                        usage = c.scalar(
                            text(
                                "SELECT usage FROM gmi.daily_product_days "
                                "WHERE owner_user_id=:o AND day="
                                "(clock_timestamp() AT TIME ZONE 'UTC')::date"
                            ),
                            dict(o=owners[index]),
                        )
                        exempt = c.scalar(
                            text("SELECT gmi.designated_test_account(:o)"),
                            dict(o=owners[index]),
                        )
                    with admin.connect() as c:
                        assert (
                            c.scalar(
                                text(
                                    "SELECT count(*) FROM gmi.strategy_control "
                                    "WHERE enabled"
                                )
                            )
                            == 0
                        )
                        assert (
                            c.scalar(
                                text(
                                    "SELECT count(*) "
                                    "FROM gmi.competition_collection_control"
                                )
                            )
                            == 0
                        )
                    assert exempt is (index == 2)
                    assert usage["successful_reports"] == 1
                    assert usage["reserved_reports"] == 0
                    assert usage["paid_attempts"] == attempts[index]
                    assert collection.state == "collected"
                    assert collection.attempt_id == identity
                    assert collection.candidates["phase"] == "candidates"
                    assert [row["igdb_id"] for row in collection.plan["profiles"]] == [
                        1950,
                        1951,
                    ]
                    assert len(collection.plan["histories"]) == 1
                    if continuing:
                        assert execution.policy.expires_at is None
                        assert collection.plan["version"] == (
                            "strategic-competition-plan-v6"
                            if semantic
                            else "strategic-competition-plan-v5"
                            if timing
                            else "strategic-competition-plan-v3"
                        )
                        assert all(
                            p["retention_until"] is None
                            for p in collection.plan["profiles"]
                        )
                        assert all(
                            h["use"]["retention_until"] is None
                            for h in collection.plan["histories"]
                        )
                    assert len(collection.collection_receipts) == 9
                    assert all(
                        row["state"] == "settled"
                        for row in collection.collection_receipts
                    )
                    assert sources.profile_requests[before[4] :] == [1950, 1951]
                    assert len(sources.history_requests) == before[3] + 1
                    before_read = counts()
                    original = await client.get(
                        path + "/artifacts/json", headers=headers[index]
                    )
                    assert original.status_code == 200, original.text
                    artifact = JointReportExport.model_validate_json(original.content)
                    assert artifact.report.report_id == report
                    strategy = await client.get(
                        path + "/strategy", headers=headers[index]
                    )
                    assert strategy.status_code == 200, strategy.text
                    value = strategy.json()["data"]
                    assert value["state"] == "completed"
                    analysis = value["analysis"]
                    assert analysis["version"] == (
                        "strategy-reader-v3" if semantic else "strategy-reader-v2"
                    )
                    if semantic:
                        excluded = int(fault.startswith("semantic-"))
                        assert analysis["partial"] is bool(excluded)
                        assert analysis["excluded_findings"] == excluded
                        assert len(analysis["findings"]) == 2 - excluded
                        ids = [r["finding"]["finding_id"] for r in analysis["findings"]]
                        assert analysis["executive_finding_ids"] == ids
                        assert ids == (
                            ["snapshot-1"] if excluded else ["snapshot-0", "snapshot-1"]
                        )
                        assert "Unbound 999" not in strategy.text
                    assert len(analysis["history_figures"]) == 1
                    assert [
                        point["value"]
                        for point in analysis["history_figures"][0]["points"]
                    ] == ["100", None, "0"]
                    assert (
                        value["original_sha256"]
                        == hashlib.sha256(original.content).hexdigest()
                    )
                    translated = await client.get(
                        path + "/translation?language=" + language,
                        headers=headers[index],
                    )
                    assert translated.status_code == 200, translated.text
                    assert translated.json()["data"]["state"] == "completed"
                    saved_translation = JointReportExport.model_validate_json(
                        json.dumps(translated.json()["data"]["report"])
                    )
                    presentation = saved_translation.presentation
                    assert presentation is not None
                    assert presentation.version == "joint-report-translation-v3"
                    missing = missing_reader_translations(
                        presentation,
                        artifact.report.structured_facts,
                        artifact.report.report_claims,
                        artifact.critic_evidence,
                    )
                    assert bool(missing) is (fault == "correspondence")
                    assert presentation.translations
                    assert "987654321" not in translated.text
                    status_path = "/api/v1/research-products/" + str(identity)
                    status = await client.get(status_path, headers=headers[index])
                    assert status.status_code == 200, status.text
                    assert status.json()["data"]["state"] == (
                        "partial" if failure else "completed"
                    )
                    replay = await client.post(GENERATE, headers=owned, json=body)
                    assert replay.status_code == 200, replay.text
                    assert replay.json()["data"] == status.json()["data"]
                    other = headers[(index + 1) % len(headers)]
                    for address in (
                        path,
                        path + "/strategy",
                        path + "/artifacts/json",
                        status_path,
                    ):
                        denied = await client.get(address, headers=other)
                        assert denied.status_code == 404, denied.text
                    if not failure or semantic:
                        pdf_headers = dict(
                            headers[index],
                            **{"X-GML-Strategy-SHA256": analysis["analysis_sha256"]},
                        )
                        pdf_path = path + "/pdf?language=" + language
                        pdf = await client.post(pdf_path, headers=pdf_headers, json={})
                        assert pdf.status_code == 200, (
                            pdf.text[:200] if pdf.status_code != 200 else ""
                        )
                        assert (
                            pdf.headers["x-gml-strategy-sha256"]
                            == analysis["analysis_sha256"]
                        )
                        document = PdfReader(io.BytesIO(pdf.content))
                        assert len(document.pages) > 0
                        extracted = "".join(
                            page.extract_text() for page in document.pages
                        )
                        assert analysis["analysis_sha256"] in "".join(extracted.split())
                        assert (
                            sum(len(page.get("/Annots", [])) for page in document.pages)
                            > 0
                        )
                        (output / (label + ".pdf")).write_bytes(pdf.content)
                        denied = await client.post(pdf_path, headers=other, json={})
                        assert denied.status_code == 404
                    unchanged = await client.get(
                        path + "/artifacts/json", headers=headers[index]
                    )
                    assert unchanged.content == original.content
                    assert counts() == before_read
                    assert counts()[0][1:3] == (0, 0) and counts()[0][4] == 0
                    results.append(
                        dict(
                            account=label,
                            language=language,
                            state=status.json()["data"]["state"],
                            report_id=report,
                            request_id=str(identity),
                            policy_revision=execution.policy.revision,
                            model_stages=observations[before[1] :],
                            competition_source_calls=9,
                            spent_units=current.spent_units,
                            exempt=exempt,
                            saved_reopen_replay_no_dispatch=True,
                            pdf_verified=not failure or semantic,
                            cross_owner_denied=True,
                        )
                    )
                if ordinary:
                    qualify(resources, enabled=False, admission_enabled=True)
                with runtime.operator_engine.begin() as c:
                    assert c.scalar(
                        text("SELECT gmi.configure_uniform_research_policy(:p,false)"),
                        dict(p=canonical(policy)),
                    )
                before = counts()
                closed = await client.post(
                    GENERATE,
                    headers=dict(headers[0], **{"Idempotency-Key": str(uuid4())}),
                    json=body,
                )
                assert closed.status_code == 503, closed.text
                if continuing:
                    # Disabling generation authority must not withdraw lawful
                    # saved report/evidence access; ordinary owner guards remain.
                    for result in results:
                        account = (
                            2
                            if result["account"].startswith("long-term")
                            else (1 if result["account"].startswith("ordinary") else 0)
                        )
                        path = "/api/v1/reports/" + result["report_id"]
                        for suffix in ("", "/artifacts/json", "/strategy"):
                            saved = await client.get(
                                path + suffix, headers=headers[account]
                            )
                            assert saved.status_code == 200, saved.text
                        saved_strategy = saved.json()["data"]
                        assert saved_strategy["state"] == "completed"
                        assert saved_strategy["analysis"]["history_figures"]
                assert counts() == before
                return results

    with (
        mock_source_sockets(fixtures),
        patch(
            "httpx._client.AsyncHTTPTransport",
            side_effect=lambda **kwargs: httpx.AsyncHTTPTransport(**kwargs),
        ),
    ):
        results = asyncio.run(run())
    assert all(client.closed for client in clients)
    result = dict(
        scope=(
            "SC38 semantic unit isolation"
            if semantic
            else "SC37 strategic timing"
            if timing
            else (
                "SC35 ordinary admission"
                if ordinary
                else ("SC34 continuing policy" if continuing else "SC33 finite policy")
            )
        )
        + " protected HTTP + real PostgreSQL + synthetic provider transports",
        saved_reads_after_membership_revoked=ordinary,
        saved_reads_after_policy_disabled=continuing,
        cases=results,
        disabled_policy_no_dispatch=True,
        newly_eligible_ordinary_without_ab_configuration=True,
        live_provider_calls=0,
        production_sql=0,
        browser_acceptance=False,
        model_quality_evaluation=False,
    )
    (output / "automatic-product-pipeline.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--continuing", action="store_true")
    parser.add_argument("--concurrent", action="store_true")
    parser.add_argument("--ordinary", action="store_true")
    parser.add_argument("--timing", action="store_true")
    parser.add_argument("--semantic", action="store_true")
    args = parser.parse_args()
    assert not args.ordinary or (args.continuing and not args.concurrent)
    assert not args.timing or (args.ordinary and args.continuing)
    assert not args.semantic or args.timing
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.automatic_product_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--continuing"] if args.continuing else []),
                *(["--concurrent"] if args.concurrent else []),
                *(["--ordinary"] if args.ordinary else []),
                *(["--timing"] if args.timing else []),
                *(["--semantic"] if args.semantic else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        if args.concurrent:
            from tools.verification.automatic_concurrent_pipeline import (
                verify as concurrency,
            )

            concurrency(resources, args.output)
        else:
            verify(
                resources,
                args.output,
                continuing=args.continuing,
                ordinary=args.ordinary,
                timing=args.timing,
                semantic=args.semantic,
            )


if __name__ == "__main__":
    main()
