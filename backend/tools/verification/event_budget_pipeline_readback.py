"""Independent full-worker assessed budget, report count and liability readback."""

from __future__ import annotations

import json

from sqlalchemy import text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)


def balances(admin, owner):
    with admin.connect() as connection:
        shared = connection.execute(
            text(
                "SELECT spent_units,held_units,assessed_units,active_count "
                "FROM gmi.research_cost_control WHERE singleton=1"
            )
        ).one()
        account = connection.execute(
            text(
                "SELECT spent_units,held_units,assessed_units,active_count "
                "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        ).one()
    return dict(shared=list(shared), account=list(account))


def verify(admin, owner, attempt_id, before, output, *, partial):
    after = balances(admin, owner)
    with admin.connect() as connection:
        attempts = list(
            connection.scalars(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o"
                ),
                dict(o=owner),
            )
        )
        typed = [
            ProductAttempt.model_validate_json(json.dumps(value)) for value in attempts
        ]
        attempt = next(row for row in typed if row.attempt_id == attempt_id)
        usage_raw = connection.execute(
            text(
                "SELECT usage FROM gmi.daily_product_days "
                "WHERE owner_user_id=:o AND day=:d"
            ),
            dict(o=owner, d=attempt.window.day),
        ).scalar_one()
        journals = list(
            connection.scalars(
                text(
                    "SELECT record FROM gmi.official_web_collection_records "
                    "WHERE owner_user_id=:o AND attempt_id=:a"
                ),
                dict(o=owner, a=attempt_id),
            )
        )
    assert usage_raw is not None and journals
    usage = DailyUsage.model_validate_json(json.dumps(usage_raw))
    rows = [
        OfficialWebCollectionRecord.model_validate_json(json.dumps(raw))
        for raw in journals
    ]
    assessed = sum(row.assessed_usd_nano for row in rows)
    receipt = dict(
        before=before,
        after=after,
        attempt=attempts,
        usage=usage_raw,
        journals=journals,
        partial=partial,
        passed=False,
    )
    path = output / "assessed-ledger-independent.json"
    path.write_text(json.dumps(receipt, indent=2, default=str) + "\n", encoding="utf-8")
    assert usage == DailyUsage.from_attempts(owner, attempt.window, typed)
    assert attempt.closed_at is not None and attempt.original is not None
    assert attempt.successful_report is (not partial)
    assert assessed == (8_000_000 if partial else 16_000_000)
    assert attempt.assessed_units == assessed
    assert attempt.held_units == 0
    for row in rows:
        assert row.money is None
        if row.state == "released":
            assert row.dispatched_at is None
            assert row.budget_assessment is None
            assert row.actual_usd_nano == 0
        else:
            assert row.dispatched_at is not None
            assert row.budget_assessment is not None
            assert row.actual_usd_nano is None
    for scope in ("shared", "account"):
        assert after[scope] == [
            before[scope][0] + attempt.spent_units,
            before[scope][1],
            before[scope][2] + assessed,
            before[scope][3],
        ], (scope, before, after, attempt.spent_units, assessed)
    receipt["passed"] = True
    path.write_text(json.dumps(receipt, indent=2, default=str) + "\n", encoding="utf-8")
