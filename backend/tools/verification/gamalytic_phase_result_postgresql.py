"""Independent commercial phase seal proof in a task-owned networkless database.

Uses actual current guards, source journal and allowance transitions. Password,
fee prerequisite and B-parent rows remain synthetic; no provider or runtime grant.
"""

# Fixed synthetic SQL; this harness never reads production input.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.sources.gamalytic_detail import project_gamalytic_detail
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as sql
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded, identity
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
from tools.verification.gamalytic_target_postgresql import (
    CONSERVATION,
    binding,
    build,
    bytea,
    reserve,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs


def publish(value: dict[str, Any]) -> str:
    bound = value["binding"]
    return (
        f"SELECT encode(gmi.publish_automatic_gamalytic_phase("
        f"'{bound['owner_user_id']}','{bound['attempt_id']}',{bytea(value)}),'hex')"
    )


def read(value: GamalyticPhaseBinding) -> str:
    return (
        f"SELECT encode(gmi.read_gamalytic_phase_result_internal("
        f"'{value.owner_user_id}','{value.attempt_id}',"
        f"'{value.preview.phase.phase}','{value.sha256}'),'hex')"
    )


def decode(value: str) -> GamalyticPhaseResult:
    return GamalyticPhaseResult.model_validate_json(bytes.fromhex(value))


def finish(
    proof: Proof,
    case: Inputs,
    record: GamalyticCollectionRecord,
    *,
    turn_id: int,
    mode: str,
) -> GamalyticCollectionRecord:
    if mode == "release":
        return record_call(
            proof,
            "unused-wait-release",
            case,
            command(record, "release", {"reason": "source_wait_expired"}),
        )
    turn = source_turn(proof, record, turn_id)
    record = record_call(proof, "dispatch", case, turn + command(record, "dispatch"))
    payload = encoded(
        {
            "steamId": str(record.binding.request.steam_app_id),
            "itemType": "game",
            "name": "Synthetic commercial detail",
            "description": "A bounded synthetic description.",
            "owners": 12,
        }
    ).encode()
    projected = project_gamalytic_detail(
        payload, record.binding.request, retrieved_at=datetime.now(UTC)
    )
    record = record_call(
        proof,
        "observe",
        case,
        command(
            record,
            "observe",
            dict(
                status_code=503 if mode == "failure" else 200,
                received_bytes=len(payload),
                body_complete=True,
                elapsed_ms=12,
            ),
        ),
    )
    return record_call(
        proof,
        "close-call",
        case,
        command(record, "fail", {"reason": "gamalytic_upstream"})
        if mode == "failure"
        else command(record, "publish", projected.model_dump(mode="json")),
    )


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install_commands(proof)
    proof.run(
        "seal-definitions",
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
    ownership = list(sql.security_statements())
    ownership.extend(
        f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner"
        for signature in sql.FUNCTION_SIGNATURES
    )
    proof.run("seal-ownership", ";".join(ownership), role="postgres")
    allowance = proof.configure(1, True, 20)
    now = datetime.now(UTC) - timedelta(seconds=35)
    saved, comparison, comparisons = fixture(2, now, allowance)
    target = build(comparison.current_policy, now, 1)
    empty = build(comparison.current_policy, now, 3, empty=True)
    seed(proof, target)
    seed(proof, empty)
    seed_saved(proof, saved, comparison)
    parents = proof.run("independent-parents-before", CONSERVATION, role="postgres")
    target_phase, empty_phase = binding(target, now), binding(empty, now)
    target_record = record_call(
        proof,
        "reserve-target",
        target,
        reserve(target, target_phase.model_dump(mode="json")),
    )
    records = [
        record_call(
            proof,
            "reserve-comparison",
            comparison,
            reserve_sql(
                comparison, comparisons.model_dump(mode="json"), str(call.operation_id)
            ),
        )
        for call in comparisons.calls
    ]
    proof.run(
        "register-zero-call",
        context(empty) + reserve(empty, empty_phase.model_dump(mode="json")),
        owner=3,
    )
    assert proof.run("unsealed-is-null", read(target_phase), owner=1) == ""
    pending = dict(
        version="gamalytic-phase-result-v1",
        binding=target_phase.model_dump(mode="json"),
        records=[],
        completed_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    )
    proof.run(
        "unfinished-not-omitted",
        context(target) + publish(pending),
        owner=1,
        error="P0001",
    )
    target_record = finish(proof, target, target_record, turn_id=801, mode="success")
    for index, mode in enumerate(("success", "failure", "release")):
        records[index] = finish(
            proof, comparison, records[index], turn_id=810 + index, mode=mode
        )
    completed = datetime.now(UTC)
    results = (
        GamalyticPhaseResult(
            binding=target_phase, records=(target_record,), completed_at=completed
        ),
        GamalyticPhaseResult(
            binding=comparisons, records=tuple(records), completed_at=completed
        ),
        GamalyticPhaseResult(binding=empty_phase, records=(), completed_at=completed),
    )
    conserved = proof.run("journals-before-publication", audit_query(), role="postgres")
    target_data, comparison_data, empty_data = (
        v.model_dump(mode="json") for v in results
    )
    for name, setup in (
        ("wrong-worker", f"SET LOCAL app.product_job_worker='{identity(999)}';"),
        ("wrong-fence", "SET LOCAL app.product_job_fence='999';"),
        ("wrong-session", f"SET LOCAL app.password_session_id='{identity(999)}';"),
        ("fee-stop", "SET LOCAL test.fees='deny';"),
        ("authentication-stop", "SET LOCAL test.authentication='deny';"),
    ):
        proof.run(
            name, context(target) + setup + publish(target_data), owner=1, error="P0001"
        )
    proof.run(
        "foreign-owner", context(target) + publish(target_data), owner=2, error="P0001"
    )
    for mutation in (
        "missing",
        "repeat",
        "order",
        "value",
        "outcome",
        "computed",
        "future",
    ):
        changed = deepcopy(comparison_data)
        if mutation == "missing":
            changed["records"].pop()
        elif mutation == "repeat":
            changed["records"][1] = changed["records"][0]
        elif mutation == "order":
            changed["records"].reverse()
        elif mutation == "value":
            changed["records"][0]["snapshot"]["estimates"][0]["value"] = "13"
        elif mutation == "outcome":
            changed["records"][1]["receipt"]["outcome"]["reason"] = (
                "gamalytic_unavailable"
            )
        elif mutation == "computed":
            changed["snapshots"] = []
        else:
            changed["completed_at"] = (
                (completed + timedelta(days=1)).isoformat().replace("+00:00", "Z")
            )
        proof.run(
            mutation, context(comparison) + publish(changed), owner=2, error="P0001"
        )
    proof.run(
        "ungranted-publication",
        context(target) + publish(target_data),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "ungranted-read",
        read(target_phase),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    # Identical concurrent publication is idempotent, not an extra call or count.
    with ThreadPoolExecutor(max_workers=2) as pool:
        outputs = list(
            pool.map(
                lambda _: proof.run(
                    "concurrent-exact-seal",
                    context(target) + publish(target_data),
                    owner=1,
                ),
                range(2),
            )
        )
    assert outputs[0] == outputs[1]
    assert decode(outputs[0]) == results[0]
    for case, value in ((comparison, results[1]), (empty, results[2])):
        returned = proof.run(
            "publish-terminal-phase",
            context(case) + publish(value.model_dump(mode="json")),
            owner=case.execution.owner_user_id.int,
        )
        assert decode(returned) == value
        assert sha256(bytes.fromhex(returned)).hexdigest() == value.sha256

    changed = deepcopy(target_data)
    changed["completed_at"] = (
        (completed - timedelta(microseconds=1)).isoformat().replace("+00:00", "Z")
    )
    proof.run(
        "cannot-rewrite-seal",
        context(target) + publish(changed),
        owner=1,
        error="immutable",
    )
    for value in results:
        assert (
            decode(
                proof.run(
                    "independent-result-read",
                    read(value.binding),
                    owner=value.binding.owner_user_id.int,
                )
            )
            == value
        )
    proof.run("foreign-result-read", read(target_phase), owner=2, error="P0001")
    proof.run(
        "bad-seal-hash",
        "UPDATE gmi.gamalytic_collection_phases SET result_sha256=repeat('0',64) WHERE owner_user_id='"
        + identity(1)
        + "'",
        role="postgres",
        error="23514",
    )
    summary = independent_readback(proof, results, parents, conserved)
    recovery_case = build(comparison.current_policy, datetime.now(UTC), 4)
    summary["unknown_takeover"] = verify_unknown_takeover(proof, recovery_case)
    summary["operations"] = len(proof.calls)
    summary["expected_rejections"] = sum(
        call["expected_error"] is not None for call in proof.calls
    )
    return summary


def verify_unknown_takeover(proof: Proof, case: Inputs) -> dict[str, Any]:
    """A new fixture claimant may omit, never settle or resend, an unknown call."""
    owner = case.execution.owner_user_id.int
    proof.run(
        "seed-recovery-owner",
        f"INSERT INTO gmi.users VALUES('{identity(owner)}')",
        role="postgres",
    )
    seed(proof, case)
    phase = binding(case, case.execution.created_at)
    record = record_call(
        proof, "recovery-reserve", case, reserve(case, phase.model_dump(mode="json"))
    )
    turn = source_turn(proof, record, 850)
    record = record_call(
        proof, "recovery-dispatch", case, turn + command(record, "dispatch")
    )
    result = GamalyticPhaseResult(
        version="gamalytic-phase-result-v2",
        binding=phase,
        records=(record,),
        completed_at=datetime.now(UTC),
    )
    value = result.model_dump(mode="json")
    proof.run(
        "same-claim-cannot-omit",
        context(case) + publish(value),
        owner=owner,
        error="P0001",
    )
    proof.run(
        "seed-new-claim",
        f"""UPDATE gmi.product_jobs SET worker_id='{identity(501)}',
        fence=fence+1,revision=revision+1,claimed_at=clock_timestamp(),
        lease_expires_at=clock_timestamp()+interval '120 seconds'
        WHERE owner_user_id='{identity(owner)}'""",
        role="postgres",
    )
    recovered = (
        context(case)
        + f"SET LOCAL app.product_job_worker='{identity(501)}';"
        + "SET LOCAL app.product_job_fence='2';"
    )
    conserved = proof.run("unknown-journal-before", audit_query(), role="postgres")
    parents = proof.run("unknown-parents-before", CONSERVATION, role="postgres")
    for label, setup in (
        ("old-worker", context(case)),
        ("wrong-fence", recovered + "SET LOCAL app.product_job_fence='3';"),
        ("fee-stop", recovered + "SET LOCAL test.fees='deny';"),
        ("authentication-stop", recovered + "SET LOCAL test.authentication='deny';"),
        (
            "wrong-session",
            recovered + f"SET LOCAL app.password_session_id='{identity(999)}';",
        ),
        (
            "cancelled",
            recovered
            + "SET LOCAL ROLE postgres;"
            + f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE owner_user_id='{identity(owner)}';"
            + "SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "expired-lease",
            recovered
            + "SET LOCAL ROLE postgres;"
            + f"UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE owner_user_id='{identity(owner)}';"
            + "SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "not-before-claim",
            recovered
            + "SET LOCAL ROLE postgres;"
            + f"UPDATE gmi.product_jobs SET claimed_at='{record.receipt.updated_at.isoformat()}' WHERE owner_user_id='{identity(owner)}';"
            + "SET LOCAL ROLE gmi_auth_function_owner;",
        ),
    ):
        proof.run(
            "unknown-" + label, setup + publish(value), owner=owner, error="P0001"
        )
    for mutation in ("v1", "missing", "invented-zero", "invented-settlement"):
        changed = deepcopy(value)
        if mutation == "v1":
            changed["version"] = "gamalytic-phase-result-v1"
        elif mutation == "missing":
            changed["records"][0]["receipt"].pop("spent_usd_nano")
        elif mutation == "invented-zero":
            changed["records"][0]["receipt"]["spent_usd_nano"] = 0
        else:
            changed["records"][0]["receipt"]["state"] = "settled"
        proof.run(
            "unknown-" + mutation,
            recovered + publish(changed),
            owner=owner,
            error="P0001",
        )
    proof.run(
        "unknown-foreign-owner", recovered + publish(value), owner=1, error="P0001"
    )
    proof.run(
        "unknown-runtime-ungranted",
        recovered + publish(value),
        owner=owner,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    raw = proof.run("unknown-seal", recovered + publish(value), owner=owner)
    assert decode(raw) == result
    assert (
        proof.run("unknown-seal-replay", recovered + publish(value), owner=owner) == raw
    )
    assert (
        decode(proof.run("unknown-independent-read", read(phase), owner=owner))
        == result
    )
    assert (
        proof.run("unknown-journal-after", audit_query(), role="postgres") == conserved
    )
    assert proof.run("unknown-parents-after", CONSERVATION, role="postgres") == parents
    proof.run(
        "unknown-no-redispatch",
        recovered + turn + command(record, "dispatch"),
        owner=owner,
        error="P0001",
    )
    # A late response can record facts against the original request. It cannot
    # overwrite this saved omission, grant the old worker execution or refund quota.
    late = record_call(
        proof,
        "unknown-late-observation",
        case,
        command(
            record,
            "observe",
            dict(
                status_code=403,
                received_bytes=0,
                body_complete=True,
                elapsed_ms=10,
            ),
        ),
    )
    assert late.receipt.state == "returned"
    assert late.receipt.spent_usd_nano is None
    assert late.allowance.state == "finished"
    assert late.allowance.occupies(datetime.now(UTC))
    proof.run(
        "returned-permission-not-omitted",
        recovered + publish(value),
        owner=owner,
        error="P0001",
    )
    assert (
        decode(proof.run("immutable-unknown-read", read(phase), owner=owner)) == result
    )
    assert result.records[0].receipt.spent_usd_nano is None
    return dict(
        status="passed",
        result_sha256=result.sha256,
        unknown_spent_usd_nano=None,
        allowance_consumed=True,
        journals_and_parents_unchanged_by_seal=True,
        late_observation_does_not_rewrite_saved_evidence=True,
        synthetic_claim_transition=True,
        actual_process_takeover=False,
    )


def independent_readback(
    proof: Proof,
    results: tuple[GamalyticPhaseResult, ...],
    parents: str,
    conserved: str,
) -> dict[str, Any]:
    target_phase = results[0].binding
    # Historical read does not require a still-active job; authorization to
    # display/export must separately be checked by the owning report service.
    historical = proof.run(
        "read-after-execution-ended",
        "SAVEPOINT original; SET LOCAL ROLE postgres;"
        "UPDATE gmi.product_jobs SET closed_at=clock_timestamp(),state='failed',"
        "worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL,"
        "command_content=NULL,quote_content=NULL,credential_digest=NULL;"
        "SET LOCAL ROLE gmi_auth_function_owner;"
        + read(target_phase)
        + "; ROLLBACK TO original",
        owner=1,
    )
    assert decode(historical) == results[0]
    assert (
        proof.run("independent-parents-after", CONSERVATION, role="postgres") == parents
    )
    assert (
        proof.run("independent-journals-after", audit_query(), role="postgres")
        == conserved
    )
    seals = json.loads(
        proof.run(
            "independent-seals",
            """SELECT jsonb_agg(jsonb_build_object(
            'owner',owner_user_id,'phase',phase,'binding_sha256',sha256,
            'result_sha256',result_sha256,'actual_sha256',encode(sha256(result_content),'hex'),
            'published_at',published_at,'bytes',octet_length(result_content))
            ORDER BY owner_user_id,phase) FROM gmi.gamalytic_collection_phases""",
            role="postgres",
        )
    )
    assert len(seals) == 3
    for row, value in zip(seals, results, strict=True):
        assert row["owner"] == str(value.binding.owner_user_id)
        assert row["binding_sha256"] == value.binding.sha256
        assert row["actual_sha256"] == row["result_sha256"] == value.sha256
        assert row["published_at"] and 0 < row["bytes"] <= 524288
    catalog: dict[str, Any] = {}
    for signature, definition, tag, definer in (
        (sql.READ_SIGNATURE, sql.READ, "$gamalytic_result_read$", False),
        (sql.PUBLISH_SIGNATURE, sql.PUBLISH, "$gamalytic_result_publish$", True),
    ):
        observed = json.loads(
            proof.run(
                "independent-function-readback",
                f"""SELECT jsonb_build_object(
                'body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
                'definer',prosecdef,'owner',pg_get_userbyid(proowner),'config',proconfig,
                'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
                'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
                FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure""",
                role="postgres",
            )
        )
        assert observed == dict(
            body_sha256=sha256(definition.split(tag)[1].encode()).hexdigest(),
            definer=definer,
            owner="gmi_auth_function_owner",
            config=["search_path=pg_catalog, gmi, pg_temp"],
            runtime_execute=False,
            public_execute=False,
        )
        catalog[signature] = observed
    return dict(
        status="passed",
        operations=len(proof.calls),
        expected_rejections=sum(c["expected_error"] is not None for c in proof.calls),
        seals=seals,
        catalog=catalog,
        parent_and_fee_and_journal_conservation=True,
        synthetic_prerequisites=[
            "password",
            "fee-guard",
            "B-parent-rows",
            "source-turn-rows",
        ],
        checkpoint_handoff_or_full_migration_or_live_acceptance=False,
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
    print(json.dumps(result))


if __name__ == "__main__":
    main()
