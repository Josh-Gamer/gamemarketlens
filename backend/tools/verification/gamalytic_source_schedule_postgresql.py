"""Networkless commercial/shared-source queue proof with synthetic prerequisites.

Uses actual queue, turn, current-call, binding and journal definitions. Password/
fee prerequisites and saved B/discovery rows are synthetic, not full migration,
provider throughput or hosted acceptance. No real HTTP/model call is made.
"""

# Fixed synthetic SQL, never production inputs.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.storage.postgresql import automatic_gamalytic_commands as owned
from game_market_intel.storage.postgresql import (
    competition_source_schedule as competition,
)
from game_market_intel.storage.postgresql import gamalytic_source_schedule as sql
from game_market_intel.storage.postgresql import news_source_schedule as news
from game_market_intel.storage.postgresql import product_job_execution_install as hooks
from game_market_intel.storage.postgresql import product_job_phase_source as phase
from game_market_intel.storage.postgresql import product_job_source as jobs
from game_market_intel.storage.postgresql import source_schedule_binding as binding
from game_market_intel.storage.postgresql import source_schedule_schema as schedule
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_comparison_owned_postgresql import (
    fixture,
    install,
    reserve_sql,
    seed_saved,
)
from tools.verification.gamalytic_current_call_postgresql import (
    audit_query,
    command,
    record_call,
)
from tools.verification.gamalytic_input_postgresql import context, seed
from tools.verification.gamalytic_target_postgresql import CONSERVATION, build, reserve
from tools.verification.gamalytic_target_postgresql import binding as target_binding

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs


def definitions() -> dict[str, str]:
    def hooked(signature: str, body: str) -> str:
        hook = dict(hooks.HOOKS)[signature]
        return replace_once(body, "\nBEGIN\n", "\nBEGIN\n" + hook)

    return {
        jobs.SOURCE_SIGNATURE: sql.source(news.source(phase.source(jobs.SOURCE))),
        binding.PARENT_SIGNATURE: sql.parent(
            news.parent(competition.parent_body(binding.PARENT))
        ),
        schedule.SIGNATURE: sql.command(
            news.command(
                competition.command_body(
                    hooked(schedule.SIGNATURE, binding.BOUND_COMMAND)
                )
            )
        ),
        binding.DISPATCH_SIGNATURE: hooked(
            binding.DISPATCH_SIGNATURE, binding.DISPATCH
        ),
        sql.REQUIRE_SIGNATURE: sql.REQUIRE,
        owned.REQUIRE_SIGNATURE: owned.REQUIRE,
        owned.COMMAND_SIGNATURE: owned.COMMAND,
    }


def install_queue(proof: Proof) -> dict[str, str]:
    install(proof)
    bodies = definitions()
    proof.run(
        "actual-queue-definitions",
        """
        CREATE ROLE gmi_operator_runtime NOLOGIN;
        CREATE FUNCTION gmi.password_policy_lock() RETURNS void LANGUAGE sql AS 'SELECT';
        CREATE TABLE gmi.daily_product_operations(owner_user_id uuid,attempt_id uuid,kind text,operation_id uuid);
        CREATE TABLE gmi.news_collection_runs(run_id uuid);
        CREATE TABLE gmi.joint_runs(run_id uuid,owner_user_id uuid,session_id uuid,credential_digest bytea,
            closed boolean,deadline timestamptz,admitted_at timestamptz);
        CREATE TABLE gmi.research_trial_discovery_runs(operation_id uuid,owner_user_id uuid,
            session_id uuid,credential_digest bytea,closed boolean,admitted_at timestamptz);
        CREATE TABLE gmi.competition_collection_control(owner_user_id uuid,enabled boolean,plan jsonb);
        """
        + schedule.DDL
        + sql.DDL
        + "".join(bodies.values()),
        role="postgres",
    )
    statements = list(schedule.security_statements())
    statements += [
        "GRANT SELECT,UPDATE ON gmi.users TO gmi_auth_function_owner",
        "GRANT SELECT ON gmi.daily_product_operations,gmi.news_collection_runs,gmi.joint_runs,gmi.research_trial_discovery_runs,gmi.competition_collection_control TO gmi_auth_function_owner",
        "REVOKE ALL ON FUNCTION gmi.password_policy_lock() FROM PUBLIC",
        "GRANT EXECUTE ON FUNCTION gmi.password_policy_lock() TO gmi_auth_function_owner",
    ]
    for signature in bodies:
        statements += [
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
        ]
    # This is the existing queue entry privilege, not a new commercial grant.
    statements += [
        f"GRANT EXECUTE ON FUNCTION gmi.{schedule.SIGNATURE} TO gmi_authenticated_runtime"
    ]
    proof.run("queue-private-ownership", ";".join(statements), role="postgres")
    return bodies


def turn(
    record: GamalyticCollectionRecord,
    number: int,
    action: str = "enter",
    *,
    provider: str = "gamalytic",
    step: str = "gamalytic-detail",
    purpose: str = "report",
) -> str:
    call = record.binding
    return f"SELECT gmi.source_turn_command('{call.owner_user_id}','{identity(number)}','{call.operation_id}','{provider}','{purpose}','{step}','{action}',120000)"


def queue(
    proof: Proof, label: str, case: Inputs, statement: str, outcome: str
) -> dict[str, Any]:
    value = json.loads(
        proof.run(
            label, context(case) + statement, owner=case.execution.owner_user_id.int
        )
    )
    assert isinstance(value, dict) and value["outcome"] == outcome, value
    return value


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    bodies = install_queue(proof)
    policy_hash = proof.configure(1, True, 20)
    now = datetime.now(UTC) - timedelta(seconds=35)
    saved, comparison, comparison_phase = fixture(2, now, policy_hash)
    target = build(comparison.current_policy, now, 1)
    seed(proof, target)
    seed_saved(proof, saved, comparison)
    first = record_call(
        proof,
        "target-reservation",
        target,
        reserve(
            target,
            target_binding(target, now + timedelta(seconds=1)).model_dump(mode="json"),
        ),
    )
    others = [
        record_call(
            proof,
            f"comparison-reservation-{i}",
            comparison,
            reserve_sql(
                comparison,
                comparison_phase.model_dump(mode="json"),
                str(call.operation_id),
            ),
        )
        for i, call in enumerate(comparison_phase.calls[:2])
    ]
    assert len(others) == 2
    second, third = others
    before_parents = proof.run("parents-before", CONSERVATION, role="postgres")
    before_audit = proof.run("commercial-before", audit_query(), role="postgres")

    assert (
        queue(proof, "target-running", target, turn(first, 701), "running")[
            "remaining_ms"
        ]
        == 30000
    )
    queue(proof, "same-provider-waits", comparison, turn(second, 702), "waiting")
    queue(proof, "second-comparison-waits", comparison, turn(third, 703), "waiting")

    # A different account's interactive search can use the other global turn.
    proof.run(
        "seed-synthetic-search",
        f"""
        INSERT INTO gmi.research_trial_discovery_runs VALUES(
            '{identity(900)}','{identity(3)}','{identity(400)}',decode('{"73" * 32}','hex'),
            false,clock_timestamp());
    """,
        role="postgres",
    )
    search_context = context(target).replace(
        str(target.execution.owner_user_id), identity(3)
    )
    search = f"SELECT gmi.source_turn_command('{identity(3)}','{identity(704)}','{identity(900)}','igdb','search','primary','enter',120000)"
    value = json.loads(
        proof.run(
            "interactive-search-during-commercial", search_context + search, owner=3
        )
    )
    assert value == dict(outcome="running", remaining_ms=24000)
    occupancy = json.loads(
        proof.run(
            "independent-occupancy",
            """
        SELECT jsonb_build_object(
            'running',(SELECT count(*) FROM gmi.source_turns WHERE state='running'),
            'waiting',(SELECT count(*) FROM gmi.source_turns WHERE state='waiting'),
            'providers',(SELECT jsonb_agg(provider ORDER BY provider) FROM gmi.source_turns WHERE state='running'))
    """,
            role="postgres",
        )
    )
    assert occupancy == dict(running=2, waiting=2, providers=["gamalytic", "igdb"])
    assert before_audit == proof.run(
        "queue-never-reserves-or-dispatches", audit_query(), role="postgres"
    )

    for label, prelude, statement in (
        ("wrong-provider", "", turn(first, 710, provider="steam")),
        ("wrong-step", "", turn(first, 711, step="primary")),
        ("wrong-purpose", "", turn(first, 712, purpose="prepare")),
        (
            "wrong-fence",
            "SET LOCAL app.product_job_fence='2';",
            turn(second, 702, "claim"),
        ),
        (
            "wrong-worker",
            f"SET LOCAL app.product_job_worker='{identity(999)}';",
            turn(second, 702, "claim"),
        ),
        (
            "cancelled-parent",
            f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE owner_user_id='{identity(2)}';",
            turn(second, 702, "claim"),
        ),
        (
            "expired-lease",
            f"UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE owner_user_id='{identity(2)}';",
            turn(second, 702, "claim"),
        ),
        (
            "expired-session",
            "SET LOCAL app.password_deadline='2020-01-01Z';",
            turn(second, 702, "claim"),
        ),
        (
            "wrong-session",
            f"SET LOCAL app.password_session_id='{identity(999)}';",
            turn(second, 702, "claim"),
        ),
        (
            "authentication-revoked",
            "SET LOCAL test.authentication='deny';",
            turn(second, 702, "claim"),
        ),
        (
            "policy-revoked",
            "UPDATE gmi.uniform_research_control SET enabled=false;",
            turn(second, 702, "claim"),
        ),
        (
            "phase-changed",
            f"""WITH changed AS (SELECT request_id,convert_to(
            (convert_from(execution_checkpoint_content,'UTF8')::jsonb||'{{"current":null}}'::jsonb)::text,'UTF8') AS content
            FROM gmi.product_jobs WHERE owner_user_id='{identity(2)}')
            UPDATE gmi.product_jobs j SET execution_checkpoint_content=c.content,
                execution_checkpoint_sha256=encode(sha256(c.content),'hex')
            FROM changed c WHERE j.request_id=c.request_id AND j.owner_user_id='{identity(2)}';""",
            turn(second, 702, "claim"),
        ),
    ):
        case = (
            target
            if label.startswith("wrong-p") or label == "wrong-step"
            else comparison
        )
        proof.run(
            label,
            context(case) + prelude + statement,
            owner=case.execution.owner_user_id.int,
            role="postgres",
            error="P0001",
        )
    proof.run(
        "foreign-owner",
        context(target) + turn(second, 702, "claim"),
        owner=1,
        error="P0001",
    )
    proof.run(
        "ungranted-commercial-api",
        context(target)
        + f"SELECT gmi.require_gamalytic_source_turn('{identity(1)}','{first.binding.operation_id}')",
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )

    # Waiting admission is not a fee/HTTP permit. Exact dispatch rechecks fees.
    queue(
        proof,
        "waiting-does-not-take-model-fee-lock",
        comparison,
        "SET LOCAL test.fees='deny';" + turn(second, 702, "claim"),
        "waiting",
    )
    proof.run(
        "dispatch-still-checks-fees",
        context(target)
        + "SET LOCAL test.fees='deny';"
        + f"SET LOCAL app.source_turn_id='{identity(701)}';"
        + command(first, "dispatch"),
        owner=1,
        error="P0001",
    )
    assert before_audit == proof.run(
        "negative-cases-conserve-journal", audit_query(), role="postgres"
    )

    first = record_call(
        proof,
        "exact-dispatch",
        target,
        f"SET LOCAL app.source_turn_id='{identity(701)}';" + command(first, "dispatch"),
    )
    assert first.receipt.state == "dispatched" and first.allowance.state == "dispatched"
    proof.run(
        "already-dispatched-cannot-reenter",
        context(target) + turn(first, 705),
        owner=1,
        error="P0001",
    )
    queue(
        proof,
        "release-source-turn-keeps-unknown",
        target,
        turn(first, 701, "finish"),
        "closed",
    )
    queue(
        proof,
        "oldest-same-provider-advances",
        comparison,
        turn(second, 702, "claim"),
        "running",
    )
    queue(
        proof,
        "next-comparison-still-waits",
        comparison,
        turn(third, 703, "claim"),
        "waiting",
    )
    second = record_call(
        proof,
        "comparison-dispatch",
        comparison,
        f"SET LOCAL app.source_turn_id='{identity(702)}';"
        + command(second, "dispatch"),
    )
    second = record_call(
        proof,
        "known-upstream-observation",
        comparison,
        command(
            second,
            "observe",
            dict(status_code=503, received_bytes=0, body_complete=True, elapsed_ms=15),
        ),
    )
    second = record_call(
        proof,
        "known-upstream-gap",
        comparison,
        command(second, "fail", dict(reason="gamalytic_upstream")),
    )
    assert second.receipt.state == "settled" and second.allowance.state == "finished"

    # Advance only a synthetic queue clock, preserving the actual parent clocks.
    proof.run(
        "inject-expired-wait",
        f"""
        UPDATE gmi.source_turns SET arrived_at=clock_timestamp()-interval '95 seconds',
            wait_until=clock_timestamp()-interval '1 second' WHERE request_id='{identity(703)}'
    """,
        role="postgres",
    )
    queue(
        proof,
        "expired-wait-explicit",
        comparison,
        turn(third, 703, "claim"),
        "source_wait_expired",
    )
    third = record_call(
        proof,
        "undispatched-wait-release",
        comparison,
        command(third, "release", dict(reason="source_wait_expired")),
    )
    assert third.receipt.state == "released" and third.allowance.state == "released"
    queue(
        proof,
        "comparison-turn-finishes",
        comparison,
        turn(second, 702, "finish"),
        "closed",
    )
    search_finish = search.replace("'enter',120000", "'finish',120000")
    assert json.loads(
        proof.run(
            "interactive-search-finishes", search_context + search_finish, owner=3
        )
    ) == dict(outcome="closed")

    # Late completion remains bound to the original proof, even after cancellation.
    proof.run(
        "inject-final-cancellation",
        f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    queue(
        proof,
        "cancelled-job-idempotent-turn-finish",
        target,
        turn(first, 701, "finish"),
        "closed",
    )
    proof.run(
        "unknown-not-refunded",
        context(target) + command(first, "release", dict(reason="source_wait_expired")),
        owner=1,
        error="P0001",
    )
    proof.run(
        "restore-only-injected-cancellation",
        f"UPDATE gmi.product_jobs SET cancellation_requested_at=NULL WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    assert before_parents == proof.run("parents-after", CONSERVATION, role="postgres")

    final = json.loads(
        proof.run(
            "independent-final",
            """
        SELECT jsonb_build_object(
            'active_turns',(SELECT count(*) FROM gmi.source_turns WHERE state IN('waiting','running')),
            'journals',(SELECT jsonb_agg(receipt->>'state' ORDER BY owner_user_id,operation_id) FROM gmi.gamalytic_collection_records),
            'allowances',(SELECT jsonb_agg(state ORDER BY owner_user_id,operation_id) FROM gmi.gamalytic_allowance_requests),
            'snapshots',(SELECT count(*) FROM gmi.gamalytic_collection_records WHERE snapshot IS NOT NULL),
            'events',(SELECT count(*) FROM gmi.gamalytic_collection_events))
    """,
            role="postgres",
        )
    )
    assert final["active_turns"] == 0 and final["snapshots"] == 0
    assert sorted(final["journals"]) == ["dispatched", "released", "settled"]
    assert sorted(final["allowances"]) == ["dispatched", "finished", "released"]
    assert final["events"] == 8
    catalog: dict[str, Any] = {}
    for signature, definition in bodies.items():
        observed = json.loads(
            proof.run(
                "independent-function-readback",
                f"""
            SELECT jsonb_build_object('body',prosrc,'definer',prosecdef,
                'owner',pg_get_userbyid(proowner),'config',proconfig,
                'runtime',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
                'public',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
            FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure
        """,
                role="postgres",
            )
        )
        assert observed["body"] in definition
        assert observed["definer"] is (signature != sql.REQUIRE_SIGNATURE)
        assert observed["owner"] == "gmi_auth_function_owner"
        assert observed["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
        assert observed["runtime"] is (signature == schedule.SIGNATURE)
        assert observed["public"] is False
        catalog[signature] = {
            **observed,
            "body": sha256(observed["body"].encode()).hexdigest(),
        }
    return dict(
        status="passed",
        operations=len(proof.calls),
        occupancy=occupancy,
        final=final,
        parents_unchanged=True,
        catalog=catalog,
        synthetic_prerequisites=[
            "password",
            "daily_fee_guard",
            "saved_B_rows",
            "discovery",
        ],
        migration_provider_throughput_or_production_acceptance=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    summary = verify(proof)
    args.output.write_text(
        json.dumps(dict(summary=summary, calls=proof.calls), indent=2), encoding="utf-8"
    )
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
