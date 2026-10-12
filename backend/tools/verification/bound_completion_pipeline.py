"""One existing five-stage flow with observation expiry at each completion."""

from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from tools.verification.daily_product_pipeline import STAGES
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.research_trial_http import PREPARE


async def verify(client, headers, resources, faults, observations):
    admin, *_ = resources
    before = len(observations)
    with admin.connect() as c:
        spent_before = c.scalar(
            text("SELECT spent_units FROM gmi.research_cost_control")
        )
    prepared = await client.post(
        PREPARE,
        headers=headers,
        json={"igdb_id": 1950, "selected_title": "Clockwork Orchard", "language": "en"},
    )
    assert prepared.status_code == 200, prepared.text
    identity = uuid4()
    faults[0] = "expire_revalidation"
    generated = await client.post(
        GENERATE,
        headers=dict(headers, **{"Idempotency-Key": str(identity)}),
        json={
            "selection": prepared.json()["data"]["selection"],
            "report_language": "zh-CN",
        },
    )
    assert generated.status_code == 200, generated.text
    assert observations[before:] == STAGES, observations[before:]
    with admin.connect() as c:
        raw = c.scalar(
            text("SELECT state FROM gmi.daily_product_attempts WHERE attempt_id=:a"),
            {"a": identity},
        )
        spent_after = c.scalar(
            text("SELECT spent_units FROM gmi.research_cost_control")
        )
    attempt = ProductAttempt.model_validate_json(json.dumps(raw))
    assert attempt.successful_report and attempt.closed_at is not None
    assert len(attempt.stages) == 5
    assert all(stage.state == "settled" for stage in attempt.stages)
    assert attempt.spent_units == spent_after - spent_before
    assert attempt.spent_units > 0 and attempt.held_units == 0
    print(
        json.dumps(
            {
                "five_stage_expired_completion": True,
                "synthetic_stages": observations[before:],
            }
        ),
        flush=True,
    )
