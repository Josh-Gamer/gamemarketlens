"""Independent persisted outcome checks for bounded native worker faults."""

from __future__ import annotations

import hashlib
import json

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.sources.official_web_request import OfficialWebSearch


def readback(admin, owner, identity, fixtures, receipt, probe, output):
    with admin.connect() as connection:
        params = dict(o=owner, a=identity)
        attempts = list(
            connection.scalars(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o"
                ),
                params,
            )
        )
        assert attempts, "Missing stored attempts are not a zero success count."
        typed = [
            ProductAttempt.model_validate_json(json.dumps(raw)) for raw in attempts
        ]
        attempt = next(row for row in typed if row.attempt_id == identity)
        usage_raw = connection.scalar(
            text(
                "SELECT usage FROM gmi.daily_product_days "
                "WHERE owner_user_id=:o AND day=:d"
            ),
            dict(o=owner, d=attempt.window.day),
        )
        assert usage_raw is not None
        usage = DailyUsage.model_validate_json(json.dumps(usage_raw))
        web_raw = list(
            connection.scalars(
                text(
                    "SELECT record FROM gmi.official_web_collection_records "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                params,
            )
        )
        events = connection.execute(
            text(
                "SELECT operation_id,action,count(*) "
                "FROM gmi.official_web_collection_events "
                "WHERE owner_user_id=:o GROUP BY operation_id,action"
            ),
            params,
        ).all()
        job = connection.execute(
            text(
                "SELECT worker_id,fence,state FROM gmi.product_jobs "
                "WHERE owner_user_id=:o AND request_id=:a"
            ),
            params,
        ).one()
        job_events = connection.execute(
            text(
                "SELECT action,state,reason FROM gmi.product_job_events "
                "WHERE owner_user_id=:o AND request_id=:a ORDER BY revision"
            ),
            params,
        ).all()
        assert attempt.original is not None
        original = connection.execute(
            text(
                "SELECT content,sha256 FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:o AND report_id=:r AND artifact_kind='json'"
            ),
            dict(o=owner, r=attempt.original.report_id),
        ).one()
    value = dict(
        fault=probe.name,
        attempt=attempt.model_dump(mode="json"),
        usage=usage_raw,
        web=web_raw,
        events=[list(row) for row in events],
        job=list(job),
        job_events=[list(row) for row in job_events],
        original_sha256=hashlib.sha256(bytes(original[0])).hexdigest(),
        calls=fixtures.web_calls,
        passed=False,
    )
    path = output / "fault-independent.json"
    path.write_text(json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8")
    probe.require_injection()
    assert usage == DailyUsage.from_attempts(owner, attempt.window, typed)
    assert not attempt.successful_report and attempt.result is None
    assert attempt.closed_at is not None and attempt.held_units == 0
    assert attempt.spent_units > 0 and attempt.dispatched
    assert value["original_sha256"] == original[1] == attempt.original.content_sha256
    assert receipt["task"]["report_id"] == attempt.original.report_id
    assert receipt["task"]["state"] == "partial"
    assert receipt["terminal"] == [True, True, True, False, True]
    assert job[0] is None and job[2] == "partial"
    assert [e[0] for e in job_events].count("claimed") == 1
    assert not {e[0] for e in job_events} & {"requeued", "recovering", "expired"}
    assert fixtures.web_calls == [("normal", "search")]
    assert len(web_raw) == 2
    rows = [
        OfficialWebCollectionRecord.model_validate_json(json.dumps(r)) for r in web_raw
    ]
    search = next(r for r in rows if isinstance(r.binding.request, OfficialWebSearch))
    extract = next(
        r for r in rows if not isinstance(r.binding.request, OfficialWebSearch)
    )
    assert search.state == "finished"
    if fixtures.assessed_budget:
        assert search.money is None and search.actual_usd_nano is None
        assert search.budget_assessment is not None
        assert search.assessed_usd_nano == 8_000_000
    else:
        assert search.money is not None and search.money.actual_usd_nano == 0
    assert search.credits is not None and search.credits.charged_credits == 1
    assert job[1] == extract.binding.fence + 1 == search.binding.fence + 1
    assert extract.state == "released"
    assert extract.dispatched_at is None
    assert extract.release_reason == "cancelled_before_dispatch"
    assert extract.money is None and extract.credits is None
    assert all(r.held_credits == 0 and r.held_usd_nano == 0 for r in rows)
    assert all(r.binding.context.owner_user_id == owner for r in rows)
    assert all(r.binding.context.attempt_id == identity for r in rows)
    actions = {(operation, action): count for operation, action, count in events}
    assert actions[(extract.binding.operation_id, "release")] == 1
    assert (extract.binding.operation_id, "dispatch") not in actions
    assert all(count == 1 for count in actions.values())
    news = [s for s in attempt.stages if s.stage in {"news_research", "news_review"}]
    assert {s.stage for s in news} == {"news_research", "news_review"}
    assert all(stage.dispatched_at is None for stage in news)
    value["passed"] = True
    path.write_text(json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8")


async def check_saved(
    browser, headers, job, task_path, generate, owned, body, counts, fixtures, output
):
    report = "/api/v1/reports/" + job["report_id"]
    for endpoint in (report, report + "/news", report + "/commercial"):
        response = await browser.get(endpoint, headers=headers[1])
        assert response.status_code == 200, (endpoint, response.status_code)
        assert response.headers["cache-control"] == "no-store"
        assert (await browser.get(endpoint, headers=headers[0])).status_code == 404
    assert (await browser.get(task_path, headers=headers[0])).status_code == 404
    before = counts(), tuple(fixtures.web_calls), tuple(fixtures.commercial_calls)
    replay = await browser.post(generate, headers=owned, json=body)
    assert replay.status_code == 200
    capture = dict(expected=job, replay=replay.json(), passed=False)
    path = output / "fault-http-replay.json"
    path.write_text(json.dumps(capture, indent=2) + "\n", encoding="utf-8")
    assert replay.json()["data"] == job
    assert before == (
        counts(),
        tuple(fixtures.web_calls),
        tuple(fixtures.commercial_calls),
    )
    capture["passed"] = True
    path.write_text(json.dumps(capture, indent=2) + "\n", encoding="utf-8")
