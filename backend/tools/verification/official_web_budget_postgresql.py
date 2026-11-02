"""Networkless native proof of assessed/shared/owner/day atomic accounting.

Synthetic frozen plans only, not authenticated runtime, real Logs, admission,
whole-worker recovery, full success publication or production migration proof.
"""

# Fixed synthetic SQL is intentionally readable.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_collection_postgresql import (
    ROLLBACK,
    command_sql,
    initial,
    parse,
)
from official_web_money_recovery_postgresql import install as install_recovery
from official_web_money_recovery_postgresql import retain_sql
from official_web_product_postgresql import seed, statement

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
    verify_official_web_credit_log,
)
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql import official_web_budget_money as money
from game_market_intel.storage.postgresql import official_web_budget_product as product
from game_market_intel.storage.postgresql import official_web_budget_schema as schema


def install(proof: Proof) -> None:
    install_recovery(proof)
    proof.run(
        "install-assessment-candidate",
        schema.DDL
        + "".join(schema.FUNCTIONS)
        + money.PROJECT
        + "".join(product.FUNCTIONS),
        role="postgres",
    )


def readback(proof: Proof, name: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(
        proof.run(
            name,
            "SELECT jsonb_build_object("
            "'control',(SELECT to_jsonb(c) FROM gmi.research_cost_control c),"
            "'owners',(SELECT jsonb_agg(to_jsonb(o) ORDER BY owner_user_id) FROM gmi.research_cost_owners o),"
            "'records',COALESCE((SELECT jsonb_agg(record ORDER BY operation_id) FROM gmi.official_web_collection_records),'[]'),"
            "'attempts',COALESCE((SELECT jsonb_agg(state ORDER BY owner_user_id) FROM gmi.daily_product_attempts),'[]'),"
            "'days',COALESCE((SELECT jsonb_agg(usage ORDER BY owner_user_id) FROM gmi.daily_product_days),'[]'),"
            "'events',(SELECT count(*) FROM gmi.official_web_collection_events),"
            "'pending',gmi.official_web_money_pending_internal())",
            role="postgres",
        )
    )
    rows = [
        OfficialWebCollectionRecord.model_validate_json(encoded(r))
        for r in result["records"]
    ]
    totals = result["control"]
    assert totals["held_units"] == 75 + sum(r.held_usd_nano for r in rows)
    assert totals["spent_units"] == 101 + sum(r.actual_usd_nano or 0 for r in rows)
    assert totals["assessed_units"] == sum(r.assessed_usd_nano for r in rows)
    assert totals["active_count"] == 2
    assert result["events"] == sum(r.revision for r in rows)
    for owner in result["owners"]:
        number = int(owner["owner_user_id"].replace("-", ""), 16)
        selected = [r for r in rows if r.binding.owner_user_id.int == number]
        assert owner["held_units"] == {19: 50, 20: 25}.get(number, 0) + sum(
            r.held_usd_nano for r in selected
        )
        assert owner["spent_units"] == (101 if number == 19 else 0) + sum(
            r.actual_usd_nano or 0 for r in selected
        )
        assert owner["assessed_units"] == sum(r.assessed_usd_nano for r in selected)
        assert owner["active_count"] == (1 if number in (19, 20) else 0)
    attempts = [
        ProductAttempt.model_validate_json(encoded(r)) for r in result["attempts"]
    ]
    for row in result["days"]:
        daily = DailyUsage.model_validate_json(encoded(row))
        expected = DailyUsage.from_attempts(
            daily.owner_user_id,
            daily.window,
            (a for a in attempts if a.owner_user_id == daily.owner_user_id),
        )
        assert daily == expected
        assert daily.successful_reports == 0
    return result


def new_journal(number: int) -> OfficialWebCollectionRecord:
    legacy = initial(number)
    binding = legacy.binding.model_dump()
    binding["supplier_quote"]["budget_accounting"] = "matched-log-full-reservation-v1"
    return OfficialWebCollectionRecord.model_validate(
        {
            **legacy.model_dump(),
            "version": "official-web-collection-record-v2",
            "binding": binding,
        }
    )


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    attempt, journal = seed(proof, 1, new_journal(1))
    revision = 1

    def advance(action: str, target: OfficialWebCollectionRecord) -> None:
        nonlocal attempt, journal, revision
        query, updated = statement(attempt, revision, target, action)
        assert parse(proof.run(action, query, owner=1)) == target
        attempt, journal, revision = updated, target, revision + 1

    advance("register", journal)
    advance("dispatch", journal.dispatch(datetime.now(UTC)))
    raw = encoded(
        {"request_id": "synthetic-budget-1", "usage": {"credits": 1}, "results": []}
    ).encode()
    advance(
        "observe",
        journal.observe(
            WebResponseObservation(
                status_code=200,
                received_bytes=len(raw),
                body_complete=True,
                elapsed_ms=1,
                receipt=observe_web_response(raw, 262144),
            ),
            datetime.now(UTC),
        ),
    )
    advance("fail", journal.fail("web_response_invalid", datetime.now(UTC)))
    assert journal.dispatched_at is not None
    log = encoded(
        {
            "logs": [
                {
                    "request_id": "synthetic-budget-1",
                    "endpoint": "search",
                    "depth": "basic",
                    "timestamp": journal.dispatched_at.isoformat(),
                    "credits": 1,
                }
            ],
            "count": 1,
            "request_id": "synthetic-log-query",
        }
    ).encode()
    verified: WebCreditVerification = verify_official_web_credit_log(
        journal,
        log,
        authenticated_account_sha256="4" * 64,
        retrieved_at=datetime.now(UTC),
    )
    advance("credits", journal.verify_credits(verified.evidence, datetime.now(UTC)))
    before = readback(proof, "before-assessment")
    assessment = prepare_web_budget_assessment(journal, verified, now=datetime.now(UTC))
    assessed = journal.assess_budget(assessment, assessment.assessed_at)
    query, after = statement(attempt, revision, assessed, "assessment")
    proof.run(
        "atomic-assessment-rollback",
        query + ROLLBACK,
        owner=1,
        error="synthetic rollback",
    )
    assert readback(proof, "rollback-readback") == before
    proof.run(
        "foreign-assessment-refused",
        query,
        owner=2,
        error="Web product transaction unavailable",
    )
    tampered = assessed.model_dump(mode="json")
    tampered["budget_assessment"]["assessed_usd_nano"] = 0
    proof.run(
        "assessment-amount-refused",
        command_sql(journal, "assessment", tampered),
        owner=1,
        error="Web budget assessment differs",
    )
    assert readback(proof, "rejection-readback") == before
    advance("assessment", assessed)
    approved = readback(proof, "assessment-readback")
    assert approved["control"]["held_units"] == 75
    assert approved["control"]["assessed_units"] == 100
    assert approved["control"]["spent_units"] == 101
    assert journal.money is None
    assert parse(proof.run("assessment-replay", query, owner=1)) == journal
    assert readback(proof, "replay-readback") == approved

    # Reserve through a non-web SQL probe; existing limits still include assessment.
    proof.run(
        "global-finite-limit",
        "UPDATE gmi.research_cost_control SET limit_units=276",
        role="postgres",
    )
    proof.run(
        "non-web-global-budget-refused",
        "UPDATE gmi.research_cost_control SET held_units=held_units+1",
        role="gmi_auth_function_owner",
        error="web_assessed_global_budget",
    )
    proof.run(
        "owner-finite-limit",
        f"UPDATE gmi.research_cost_owners SET limit_units=100 WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    proof.run(
        "non-web-owner-budget-refused",
        f"UPDATE gmi.research_cost_owners SET held_units=held_units+1 WHERE owner_user_id='{identity(1)}'",
        owner=1,
        error="web_assessed_owner_budget",
    )

    evidence = WebMoneyEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="d" * 64,
        actual_usd_nano=40,
        verified_at=datetime.now(UTC),
    )
    actual = journal.verify_money(evidence, datetime.now(UTC))
    actual_sql, _ = statement(attempt, revision, actual, "money")
    # A lost counter is never silently interpreted as a zero balance.
    proof.run(
        "missing-daily-counter-refused",
        f"UPDATE gmi.daily_product_days SET usage=usage-'assessed_units' WHERE owner_user_id='{identity(1)}';"
        + actual_sql,
        role="postgres",
        owner=1,
        error="Web assessed daily counter missing",
    )
    proof.run("retain-actual-before-post", retain_sql(journal, evidence), owner=1)
    pending = readback(proof, "retained-actual-readback")
    assert pending["pending"] is True and pending["control"]["assessed_units"] == 100
    proof.run(
        "actual-posting-rollback",
        actual_sql + ROLLBACK,
        owner=1,
        error="synthetic rollback",
    )
    assert readback(proof, "actual-rollback-readback") == pending
    advance("money", actual)
    final = readback(proof, "actual-readback")
    assert (
        final["control"]["held_units"] == 75 and final["control"]["assessed_units"] == 0
    )
    assert final["control"]["spent_units"] == 141 and final["pending"] is False
    assert journal.budget_assessment == assessment
    assert parse(proof.run("actual-replay", actual_sql, owner=1)) == journal
    assert readback(proof, "final-independent-readback") == final
    return {
        "passed": True,
        "operations": len(proof.calls),
        "actual_usd_unknown_until_receipt": True,
        "shared_owner_day_atomic": True,
        "runtime_and_provider_verified": False,
        "snapshot": final,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    proof = Proof(args.container, args.output / "progress.json")
    try:
        result = verify(proof)
        (args.output / "readback.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        print(json.dumps({k: v for k, v in result.items() if k != "snapshot"}))
    finally:
        (args.output / "operations.json").write_text(
            json.dumps(proof.calls, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
