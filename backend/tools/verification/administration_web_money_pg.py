"""Networkless admin recovery of a committed receipt, not supplier/API acceptance.

Real ledger, receipt custody and administrator guard; synthetic parent plan,
password authority and original dispatch capture. No production connection.
"""

# Fixed synthetic SQL.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from threading import Barrier

from administration_web_quote_pg import ACTOR, SESSION, invoke, management
from gamalytic_allowance_postgresql import Proof, identity
from official_web_collection_postgresql import ROLLBACK, initial, parse
from official_web_money_recovery_postgresql import install, readback, retain_sql
from official_web_product_postgresql import seed, statement

from game_market_intel.research_reports.official_web_accounting import WebMoneyEvidence
from game_market_intel.storage.postgresql import administration_web_money_schema as sql
from game_market_intel.storage.postgresql import (
    official_web_completion_schema as completion,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical


def snapshot(proof, label):
    return {
        "ledger": readback(proof, label),
        "recoveries": json.loads(
            proof.run(
                label + "-audit",
                "SELECT COALESCE(jsonb_agg(result ORDER BY request_id),'[]') FROM gmi.official_web_money_recoveries",
                role="postgres",
            )
        ),
    }


def verify(proof):
    proof.check_container()
    install(proof)
    management(proof)
    proof.run(
        "install-candidate-admin-recovery",
        completion.DDL
        + "GRANT SELECT ON gmi.official_web_completion_authority TO gmi_auth_function_owner;"
        + sql.DDL
        + "".join(sql.FUNCTIONS)
        + ";".join(sql.security_statements())
        + ";",
        role="postgres",
    )
    journals = []
    for owner in (1, 2):
        fixture = initial(owner)
        if owner == 2:
            # Existing fixture risk cap is 225 with 75 already held. Use 50 for
            # the unrelated source so both calls fit, without raising the cap.
            quote = fixture.binding.supplier_quote.model_copy(
                update={"reserve_usd_nano": 50}
            )
            binding = fixture.binding.model_copy(update={"supplier_quote": quote})
            fixture = fixture.model_copy(update={"binding": binding})
        attempt, journal = seed(proof, owner, fixture)
        for revision, action in ((1, "register"), (2, "dispatch")):
            target = (
                journal if action == "register" else journal.dispatch(datetime.now(UTC))
            )
            query, attempt = statement(attempt, revision, target, action)
            assert parse(proof.run(f"{owner}-{action}", query, owner=owner)) == target
            journal = target
        journals.append(journal)
    journal = journals[0]
    # Explicit fixture, not proof of the actual job registration trigger.
    proof.run(
        "seed-original-expired-dispatch-custody",
        "INSERT INTO gmi.official_web_completion_authority "
        "(operation_id,owner_user_id,binding_sha256,session_id,credential_digest,session_policy,session_deadline,worker_id,fence) "
        "SELECT operation_id,owner_user_id,binding_sha256,(record#>>'{binding,session_id}')::uuid,"
        "decode(repeat('aa',32),'hex'),'synthetic-expired',clock_timestamp()-interval '1 hour',"
        "(record#>>'{binding,worker_id}')::uuid,(record#>>'{binding,fence}')::bigint "
        "FROM gmi.official_web_collection_records;",
        role="postgres",
    )
    evidence = WebMoneyEvidence(
        binding_sha256=journal.binding.sha256,
        evidence_sha256="8" * 64,
        actual_usd_nano=140,
        verified_at=datetime.now(UTC),
    )
    receipt_hash = sha256(canonical(evidence)).hexdigest()
    request = identity(701)
    operation = str(journal.binding.operation_id)
    decision = (
        f"SELECT gmi.recover_administration_web_money('{ACTOR}','{request}',"
        f"'{identity(1)}','{operation}','{receipt_hash}')"
    )
    observe = (
        f"SELECT gmi.read_administration_web_money_recovery('{ACTOR}','{request}')"
    )
    before = snapshot(proof, "before-retention")
    invoke(
        proof,
        "missing-receipt-refused",
        decision,
        error="Committed unposted web receipt unavailable",
    )
    invoke(
        proof,
        "same-transaction-receipt-refused",
        decision,
        mutation=f"SET LOCAL app.current_user_id='{identity(1)}';"
        + retain_sql(journal, evidence)
        + f";SET LOCAL app.current_user_id='{ACTOR}';",
        error="Committed unposted web receipt unavailable",
    )
    assert snapshot(proof, "refusals-rollback") == before
    # Establish the competing hold BEFORE receipt custody: pending verified
    # money correctly blocks any new positive reservation.
    proof.run(
        "finite-ledger-probe",
        "UPDATE gmi.research_cost_control SET held_units=held_units+50;"
        f"UPDATE gmi.research_cost_owners SET held_units=held_units+50,limit_units=150 WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    proof.run("retain-verified-receipt", retain_sql(journal, evidence), owner=1)
    retained = snapshot(proof, "retained-but-unposted")
    invoke(proof, "finite-limit-refusal-preserves-receipt", decision, error="23514")
    proof.run(
        "ordinary-runtime-refused",
        decision,
        owner=99,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    invoke(
        proof,
        "direct-table-refused",
        "SELECT * FROM gmi.official_web_money_recoveries",
        error="42501",
    )
    invoke(proof, "actor-substitution-refused", decision, actor=1, error="42501")
    invoke(proof, "wrong-credential-refused", decision, digest="79" * 32, error="42501")
    invoke(
        proof,
        "wrong-receipt-refused",
        decision.replace(receipt_hash, "f" * 64),
        error="Committed unposted web receipt unavailable",
    )
    invoke(
        proof,
        "wrong-owner-refused",
        decision.replace(identity(1), identity(2)),
        error="Web recovery operation unavailable",
    )
    for name, mutation in (
        (
            "disabled",
            f"UPDATE gmi.users SET status='disabled' WHERE user_id='{ACTOR}';",
        ),
        (
            "revoked",
            f"UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() WHERE session_id='{SESSION}';",
        ),
        (
            "observe-only",
            f"UPDATE gmi.administration_grants SET capabilities=ARRAY['observe'] WHERE user_id='{ACTOR}';",
        ),
        (
            "sensitive-expired",
            f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '301 seconds' WHERE session_id='{SESSION}';",
        ),
        (
            "origin-missing",
            f"DELETE FROM gmi.official_web_completion_authority WHERE operation_id='{operation}';",
        ),
    ):
        invoke(
            proof,
            name,
            decision,
            mutation=mutation,
            error="Web recovery original custody unavailable"
            if name == "origin-missing"
            else "42501",
        )
    assert snapshot(proof, "denials-preserve-ledger-custody-and-audit") == retained
    assert invoke(proof, "no-recovery-audit-yet", observe) == ""
    proof.run(
        "release-only-synthetic-unsent-probe",
        "UPDATE gmi.research_cost_control SET held_units=held_units-50;"
        f"UPDATE gmi.research_cost_owners SET held_units=held_units-50 WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    released = snapshot(proof, "after-unsent-probe")
    invoke(
        proof,
        "posting-and-audit-roll-back-together",
        decision + ROLLBACK,
        error="synthetic rollback",
    )
    assert snapshot(proof, "rollback-preserves-committed-receipt") == released
    barrier = Barrier(2)

    def recover(_):
        barrier.wait(timeout=5)
        return json.loads(invoke(proof, "same-request-concurrent-recovery", decision))

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(recover, range(2)))
    assert results[0] == results[1]
    posted = snapshot(proof, "independent-posted-ledger-and-audit")
    audit = results[0]
    assert posted["recoveries"] == [audit]
    assert audit["actor_user_id"] == ACTOR and audit["owner_user_id"] == identity(1)
    assert audit["actual_usd_nano"] == 140 and audit["receipt_sha256"] == receipt_hash
    old, new = released["ledger"], posted["ledger"]
    assert old["receipts"] == new["receipts"] and old["reviews"] == new["reviews"]
    assert new["control"]["held_units"] == old["control"]["held_units"] - 100
    assert new["control"]["spent_units"] == old["control"]["spent_units"] + 140
    assert new["control"]["limit_units"] == old["control"]["limit_units"]
    old_other = next(
        r for r in old["records"] if r["binding"]["owner_user_id"] == identity(2)
    )
    new_other = next(
        r for r in new["records"] if r["binding"]["owner_user_id"] == identity(2)
    )
    assert old_other == new_other and new_other["money"] is None
    target = next(
        r for r in new["records"] if r["binding"]["owner_user_id"] == identity(1)
    )
    assert target["credits"] is None and target["money"] == evidence.model_dump(
        mode="json"
    )
    assert target["binding"] == journal.binding.model_dump(mode="json")
    assert target["state"] == journal.state  # accounting does not complete content
    for original, revised in zip(old["attempts"], new["attempts"], strict=True):
        assert {k: v for k, v in original.items() if k != "source_charges"} == {
            k: v for k, v in revised.items() if k != "source_charges"
        }
    invoke(
        proof,
        "new-request-cannot-repost-operation",
        decision.replace(request, identity(702)),
        error="Web recovery already has an audit",
    )
    proof.run(
        "audit-is-immutable",
        "DELETE FROM gmi.official_web_money_recoveries",
        role="postgres",
        error="immutable",
    )
    assert json.loads(invoke(proof, "exact-independent-audit-read", observe)) == audit
    invoke(
        proof,
        "successful-replay-restores-actor",
        decision + ";DO $check$ BEGIN "
        f"IF current_setting('app.current_user_id')<>'{ACTOR}' THEN RAISE EXCEPTION 'context leaked'; END IF; END $check$",
    )
    expiry = f"UPDATE gmi.administration_assurances SET authenticated_at=clock_timestamp()-interval '301 seconds' WHERE session_id='{SESSION}';"
    assert (
        json.loads(
            invoke(proof, "expired-sensitive-can-observe", observe, mutation=expiry)
        )
        == audit
    )
    invoke(proof, "expired-sensitive-cannot-write-replay", decision, error="42501")
    assert snapshot(proof, "final-independent-cross-check") == posted
    return dict(
        status="passed",
        calls=proof.calls,
        audit=audit,
        live_calls=0,
        production=False,
        boundary=__doc__,
        preserved_unknown_owner=identity(2),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "calls"}))


if __name__ == "__main__":
    main()
