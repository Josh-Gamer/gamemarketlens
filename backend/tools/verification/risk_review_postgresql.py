"""Networkless review of original-day source holds with synthetic legacy model rows.

Uses the real management guard, full inventory SQL, web journal, owner/day/shared
accounting, retained evidence and batch functions. The four model relation shapes,
historical-hold lookup and password assurance are explicit fixture dependencies.
The full predecessor/successor catalog is checked separately.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from administration_web_quote_pg import ACTOR, DIGEST, SESSION
from closed_web_log_recovery_pg import prepare, seed_closed
from gamalytic_allowance_postgresql import Proof, identity
from official_web_budget_postgresql import readback

from game_market_intel.administration_risk_review import RiskReviewReceipt
from game_market_intel.storage.postgresql import administration_risk_review as review
from game_market_intel.storage.postgresql import (
    administration_web_money_schema as money,
)
from game_market_intel.storage.postgresql import official_web_unsent_recovery as unsent

# Only synthetic finance rows are needed for the non-actionable, unlinked cases.
# ruff: noqa: E501
MODELS = """
CREATE TABLE gmi.review_fixture_complete(visible boolean NOT NULL);
INSERT INTO gmi.review_fixture_complete VALUES(true);
CREATE VIEW gmi.research_cost_operations AS
    SELECT lpad(to_hex(CASE WHEN n=0 THEN 19 ELSE 20 END),32,'0')::uuid owner_user_id,
        lpad(to_hex(10000+n),32,'0')::uuid operation_id,
        'dispatched'::text extraction_state,(CASE WHEN n=0 THEN 50 ELSE 1 END)::bigint extraction_reserved,
        NULL::bigint extraction_spent,'released'::text synthesis_state,0::bigint synthesis_reserved,
        NULL::bigint synthesis_spent,true closed
    FROM generate_series(0,25) n CROSS JOIN gmi.review_fixture_complete f WHERE f.visible OR n<>25;
CREATE VIEW gmi.news_model_operations AS SELECT r.*,NULL::timestamptz created_at
    FROM gmi.research_cost_operations r WHERE false;
CREATE VIEW gmi.report_translation_attempts AS
    SELECT owner_user_id,operation_id attempt_id,extraction_reserved reserved_units,extraction_state progress,
        closed slot_released,NULL::timestamptz created_at,NULL::bigint settled_usd_nano
    FROM gmi.research_cost_operations WHERE false;
CREATE VIEW gmi.strategy_attempts AS
    SELECT owner_user_id,operation_id run_id,synthesis_reserved,synthesis_spent,synthesis_state,
        extraction_reserved review_reserved,extraction_spent review_spent,extraction_state review_state,
        closed slot_released,NULL::timestamptz created_at FROM gmi.research_cost_operations WHERE false;
CREATE VIEW gmi.daily_product_operations AS SELECT 'research'::text kind,operation_id,owner_user_id,
    NULL::uuid attempt_id,NULL::timestamptz bound_at FROM gmi.research_cost_operations WHERE false;
CREATE VIEW gmi.model_followups AS SELECT kind,operation_id,owner_user_id,'extraction'::text stage,
    NULL::uuid case_id,NULL::text state,NULL::text reason,NULL::timestamptz due_at,NULL::timestamptz assessed_at,
    NULL::timestamptz escalated_at,NULL::timestamptz review_due_at FROM gmi.daily_product_operations WHERE false;
CREATE FUNCTION gmi.historical_model_hold(text,uuid,text,bigint) RETURNS jsonb LANGUAGE sql
    AS 'SELECT jsonb_build_object(''held_units'',$4)';
GRANT SELECT ON gmi.research_cost_operations,gmi.news_model_operations,gmi.report_translation_attempts,
    gmi.strategy_attempts,gmi.daily_product_operations,gmi.model_followups TO gmi_auth_function_owner;
"""


def invoke(proof: Proof, name: str, query: str, *, mutation="", error=None, actor=99):
    return proof.run(
        name,
        mutation
        + "SET LOCAL SESSION AUTHORIZATION management_review_fixture;"
        + f"SET LOCAL app.password_session_id='{SESSION}';"
        + f"SET LOCAL app.password_credential_digest='{DIGEST}';"
        + query,
        owner=actor,
        role="postgres",
        error=error,
    )


def install(proof: Proof) -> None:
    permissions = (
        "CREATE ROLE gmi_administration_runtime NOLOGIN NOSUPERUSER NOBYPASSRLS;"
        "CREATE ROLE management_review_fixture LOGIN NOSUPERUSER NOBYPASSRLS;"
        "GRANT gmi_administration_runtime TO management_review_fixture WITH INHERIT TRUE,SET FALSE;"
        "GRANT USAGE ON SCHEMA gmi TO gmi_administration_runtime;"
        f"ALTER TABLE gmi.{review.TABLE} ENABLE ROW LEVEL SECURITY;"
        f"ALTER TABLE gmi.{review.TABLE} FORCE ROW LEVEL SECURITY;"
        f"CREATE POLICY review_fixture ON gmi.{review.TABLE} TO gmi_auth_function_owner USING(true) WITH CHECK(true);"
        f"GRANT SELECT,INSERT ON gmi.{review.TABLE} TO gmi_auth_function_owner;"
        f"CREATE TRIGGER preserve_review BEFORE UPDATE OR DELETE ON gmi.{review.TABLE} "
        "FOR EACH ROW EXECUTE FUNCTION gmi.immutable_official_web_recovery_internal();"
    )
    for signature in (
        review.READ_SIGNATURE,
        review.APPLY_SIGNATURE,
        review.UNSENT_SIGNATURE,
    ):
        permissions += (
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
        )
        if signature != review.UNSENT_SIGNATURE:
            permissions += f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_administration_runtime;"
    proof.run(
        "install-actual-review-with-legacy-model-fixtures",
        MODELS
        + money.DDL
        + "".join(money.FUNCTIONS)
        + ";".join(money.security_statements())
        + ";"
        + review.DDL
        + review.single_unsent(unsent.REAP)
        + review.APPLY
        + review.READ
        + permissions,
        role="postgres",
    )


def exercise(proof: Proof) -> dict[str, object]:
    sample = prepare(proof)
    seed_closed(proof, sample)
    install(proof)
    before = readback(proof, "original-complete-financial-ledgers")

    def page(number: int, part: int) -> str:
        return f"SELECT gmi.review_administration_risk('{ACTOR}','{identity(number)}',{part})"

    def status(number: int | None) -> str:
        request = f"'{identity(number)}'" if number else "NULL"
        return f"SELECT gmi.read_administration_risk_review('{ACTOR}',{request})"

    proof.run(
        "simulate-missing-legacy-row",
        "UPDATE gmi.review_fixture_complete SET visible=false",
        role="postgres",
    )
    mismatch = RiskReviewReceipt.model_validate_json(
        invoke(proof, "inconsistent-detailed-balance", page(8001, 1))
    )
    assert (
        mismatch.state == "ledger_conflict"
        and mismatch.reviewed == mismatch.released == 0
    )
    assert readback(proof, "no-posting-on-mismatch") == before
    proof.run(
        "restore-legacy-projection",
        "UPDATE gmi.review_fixture_complete SET visible=true",
        role="postgres",
    )
    invoke(proof, "ordinary-account-denied", page(8002, 1), actor=1, error="42501")
    assert invoke(proof, "unknown-request-does-not-mutate", status(8002)) == ""
    first = RiskReviewReceipt.model_validate_json(
        invoke(proof, "open-review", page(8002, 1))
    )
    assert (
        first.state == "continue"
        and first.reviewed == 20
        and first.remaining == 27
        and first.posted == 0
    )
    assert (
        RiskReviewReceipt.model_validate_json(
            invoke(proof, "resume-after-disconnect", status(8002))
        )
        == first
    )
    invoke(proof, "cannot-skip-a-page", page(8002, 3), error="P0001")
    invoke(
        proof,
        "expired-authority-cannot-continue",
        page(8002, 2),
        mutation=f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '6 minutes' WHERE session_id='{SESSION}';",
        error="42501",
    )
    assert (
        readback(proof, "no-economic-effects-from-observation-and-refusals") == before
    )
    barrier = Barrier(2)

    def finish(_: int) -> RiskReviewReceipt:
        barrier.wait(timeout=5)
        return RiskReviewReceipt.model_validate_json(
            invoke(proof, "duplicate-finish-request", page(8002, 2))
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        left, right = pool.map(finish, (0, 1))
    amount = sample.journal.binding.supplier_quote.reserve_usd_nano
    assert left == right and left.state == "complete" and left.reviewed == 27
    assert left.posted == 1 and left.released == amount and left.exceptions == 0
    assert left.remaining == 26 and left.held == 75 and left.available == left.cap - 75
    assert (
        RiskReviewReceipt.model_validate_json(
            invoke(proof, "older-page-replay", page(8002, 1))
        )
        == first
    )
    assert (
        RiskReviewReceipt.model_validate_json(
            invoke(proof, "latest-on-reopen", status(None))
        )
        == left
    )
    after = readback(proof, "independent-final-owner-day-global-and-success")
    assert after["control"]["spent_units"] == before["control"]["spent_units"]
    assert after["control"]["held_units"] == before["control"]["held_units"] - amount
    assert (
        after["control"]["assessed_units"]
        == before["control"]["assessed_units"] + amount
    )
    assert (
        after["days"][0]["successful_reports"]
        == before["days"][0]["successful_reports"]
    )
    assert (
        after["attempts"][0]["result"] == before["attempts"][0]["result"]
        and after["records"][0]["money"] is None
    )
    receipt_count = proof.run(
        "one-financial-posting",
        "SELECT count(*) FROM gmi.administration_web_log_postings",
        role="postgres",
    )
    assert receipt_count == "1"
    proof.run(
        "review-receipts-are-immutable",
        f"UPDATE gmi.{review.TABLE} SET upper_key=NULL",
        role="postgres",
        error="append-only",
    )
    for number in (1, 2):
        other = RiskReviewReceipt.model_validate_json(
            invoke(proof, "separate-review-reuses-ledger", page(8003, number))
        )
        assert other.posted == other.released == 0
    assert readback(proof, "subsequent-review-preserves-every-ledger") == after
    return {
        "reviewed": left.reviewed,
        "retained": left.remaining,
        "released": left.released,
        "actual_usd_nano": None,
        "duplicate_postings": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new evidence path.")
    proof = Proof(args.container, args.output)
    result = exercise(proof)
    args.output.write_text(
        json.dumps(
            {"status": "passed", "result": result, "calls": proof.calls}, indent=2
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
