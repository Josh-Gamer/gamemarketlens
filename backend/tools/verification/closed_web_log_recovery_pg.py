"""Networkless check of a closed task's matched Tavily log and monetary transfer.

Uses the real journal, original-dispatch receipt, shared, owner and UTC-day
accounting functions. The fixture supplies a synthetic password session and job.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier

from administration_web_quote_pg import ACTOR, invoke, management
from gamalytic_allowance_postgresql import Proof, identity
from official_web_budget_postgresql import readback
from official_web_collection_postgresql import byte_sql
from official_web_wait_completion_postgresql import Sample, install

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.storage.postgresql import administration_web_log_recovery as sql
from game_market_intel.storage.postgresql.automatic_collection import canonical


def prepare(proof: Proof) -> Sample:
    proof.check_container()
    install(proof)
    sample = Sample(proof, 1)
    install_management(proof)
    return sample


def install_management(proof: Proof) -> None:
    # Both the management and source fixtures define the same two synthetic helpers.
    # Keep the management session guard for the rest of this isolated test.
    proof.run(
        "name-the-source-fixture-helpers",
        "ALTER FUNCTION gmi.password_policy_lock() RENAME TO "
        "source_fixture_password_lock;"
        "ALTER FUNCTION gmi.password_business_guard(uuid) RENAME TO "
        "source_fixture_business_guard",
        role="postgres",
    )
    management(proof)
    database_setup = (
        "CREATE ROLE web_evidence_verifier LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;"
        "GRANT gmi_operator_runtime TO web_evidence_verifier "
        "WITH INHERIT TRUE, SET FALSE;"
        "GRANT EXECUTE ON FUNCTION gmi.administration_guard(uuid,text) "
        "TO gmi_auth_function_owner;"
    )
    for table in ("administration_web_log_evidence", "administration_web_log_postings"):
        database_setup += (
            f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY;"
            f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY;"
            f"GRANT SELECT,INSERT ON gmi.{table} TO gmi_auth_function_owner;"
            f"CREATE POLICY test_writer ON gmi.{table} TO gmi_auth_function_owner "
            "USING(true) WITH CHECK(true);"
        )
    for signature in (sql.RETAIN_SIGNATURE, sql.POST_SIGNATURE):
        database_setup += (
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime;"
        )
    proof.run(
        "install-closed-source-review",
        sql.DDL + sql.RETAIN + sql.POST + database_setup,
        role="postgres",
    )


def seed_closed(proof: Proof, sample: Sample) -> tuple[ProductAttempt, str]:
    operation = sample.journal.binding.operation_id
    proof_row = sample.verified.receipt
    evidence_request = identity(7101)
    deposit = (
        "SET LOCAL SESSION AUTHORIZATION web_evidence_verifier;"
        f"SELECT gmi.retain_verified_web_log('{evidence_request}','{operation}',"
        f"convert_from({byte_sql(canonical(proof_row))},'UTF8')::jsonb,"
        f"'{sample.verified.log_response_sha256}','{sample.verified.evidence.verified_at.isoformat()}');"
    )
    decision = (
        f"SELECT gmi.assess_administration_web_log("
        f"'{ACTOR}','{identity(7102)}','{operation}')"
    )
    assert (
        proof.run("deposit-exact-matched-log", deposit, role="postgres")
        == proof_row.sha256
    )
    assert (
        proof.run("repeat-deposit-same-evidence", deposit, role="postgres")
        == proof_row.sha256
    )
    invoke(
        proof,
        "job-still-running",
        decision,
        error="Closed source reservation cannot be assessed",
    )
    return close_attempt(proof, sample.attempt), decision


def close_attempt(proof: Proof, attempt: ProductAttempt) -> ProductAttempt:
    closed = attempt.fail_after_fencing(datetime.now(UTC))
    # One attempt is seeded for this owner's original day.
    daily = DailyUsage.from_attempts(closed.owner_user_id, closed.window, [closed])
    proof.run(
        "end-synthetic-job-and-product",
        "UPDATE gmi.product_jobs SET state='cancelled',closed_at=clock_timestamp(),"
        "worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL,credential_digest=NULL,"
        "command_content=NULL,quote_content=NULL "
        f"WHERE owner_user_id='{closed.owner_user_id}' "
        f"AND request_id='{closed.attempt_id}';"
        "UPDATE gmi.daily_product_attempts SET "
        f"state=convert_from({byte_sql(canonical(closed))},'UTF8')::jsonb,"
        f"revision=revision+1 WHERE owner_user_id='{closed.owner_user_id}' "
        f"AND attempt_id='{closed.attempt_id}';"
        "UPDATE gmi.daily_product_days SET "
        f"usage=convert_from({byte_sql(canonical(daily))},'UTF8')::jsonb "
        f"WHERE owner_user_id='{closed.owner_user_id}' AND day='{closed.window.day}';",
        role="postgres",
    )
    return closed


def exercise(proof: Proof, sample: Sample) -> dict[str, object]:
    closed, decision = seed_closed(proof, sample)
    before = readback(proof, "closed-before-direct-review")
    invoke(proof, "another-actor", decision, actor=1, error="42501")
    invoke(proof, "invalid-session", decision, digest="79" * 32, error="42501")
    assert readback(proof, "refusals-preserved-every-ledger") == before
    barrier = Barrier(2)

    def review(request_number: int) -> dict[str, object]:
        barrier.wait(timeout=5)
        command = decision.replace(identity(7102), identity(request_number))
        return json.loads(invoke(proof, "concurrent-independent-request", command))

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(review, (7102, 7103))
    assert first == second
    after = readback(proof, "independent-after-two-reviewers")
    amount = sample.journal.binding.supplier_quote.reserve_usd_nano
    assert first["assessed_units"] == amount and first["actual_units"] is None
    assert after["control"]["held_units"] == before["control"]["held_units"] - amount
    assert (
        after["control"]["assessed_units"]
        == before["control"]["assessed_units"] + amount
    )
    assert after["control"]["spent_units"] == before["control"]["spent_units"]

    def account_balance(snapshot):
        return next(
            row
            for row in snapshot["owners"]
            if row["owner_user_id"] == str(closed.owner_user_id)
        )

    account_before, account_after = account_balance(before), account_balance(after)
    assert account_after["held_units"] == account_before["held_units"] - amount
    assert account_after["assessed_units"] == account_before["assessed_units"] + amount
    assert after["days"][0]["held_units"] == before["days"][0]["held_units"] - amount
    assert (
        after["days"][0]["assessed_units"]
        == before["days"][0].get("assessed_units", 0) + amount
    )
    assert (
        after["days"][0]["successful_reports"]
        == before["days"][0]["successful_reports"]
    )
    assert after["attempts"][0]["result"] == before["attempts"][0]["result"]
    assert (
        after["records"][0]["money"] is None and after["events"] == before["events"] + 2
    )
    count = proof.run(
        "independent-audit-cardinality",
        "SELECT count(*) FROM gmi.administration_web_log_postings",
        role="postgres",
    )
    assert count == "1"
    assert json.loads(invoke(proof, "subsequent-replay", decision)) == first
    assert readback(proof, "final-accounting-stable") == after
    return {
        "one_credit_receipt": True,
        "released_units": amount,
        "actual_units": None,
        "audit_rows": 1,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new evidence path.")
    proof = Proof(args.container, args.output)
    result = exercise(proof, prepare(proof))
    args.output.write_text(
        json.dumps(
            {"status": "passed", "result": result, "calls": proof.calls}, indent=2
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
