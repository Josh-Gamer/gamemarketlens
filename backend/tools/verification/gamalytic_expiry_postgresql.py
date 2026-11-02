"""Natural source-phase expiry publication in a private networkless database.

Real clocks, journal/allowance functions and current lease/custody guards are
used. Password/fee prerequisites and the claimant transition are synthetic.
This verifies the publication boundary, not worker continuation or full migration.
"""

# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic, sleep

from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as sql
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_comparison_owned_postgresql import (
    fixture,
    reserve_sql,
    seed_saved,
)
from tools.verification.gamalytic_current_call_postgresql import (
    audit_query,
    command,
    install_commands,
    record_call,
    source_turn,
)
from tools.verification.gamalytic_input_postgresql import context, seed
from tools.verification.gamalytic_phase_result_postgresql import (
    decode,
    finish,
    publish,
    read,
)
from tools.verification.gamalytic_target_postgresql import (
    CONSERVATION,
    binding,
    build,
    bytea,
    reserve,
)


def expire_sql(phase: GamalyticPhaseBinding) -> str:
    return (
        "SELECT encode(gmi.expire_automatic_gamalytic_phase("
        f"'{phase.owner_user_id}','{phase.attempt_id}',"
        f"'{phase.execution_sha256}','{phase.preview.phase.phase}'),'hex')"
    )


def verify(proof: Proof) -> dict[str, object]:
    proof.check_container()
    install_commands(proof)
    proof.run(
        "expiry-definitions",
        sql.DDL
        + sql.READ
        + sql.EXPIRED_CAPTURE
        + sql.EXPIRED_INVENTORY
        + sql.EXPIRED_BIND
        + sql.PUBLISH
        + sql.EXPIRE
        + sql.UNSTARTED,
        role="postgres",
    )
    proof.run(
        "expiry-private-ownership",
        ";".join(
            (
                *sql.security_statements(),
                *(
                    f"ALTER FUNCTION gmi.{s} OWNER TO gmi_auth_function_owner"
                    for s in sql.FUNCTION_SIGNATURES
                ),
                f"INSERT INTO gmi.users VALUES('{identity(4)}')",
            )
        ),
        role="postgres",
    )
    allowance = proof.configure(1, True, 20)
    now = datetime.now(UTC)
    saved, comparison, comparisons = fixture(2, now - timedelta(seconds=350), allowance)
    target = build(comparison.current_policy, now - timedelta(seconds=80), 1)
    absent = build(comparison.current_policy, now - timedelta(seconds=80), 3)
    legacy = build(
        comparison.current_policy, now - timedelta(seconds=80), 4, empty=True
    )
    seed_saved(proof, saved, comparison)
    for case in (target, absent, legacy):
        seed(proof, case)
    # Synthetic lease fixture; original phase/product clocks are never changed.
    proof.run(
        "fixture-current-leases",
        "UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()+interval '180 seconds'",
        role="postgres",
    )
    target_phase = binding(target, target.execution.created_at)
    absent_phase = binding(absent, absent.execution.created_at)
    legacy_phase = binding(legacy, legacy.execution.created_at)
    reserved = record_call(
        proof,
        "expiry-reserve-unused",
        target,
        reserve(target, target_phase.model_dump(mode="json")),
    )
    proof.run(
        "expiry-bind-no-call",
        context(absent)
        + f"SELECT gmi.bind_automatic_gamalytic_target('{absent.context.owner_user_id}','{absent.context.attempt_id}',{bytea(absent_phase.model_dump(mode='json'))})",
        owner=3,
    )
    proof.run(
        "legacy-bind",
        context(legacy) + reserve(legacy, legacy_phase.model_dump(mode="json")),
        owner=4,
    )
    old = GamalyticPhaseResult(
        binding=legacy_phase, records=(), completed_at=datetime.now(UTC)
    )
    old_bytes = proof.run(
        "legacy-v1-seal",
        context(legacy) + publish(old.model_dump(mode="json")),
        owner=4,
    )
    assert decode(old_bytes) == old
    records = [
        record_call(
            proof,
            "expiry-comparison-reserve",
            comparison,
            reserve_sql(
                comparison, comparisons.model_dump(mode="json"), str(call.operation_id)
            ),
        )
        for call in comparisons.calls[:2]
    ]
    assert len(comparisons.calls) == 3
    records[0] = finish(proof, comparison, records[0], turn_id=901, mode="success")
    turn = source_turn(proof, records[1], 902)
    records[1] = record_call(
        proof,
        "expiry-unknown-dispatch",
        comparison,
        turn + command(records[1], "dispatch"),
    )
    early = dict(
        version="gamalytic-phase-result-v3",
        binding=absent_phase.model_dump(mode="json"),
        records=[],
        completed_at=absent_phase.preview.phase.deadline_at.isoformat().replace(
            "+00:00", "Z"
        ),
    )
    proof.run(
        "expiry-cannot-run-early",
        context(absent) + publish(early),
        owner=3,
        error="P0001",
    )
    deadline = max(
        v.preview.phase.deadline_at for v in (target_phase, absent_phase, comparisons)
    )
    limit = monotonic() + 95
    print(
        "Registered real journals; waiting for original source-phase deadlines.",
        flush=True,
    )
    while datetime.now(UTC) <= deadline:
        if monotonic() >= limit:
            raise TimeoutError(
                "Natural phase expiry did not occur within the bounded proof."
            )
        sleep(min(5.0, max(0.01, (deadline - datetime.now(UTC)).total_seconds())))
    proof.run("actual-expired-clock", "SELECT clock_timestamp()", role="postgres")
    stamp = datetime.now(UTC)
    absent_result = GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=absent_phase,
        records=(),
        completed_at=stamp,
    )
    incomplete = dict(
        version="gamalytic-phase-result-v3",
        binding=target_phase.model_dump(mode="json"),
        records=[],
        completed_at=stamp.isoformat().replace("+00:00", "Z"),
    )
    proof.run(
        "reserved-not-silently-omitted",
        context(target) + publish(incomplete),
        owner=1,
        error="P0001",
    )
    proof.run(
        "expired-cannot-dispatch",
        context(target) + command(reserved, "dispatch"),
        owner=1,
        error="P0001",
    )
    target_result = decode(
        proof.run(
            "expired-unused-atomic-closure",
            context(target) + expire_sql(target_phase),
            owner=1,
        )
    )
    released = target_result.records[0]
    assert released.receipt.state == released.allowance.state == "released"
    assert released.receipt.dispatched_request_units == 0
    mixed = GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=comparisons,
        records=tuple(records),
        completed_at=datetime.now(UTC),
    )
    proof.run(
        "expired-same-claim-cannot-omit-unknown",
        context(comparison) + publish(mixed.model_dump(mode="json")),
        owner=2,
        error="P0001",
    )
    proof.run(
        "fixture-new-claim",
        f"UPDATE gmi.product_jobs SET worker_id='{identity(501)}',fence=2,revision=revision+1,claimed_at=clock_timestamp() WHERE owner_user_id='{identity(2)}'",
        role="postgres",
    )
    recovered = (
        context(comparison)
        + f"SET LOCAL app.product_job_worker='{identity(501)}';SET LOCAL app.product_job_fence='2';"
    )
    mixed = decode(
        proof.run(
            "expired-recovered-atomic-closure",
            recovered + expire_sql(comparisons),
            owner=2,
        )
    )
    return verify_publication(
        proof,
        target_result,
        mixed,
        absent_result,
        old_bytes,
        context(target),
        recovered,
        context(absent),
    )


def verify_publication(
    proof: Proof,
    target_result: GamalyticPhaseResult,
    mixed: GamalyticPhaseResult,
    absent_result: GamalyticPhaseResult,
    old_bytes: str,
    target_context: str,
    recovered: str,
    absent_context: str,
) -> dict[str, object]:
    """Verify saved journals without reseeding or repeating source operations."""
    absent_phase = absent_result.binding
    comparisons = mixed.binding
    legacy_phase = decode(old_bytes).binding
    before = proof.run("expiry-journals-before", audit_query(), role="postgres")
    parents = proof.run("expiry-parents-before", CONSERVATION, role="postgres")
    valid = absent_result.model_dump(mode="json")
    for label, setup in (
        ("wrong-worker", f"SET LOCAL app.product_job_worker='{identity(999)}';"),
        ("wrong-fence", "SET LOCAL app.product_job_fence='9';"),
        ("wrong-session", f"SET LOCAL app.password_session_id='{identity(999)}';"),
        ("fee-stop", "SET LOCAL test.fees='deny';"),
        ("authentication-stop", "SET LOCAL test.authentication='deny';"),
        (
            "disabled-policy",
            "SET LOCAL ROLE postgres;UPDATE gmi.uniform_research_control SET enabled=false;SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "disabled-source",
            "SET LOCAL ROLE postgres;UPDATE gmi.gamalytic_allowance_control SET revision=NULL;SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "cancelled",
            f"SET LOCAL ROLE postgres;UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE owner_user_id='{identity(3)}';SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "expired-lease",
            f"SET LOCAL ROLE postgres;UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE owner_user_id='{identity(3)}';SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "product-expired",
            f"SET LOCAL ROLE postgres;UPDATE gmi.product_jobs SET execution_seconds=1,execution_deadline=execution_started_at+interval '1 second' WHERE owner_user_id='{identity(3)}';SET LOCAL ROLE gmi_auth_function_owner;",
        ),
    ):
        proof.run(
            "expiry-" + label,
            absent_context + setup + publish(valid),
            owner=3,
            error="P0001",
        )
        proof.run(
            "expiry-command-" + label,
            absent_context + setup + expire_sql(absent_phase),
            owner=3,
            error="P0001",
        )
    proof.run(
        "expiry-foreign-owner",
        absent_context + publish(valid),
        owner=1,
        error="P0001",
    )
    for signature, args in (
        (
            sql.EXPIRED_CAPTURE_SIGNATURE.split("(")[0],
            f"'{absent_phase.owner_user_id}','{absent_phase.attempt_id}','{absent_phase.execution_sha256}','commercial_target'",
        ),
        (
            sql.EXPIRED_BIND_SIGNATURE.split("(")[0],
            f"'{absent_phase.owner_user_id}','{absent_phase.attempt_id}',{bytea(absent_phase.model_dump(mode='json'))}",
        ),
    ):
        proof.run(
            "expiry-helper-private",
            absent_context + f"SELECT gmi.{signature}({args})",
            owner=3,
            role="gmi_authenticated_runtime",
            error="42501",
        )
    for label in (
        "omit-valid",
        "omit-unknown",
        "invent-zero",
        "reorder",
        "wrong-binding",
        "early-time",
        "old-version",
    ):
        changed = deepcopy(mixed.model_dump(mode="json"))
        if label == "omit-valid":
            changed["records"].pop(0)
        elif label == "omit-unknown":
            changed["records"].pop()
        elif label == "invent-zero":
            changed["records"][1]["receipt"]["spent_usd_nano"] = 0
        elif label == "reorder":
            changed["records"].reverse()
        elif label == "wrong-binding":
            changed["binding"]["preview"]["operation_id"] = identity(999)
        elif label == "early-time":
            changed["completed_at"] = (
                comparisons.preview.phase.started_at.isoformat().replace("+00:00", "Z")
            )
        else:
            changed["version"] = "gamalytic-phase-result-v2"
        proof.run(
            "expiry-" + label, recovered + publish(changed), owner=2, error="P0001"
        )
    for result, setup, owner in (
        (target_result, target_context, 1),
        (mixed, recovered, 2),
        (absent_result, absent_context, 3),
    ):
        raw = proof.run(
            "expiry-publish",
            setup + publish(result.model_dump(mode="json")),
            owner=owner,
        )
        assert decode(raw) == result
        assert (
            proof.run(
                "expiry-command-exact-replay",
                setup + expire_sql(result.binding),
                owner=owner,
            )
            == raw
        )
        assert (
            proof.run(
                "expiry-exact-replay",
                setup + publish(result.model_dump(mode="json")),
                owner=owner,
            )
            == raw
        )
        assert (
            decode(
                proof.run("expiry-independent-read", read(result.binding), owner=owner)
            )
            == result
        )
    assert proof.run("expiry-journals-after", audit_query(), role="postgres") == before
    assert proof.run("expiry-parents-after", CONSERVATION, role="postgres") == parents
    assert (
        proof.run("legacy-unchanged-after-expiry", read(legacy_phase), owner=4)
        == old_bytes
    )
    independent = json.loads(
        proof.run(
            "expiry-independent-outcomes",
            """SELECT jsonb_agg(jsonb_build_object('owner',owner_user_id,'phase',phase,
        'registered_at',registered_at,'published_at',published_at,
        'deadline',binding#>'{preview,phase,deadline_at}',
        'sha256',result_sha256,'actual_sha256',encode(sha256(result_content),'hex'),
        'result',convert_from(result_content,'UTF8')::jsonb) ORDER BY owner_user_id)
        FROM gmi.gamalytic_collection_phases""",
            role="postgres",
        )
    )
    for row in independent:
        assert row["sha256"] == row["actual_sha256"]
    assert len(independent) == 4
    assert mixed.records[0].snapshot is not None
    assert mixed.records[1].receipt.spent_usd_nano is None
    assert mixed.records[1].allowance.state == "dispatched"
    return dict(
        status="passed",
        operations=len(proof.calls),
        expected_rejections=sum(c["expected_error"] is not None for c in proof.calls),
        natural_source_expiry=True,
        original_clocks_unchanged=True,
        valid_evidence_and_unknown_journal_retained=True,
        absent_call_not_reserved=True,
        parents_and_accounting_unchanged_by_seal=True,
        atomic_reserved_release_and_unknown_preservation=True,
        expiry_command_current_guards_and_immutable_replay=True,
        outcomes=independent,
        synthetic_prerequisites=[
            "password",
            "fee-guard",
            "B-parent-rows",
            "claim-transition",
            "lease-fixture",
        ],
        worker_continuation_or_full_migration_or_unregistered_expiry=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(
        json.dumps({"summary": result, "calls": proof.calls}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({k: v for k, v in result.items() if k != "outcomes"}))


if __name__ == "__main__":
    main()
