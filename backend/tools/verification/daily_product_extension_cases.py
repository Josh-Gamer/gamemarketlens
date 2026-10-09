"""Native SC21 extension execution, exact saved versions and read-only replay."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text


async def verify_extensions(
    client, headers, report_id, state, counters, observations, fixtures, faults, admin
):
    path = "/api/v1/reports/" + report_id
    original = await client.get(path + "/artifacts/json", headers=headers[0])
    assert original.status_code == 200, original.text
    original_bytes = original.content
    strategy = await client.get(path + "/strategy", headers=headers[0])
    assert strategy.status_code == 200, strategy.text
    strategy_request = {
        "request": {
            "purpose": "Explicit synthetic extension of the same saved evidence.",
            "platform": "Windows",
            "region": "US",
            "as_of": datetime.now(UTC).isoformat(),
            "selections": [
                {
                    "report_id": report_id,
                    "original_sha256": hashlib.sha256(original_bytes).hexdigest(),
                    "role": "target",
                    "selection_reason": "Same original; no fresh source collection.",
                }
            ],
        },
        "prior_attempt": strategy.json()["data"]["attempt_id"],
    }

    def successful_reports():
        with admin.connect() as connection:
            return connection.scalar(
                text(
                    "SELECT sum((usage->>'successful_reports')::integer) "
                    "FROM gmi.daily_product_days"
                )
            )

    baseline = successful_reports()
    cases = []
    for kind, suffix, body, expected in (
        (
            "translation",
            "/translation?language=en",
            {"mode": "add", "prior_attempt": None},
            ["JointTranslationContent"],
        ),
        (
            "translation",
            "/translation?language=zh-TW",
            {"mode": "add", "prior_attempt": None},
            ["JointTranslationContent"],
        ),
        (
            "strategy",
            "/strategy",
            strategy_request,
            ["StrategySynthesisContent", "StrategyReviewContent"],
        ),
    ):
        faults[0] = ""
        identity = uuid4()
        owned = dict(headers[0], **{"Idempotency-Key": str(identity)})
        before_calls = len(observations)
        before_sources = len(fixtures.requests)
        generated = await client.post(path + suffix, headers=owned, json=body)
        assert generated.status_code == 200, generated.text
        attempt = state(identity)
        assert attempt.kind == kind and attempt.result is not None
        assert attempt.original.report_id == report_id and attempt.closed_at is not None
        assert not attempt.successful_report
        assert observations[before_calls:] == expected
        assert len(fixtures.requests) == before_sources
        assert all(stage.state == "settled" for stage in attempt.stages)
        before = counters(), len(observations), len(fixtures.requests)
        replay = await client.post(path + suffix, headers=owned, json=body)
        assert replay.status_code == 200, replay.text
        assert replay.json()["data"]["state"] == "completed"
        status_path = "/api/v1/research-products/" + str(identity)
        status = await client.get(status_path, headers=headers[0])
        assert status.json() == replay.json()
        reopened = await client.get(path + suffix, headers=headers[0])
        assert (
            reopened.status_code == 200
            and reopened.json()["data"]["state"] == "completed"
        )
        unchanged = await client.get(path + "/artifacts/json", headers=headers[0])
        assert unchanged.content == original_bytes
        denied = await client.get(status_path, headers=headers[1])
        assert denied.status_code == 404
        assert before == (counters(), len(observations), len(fixtures.requests))
        assert successful_reports() == baseline
        assert counters()[1:3] == (0, 0) and counters()[4] == 0
        cases.append(
            {
                "kind": kind,
                "request_id": str(identity),
                "result": "completed",
                "actual_synthetic_stages": observations[before_calls:],
                "settled_units": attempt.spent_units,
                "readonly_replay_no_dispatch": True,
                "original_unchanged": True,
                "success_count_unchanged": True,
                "saved_reopen": True,
                "cross_owner_denied": True,
            }
        )
    return cases
