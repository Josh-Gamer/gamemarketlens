"""Networkless commercial-input SQL proof, using synthetic password/fee guards.

Uses the actual queue table and execution/lease functions. The password and daily
fee prerequisites are controlled stubs: this is not full admission, migration or
runtime dispatch acceptance. All saved inputs are synthetic and no provider runs.
"""

# Fixed SQL statements are kept readable as database evidence.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import automatic_gamalytic_input_schema as sql
from game_market_intel.storage.postgresql import product_job_execution as execution_sql
from game_market_intel.storage.postgresql import product_job_phase_schema as phase_sql
from game_market_intel.storage.postgresql import product_job_schema as job_sql
from game_market_intel.storage.postgresql import product_job_source as source_sql
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded, identity

if TYPE_CHECKING:
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import Inputs, inputs
    from test_commercial_product_phases import commercial_policy
    from test_joint_game_evidence import scope
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import Inputs, inputs
    from tests.unit.test_commercial_product_phases import commercial_policy
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_strategy_core import NOW


def shift(value: Any, offset: timedelta) -> Any:
    if isinstance(value, datetime):
        return value + offset
    if isinstance(value, dict):
        return {k: shift(v, offset) for k, v in value.items()}
    if isinstance(value, tuple):
        return tuple(shift(v, offset) for v in value)
    if isinstance(value, list):
        return [shift(v, offset) for v in value]
    return value


def fixture(owner: int, now: datetime, *, empty: bool = False) -> Inputs:
    policy = UniformResearchPolicy.model_validate(
        shift(commercial_policy().model_dump(), now - NOW)
    )
    selected = scope(("igdb",) if empty else ("igdb", "steam_store"), at=now)
    if empty:
        selected = selected.model_copy(
            update={
                "bindings": tuple(
                    b for b in selected.bindings if b.stream != "steam_store"
                )
            }
        )
    with patch("tests.unit.test_automatic_gamalytic_target.NOW", now):
        return inputs(selected, policy=policy, owner=owner, request=100 + owner)


def binary(value: str) -> str:
    bytes.fromhex(value)
    return f"decode('{value}','hex')"


def install(proof: Proof) -> None:
    proof.run(
        "private-input-fixture",
        """
        CREATE SCHEMA gmi;
        CREATE ROLE gmi_auth_function_owner NOLOGIN;
        CREATE ROLE gmi_authenticated_runtime NOLOGIN;
        GRANT USAGE ON SCHEMA gmi TO gmi_auth_function_owner,gmi_authenticated_runtime;
        CREATE TABLE gmi.users(user_id uuid PRIMARY KEY);
        INSERT INTO gmi.users VALUES ('00000000-0000-0000-0000-000000000001'),
            ('00000000-0000-0000-0000-000000000002');
        """
        + job_sql.DDL
        + phase_sql.DDL
        + """
        CREATE TABLE gmi.automatic_research_plans(
            owner_user_id uuid, attempt_id uuid, request_sha256 text,
            selected_object_sha256 text, policy_revision integer, created_at timestamptz,
            content bytea, sha256 text, plan jsonb, PRIMARY KEY(owner_user_id,attempt_id));
        CREATE TABLE gmi.daily_product_attempts(
            owner_user_id uuid, attempt_id uuid, created_at timestamptz, state jsonb,
            PRIMARY KEY(owner_user_id,attempt_id));
        CREATE TABLE gmi.uniform_research_policies(
            revision integer PRIMARY KEY, content bytea, sha256 text, policy jsonb);
        CREATE TABLE gmi.uniform_research_control(singleton integer, enabled boolean, revision integer);
        CREATE FUNCTION gmi.password_business_guard(uuid) RETURNS boolean
            LANGUAGE sql AS 'SELECT COALESCE(current_setting(''test.authentication'',true)<>''deny'',true)';
        CREATE FUNCTION gmi.lock_daily_product_execution(uuid) RETURNS boolean
            LANGUAGE sql AS 'SELECT COALESCE(current_setting(''test.fees'',true)<>''deny'',true)';
        """
        + source_sql.LEASE
        + execution_sql.REQUIRE
        + sql.READ,
        role="postgres",
    )
    tables = ("product_jobs", "automatic_research_plans", "daily_product_attempts")
    statements = []
    for table in tables:
        statements.extend(
            [
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"CREATE POLICY owned ON gmi.{table} TO gmi_auth_function_owner "
                "USING(owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid)",
            ]
        )
    statements.append(
        "GRANT SELECT ON ALL TABLES IN SCHEMA gmi TO gmi_auth_function_owner"
    )
    # The existing execution guard locks the current job; this does not grant a
    # runtime caller direct UPDATE or permit a product mutation in this proof.
    statements.append("GRANT UPDATE ON gmi.product_jobs TO gmi_auth_function_owner")
    for signature in (
        source_sql.LEASE_SIGNATURE,
        execution_sql.REQUIRE_SIGNATURE,
        *sql.FUNCTION_SIGNATURES,
        "password_business_guard(uuid)",
        "lock_daily_product_execution(uuid)",
    ):
        statements.extend(
            [
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
            ]
        )
    proof.run("private-input-ownership", ";".join(statements), role="postgres")


def seed(proof: Proof, case: Inputs) -> None:
    value = snapshot(case)
    plan = case.execution
    started = plan.created_at
    assert case.authorization is not None
    end = case.authorization.admission_deadline
    policy = encoded(case.current_policy.model_dump(mode="json")).encode().hex()
    state = encoded(case.attempt.model_dump(mode="json")).encode().hex()
    checkpoint = binary(value["checkpoint"])
    proof.run(
        f"seed-{plan.owner_user_id}",
        f"""
        INSERT INTO gmi.uniform_research_policies VALUES(
            {plan.policy.revision},{binary(policy)},'{plan.policy.sha256}',
            convert_from({binary(policy)},'UTF8')::jsonb) ON CONFLICT DO NOTHING;
        INSERT INTO gmi.uniform_research_control
            SELECT 1,true,{plan.policy.revision} WHERE NOT EXISTS(SELECT 1 FROM gmi.uniform_research_control);
        INSERT INTO gmi.automatic_research_plans VALUES(
            '{plan.owner_user_id}','{plan.attempt_id}','{plan.request_sha256}',
            '{plan.selected_object_sha256}',{plan.policy.revision},'{started.isoformat()}',
            {binary(value["execution"])},'{plan.sha256}',
            convert_from({binary(value["execution"])},'UTF8')::jsonb);
        INSERT INTO gmi.daily_product_attempts VALUES(
            '{plan.owner_user_id}','{plan.attempt_id}','{started.isoformat()}',
            convert_from({binary(state)},'UTF8')::jsonb);
        INSERT INTO gmi.product_jobs(
            owner_user_id,request_id,request_sha256,command_sha256,quote_sha256,
            command_content,quote_content,kind,state,phase,revision,fence,
            accepted_at,wait_deadline,execution_seconds,execution_started_at,execution_deadline,
            worker_id,claimed_at,lease_expires_at,session_id,credential_digest,session_policy,
            session_deadline,reservation_day,reservation_pending,reserved_units,
            execution_checkpoint_content,execution_checkpoint_sha256)
        VALUES(
            '{plan.owner_user_id}','{plan.attempt_id}','{plan.request_sha256}',
            '{case.stored.sha256}','{case.quote.sha256}',{binary(value["command"])},{binary(value["quote"])},
            'report','processing','preparation',1,1,
            '{started.isoformat()}','{(started + timedelta(minutes=30)).isoformat()}',
            {case.quote.execution_seconds},'{started.isoformat()}',
            '{case.checkpoint.execution_deadline.isoformat()}',
            '{identity(500)}','{started.isoformat()}','{(started + timedelta(seconds=120)).isoformat()}',
            '{identity(400)}',decode('{"73" * 32}','hex'),'synthetic',
            '{end.isoformat()}','{started.date().isoformat()}',false,{case.quote.risk_units},
            {checkpoint},encode(sha256({checkpoint}),'hex'));
        """,
        role="postgres",
    )


def context(case: Inputs) -> str:
    assert case.authorization is not None
    return (
        f"SET LOCAL app.product_job_worker='{identity(500)}';"
        "SET LOCAL app.product_job_fence='1';"
        f"SET LOCAL app.password_session_id='{identity(400)}';"
        f"SET LOCAL app.password_credential_digest='{'73' * 32}';"
        "SET LOCAL app.password_policy_version='synthetic';"
        f"SET LOCAL app.password_deadline='{case.authorization.admission_deadline.isoformat()}';"
    )


def read(case: Inputs) -> str:
    plan = case.execution
    return (
        f"SELECT gmi.read_automatic_gamalytic_input('{plan.owner_user_id}',"
        f"'{plan.attempt_id}','{plan.sha256}')"
    )


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    return verify_inputs(proof)


def verify_inputs(proof: Proof) -> dict[str, Any]:
    """Run on the already installed, empty private fixture; no automatic retry."""
    proof.check_container()
    now = datetime.now(UTC) - timedelta(seconds=1)
    normal, empty = fixture(1, now), fixture(2, now, empty=True)
    for case in (normal, empty):
        seed(proof, case)
    before = proof.run(
        "independent-before",
        """SELECT jsonb_build_object(
            'jobs',(SELECT jsonb_agg(to_jsonb(j) ORDER BY owner_user_id) FROM gmi.product_jobs j),
            'plans',(SELECT jsonb_agg(to_jsonb(e) ORDER BY owner_user_id) FROM gmi.automatic_research_plans e),
            'attempts',(SELECT jsonb_agg(to_jsonb(a) ORDER BY owner_user_id) FROM gmi.daily_product_attempts a))""",
        role="postgres",
    )
    for owner, case in ((1, normal), (2, empty)):
        raw = proof.run("owned-complete-input", context(case) + read(case), owner=owner)
        document = json.loads(raw)
        assert document == snapshot(case)
        captured = AutomaticGamalyticTargetInput.capture(document)
        target = captured.prepare(
            case.context, case.current_policy, authorization=case.authorization, now=now
        )
        assert target == case.bind(at=now)
        assert (target.collection is None) == (owner == 2)
        if owner == 2:
            assert target.omission == "missing_steam_identity"
        assert (
            proof.run("same-input-replay", context(case) + read(case), owner=owner)
            == raw
        )

    for label, mutation in (
        ("worker", f"SET LOCAL app.product_job_worker='{identity(501)}';"),
        ("fence", "SET LOCAL app.product_job_fence='2';"),
        ("session", f"SET LOCAL app.password_session_id='{identity(401)}';"),
        ("credential", f"SET LOCAL app.password_credential_digest='{'74' * 32}';"),
        ("policy", "SET LOCAL app.password_policy_version='different';"),
        (
            "deadline",
            f"SET LOCAL app.password_deadline='{(now + timedelta(hours=3)).isoformat()}';",
        ),
        ("authentication", "SET LOCAL test.authentication='deny';"),
        ("fees", "SET LOCAL test.fees='deny';"),
    ):
        proof.run(
            label + "-rejected",
            context(normal) + mutation + read(normal),
            owner=1,
            error="P0001",
        )
    proof.run(
        "cross-owner-rejected", context(normal) + read(normal), owner=2, error="P0001"
    )
    proof.run("missing-owner-rejected", context(normal) + read(normal), error="P0001")
    proof.run("missing-worker-rejected", read(normal), owner=1, error="P0001")
    proof.run(
        "runtime-function-not-granted",
        context(normal) + read(normal),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "runtime-table-not-granted",
        "SELECT * FROM gmi.product_jobs",
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )

    # Every failed mutation/read is inside one transaction and rolls back. The
    # original successful inputs remain available; no fixture rebuild or retry.
    mutations = {
        "missing-plan": "DELETE FROM gmi.automatic_research_plans",
        "missing-attempt": "DELETE FROM gmi.daily_product_attempts",
        "missing-command": "UPDATE gmi.product_jobs SET command_content=NULL,quote_content=NULL,credential_digest=NULL,"
        "state='failed',closed_at=clock_timestamp(),worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL",
        "cancelled": "UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp()",
        "lease-expired": "UPDATE gmi.product_jobs SET lease_expires_at=claimed_at+interval '1 millisecond'",
        "session-expired": "UPDATE gmi.product_jobs SET session_deadline=clock_timestamp()-interval '1 second'",
        "plan-hash": "UPDATE gmi.automatic_research_plans SET sha256=repeat('0',64)",
        "plan-json": "UPDATE gmi.automatic_research_plans SET plan=plan-'policy'",
        "plan-request": "UPDATE gmi.automatic_research_plans SET request_sha256=repeat('0',64)",
        "plan-selected": "UPDATE gmi.automatic_research_plans SET selected_object_sha256=repeat('0',64)",
        "policy-disabled": "UPDATE gmi.uniform_research_control SET enabled=false",
        "policy-revision": "UPDATE gmi.uniform_research_control SET revision=999",
        "policy-hash": "UPDATE gmi.uniform_research_policies SET sha256=repeat('0',64)",
        "attempt-owner": "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{owner_user_id}',to_jsonb('"
        + identity(2)
        + "'::text))",
        "attempt-plan": "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{execution_budget,plan_sha256}',to_jsonb(repeat('0',64)))",
        "attempt-no-stages": "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{stages}','[]'::jsonb)",
        "attempt-started": "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{stages,0,state}','\"claimed\"'::jsonb)",
        "attempt-original": "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{original}','{}'::jsonb)",
        "attempt-missing-result": "UPDATE gmi.daily_product_attempts SET state=state-'result'",
        "attempt-closed": "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{closed_at}',to_jsonb(clock_timestamp()))",
    }
    for label, mutation in mutations.items():
        proof.run(
            label + "-rejected",
            context(normal)
            + f"SET LOCAL app.current_user_id='{identity(1)}';"
            + mutation
            + ";"
            + read(normal),
            role="postgres",
            error="P0001",
        )

    after = proof.run(
        "independent-after",
        """SELECT jsonb_build_object(
            'jobs',(SELECT jsonb_agg(to_jsonb(j) ORDER BY owner_user_id) FROM gmi.product_jobs j),
            'plans',(SELECT jsonb_agg(to_jsonb(e) ORDER BY owner_user_id) FROM gmi.automatic_research_plans e),
            'attempts',(SELECT jsonb_agg(to_jsonb(a) ORDER BY owner_user_id) FROM gmi.daily_product_attempts a))""",
        role="postgres",
    )
    assert after == before
    catalog = json.loads(
        proof.run(
            "independent-function-readback",
            f"""SELECT jsonb_build_object('body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
            'definer',prosecdef,'owner',pg_get_userbyid(proowner),
            'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'))
            FROM pg_proc WHERE oid='gmi.{sql.SIGNATURE}'::regprocedure""",
            role="postgres",
        )
    )
    body = sql.READ.split("$gamalytic_input_read$")[1]
    assert catalog == {
        "body_sha256": sha256(body.encode()).hexdigest(),
        "definer": True,
        "owner": "gmi_auth_function_owner",
        "runtime_execute": False,
    }
    return {
        "status": "passed",
        "operations": len(proof.calls),
        "unchanged_jobs_plans_attempts": [2, 2, 2],
        "input_sha256": sha256(before.encode()).hexdigest(),
        "catalog": catalog,
        "synthetic_prerequisites": ["password", "daily_fee_guard"],
        "dispatch_or_migration_acceptance": False,
    }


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
