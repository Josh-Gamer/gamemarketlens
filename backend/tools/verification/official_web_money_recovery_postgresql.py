"""Networkless recovery proof; synthetic parent/fence and non-web hold probe.

Uses the atomic product command, inherited finite USD constraints and append-only
verified receipts. Not authenticated operator or full runtime admission proof.
"""

# Fixed fixture SQL is deliberately explicit.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_collection_postgresql import (
    ROLLBACK,
    byte_sql,
    command_sql,
    initial,
    parse,
    register_sql,
)
from official_web_product_postgresql import install as product_install
from official_web_product_postgresql import seed, statement

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.storage.postgresql import official_web_money_recovery as sql
from game_market_intel.storage.postgresql.automatic_collection import canonical


def install(proof: Proof) -> None:
    product_install(proof)
    proof.run(
        "install-private-recovery",
        sql.DDL
        + "".join(sql.FUNCTIONS)
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            for name in sql.FUNCTION_SIGNATURES
        )
        + ";".join(sql.security_statements())
        + ";"
        + sql.TRIGGERS,
        role="postgres",
    )


def retain_sql(value: OfficialWebCollectionRecord, evidence: WebMoneyEvidence) -> str:
    b = value.binding
    return (
        "SELECT encode(gmi.retain_official_web_money_internal("
        f"'{b.owner_user_id}','{b.operation_id}','{b.sha256}',"
        f"{byte_sql(canonical(evidence))}),'hex')"
    )


def review_sql(value: OfficialWebCollectionRecord, review: dict[str, Any]) -> str:
    b = value.binding
    return (
        f"SET LOCAL app.operator_user_id='{identity(99)}';"
        "SELECT encode(gmi.review_official_web_quote_internal("
        f"'{b.owner_user_id}','{b.operation_id}','{identity(99)}',"
        f"{byte_sql(encoded(review).encode('utf-8'))}),'hex')"
    )


def readback(proof: Proof, name: str) -> dict[str, Any]:
    value: dict[str, Any] = json.loads(
        proof.run(
            name,
            "SELECT jsonb_build_object("
            "'control',(SELECT to_jsonb(c) FROM gmi.research_cost_control c),"
            "'owners',(SELECT jsonb_agg(to_jsonb(o) ORDER BY owner_user_id) FROM gmi.research_cost_owners o),"
            "'records',COALESCE((SELECT jsonb_agg(record ORDER BY operation_id) FROM gmi.official_web_collection_records),'[]'),"
            "'events',(SELECT count(*) FROM gmi.official_web_collection_events),"
            "'receipts',COALESCE((SELECT jsonb_agg(to_jsonb(m)-'content' ORDER BY operation_id) FROM gmi.official_web_money_receipts m),'[]'),"
            "'reviews',COALESCE((SELECT jsonb_agg(to_jsonb(a)-'content' ORDER BY operation_id,replacement_sha256) FROM gmi.official_web_quote_reviews a),'[]'),"
            "'pending',gmi.official_web_money_pending_internal(),"
            "'attempts',(SELECT jsonb_agg(state ORDER BY owner_user_id) FROM gmi.daily_product_attempts),"
            "'days',(SELECT jsonb_agg(usage ORDER BY owner_user_id) FROM gmi.daily_product_days),"
            "'product_events',(SELECT count(*) FROM gmi.daily_product_events))",
            role="postgres",
        )
    )
    records = [
        OfficialWebCollectionRecord.model_validate_json(encoded(r))
        for r in value["records"]
    ]
    assert value["events"] == sum(r.revision for r in records)
    for receipt in value["receipts"]:
        evidence = WebMoneyEvidence.model_validate_json(encoded(receipt["evidence"]))
        assert receipt["receipt_sha256"] == sha256(canonical(evidence)).hexdigest()
        record = next(
            r for r in records if str(r.binding.operation_id) == receipt["operation_id"]
        )
        assert evidence.binding_sha256 == record.binding.sha256
    attempts = [
        ProductAttempt.model_validate_json(encoded(a)) for a in value["attempts"]
    ]
    for day in value["days"]:
        usage = DailyUsage.model_validate_json(encoded(day))
        assert usage == DailyUsage.from_attempts(
            usage.owner_user_id,
            usage.window,
            (a for a in attempts if a.owner_user_id == usage.owner_user_id),
        )
    return value


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    attempt, journal = seed(proof, 1)
    revision = 1
    for action, target in (
        ("register", journal),
        ("dispatch", journal.dispatch(datetime.now(UTC))),
    ):
        query, changed = statement(attempt, revision, target, action)
        assert parse(proof.run(action, query, owner=1)) == target
        attempt, journal, revision = changed, target, revision + 1

    evidence = WebMoneyEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="8" * 64,
        actual_usd_nano=140,
        verified_at=datetime.now(UTC),
    )
    settled = journal.verify_money(evidence, datetime.now(UTC))
    posting, after = statement(attempt, revision, settled, "money")
    retention = retain_sql(journal, evidence)

    # A different, synthetic known-unsent reservation occupies 50 under the
    # same owner's finite 150 cap. Never raise that cap to post the overage.
    proof.run(
        "seed-competing-hold-probe",
        "UPDATE gmi.research_cost_control SET held_units=held_units+50 WHERE singleton=1;"
        f"UPDATE gmi.research_cost_owners SET held_units=held_units+50,limit_units=150 WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    before = readback(proof, "before-retention")
    proof.run(
        "posting-without-receipt", posting, owner=1, error="Commit verified web receipt"
    )
    proof.run(
        "same-transaction-not-durable",
        retention + ";" + posting,
        owner=1,
        error="Commit verified web receipt",
    )
    assert readback(proof, "both-refusals-preserve-original") == before
    proof.run(
        "retain-foreign-owner", retention, owner=2, error="Web money owner unavailable"
    )
    proof.run(
        "runtime-cannot-retain",
        retention,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied",
    )

    assert (
        proof.run("retain-verified-actual", retention, owner=1)
        == canonical(evidence).hex()
    )
    kept = readback(proof, "verified-but-unposted")
    assert kept["pending"] is True and len(kept["receipts"]) == 1
    assert kept["control"] == before["control"]
    assert kept["records"] == before["records"] and kept["days"] == before["days"]
    proof.run("retain-exact-replay", retention, owner=1)
    conflict = evidence.model_copy(update={"actual_usd_nano": 141})
    proof.run(
        "conflicting-verified-actual",
        retain_sql(journal, conflict),
        owner=1,
        error="Web verified receipt is immutable",
    )
    proof.run("finite-ledger-refusal", posting, owner=1, error="check constraint")
    assert readback(proof, "receipt-survives-ledger-failure") == kept
    proof.run(
        "pending-blocks-positive-non-web-hold",
        "UPDATE gmi.research_cost_control SET held_units=held_units+1 WHERE singleton=1",
        role="postgres",
        error="Verified web money is pending",
    )
    proof.run(
        "pending-blocks-new-web",
        register_sql(initial(2)),
        owner=2,
        error="Web shared or owner money budget unavailable",
    )

    quote = journal.binding.supplier_quote.model_copy(
        update={"reserve_usd_nano": 140, "pricing_evidence_sha256": "9" * 64}
    )
    review: dict[str, Any] = {
        "actor_user_id": identity(99),
        "authority_sha256": "a" * 64,
        "reason": "verified-price-correction",
        "receipt_sha256": sha256(canonical(evidence)).hexdigest(),
        "replacement_quote": quote.model_dump(mode="json"),
    }
    decision = review_sql(journal, review)
    proof.run(
        "unposted-cannot-be-reviewed-away",
        decision,
        owner=1,
        error="requires posted verified money",
    )
    assert readback(proof, "refusals-still-preserve-custody") == kept

    # Release only the fixture's known-unsent probe; no actual/unknown deletion.
    proof.run(
        "release-competing-known-unsent-probe",
        "UPDATE gmi.research_cost_control SET held_units=held_units-50 WHERE singleton=1;"
        f"UPDATE gmi.research_cost_owners SET held_units=held_units-50 WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    released = readback(proof, "after-known-unsent-probe")
    proof.run(
        "posting-rollback", posting + ROLLBACK, owner=1, error="synthetic rollback"
    )
    assert readback(proof, "rollback-keeps-verified-receipt") == released
    assert (
        parse(proof.run("post-actual-without-limit-increase", posting, owner=1))
        == settled
    )
    proof.run("posting-exact-replay", posting, owner=1)
    posted = readback(proof, "posted-independent-readback")
    assert posted["pending"] is False
    assert (
        posted["control"]["held_units"] == 75
        and posted["control"]["spent_units"] == 241
    )
    assert posted["control"]["limit_units"] == before["control"]["limit_units"]
    owner = next(o for o in posted["owners"] if o["owner_user_id"] == identity(1))
    assert (
        owner["limit_units"] == 150
        and owner["spent_units"] == 140
        and owner["held_units"] == 0
    )
    assert posted["attempts"][0] == after.model_dump(mode="json")
    assert posted["days"][0]["successful_reports"] == 0
    assert posted["days"][0]["paid_attempts"] == 1
    assert posted["product_events"] == 4
    proof.run(
        "unreviewed-old-quote-denied",
        register_sql(initial(2)),
        owner=2,
        error="Web shared or owner money budget unavailable",
    )
    proof.run(
        "runtime-cannot-review",
        decision,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied",
    )
    proof.run(
        "review-owner-mismatch", decision, owner=2, error="Web money owner unavailable"
    )
    for label, changed_review in (
        ("wrong-receipt", {**review, "receipt_sha256": "f" * 64}),
        (
            "different-account",
            {
                **review,
                "replacement_quote": {
                    **review["replacement_quote"],
                    "account_sha256": "e" * 64,
                },
            },
        ),
        (
            "insufficient-reserve",
            {
                **review,
                "replacement_quote": {
                    **review["replacement_quote"],
                    "reserve_usd_nano": 139,
                },
            },
        ),
        (
            "same-pricing",
            {
                **review,
                "replacement_quote": {
                    **review["replacement_quote"],
                    "pricing_evidence_sha256": "6" * 64,
                },
            },
        ),
    ):
        proof.run(
            label,
            review_sql(journal, changed_review),
            owner=1,
            error="requires posted verified money"
            if label == "wrong-receipt"
            else "replacement quote differs",
        )
    proof.run(
        "review-rollback", decision + ROLLBACK, owner=1, error="synthetic rollback"
    )
    assert readback(proof, "review-failures-preserve-original") == posted
    assert (
        proof.run("review-exact-new-quote", decision, owner=1)
        == encoded(review).encode("utf-8").hex()
    )
    proof.run("review-exact-replay", decision, owner=1)
    proof.run(
        "review-cannot-overwrite-audit",
        review_sql(journal, {**review, "authority_sha256": "b" * 64}),
        owner=1,
        error="Web quote review is immutable",
    )
    for table in sql.TABLES:
        proof.run(
            f"no-runtime-read-{table}",
            f"SELECT * FROM gmi.{table}",
            role="gmi_authenticated_runtime",
            error="permission denied",
        )
        proof.run(
            f"no-delete-{table}",
            f"DELETE FROM gmi.{table}",
            role="postgres",
            error="Web recovery audit is append-only",
        )
    proof.run(
        "review-does-not-clear-old-quote",
        register_sql(initial(2)),
        owner=2,
        error="Web shared or owner money budget unavailable",
    )
    candidate = initial(2)
    candidate = candidate.model_copy(
        update={
            "binding": candidate.binding.model_copy(update={"supplier_quote": quote})
        }
    )
    assert (
        parse(
            proof.run("exact-reviewed-quote-admitted", register_sql(candidate), owner=2)
        )
        == candidate
    )
    released_candidate = candidate.release(
        "cancelled_before_dispatch", datetime.now(UTC)
    )
    proof.run(
        "known-unsent-reviewed-candidate-release",
        command_sql(candidate, "release", released_candidate),
        owner=2,
    )
    final = readback(proof, "final-independent-readback")
    assert final["control"] == posted["control"]
    assert final["days"] == posted["days"] and final["attempts"] == posted["attempts"]
    assert (
        final["pending"] is False
        and len(final["reviews"]) == len(final["receipts"]) == 1
    )
    return final


def boundaries(proof: Proof) -> dict[str, Any]:
    """Same database: zero quote/zero actual must not skip durable custody."""
    before = readback(proof, "before-zero-boundaries")
    current = initial(3)
    free_quote = current.binding.supplier_quote.model_copy(
        update={
            "account_sha256": "c" * 64,
            "reserve_usd_nano": 0,
            "charge_basis": "verified-included-charge",
        }
    )
    # Explicitly separate synthetic supplier account, not a production bypass.
    current = current.model_copy(
        update={
            "binding": current.binding.model_copy(update={"supplier_quote": free_quote})
        }
    )
    proof.run("zero-quote-register", register_sql(current), owner=3)
    sent = current.dispatch(datetime.now(UTC))
    proof.run("zero-quote-dispatch", command_sql(current, "dispatch", sent), owner=3)
    evidence = WebMoneyEvidence(
        binding_sha256=sent.binding.sha256,
        evidence_sha256="d" * 64,
        actual_usd_nano=0,
        verified_at=datetime.now(UTC),
    )
    settled = sent.verify_money(evidence, datetime.now(UTC))
    posting = command_sql(sent, "money", settled)
    proof.run(
        "zero-needs-committed-receipt",
        posting,
        owner=3,
        error="Commit verified web receipt",
    )
    proof.run("zero-retain", retain_sql(sent, evidence), owner=3)
    proof.run("zero-post", posting, owner=3)
    same_money = readback(proof, "zero-independent-readback")
    assert same_money["control"] == before["control"]
    assert same_money["pending"] is False

    current = initial(4)
    current = current.model_copy(
        update={
            "binding": current.binding.model_copy(update={"supplier_quote": free_quote})
        }
    )
    proof.run("included-overage-register", register_sql(current), owner=4)
    sent = current.dispatch(datetime.now(UTC))
    proof.run(
        "included-overage-dispatch",
        command_sql(current, "dispatch", sent),
        owner=4,
    )
    evidence = WebMoneyEvidence(
        binding_sha256=sent.binding.sha256,
        evidence_sha256="e" * 64,
        actual_usd_nano=10,
        verified_at=datetime.now(UTC),
    )
    proof.run("included-overage-retain", retain_sql(sent, evidence), owner=4)
    settled = sent.verify_money(evidence, datetime.now(UTC))
    proof.run("included-overage-post", command_sql(sent, "money", settled), owner=4)
    revised = free_quote.model_copy(
        update={
            "reserve_usd_nano": 10,
            "charge_basis": "bounded-incremental-charge",
            "pricing_evidence_sha256": "f" * 64,
        }
    )
    review: dict[str, Any] = {
        "actor_user_id": identity(99),
        "authority_sha256": "a" * 64,
        "reason": "verified-price-correction",
        "receipt_sha256": sha256(canonical(evidence)).hexdigest(),
        "replacement_quote": revised.model_dump(mode="json"),
    }
    proof.run("included-price-correction", review_sql(sent, review), owner=4)
    next_record = initial(5)
    next_record = next_record.model_copy(
        update={
            "binding": next_record.binding.model_copy(
                update={"supplier_quote": revised}
            )
        }
    )
    proof.run("corrected-included-quote", register_sql(next_record), owner=5)
    released = next_record.release("cancelled_before_dispatch", datetime.now(UTC))
    proof.run(
        "release-zero-boundary-candidate",
        command_sql(next_record, "release", released),
        owner=5,
    )
    result = readback(proof, "after-zero-boundaries")
    assert result["control"]["spent_units"] == before["control"]["spent_units"] + 10
    assert result["control"]["held_units"] == before["control"]["held_units"]
    assert result["control"]["limit_units"] == before["control"]["limit_units"]
    assert result["days"] == before["days"]
    assert result["pending"] is False
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--readback-only", action="store_true")
    mode.add_argument("--boundaries-only", action="store_true")
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    proof.check_container()
    try:
        result = (
            readback(proof, "restart-independent-readback")
            if args.readback_only
            else boundaries(proof)
            if args.boundaries_only
            else verify(proof)
        )
    except Exception:
        args.output.write_text(
            json.dumps({"status": "failed", "calls": proof.calls}, indent=2),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {"status": "passed", "calls": proof.calls, "readback": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "operations": len(proof.calls)}))


if __name__ == "__main__":
    main()
