"""Native atomic web start/checkpoint proof with synthetic auth/account parents.

No external calls or runtime grants. This exercises exact start, quote, lease,
initial checkpoint and daily writes, not complete phase execution or adoption.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql import (
    official_web_execution_rules as execution,
)
from game_market_intel.storage.postgresql import product_job_admission as admission
from game_market_intel.storage.postgresql import product_job_claims as claims
from game_market_intel.storage.postgresql import product_job_reads as reads
from game_market_intel.storage.postgresql import product_job_source as source
from game_market_intel.storage.postgresql import product_job_start as start
from tools.verification.commercial_admission_postgresql import value_sql
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_target_postgresql import bytea
from tools.verification.official_web_admission_postgresql import (
    current_policy,
    sample,
    setup,
)
from tools.verification.official_web_execution_postgresql import (
    definitions as binding_definitions,
)
from tools.verification.official_web_execution_postgresql import (
    install as binding_install,
)

if TYPE_CHECKING:
    from test_official_web_checkpoint import PREDECESSORS
    from test_official_web_execution_rules import START
else:
    from tests.unit.test_official_web_checkpoint import PREDECESSORS
    from tests.unit.test_official_web_execution_rules import START

# Fixed synthetic fixture SQL only.
# ruff: noqa: E501
EXTRA = """
ALTER TABLE gmi.product_jobs
 ADD COLUMN session_deadline timestamptz, ADD COLUMN wait_deadline timestamptz,
 ADD COLUMN accepted_at timestamptz, ADD COLUMN claimed_at timestamptz,
 ADD COLUMN command_content bytea, ADD COLUMN reserved_units bigint,
 ADD COLUMN reservation_day date, ADD COLUMN revision bigint DEFAULT 1,
 ADD COLUMN phase text DEFAULT 'preparation', ADD COLUMN report_id text,
 ADD PRIMARY KEY(owner_user_id,request_id);
ALTER TABLE gmi.daily_product_attempts ADD COLUMN day date,
 ADD COLUMN revision bigint, ADD COLUMN updated_at timestamptz,
 ADD PRIMARY KEY(owner_user_id,attempt_id);
ALTER TABLE gmi.daily_product_events ADD COLUMN owner_user_id uuid,
 ADD COLUMN attempt_id uuid, ADD COLUMN revision bigint, ADD COLUMN state jsonb,
 ADD COLUMN occurred_at timestamptz;
CREATE TABLE gmi.daily_product_days(owner_user_id uuid,day date,usage jsonb,
 PRIMARY KEY(owner_user_id,day));
CREATE TABLE gmi.daily_product_control(singleton integer,active_version text);
INSERT INTO gmi.daily_product_control VALUES(1,'synthetic-web-start');
CREATE TABLE gmi.daily_product_operations(owner_user_id uuid,attempt_id uuid,operation_id uuid);
CREATE TABLE gmi.product_job_events(event_id uuid,owner_user_id uuid,request_id uuid,
 revision bigint,occurred_at timestamptz,action text,state text,phase text,reason text);
CREATE TABLE gmi.automatic_reports(owner_user_id uuid,report_id text,lifecycle_state text);
CREATE TABLE gmi.automatic_report_artifacts(owner_user_id uuid,report_id text,
 artifact_kind text,sha256 text,content bytea,byte_count integer);
CREATE FUNCTION gmi.designated_test_account(uuid) RETURNS boolean
 LANGUAGE sql AS $$ SELECT false $$;
CREATE FUNCTION gmi.read_owned_daily_product_allowance(uuid,date,text) RETURNS jsonb
 LANGUAGE sql AS $$ SELECT jsonb_build_object('limits',jsonb_build_object(
 'successful_reports',5,'paid_attempts',8,'risk_units',
 COALESCE(NULLIF(current_setting('probe.risk_limit',true),'')::bigint,1000000000))) $$;
"""


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        *binding_definitions(),
        (source.LEASE_SIGNATURE, source.LEASE),
        ("product_job_authorization_state(gmi.product_jobs,boolean)", claims.AUTH),
        (reads.PUBLIC_SIGNATURE, reads.PUBLIC),
        (
            "product_job_allowance(uuid,text,bigint,timestamp with time zone,uuid)",
            admission.ALLOWANCE,
        ),
        *(
            (signature, transform(previous))
            for signature, transform, previous in PREDECESSORS
        ),
        (start.SIGNATURE, execution.start(START)),
    )


def install(proof: Proof) -> None:
    binding_install(proof)
    proof.run("synthetic-start-parents", EXTRA)
    extra = definitions()[len(binding_definitions()) :]
    proof.run(
        "start-checkpoint-private-definitions",
        "\n".join(body for _, body in extra)
        + "\n".join(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in extra
        ),
    )


def context(plan: AutomaticResearchPlan) -> str:
    return f"""
SET LOCAL app.password_session_id='{identity(20)}';
SET LOCAL app.password_credential_digest='{"c" * 64}';
SET LOCAL app.password_policy_version='synthetic';
SET LOCAL app.password_deadline='{(plan.created_at + timedelta(hours=4)).isoformat()}';
SET LOCAL app.product_job_worker='{identity(30)}';
SET LOCAL app.product_job_fence='1';
"""


def seed(
    proof: Proof, plan: AutomaticResearchPlan, command: Any, quote: ProductJobQuote
) -> None:
    parents = setup(plan).replace(
        "DELETE FROM gmi.uniform_research_control; DELETE FROM gmi.uniform_research_policies;",
        "DELETE FROM gmi.uniform_research_control;",
    )
    proof.run(
        "accepted-synthetic-parent-" + str(plan.attempt_id.int),
        parents
        + f"""
DELETE FROM gmi.application_sessions;
INSERT INTO gmi.application_sessions VALUES('{plan.owner_user_id}','{identity(20)}',NULL,
 '{(plan.created_at + timedelta(hours=4)).isoformat()}','{(plan.created_at + timedelta(hours=4)).isoformat()}');
INSERT INTO gmi.product_jobs(owner_user_id,request_id,kind,state,reservation_pending,
 lease_expires_at,request_sha256,worker_id,fence,session_id,credential_digest,session_policy,
 session_deadline,quote_content,quote_sha256,execution_seconds,command_content,
 reserved_units,reservation_day,accepted_at,claimed_at,wait_deadline)
VALUES('{plan.owner_user_id}','{plan.attempt_id}','report','processing',true,
 clock_timestamp()+interval '2 minutes','{plan.request_sha256}','{identity(30)}',1,
 '{identity(20)}',decode('{"c" * 64}','hex'),'synthetic',
 '{(plan.created_at + timedelta(hours=4)).isoformat()}',
 {bytea(quote.model_dump(mode="json"))},'{quote.sha256}',{plan.deadline_seconds},
 {bytea(command.model_dump(mode="json"))},{quote.risk_units},
 '{plan.created_at.date().isoformat()}','{plan.created_at.isoformat()}',
 '{plan.created_at.isoformat()}',clock_timestamp()+interval '30 minutes');
""",
        owner=1,
    )


def start_sql(plan: AutomaticResearchPlan) -> str:
    return (
        f"SELECT gmi.start_product_job('{plan.owner_user_id}','{plan.attempt_id}',"
        f"'{identity(30)}',1,'{plan.created_at.isoformat()}',"
        f"{bytea(plan.model_dump(mode='json'))})"
    )


def snapshot(proof: Proof, label: str) -> dict[str, Any]:
    result = json.loads(
        proof.run(
            label,
            """
SELECT jsonb_build_object(
 'jobs',(SELECT COALESCE(jsonb_agg(to_jsonb(j) ORDER BY request_id),'[]') FROM gmi.product_jobs j),
 'plans',(SELECT COALESCE(jsonb_agg(to_jsonb(p) ORDER BY attempt_id),'[]') FROM gmi.automatic_research_plans p),
 'attempts',(SELECT COALESCE(jsonb_agg(to_jsonb(a) ORDER BY attempt_id),'[]') FROM gmi.daily_product_attempts a),
 'days',(SELECT COALESCE(jsonb_agg(to_jsonb(d) ORDER BY owner_user_id,day),'[]') FROM gmi.daily_product_days d),
 'events',(SELECT count(*) FROM gmi.product_job_events),
 'daily_events',(SELECT count(*) FROM gmi.daily_product_events))
""",
        )
    )
    assert isinstance(result, dict)
    return result


def cases(proof: Proof) -> tuple[list[AutomaticResearchPlan], dict[str, int]]:
    plans = []
    refusals = 0
    for number, (version, translated, included) in enumerate(
        ((7, False, False), (8, True, False), (9, True, False), (9, False, True)),
        start=101,
    ):
        policy = current_policy(
            comparisons=3, ongoing=True, included=included, version=version
        ).model_copy(update=dict(revision=number))
        plan, command, _ = sample(policy, translated=translated)
        plan = plan.model_copy(update=dict(attempt_id=UUID(int=number)))
        quote = ProductJobQuote.automatic(plan)
        seed(proof, plan, command, quote)
        ctx, call = context(plan), start_sql(plan)
        before = snapshot(proof, f"v{version}-{number}-before")
        if version == 9:
            # Deterministic failure after earlier start writes proves whole rollback.
            proof.run(
                "inject-checkpoint-write-failure",
                """
CREATE FUNCTION gmi.probe_checkpoint_failure() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF current_setting('probe.fail_checkpoint',true)='true'
 AND NEW.execution_checkpoint_content IS NOT NULL THEN
 RAISE EXCEPTION 'Synthetic checkpoint write failure.'; END IF; RETURN NEW; END $$;
CREATE TRIGGER probe_checkpoint_failure BEFORE UPDATE ON gmi.product_jobs
 FOR EACH ROW EXECUTE FUNCTION gmi.probe_checkpoint_failure();
"""
                if number == 103
                else "SELECT 1",
            )
            proof.run(
                f"{number}-atomic-rollback",
                ctx + "SET LOCAL probe.fail_checkpoint='true';" + call,
                owner=1,
                error="P0001",
            )
            assert snapshot(proof, f"{number}-rollback-readback") == before
            refusals += 1
            denied = json.loads(
                proof.run(
                    f"{number}-daily-risk-refusal",
                    ctx + "SET LOCAL probe.risk_limit='1';" + call,
                    owner=1,
                )
            )
            assert not denied["started"] and denied["reason"] == "daily_risk"
            assert snapshot(proof, f"{number}-risk-readback") == before
            refusals += 1
            for label, mutation in (
                (
                    "worker",
                    f"UPDATE gmi.product_jobs SET worker_id='{identity(90)}' WHERE request_id='{plan.attempt_id}';",
                ),
                (
                    "cancelled",
                    f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE request_id='{plan.attempt_id}';",
                ),
                (
                    "lease",
                    f"UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE request_id='{plan.attempt_id}';",
                ),
                (
                    "risk",
                    f"UPDATE gmi.product_jobs SET reserved_units=reserved_units+1 WHERE request_id='{plan.attempt_id}';",
                ),
            ):
                proof.run(
                    f"{number}-{label}-refused",
                    ctx + mutation + call,
                    owner=1,
                    error="P0001",
                )
                refusals += 1
        result = json.loads(proof.run(f"{number}-atomic-start", ctx + call, owner=1))
        assert result["started"] and not result["replayed"]
        state = ProductAttempt.model_validate_json(json.dumps(result["attempt"]))
        assert (
            state.execution_budget == plan.budget
            and state.source_charges == plan.source_charges
        )
        after = snapshot(proof, f"{number}-saved-start")
        replay = json.loads(
            proof.run(f"{number}-lost-response-replay", ctx + call, owner=1)
        )
        assert (
            replay["started"]
            and replay["replayed"]
            and replay["attempt"] == result["attempt"]
        )
        assert snapshot(proof, f"{number}-replay-no-extra-writes") == after
        plans.append(plan)
    return plans, dict(start_cases=len(plans), start_refusals=refusals)


def readback(proof: Proof, plans: list[AutomaticResearchPlan]) -> dict[str, Any]:
    rows = json.loads(
        proof.run(
            "independent-saved-checkpoints-and-day",
            """
SELECT jsonb_build_object('rows',(SELECT jsonb_agg(jsonb_build_object(
 'plan',p.plan,'state',a.state,'checkpoint',convert_from(j.execution_checkpoint_content,'UTF8')::jsonb,
 'checkpoint_hash',j.execution_checkpoint_sha256,
 'actual_hash',encode(sha256(j.execution_checkpoint_content),'hex'),
 'validated',gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content))
 ORDER BY p.attempt_id)
 FROM gmi.automatic_research_plans p JOIN gmi.product_jobs j
 ON (j.owner_user_id,j.request_id)=(p.owner_user_id,p.attempt_id)
 JOIN gmi.daily_product_attempts a
 ON (a.owner_user_id,a.attempt_id)=(p.owner_user_id,p.attempt_id)),
 'usage',(SELECT usage FROM gmi.daily_product_days),
 'operations',(SELECT count(*) FROM gmi.daily_product_operations),
 'web_calls',(SELECT count(*) FROM gmi.official_web_collection_records))
""",
        )
    )
    assert isinstance(rows, dict)
    attempts: list[ProductAttempt] = []
    for raw, plan in zip(rows["rows"], plans, strict=True):
        actual = AutomaticResearchPlan.model_validate_json(json.dumps(raw["plan"]))
        attempt = ProductAttempt.model_validate_json(json.dumps(raw["state"]))
        saved = ProductJobCheckpoint.model_validate_json(json.dumps(raw["checkpoint"]))
        assert actual == plan and raw["validated"] == raw["checkpoint"]
        assert raw["checkpoint_hash"] == raw["actual_hash"]
        saved.require_bound(
            ProductExecutionContext(
                plan.owner_user_id, plan.attempt_id, plan.request_sha256
            ),
            ProductJobQuote.automatic(plan),
            plan,
            attempt,
        )
        assert not saved.completed and attempt.result is None
        attempts.append(attempt)
    usage = DailyUsage.from_attempts(
        attempts[0].owner_user_id, attempts[0].window, attempts
    )
    assert DailyUsage.model_validate_json(json.dumps(rows["usage"])) == usage
    assert (
        usage.reserved_attempts == 4
        and usage.paid_attempts == 0
        and usage.successful_reports == 0
    )
    assert rows["operations"] == 0 and rows["web_calls"] == 0
    return rows


def tampering(proof: Proof, plan: AutomaticResearchPlan) -> int:
    raw = json.loads(
        proof.run(
            "checkpoint-tamper-fixture",
            f"SELECT convert_from(execution_checkpoint_content,'UTF8')::jsonb FROM gmi.product_jobs WHERE request_id='{plan.attempt_id}'",
        )
    )
    failures = 0
    for label in (
        "version",
        "inventory",
        "deadline",
        "source",
        "quote_source",
        "model_only_risk",
        "foreign",
    ):
        value = deepcopy(raw)
        mutation = ""
        if label == "version":
            value["version"] = "product-job-checkpoint-v2"
        elif label == "inventory":
            value["inventory"]["version"] = "product-phase-inventory-v2"
        elif label == "deadline":
            value["execution_deadline"] = (
                plan.deadline_at + timedelta(seconds=1)
            ).isoformat()
        elif label == "source":
            mutation = f"ALTER TABLE gmi.daily_product_attempts DISABLE TRIGGER competition_product_budget_guard; UPDATE gmi.daily_product_attempts SET state=state-'source_charges' WHERE attempt_id='{plan.attempt_id}';"
        elif label == "quote_source":
            mutation = f"UPDATE gmi.product_jobs SET quote_content=convert_to((convert_from(quote_content,'UTF8')::jsonb-'source_reservations')::text,'UTF8') WHERE request_id='{plan.attempt_id}'; UPDATE gmi.product_jobs SET quote_sha256=encode(sha256(quote_content),'hex') WHERE request_id='{plan.attempt_id}';"
            # The call below matches the forged digest, isolating the source check.
        elif label == "model_only_risk":
            mutation = f"UPDATE gmi.product_jobs SET reserved_units=reserved_units-1 WHERE request_id='{plan.attempt_id}';"
        else:
            value["owner_user_id"] = identity(2)
        content = (
            f"convert_to(jsonb_set({value_sql(value)},'{{quote_sha256}}',to_jsonb(j.quote_sha256))::text,'UTF8')"
            if label == "quote_source"
            else bytea(value)
        )
        proof.run(
            label + "-checkpoint-refused",
            mutation
            + f"SELECT gmi.validate_product_job_checkpoint(j,{content}) FROM gmi.product_jobs j WHERE request_id='{plan.attempt_id}'",
            error="P0001",
        )
        failures += 1
    return failures


def catalog(proof: Proof) -> int:
    actual = json.loads(
        proof.run(
            "independent-private-function-bodies",
            """
SELECT jsonb_object_agg(p.oid::regprocedure::text,jsonb_build_object('body',p.prosrc,
 'public',EXISTS(SELECT 1 FROM aclexplode(p.proacl) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
 'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE')))
 FROM pg_proc p WHERE p.pronamespace='gmi'::regnamespace
""",
        )
    )
    for signature, body in definitions():
        found = actual["gmi." + signature]
        assert found["body"] in body and not found["public"] and not found["runtime"]
    return len(definitions())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("New proof output in an existing directory required.")
    proof = Proof(args.container, args.output)
    install(proof)
    plans, result = cases(proof)
    result["checkpoint_refusals"] = tampering(proof, plans[-1])
    observed = readback(proof, plans)
    result["private_bodies"] = catalog(proof)
    args.output.write_text(
        json.dumps(
            dict(status="passed", result=result, readback=observed, calls=proof.calls),
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
