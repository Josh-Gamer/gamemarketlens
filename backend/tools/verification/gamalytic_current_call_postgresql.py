"""Networkless current-call/late-accounting proof, not runtime adoption.

Actual current input, binding, quota/journal and source-dispatch guards execute.
Password/daily-fee prerequisites, saved B rows and source-parent projection are
synthetic. Queue admission, migration, HTTP and production remain separate.
"""

# Reviewed synthetic SQL, never production inputs.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowancePolicy,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.sources.gamalytic_detail import project_gamalytic_detail
from game_market_intel.storage.postgresql import automatic_gamalytic_commands as sql
from game_market_intel.storage.postgresql import source_schedule_binding as schedule
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded, identity
from tools.verification.gamalytic_comparison_owned_postgresql import (
    fixture,
    install,
    reserve_sql,
    seed_saved,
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


def current(record: GamalyticCollectionRecord) -> str:
    call = record.binding
    return f"SELECT gmi.require_automatic_gamalytic_call('{call.owner_user_id}','{call.operation_id}','{call.sha256}')"


def command(
    record: GamalyticCollectionRecord,
    action: str,
    payload: dict[str, Any] | None = None,
) -> str:
    call = record.binding
    content = "NULL" if payload is None else bytea(payload)
    return f"SELECT gmi.automatic_gamalytic_collection_command('{call.owner_user_id}','{call.operation_id}','{call.sha256}',{record.revision},'{action}',{content})"


def record_call(
    proof: Proof, name: str, case: Inputs, statement: str
) -> GamalyticCollectionRecord:
    result = proof.run(
        name, context(case) + statement, owner=case.execution.owner_user_id.int
    )
    return GamalyticCollectionRecord.model_validate_json(result)


def source_turn(proof: Proof, record: GamalyticCollectionRecord, number: int) -> str:
    call = record.binding
    proof.run(
        "seed-source-turn",
        f"""
        INSERT INTO gmi.source_turns VALUES(
            '{identity(number)}','{call.owner_user_id}','{call.operation_id}','gamalytic','report','gamalytic-detail',
            '{identity(400)}',decode('{"73" * 32}','hex'),'synthetic','running',
            clock_timestamp()+interval '30 seconds','{call.deadline_at.isoformat()}')
        """,
        role="postgres",
    )
    return f"SET LOCAL app.source_turn_id='{identity(number)}';"


def install_commands(proof: Proof) -> None:
    install(proof)
    proof.run(
        "current-call-definitions",
        """
        CREATE TABLE gmi.source_turns(
            request_id uuid PRIMARY KEY, owner_user_id uuid, operation_id uuid,
            provider text, purpose text, step text, session_id uuid,
            credential_digest bytea, session_policy text, state text,
            lease_until timestamptz, parent_deadline timestamptz);
        CREATE FUNCTION gmi.source_parent_deadline(uuid,uuid,text)
        RETURNS timestamptz LANGUAGE sql SET search_path=pg_catalog,gmi,pg_temp AS
            'SELECT (binding->>''deadline_at'')::timestamptz FROM gmi.gamalytic_collection_records
            WHERE owner_user_id=$1 AND operation_id=$2 AND $3=''report''';
        """
        + schedule.DISPATCH
        + sql.REQUIRE
        + sql.COMMAND,
        role="postgres",
    )
    statements = [
        "GRANT SELECT,UPDATE ON gmi.source_turns TO gmi_auth_function_owner",
        "REVOKE ALL ON gmi.source_turns FROM PUBLIC",
    ]
    for signature in (
        *sql.FUNCTION_SIGNATURES,
        "source_dispatch_guard(uuid,uuid,text,text,text,boolean)",
        "source_parent_deadline(uuid,uuid,text)",
    ):
        statements += [
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
        ]
    proof.run("current-call-private-ownership", ";".join(statements), role="postgres")


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install_commands(proof)
    policy_hash = proof.configure(1, True, 20)
    now = datetime.now(UTC) - timedelta(seconds=35)
    saved, comparison, phase = fixture(2, now, policy_hash)
    target = build(comparison.current_policy, now, 1)
    seed(proof, target)
    seed_saved(proof, saved, comparison)
    before = json.loads(proof.run("parents-before", CONSERVATION, role="postgres"))
    target_phase = binding(target, now + timedelta(seconds=1))
    target_record = record_call(
        proof,
        "reserve-target",
        target,
        reserve(target, target_phase.model_dump(mode="json")),
    )
    records = [
        record_call(
            proof,
            f"reserve-comparison-{index}",
            comparison,
            reserve_sql(
                comparison, phase.model_dump(mode="json"), str(call.operation_id)
            ),
        )
        for index, call in enumerate(phase.calls)
    ]
    assert len(records) == 3
    for case, record in ((target, target_record), (comparison, records[0])):
        assert (
            proof.run(
                "current-exact-phase",
                context(case) + current(record),
                owner=case.execution.owner_user_id.int,
            )
            == "t"
        )
    no_mutation = proof.run("journal-before-negative", audit_query(), role="postgres")

    disabled = GamalyticAllowancePolicy(
        revision=2,
        enabled=False,
        request_limit=20,
        authorization_reference="synthetic-only-not-a-production-entitlement",
    )
    for label, setup in (
        ("wrong-worker", f"SET LOCAL app.product_job_worker='{identity(999)}';"),
        ("wrong-fence", "SET LOCAL app.product_job_fence='2';"),
        ("wrong-session", f"SET LOCAL app.password_session_id='{identity(999)}';"),
        ("authentication", "SET LOCAL test.authentication='deny';"),
        ("fees", "SET LOCAL test.fees='deny';"),
        (
            "cancelled",
            "SET LOCAL ROLE postgres;UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp();SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "lease-expired",
            "SET LOCAL ROLE postgres;UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second';SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "policy-disabled",
            "SET LOCAL ROLE postgres;UPDATE gmi.uniform_research_control SET enabled=false;SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "allowance-disabled",
            "SELECT gmi.configure_gamalytic_allowance(1,"
            + bytea(disabled.model_dump(mode="json"))
            + ");",
        ),
        (
            "saved-B-removed",
            "SET LOCAL ROLE postgres;DELETE FROM gmi.competition_collection_artifacts;SET LOCAL ROLE gmi_auth_function_owner;",
        ),
        (
            "phase-missing",
            "SET LOCAL ROLE postgres;DELETE FROM gmi.gamalytic_collection_phases;SET LOCAL ROLE gmi_auth_function_owner;",
        ),
    ):
        proof.run(
            label,
            context(comparison) + setup + current(records[0]),
            owner=2,
            error="P0001",
        )
    proof.run(
        "cross-owner", context(target) + current(records[0]), owner=1, error="P0001"
    )
    proof.run(
        "ungranted-runtime",
        context(comparison) + current(records[0]),
        owner=2,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "no-source-turn",
        context(target) + command(target_record, "dispatch"),
        owner=1,
        error="P0001",
    )
    turn = source_turn(proof, target_record, 701)
    for label, mutation in (
        ("other-provider", "provider='steam'"),
        ("other-operation", f"operation_id='{identity(999)}'"),
        ("other-step", "step='steam_store'"),
        ("source-expired", "lease_until=clock_timestamp()-interval '1 second'"),
        ("source-waiting", "state='waiting'"),
        ("source-session", f"session_id='{identity(999)}'"),
    ):
        proof.run(
            label,
            context(target)
            + turn
            + "SET LOCAL ROLE postgres;UPDATE gmi.source_turns SET "
            + mutation
            + ";SET LOCAL ROLE gmi_auth_function_owner;"
            + command(target_record, "dispatch"),
            owner=1,
            error="P0001",
        )
    assert (
        proof.run("journal-after-negative", audit_query(), role="postgres")
        == no_mutation
    )

    target_record = record_call(
        proof, "target-dispatch", target, turn + command(target_record, "dispatch")
    )
    assert target_record.receipt.state == "dispatched"
    proof.run(
        "no-duplicate-dispatch",
        context(target) + turn + command(target_record, "dispatch"),
        owner=1,
        error="P0001",
    )
    payload = encoded(
        {
            "steamId": str(target_record.binding.request.steam_app_id),
            "itemType": "game",
            "name": "Synthetic title",
            "description": "A synthetic source description.",
        }
    ).encode()
    snapshot = project_gamalytic_detail(
        payload, target_record.binding.request, retrieved_at=datetime.now(UTC)
    )
    observation = dict(
        status_code=200, received_bytes=len(payload), body_complete=True, elapsed_ms=12
    )
    target_record = record_call(
        proof, "target-observe", target, command(target_record, "observe", observation)
    )
    # Publication cannot use an old worker proof even with an acknowledged response.
    proof.run(
        "stale-publication",
        context(target)
        + "SET LOCAL app.product_job_fence='999';"
        + command(target_record, "publish", snapshot.model_dump(mode="json")),
        owner=1,
        error="P0001",
    )
    target_record = record_call(
        proof,
        "target-publish",
        target,
        command(target_record, "publish", snapshot.model_dump(mode="json")),
    )
    assert (
        target_record.snapshot == snapshot and target_record.receipt.state == "settled"
    )
    assert (
        proof.run(
            "current-after-publish", context(target) + current(target_record), owner=1
        )
        == "t"
    )
    proof.run(
        "no-duplicate-publication",
        context(target)
        + command(target_record, "publish", snapshot.model_dump(mode="json")),
        owner=1,
        error="P0001",
    )

    for index in (0, 1):
        turn = source_turn(proof, records[index], 710 + index)
        records[index] = record_call(
            proof,
            f"comparison-dispatch-{index}",
            comparison,
            turn + command(records[index], "dispatch"),
        )
    # Simulate actual worker replacement after both dispatch acknowledgements.
    proof.run(
        "replace-worker-fence",
        "UPDATE gmi.product_jobs SET fence=2 WHERE owner_user_id='" + identity(2) + "'",
        role="postgres",
    )
    proof.run(
        "replaced-worker-current",
        context(comparison) + current(records[0]),
        owner=2,
        error="P0001",
    )
    wrong_session = (
        context(comparison) + f"SET LOCAL app.password_session_id='{identity(999)}';"
    )
    failure = dict(
        status_code=503, received_bytes=10, body_complete=True, elapsed_ms=15
    )
    proof.run(
        "late-observation-wrong-session",
        wrong_session + command(records[0], "observe", failure),
        owner=2,
        error="P0001",
    )
    records[0] = record_call(
        proof,
        "late-observation-original-proof",
        comparison,
        command(records[0], "observe", failure),
    )
    records[0] = record_call(
        proof,
        "late-ordinary-source-failure",
        comparison,
        command(records[0], "fail", {"reason": "gamalytic_upstream"}),
    )
    assert records[0].receipt.state == "settled"
    # Original response-less dispatch remains unknown until its exact local
    # transport termination is acknowledged; it is never released as undispatched.
    proof.run(
        "unknown-cannot-release",
        context(comparison)
        + command(records[1], "release", {"reason": "source_wait_expired"}),
        owner=2,
        error="P0001",
    )
    unknown = json.loads(
        proof.run("independent-unknown-held", audit_query(), role="postgres")
    )
    records[1] = record_call(
        proof,
        "late-transport-termination",
        comparison,
        command(records[1], "transport_failed", {"reason": "gamalytic_timeout"}),
    )
    assert (
        records[1].receipt.outcome is not None
        and records[1].receipt.outcome.kind == "transport_failure"
    )
    records[2] = record_call(
        proof,
        "undispatched-release-after-fence-loss",
        comparison,
        command(records[2], "release", {"reason": "source_wait_expired"}),
    )
    assert records[2].receipt.state == "released"

    after = json.loads(proof.run("parents-after", CONSERVATION, role="postgres"))
    expected = deepcopy(before)
    for job in expected["jobs"]:
        if job["owner_user_id"] == identity(2):
            job["fence"] = 2
    assert after == expected
    audit = json.loads(
        proof.run("independent-final-journal", audit_query(), role="postgres")
    )
    all_records = (target_record, *records)
    for item in all_records:
        key = str(item.binding.operation_id)
        stored = next(row for row in audit["journal"] if row["operation_id"] == key)
        quota = next(row for row in audit["quota"] if row["operation_id"] == key)
        assert stored["receipt"] == json.loads(item.receipt.model_dump_json()) or (
            # PostgreSQL timestamps retain +00:00; model JSON uses equivalent Z.
            type(item.receipt).model_validate_json(encoded(stored["receipt"]))
            == item.receipt
        )
        assert stored["snapshot"] == (
            json.loads(item.snapshot.model_dump_json()) if item.snapshot else None
        )
        assert (
            type(item.allowance).model_validate_json(encoded(quota)) == item.allowance
        )
        events = [e for e in audit["events"] if e["operation_id"] == key]
        assert [e["revision"] for e in events] == list(range(1, item.revision + 1))
        assert events[-1]["receipt"] == stored["receipt"]
        assert events[-1]["allowance"] == quota
    unknown_key = str(records[1].binding.operation_id)
    unknown_receipt = next(
        row for row in unknown["journal"] if row["operation_id"] == unknown_key
    )["receipt"]
    unknown_quota = next(
        row for row in unknown["quota"] if row["operation_id"] == unknown_key
    )
    assert (
        unknown_receipt["state"] == "dispatched"
        and unknown_receipt["spent_usd_nano"] is None
    )
    assert unknown_quota["state"] == "dispatched" and unknown_quota["closed_at"] is None
    assert len(audit["journal"]) == len(audit["quota"]) == 4
    catalog: dict[str, Any] = {}
    for signature, definition, tag in (
        (sql.REQUIRE_SIGNATURE, sql.REQUIRE, "$gamalytic_current$"),
        (sql.COMMAND_SIGNATURE, sql.COMMAND, "$gamalytic_owned_command$"),
    ):
        observed = json.loads(
            proof.run(
                "independent-private-catalog",
                f"""
            SELECT jsonb_build_object(
                'body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
                'definer',prosecdef,'owner',pg_get_userbyid(proowner),'config',proconfig,
                'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
                'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
            FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure
            """,
                role="postgres",
            )
        )
        assert observed == dict(
            body_sha256=sha256(definition.split(tag)[1].encode()).hexdigest(),
            definer=True,
            owner="gmi_auth_function_owner",
            config=["search_path=pg_catalog, gmi, pg_temp"],
            runtime_execute=False,
            public_execute=False,
        )
        catalog[signature] = observed
    return dict(
        status="passed",
        operations=len(proof.calls),
        journals=4,
        final_states=[r.receipt.state for r in all_records],
        allowance_states=[r.allowance.state for r in all_records],
        original_unknown_retained_until_exact_transport_termination=True,
        parents_unchanged_except_injected_owner2_fence=True,
        catalog=catalog,
        synthetic_prerequisites=[
            "password",
            "daily_fee_guard",
            "B_rows",
            "source_parent_and_turn_rows",
        ],
        queue_migration_provider_or_production_acceptance=False,
    )


def audit_query() -> str:
    return """SELECT jsonb_build_object(
        'journal',(SELECT jsonb_agg(to_jsonb(r) ORDER BY operation_id) FROM gmi.gamalytic_collection_records r),
        'quota',(SELECT jsonb_agg(to_jsonb(a) ORDER BY operation_id) FROM gmi.gamalytic_allowance_requests a),
        'events',(SELECT jsonb_agg(to_jsonb(e) ORDER BY operation_id,revision) FROM gmi.gamalytic_collection_events e))"""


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
