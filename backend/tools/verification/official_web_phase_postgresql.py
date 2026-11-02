"""Native phase admission/handoff proof with synthetic account and sealed parents.

Actual checkpoint, lease, phase and handoff bodies execute. Synthetic publication
fixtures do not prove publisher permission, web recovery, claims or a whole worker.
No provider calls, runtime grants or installation outside the isolated container.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid5

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as result
from game_market_intel.storage.postgresql import gamalytic_phase_schema as phase
from game_market_intel.storage.postgresql import news_binding_values as values
from game_market_intel.storage.postgresql import product_job_claims as claims
from game_market_intel.storage.postgresql import product_job_execution as execution
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import product_job_phase_model as model
from game_market_intel.storage.postgresql import product_job_phase_source as source
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_target_postgresql import bytea
from tools.verification.official_web_admission_postgresql import current_policy, sample
from tools.verification.official_web_checkpoint_postgresql import (
    context,
    seed,
    snapshot,
    start_sql,
)
from tools.verification.official_web_checkpoint_postgresql import (
    definitions as start_definitions,
)
from tools.verification.official_web_checkpoint_postgresql import (
    install as start_install,
)

if TYPE_CHECKING:
    from test_official_web_phase_access import PREDECESSORS
else:
    from tests.unit.test_official_web_phase_access import PREDECESSORS

# Fixed synthetic fixture SQL; never production or caller-selected identifiers.
# ruff: noqa: E501


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        *(
            (signature, transform(previous))
            for signature, transform, previous in PREDECESSORS
        ),
        (execution.REQUIRE_SIGNATURE, execution.REQUIRE),
        (source.PHASE_SIGNATURE, source.PHASE),
        (values.TIME_SIGNATURE, values.TIME),
        (claims.AUTH_SIGNATURE, coverage.authorization(claims.AUTH)),
    )


def install(proof: Proof) -> None:
    start_install(proof)
    proof.run(
        "phase-parents",
        phase.DDL
        + result.DDL
        + """
ALTER TABLE gmi.daily_product_operations ADD COLUMN kind text;
CREATE FUNCTION gmi.probe_handoff_failure() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF current_setting('probe.fail_handoff',true)='true'
 AND NEW.execution_checkpoint_content IS DISTINCT FROM OLD.execution_checkpoint_content
 THEN RAISE EXCEPTION 'Synthetic handoff write failure.'; END IF; RETURN NEW; END $$;
CREATE TRIGGER probe_handoff_failure BEFORE UPDATE ON gmi.product_jobs
 FOR EACH ROW EXECUTE FUNCTION gmi.probe_handoff_failure();
""",
    )
    bodies = definitions()
    # Later phases are outside this proof. PostgreSQL resolves their signatures
    # in a false branch; unexpected execution must fail, never grant custody.
    for name in ("collection", "news", "strategy", "translation"):
        proof.run(
            "unreached-reference-" + name,
            f"""CREATE FUNCTION gmi.product_job_{name}_reference(gmi.product_jobs,timestamptz)
 RETURNS jsonb LANGUAGE plpgsql AS $$ BEGIN
 RAISE EXCEPTION 'Uncovered reference executed in phase fixture.'; END $$;
 REVOKE ALL ON FUNCTION gmi.product_job_{name}_reference(gmi.product_jobs,timestamptz) FROM PUBLIC;""",
        )
    proof.run(
        "private-phase-definitions",
        "\n".join(
            body.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
            for _, body in bodies
        )
        + "\n".join(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in bodies
        ),
    )


def saved(proof: Proof, plan: AutomaticResearchPlan) -> ProductJobCheckpoint:
    value = proof.run(
        "independent-current-checkpoint",
        f"SELECT convert_from(execution_checkpoint_content,'UTF8')::jsonb FROM gmi.product_jobs WHERE request_id='{plan.attempt_id}'",
    )
    return ProductJobCheckpoint.model_validate_json(value)


def seal_fixture(proof: Proof, plan: AutomaticResearchPlan) -> None:
    """Seed typed missing-identity publication, never claim publisher execution."""
    cp = saved(proof, plan)
    assert cp.current is not None and cp.current.phase == "commercial_target"
    binding = GamalyticPhaseBinding.model_validate(
        dict(
            owner_user_id=plan.owner_user_id,
            attempt_id=plan.attempt_id,
            request_sha256=plan.request_sha256,
            execution_sha256=plan.sha256,
            policy_sha256=plan.policy.sha256,
            preview=dict(
                version="automatic-gamalytic-target-v1",
                execution_sha256=plan.sha256,
                command_sha256="a" * 64,
                identity_sha256="b" * 64,
                phase=cp.current.model_dump(),
                operation_id=uuid5(
                    plan.attempt_id, "gamalytic:commercial_target:" + plan.sha256
                ),
                metric_scope="steam_game",
                purchase_option_not_measured=False,
                collection=None,
                omission="missing_steam_identity",
            ),
        )
    )
    seal = GamalyticPhaseResult(
        binding=binding, records=(), completed_at=datetime.now(UTC)
    )
    assert seal.completed_at < cp.current.deadline_at
    body, sealed = (
        bytea(binding.model_dump(mode="json")),
        bytea(seal.model_dump(mode="json")),
    )
    proof.run(
        "synthetic-typed-sealed-target",
        f"""INSERT INTO gmi.gamalytic_collection_phases(
 owner_user_id,attempt_id,phase,operation_id,content,sha256,binding,registered_at,
 result_content,result_sha256,published_at)
 VALUES('{plan.owner_user_id}','{plan.attempt_id}','commercial_target',
 '{binding.preview.operation_id}',{body},encode(sha256({body}),'hex'),
 convert_from({body},'UTF8')::jsonb,'{cp.current.started_at.isoformat()}',
 {sealed},encode(sha256({sealed}),'hex'),'{seal.completed_at.isoformat()}');""",
        owner=1,
    )


def refuse(proof: Proof, name: str, sql: str, reason: str) -> None:
    proof.run(name, sql, owner=1, error="P0001")
    assert reason in proof.calls[-1]["stderr"]


def model_call(plan: AutomaticResearchPlan, kind: str = "research") -> str:
    assert kind in {"research", "news", "strategy", "translation"}
    return f"SELECT gmi.require_product_job_model_phase('{plan.owner_user_id}','{plan.attempt_id}','{kind}')"


def source_call(plan: AutomaticResearchPlan, kind: str = "research") -> str:
    assert kind in {"research", "news"}
    return f"SELECT gmi.require_product_job_source_phase(j,'{kind}') FROM gmi.product_jobs j WHERE request_id='{plan.attempt_id}'"


def cases(proof: Proof) -> list[AutomaticResearchPlan]:
    plans = []
    for number, (version, included) in enumerate(
        ((7, False), (8, False), (9, False), (9, True)), 201
    ):
        policy = current_policy(
            comparisons=3, ongoing=True, included=included, version=version
        ).model_copy(update=dict(revision=number))
        plan, command, _ = sample(policy, translated=True)
        plan = plan.model_copy(update=dict(attempt_id=UUID(int=number)))
        seed(proof, plan, command, ProductJobQuote.automatic(plan))
        started = json.loads(
            proof.run(f"{number}-start", context(plan) + start_sql(plan), owner=1)
        )
        assert started["started"]
        ctx = context(plan)
        if version >= 8:
            before = snapshot(proof, f"{number}-before-target")
            refuse(
                proof,
                f"{number}-model-before-phase",
                ctx + model_call(plan),
                "not current",
            )
            refuse(
                proof,
                f"{number}-source-before-phase",
                ctx + source_call(plan),
                "not current",
            )
            handoff = f"SELECT encode(gmi.handoff_product_job_commercial('{plan.owner_user_id}','{plan.attempt_id}','commercial_target'),'hex')"
            refuse(proof, f"{number}-no-seal", ctx + handoff, "no prior sealed result")
            assert snapshot(proof, f"{number}-refusals-preserve-start") == before
            seal_fixture(proof, plan)
            refuse(
                proof,
                f"{number}-handoff-write-failure",
                ctx + "SET LOCAL probe.fail_handoff='true';" + handoff,
                "Synthetic handoff write failure.",
            )
            assert snapshot(proof, f"{number}-handoff-rollback") == before
            first = proof.run(f"{number}-handoff", ctx + handoff, owner=1)
            after = snapshot(proof, f"{number}-after-handoff")
            assert (
                proof.run(f"{number}-lost-handoff-response", ctx + handoff, owner=1)
                == first
            )
            assert snapshot(proof, f"{number}-replay-conservation") == after
            for key in ("attempts", "days", "daily_events", "plans"):
                assert after[key] == before[key]
        else:
            after = snapshot(proof, f"{number}-legacy-current")

        assert (
            proof.run(f"{number}-research-model", ctx + model_call(plan), owner=1)
            == "t"
        )
        assert (
            proof.run(f"{number}-research-source", ctx + source_call(plan), owner=1)
            == "t"
        )
        refuse(
            proof,
            f"{number}-future-model",
            ctx + model_call(plan, "news"),
            "not current",
        )
        refuse(
            proof,
            f"{number}-future-source",
            ctx + source_call(plan, "news"),
            "not current",
        )
        for label, mutation in (
            ("worker", f"SET LOCAL app.product_job_worker='{identity(99)}';"),
            ("fence", "SET LOCAL app.product_job_fence='2';"),
            (
                "cancel",
                f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE request_id='{plan.attempt_id}';",
            ),
            (
                "lease",
                f"UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE request_id='{plan.attempt_id}';",
            ),
        ):
            refuse(
                proof,
                f"{number}-{label}",
                ctx + mutation + model_call(plan),
                "Product job execution lease unavailable.",
            )
        short = f"UPDATE gmi.application_sessions SET idle_expires_at=clock_timestamp()+interval '1 second' WHERE user_id='{plan.owner_user_id}';"
        refuse(
            proof,
            f"{number}-short-session",
            ctx + short + model_call(plan),
            "session coverage",
        )
        if version == 9:
            refuse(
                proof,
                f"{number}-missing-source-hold",
                ctx
                + f"""
ALTER TABLE gmi.daily_product_attempts DISABLE TRIGGER competition_product_budget_guard;
UPDATE gmi.daily_product_attempts SET state=state-'source_charges' WHERE attempt_id='{plan.attempt_id}';
"""
                + model_call(plan),
                "source",
            )
        # Deterministic phase expiry without lengthening or rebasing stored clocks.
        body = dict(definitions())[model.SIGNATURE]
        assert body.count("    stamp:=clock_timestamp();") == 1
        fault = body.replace(
            "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1
        ).replace(
            "    stamp:=clock_timestamp();",
            "    stamp:=(value#>>'{current,deadline_at}')::timestamptz;",
            1,
        )
        refuse(
            proof,
            f"{number}-expired-phase",
            ctx + fault + model_call(plan),
            "budget exhausted",
        )
        assert (
            proof.run(
                f"{number}-rollback-restores-phase", ctx + model_call(plan), owner=1
            )
            == "t"
        )
        assert snapshot(proof, f"{number}-fault-conservation") == after
        plans.append(plan)
    return plans


def readback(proof: Proof, plans: list[AutomaticResearchPlan]) -> dict[str, Any]:
    observed = json.loads(
        proof.run(
            "independent-phase-and-accounting-readback",
            """
SELECT jsonb_build_object('rows',(SELECT jsonb_agg(jsonb_build_object(
 'plan',p.plan,'state',a.state,'checkpoint',convert_from(j.execution_checkpoint_content,'UTF8')::jsonb,
 'valid',gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content),
 'hash_matches',j.execution_checkpoint_sha256=encode(sha256(j.execution_checkpoint_content),'hex'))
 ORDER BY p.attempt_id) FROM gmi.automatic_research_plans p
 JOIN gmi.product_jobs j ON(j.owner_user_id,j.request_id)=(p.owner_user_id,p.attempt_id)
 JOIN gmi.daily_product_attempts a ON(a.owner_user_id,a.attempt_id)=(p.owner_user_id,p.attempt_id)),
 'usage',(SELECT usage FROM gmi.daily_product_days),
 'model_operations',(SELECT count(*) FROM gmi.daily_product_operations),
 'web_journals',(SELECT count(*) FROM gmi.official_web_collection_records))
""",
            owner=1,
        )
    )
    if not isinstance(observed, dict):
        raise AssertionError("Independent readback requires an object.")
    attempts = []
    for row, plan in zip(observed["rows"], plans, strict=True):
        attempt = ProductAttempt.model_validate_json(json.dumps(row["state"]))
        cp = ProductJobCheckpoint.model_validate_json(json.dumps(row["checkpoint"]))
        assert row["valid"] == row["checkpoint"] and row["hash_matches"]
        assert (
            AutomaticResearchPlan.model_validate_json(json.dumps(row["plan"])) == plan
        )
        cp.require_bound(
            ProductExecutionContext(
                plan.owner_user_id, plan.attempt_id, plan.request_sha256
            ),
            ProductJobQuote.automatic(plan),
            plan,
            attempt,
        )
        assert cp.current is not None and cp.current.phase == "research"
        assert len(cp.completed) == (
            0 if plan.version == "automatic-research-plan-v5" else 1
        )
        assert (
            attempt.original is None
            and attempt.result is None
            and not attempt.successful_report
        )
        assert attempt.source_charges == plan.source_charges
        attempts.append(attempt)
    usage = DailyUsage.from_attempts(
        attempts[0].owner_user_id, attempts[0].window, attempts
    )
    assert DailyUsage.model_validate_json(json.dumps(observed["usage"])) == usage
    assert (usage.reserved_attempts, usage.paid_attempts, usage.successful_reports) == (
        4,
        0,
        0,
    )
    assert observed["model_operations"] == observed["web_journals"] == 0
    return observed


def catalog(proof: Proof) -> int:
    rows = json.loads(
        proof.run(
            "independent-private-phase-catalog",
            """
SELECT jsonb_object_agg(p.oid::regprocedure::text,jsonb_build_object('body',p.prosrc,
 'public',EXISTS(SELECT 1 FROM aclexplode(p.proacl) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
 'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE')))
 FROM pg_proc p WHERE p.pronamespace='gmi'::regnamespace
""",
        )
    )
    expected = dict((*start_definitions(), *definitions()))
    for signature, body in expected.items():
        actual = rows["gmi." + signature]
        assert actual["body"] in body and not actual["public"] and not actual["runtime"]
    return len(expected)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("New proof output in an existing directory required.")
    proof = Proof(args.container, args.output)
    install(proof)
    plans = cases(proof)
    observed = readback(proof, plans)
    result = dict(
        cases=len(plans),
        refusals=sum(row["expected_error"] is not None for row in proof.calls),
        private_bodies=catalog(proof),
        native_phase=True,
        publisher_fixture=True,
        whole_worker=False,
    )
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
