"""Expired untouched inventory proof with real PostgreSQL guards and no network.

Synthetic password/fee prerequisites and saved B fixtures are explicit. This
does not prove full migration, worker reauthentication or whole-product progress.
"""

# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as sql
from game_market_intel.storage.postgresql.product_job_commercial_resume import READY
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_comparison_owned_postgresql import fixture, seed_saved
from tools.verification.gamalytic_current_call_postgresql import (
    audit_query,
    install_commands,
)
from tools.verification.gamalytic_expiry_postgresql import expire_sql
from tools.verification.gamalytic_input_postgresql import context, seed
from tools.verification.gamalytic_phase_result_postgresql import decode, read
from tools.verification.gamalytic_target_postgresql import (
    CONSERVATION,
    binding,
    build,
    bytea,
    reserve,
)


def seal(phase: GamalyticPhaseBinding) -> str:
    return (
        "SELECT encode(gmi.seal_unstarted_gamalytic_phase("
        f"'{phase.owner_user_id}','{phase.attempt_id}',"
        f"{bytea(phase.model_dump(mode='json'))}),'hex')"
    )


def verify(proof: Proof) -> dict[str, object]:
    proof.check_container()
    install_commands(proof)
    proof.run(
        "unstarted-definitions",
        sql.DDL
        + sql.READ
        + sql.EXPIRED_CAPTURE
        + sql.EXPIRED_INVENTORY
        + sql.EXPIRED_BIND
        + sql.PUBLISH
        + sql.EXPIRE
        + READY
        + sql.UNSTARTED,
        role="postgres",
    )
    proof.run(
        "unstarted-ownership",
        ";".join(
            (
                *sql.security_statements(),
                *(
                    f"ALTER FUNCTION gmi.{s} OWNER TO gmi_auth_function_owner"
                    for s in sql.FUNCTION_SIGNATURES
                ),
                "ALTER FUNCTION gmi.product_job_commercial_calls_ready(gmi.product_jobs,jsonb) OWNER TO gmi_auth_function_owner",
                "REVOKE ALL ON FUNCTION gmi.product_job_commercial_calls_ready(gmi.product_jobs,jsonb) FROM PUBLIC,gmi_authenticated_runtime",
                *(
                    f"GRANT EXECUTE ON FUNCTION gmi.{s} TO gmi_authenticated_runtime"
                    for s in (
                        sql.EXPIRED_CAPTURE_SIGNATURE,
                        sql.UNSTARTED_SIGNATURE,
                        sql.EXPIRE_SIGNATURE,
                    )
                ),
            )
        ),
        role="postgres",
    )
    policy_hash = proof.configure(1, True, 20)
    saved, comparison, comparisons = fixture(
        2, datetime.now(UTC) - timedelta(seconds=500), policy_hash
    )
    target = build(
        comparison.current_policy, datetime.now(UTC) - timedelta(seconds=160), 1
    )
    seed_saved(proof, saved, comparison)
    seed(proof, target)
    target_phase = binding(target, target.execution.created_at)
    assert datetime.now(UTC) >= comparisons.preview.phase.deadline_at
    proof.run(
        "synthetic-current-leases",
        "UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()+interval '180 seconds'",
        role="postgres",
    )
    parents = proof.run("unstarted-parents-before", CONSERVATION, role="postgres")
    journals = proof.run("unstarted-journals-before", audit_query(), role="postgres")
    for value, phase in ((target, target_phase), (comparison, comparisons)):
        owner = phase.owner_user_id.int
        original = phase.preview.phase
        assert (
            proof.run(
                "explicit-unregistered-absence",
                context(value) + expire_sql(phase),
                owner=owner,
            )
            == ""
        )
        for label, changed in (
            ("worker", f"SET LOCAL app.product_job_worker='{identity(999)}';"),
            ("fence", "SET LOCAL app.product_job_fence='99';"),
            ("session", f"SET LOCAL app.password_session_id='{identity(999)}';"),
            ("authentication", "SET LOCAL test.authentication='deny';"),
            ("fees", "SET LOCAL test.fees='deny';"),
            (
                "cancelled",
                f"SET LOCAL ROLE postgres;UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE owner_user_id='{phase.owner_user_id}';SET LOCAL ROLE gmi_auth_function_owner;",
            ),
            (
                "lease",
                f"SET LOCAL ROLE postgres;UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE owner_user_id='{phase.owner_user_id}';SET LOCAL ROLE gmi_auth_function_owner;",
            ),
            (
                "policy",
                "SET LOCAL ROLE postgres;UPDATE gmi.uniform_research_control SET enabled=false;SET LOCAL ROLE gmi_auth_function_owner;",
            ),
            (
                "source",
                "SET LOCAL ROLE postgres;UPDATE gmi.gamalytic_allowance_control SET revision=NULL;SET LOCAL ROLE gmi_auth_function_owner;",
            ),
        ):
            proof.run(
                "unstarted-reject-" + label,
                context(value) + changed + seal(phase),
                owner=owner,
                error="P0001",
            )
        proof.run(
            "unstarted-owner-isolation",
            context(value) + seal(phase),
            owner=3 - owner,
            error="P0001",
        )
        proof.run(
            "unstarted-private-guard",
            context(value)
            + f"SELECT gmi.require_expired_gamalytic_inventory('{phase.owner_user_id}','{phase.attempt_id}',{bytea(phase.model_dump(mode='json'))})",
            owner=owner,
            role="gmi_authenticated_runtime",
            error="42501",
        )
        # Fail after the real insert: the transaction must leave no phase row.
        proof.run(
            "unstarted-rollback",
            context(value) + seal(phase) + ";SELECT 1/0",
            owner=owner,
            error="22012",
        )
        assert (
            proof.run(
                "unstarted-still-absent",
                context(value) + expire_sql(phase),
                owner=owner,
            )
            == ""
        )
        before = datetime.now(UTC)
        raw = proof.run(
            "unstarted-runtime-seal",
            context(value) + seal(phase),
            owner=owner,
            role="gmi_authenticated_runtime",
        )
        result = decode(raw)
        assert result.binding == phase and result.binding.preview.phase == original
        assert result.version == "gamalytic-phase-result-v3" and result.records == ()
        assert before <= result.completed_at <= datetime.now(UTC)
        assert (
            proof.run(
                "unstarted-idempotent-replay", context(value) + seal(phase), owner=owner
            )
            == raw
        )
        assert (
            proof.run(
                "unstarted-expire-replay",
                context(value) + expire_sql(phase),
                owner=owner,
            )
            == raw
        )
        assert (
            decode(proof.run("unstarted-owned-read", read(phase), owner=owner))
            == result
        )
        if owner == 1:
            proof.run(
                "unstarted-not-dispatch-authority",
                context(value) + reserve(value, phase.model_dump(mode="json")),
                owner=owner,
                error="P0001",
            )
    independent = json.loads(
        proof.run(
            "unstarted-independent-readback",
            """SELECT jsonb_agg(jsonb_build_object(
            'owner',owner_user_id,'phase',phase,'registered_at',registered_at,'published_at',published_at,
            'deadline',binding#>>'{preview,phase,deadline_at}',
            'bytes_match',sha256=encode(sha256(content),'hex') AND result_sha256=encode(sha256(result_content),'hex'),
            'records',convert_from(result_content,'UTF8')::jsonb->'records',
            'completed',convert_from(result_content,'UTF8')::jsonb->>'completed_at'
        ) ORDER BY owner_user_id) FROM gmi.gamalytic_collection_phases""",
            role="postgres",
        )
    )
    assert len(independent) == 2
    for row in independent:
        assert row["bytes_match"] and row["records"] == []
        registered = datetime.fromisoformat(row["registered_at"])
        assert registered == datetime.fromisoformat(row["published_at"])
        assert registered == datetime.fromisoformat(row["completed"])
        assert registered >= datetime.fromisoformat(row["deadline"])
    assert (
        proof.run("unstarted-parents-after", CONSERVATION, role="postgres") == parents
    )
    assert (
        proof.run("unstarted-journals-after", audit_query(), role="postgres")
        == journals
    )
    return dict(
        status="passed",
        operations=len(proof.calls),
        expected_rejections=sum(c["expected_error"] is not None for c in proof.calls),
        actual_timestamp_atomic_seal=True,
        registered_clock_not_backdated=True,
        parents_fees_quota_unchanged=True,
        no_dispatch=True,
        immutable_replay=True,
        independent_readback=independent,
        full_migration_or_worker_resume=False,
    )


def verify_orphans(proof: Proof) -> dict[str, object]:
    """Rollback-only corrupt custody probes on an existing completed fixture."""
    proof.check_container()
    rows = json.loads(
        proof.run(
            "orphan-fixture-read",
            "SELECT jsonb_agg(jsonb_build_object('binding',p.binding,'deadline',j.session_deadline)) "
            "FROM gmi.gamalytic_collection_phases p JOIN gmi.product_jobs j "
            "ON j.owner_user_id=p.owner_user_id AND j.request_id=p.attempt_id",
            role="postgres",
        )
    )
    before = proof.run(
        "orphan-seals-before",
        "SELECT jsonb_agg(to_jsonb(p) ORDER BY owner_user_id) FROM gmi.gamalytic_collection_phases p",
        role="postgres",
    )
    for row in rows:
        phase = GamalyticPhaseBinding.model_validate_json(json.dumps(row["binding"]))
        call = phase.calls[0]
        setup = (
            f"SET LOCAL app.product_job_worker='{identity(500)}';"
            "SET LOCAL app.product_job_fence='1';"
            f"SET LOCAL app.password_session_id='{identity(400)}';"
            f"SET LOCAL app.password_credential_digest='{'73' * 32}';"
            "SET LOCAL app.password_policy_version='synthetic';"
            f"SET LOCAL app.password_deadline='{row['deadline']}';"
            "SET LOCAL ROLE postgres;"
            f"UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()+interval '120 seconds' WHERE owner_user_id='{phase.owner_user_id}';"
        )
        orphan = (
            f"DELETE FROM gmi.gamalytic_collection_phases WHERE owner_user_id='{phase.owner_user_id}';"
            "INSERT INTO gmi.gamalytic_allowance_requests("
            "operation_id,owner_user_id,attempt_id,binding_sha256,allowance_sha256,state,revision,created_at,updated_at)"
            f" VALUES('{call.operation_id}','{phase.owner_user_id}','{phase.attempt_id}',"
            f"'{call.sha256}','{call.supplier_allowance_sha256}','reserved',1,transaction_timestamp(),transaction_timestamp());"
        )
        for label, corruption, expected in (
            (
                "quota-without-phase",
                orphan,
                "Unregistered commercial phase has orphan journals.",
            ),
            (
                "late-unsealed",
                f"UPDATE gmi.gamalytic_collection_phases SET result_content=NULL,result_sha256=NULL,published_at=NULL WHERE owner_user_id='{phase.owner_user_id}';",
                "Late commercial custody has no empty expiry seal.",
            ),
        ):
            proof.run(
                label,
                setup
                + corruption
                + "SET LOCAL ROLE gmi_auth_function_owner;"
                + seal(phase),
                owner=phase.owner_user_id.int,
                error=expected,
            )
    assert (
        proof.run(
            "orphan-seals-after",
            "SELECT jsonb_agg(to_jsonb(p) ORDER BY owner_user_id) FROM gmi.gamalytic_collection_phases p",
            role="postgres",
        )
        == before
    )
    assert (
        proof.run(
            "orphan-quota-rollback",
            "SELECT count(*) FROM gmi.gamalytic_allowance_requests",
            role="postgres",
        )
        == "0"
    )
    return dict(status="passed", cases=len(rows) * 2, prior_seals_preserved=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__ + " Retains native evidence.")
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = {**verify(proof), "orphan_protection": verify_orphans(proof)}
    args.output.write_text(
        json.dumps(dict(summary=result, calls=proof.calls), indent=2), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "independent_readback"}))


if __name__ == "__main__":
    main()
