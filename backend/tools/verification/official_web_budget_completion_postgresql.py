"""Networkless original-dispatch proof for matched-usage completion.

Uses real SQL role/lease constraints with synthetic parent plans and identity.
Not the final allowance/admission installer or whole-worker production proof.
"""

# Fixed synthetic statements keep each operation inspectable.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_budget_postgresql import new_journal, readback
from official_web_collection_postgresql import ROLLBACK, byte_sql, parse
from official_web_completion_postgresql import context, seed_job
from official_web_completion_postgresql import install as install_completion
from official_web_product_postgresql import seed, statement

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    verify_official_web_credit_log,
)
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql import official_web_budget_completion as owned
from game_market_intel.storage.postgresql import official_web_budget_money as money
from game_market_intel.storage.postgresql import official_web_budget_product as product
from game_market_intel.storage.postgresql import official_web_budget_schema as schema
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def install(proof: Proof) -> None:
    install_completion(proof)
    guarded = replace_once(
        product.COMMAND,
        "    -- Same global-money-before-owner order as model work.",
        "    PERFORM gmi.password_policy_lock();\n"
        "    -- Same global-money-before-owner order as model work.",
    )
    proof.run(
        "install-budget-original-proof-candidate",
        schema.DDL
        + "".join(schema.FUNCTIONS)
        + money.PROJECT
        + product.RECEIPT
        + guarded
        + "".join(body for _, body in owned.FUNCTIONS)
        + ";".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
            for signature, _ in owned.FUNCTIONS
        ),
        role="postgres",
    )


def read_sql(journal: OfficialWebCollectionRecord) -> str:
    b = journal.binding
    return (
        "SELECT jsonb_build_object('journal',encode(journal,'hex'),"
        "'attempt',attempt,'revision',revision,'pending_money',pending_money) "
        "FROM gmi.read_official_web_budget("
        f"'{b.owner_user_id}','{b.operation_id}','{b.sha256}')"
    )


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    attempt, journal = seed(proof, 1, new_journal(1))
    seed_job(proof, journal)
    bound = context(journal)
    revision = 1

    def advance(action: str, target: OfficialWebCollectionRecord) -> None:
        nonlocal attempt, journal, revision
        query, updated = statement(attempt, revision, target, action)
        assert parse(proof.run(action, bound + query, owner=1)) == target
        attempt, journal, revision = updated, target, revision + 1

    advance("register", journal)
    proof.run(
        "reserved-completion-read-refused",
        bound + read_sql(journal),
        owner=1,
        role="gmi_authenticated_runtime",
        error="Web completion proof differs",
    )
    advance("dispatch", journal.dispatch(datetime.now(UTC)))
    raw = encoded(
        {"request_id": "owned-budget-1", "usage": {"credits": 1}, "results": []}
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
    logs = encoded(
        {
            "logs": [
                {
                    "request_id": "owned-budget-1",
                    "endpoint": "search",
                    "depth": "basic",
                    "timestamp": journal.dispatched_at.isoformat(),
                    "credits": 1,
                }
            ],
            "count": 1,
            "request_id": "separate-owned-log-query",
        }
    ).encode()
    verified = verify_official_web_credit_log(
        journal,
        logs,
        authenticated_account_sha256="4" * 64,
        retrieved_at=datetime.now(UTC),
    )
    advance("credits", journal.verify_credits(verified.evidence, datetime.now(UTC)))
    assessment = prepare_web_budget_assessment(journal, verified, now=datetime.now(UTC))
    assessed = journal.assess_budget(assessment, assessment.assessed_at)
    query, after = statement(attempt, revision, assessed, "assessment")
    query = replace_once(
        query,
        "gmi.official_web_product_command_internal(",
        "gmi.complete_official_web_budget(",
    )
    query = replace_once(
        query, f",{journal.revision},'assessment',", f",{journal.revision},"
    )
    baseline = readback(proof, "before-original-budget")
    state = json.loads(
        proof.run(
            "owned-budget-read",
            bound + read_sql(journal),
            owner=1,
            role="gmi_authenticated_runtime",
        )
    )
    assert bytes.fromhex(state["journal"]) == canonical(journal)
    assert state["pending_money"] is False and state["attempt"] == attempt.model_dump(
        mode="json"
    )

    for field, value in (
        ("password_session_id", identity(99)),
        ("password_credential_digest", "b" * 64),
        ("password_policy_version", "foreign"),
        ("password_deadline", "2000-01-01T00:00:00Z"),
        ("product_job_worker", identity(98)),
        ("product_job_fence", "2"),
    ):
        mutation = bound + f"SET LOCAL app.{field}='{value}';"
        proof.run(
            "foreign-" + field,
            mutation + query,
            owner=1,
            role="gmi_authenticated_runtime",
            error="Web completion proof differs",
        )
    proof.run(
        "foreign-owner",
        bound + query,
        owner=2,
        role="gmi_authenticated_runtime",
        error="Web completion authority unavailable",
    )
    for table in (
        "official_web_completion_authority",
        "official_web_collection_records",
        "research_cost_control",
    ):
        proof.run(
            "no-direct-" + table,
            "SELECT * FROM gmi." + table,
            owner=1,
            role="gmi_authenticated_runtime",
            error="permission denied for table",
        )
    private, _ = statement(attempt, revision, assessed, "assessment")
    proof.run(
        "no-private-command-grant",
        bound + private,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for function",
    )
    assert readback(proof, "authority-refusals-unchanged") == baseline

    # A retained exact dollar receipt cannot be bypassed by this new wrapper.
    evidence = WebMoneyEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="c" * 64,
        actual_usd_nano=40,
        verified_at=datetime.now(UTC),
    )
    b = journal.binding
    retain = (
        "SELECT encode(gmi.retain_official_web_money("
        f"'{b.owner_user_id}','{b.operation_id}','{b.sha256}',{byte_sql(canonical(evidence))}),'hex')"
    )
    proof.run(
        "pending-actual-rejects-assessment",
        bound + retain + ";" + query,
        owner=1,
        role="gmi_authenticated_runtime",
        error="Web transition changed unrelated or immutable data",
    )
    assert readback(proof, "refused-receipt-transaction-rolled-back") == baseline
    proof.run(
        "takeover-cancel-expire",
        f"UPDATE gmi.product_jobs SET worker_id='{identity(99)}',fence=2,"
        f"session_id='{identity(98)}',credential_digest=decode('{'b' * 64}','hex'),"
        "lease_expires_at=clock_timestamp()-interval '1 second',cancellation_requested_at=clock_timestamp(),"
        f"session_deadline=clock_timestamp()-interval '1 second' WHERE owner_user_id='{b.owner_user_id}'",
        role="postgres",
    )
    late = bound + "SET LOCAL app.synthetic_revoked='true';"
    proof.run(
        "old-worker-cannot-start-work",
        late
        + f"SELECT gmi.require_product_job_lease(j,true) FROM gmi.product_jobs j WHERE owner_user_id='{b.owner_user_id}'",
        owner=1,
        error="Product job execution lease unavailable",
    )
    proof.run(
        "atomic-completion-rollback",
        late + query + ROLLBACK,
        owner=1,
        role="gmi_authenticated_runtime",
        error="synthetic rollback",
    )
    assert readback(proof, "rollback-independent") == baseline
    assert (
        parse(
            proof.run(
                "original-budget-completion-after-takeover",
                late + query,
                owner=1,
                role="gmi_authenticated_runtime",
            )
        )
        == assessed
    )
    final = readback(proof, "completed-independent")
    assert (
        final["control"]["assessed_units"] == 100
        and final["control"]["held_units"] == 75
    )
    assert final["control"]["spent_units"] == 101
    assert (
        parse(
            proof.run(
                "exact-replay",
                late + query,
                owner=1,
                role="gmi_authenticated_runtime",
            )
        )
        == assessed
    )
    assert readback(proof, "replay-independent") == final
    proof.run(
        "retain-late-actual", late + retain, owner=1, role="gmi_authenticated_runtime"
    )
    state = json.loads(
        proof.run(
            "pending-actual-explicit-readback",
            late + read_sql(assessed),
            owner=1,
            role="gmi_authenticated_runtime",
        )
    )
    assert state["pending_money"] is True
    assert bytes.fromhex(state["journal"]) == canonical(assessed)
    assert state["attempt"] == after.model_dump(mode="json")
    pending = readback(proof, "final-pending-independent")
    assert pending["pending"] and pending["control"]["assessed_units"] == 100
    assert pending["control"]["spent_units"] == 101
    return {
        "passed": True,
        "operations": len(proof.calls),
        "snapshot": pending,
        "original_proof_verified": True,
        "whole_worker_or_production": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    proof = Proof(args.container, args.output / "progress.json")
    proof.check_container()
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
