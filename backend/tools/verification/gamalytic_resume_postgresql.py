"""Networkless commercial continuation over real checkpoint and journal guards.

Account/fee admission remains an explicit fixture projection. Total deadlines now
use the actual versioned budget SQL, checked against every allowed source count.
Root/B/seals remain synthetic; the full successor installer is not proved here.
This proves eligibility and entered-phase replay, not fresh reauthorization,
worker takeover, full migration or any supplier/model/production operation.
"""

# Fixed synthetic SQL only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import (
    product_job_commercial_resume as commercial,
)
from game_market_intel.storage.postgresql import product_job_phase_resume as phase
from game_market_intel.storage.postgresql import product_job_resume as prior
from tools.verification.commercial_budget_postgresql import (
    install_and_verify,
    verify_state,
)
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_comparison_handoff_postgresql import Completion
from tools.verification.gamalytic_handoff_postgresql import JOBS, SNAPSHOT, where
from tools.verification.gamalytic_input_postgresql import context
from tools.verification.gamalytic_progress_postgresql import verify as progress
from tools.verification.gamalytic_target_postgresql import binding, bytea

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs

DEFINITIONS = (
    (commercial.READY_SIGNATURE, commercial.READY),
    (prior.COLLECTION_SIGNATURE, prior.COLLECTION),
    (
        prior.ELIGIBLE_SIGNATURE,
        commercial.eligible(news.TRANSFORMS[prior.ELIGIBLE_SIGNATURE](prior.ELIGIBLE)),
    ),
    (phase.SIGNATURE, dict(news.PHASE_HELPERS)[phase.SIGNATURE]),
    (
        prior.SIGNATURE,
        commercial.resume(news.TRANSFORMS[prior.SIGNATURE](prior.RESUME)),
    ),
)
JOURNALS = """SELECT jsonb_build_object(
    'calls',(SELECT jsonb_agg(to_jsonb(r) ORDER BY operation_id) FROM gmi.gamalytic_collection_records r),
    'quota',(SELECT jsonb_agg(to_jsonb(a) ORDER BY operation_id) FROM gmi.gamalytic_allowance_requests a),
    'events',(SELECT count(*) FROM gmi.gamalytic_collection_events))"""


def install(proof: Proof) -> None:
    proof.run(
        "resume-fixture-prerequisites",
        """CREATE TABLE gmi.research_cost_control(singleton integer,enabled boolean,policy jsonb);
        CREATE TABLE gmi.research_cost_owners(owner_user_id uuid,eligible boolean);
        CREATE TABLE gmi.private_research_members(owner_user_id uuid,trial_id text);
        CREATE TABLE gmi.report_translation_control(singleton integer,enabled boolean,policy jsonb);
        CREATE TABLE gmi.strategy_attempts(owner_user_id uuid,run_id uuid);
        INSERT INTO gmi.research_cost_owners SELECT user_id,true FROM gmi.users;
        INSERT INTO gmi.private_research_members SELECT user_id,'synthetic' FROM gmi.users;
        CREATE FUNCTION gmi.private_research_member(uuid,text) RETURNS boolean LANGUAGE sql
            AS 'SELECT COALESCE(current_setting(''test.member'',true)<>''deny'',true)';
        CREATE FUNCTION gmi.daily_product_operations_fenced(uuid,uuid) RETURNS boolean LANGUAGE sql
            AS 'SELECT COALESCE(current_setting(''test.fenced'',true)<>''deny'',true)';
        CREATE FUNCTION gmi.product_job_extension_resumable(gmi.product_jobs)
            RETURNS boolean LANGUAGE sql AS 'SELECT false';
        GRANT SELECT ON gmi.research_cost_control,gmi.research_cost_owners,
            gmi.private_research_members,gmi.report_translation_control,gmi.strategy_attempts
            TO gmi_auth_function_owner;""",
        role="postgres",
    )
    for signature, definition in DEFINITIONS:
        proof.run(
            "install-private-resume-helper",
            definition
            + f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            + f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;",
            role="postgres",
        )


def eligible(case: Inputs) -> str:
    return f"SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j WHERE {where(case)}"


def resume(case: Inputs, *, worker: int = 500, fence: int = 1) -> str:
    return (
        f"SELECT gmi.resume_product_job('{case.context.owner_user_id}',"
        f"'{case.context.attempt_id}','{identity(worker)}',{fence})"
    )


def conserved(proof: Proof, prefix: str) -> tuple[str, ...]:
    return tuple(
        proof.run(f"{prefix}-{index}", query, role="postgres")
        for index, query in enumerate((JOBS, SNAPSHOT, JOURNALS))
    )


def journal_states(proof: Proof, case: Inputs) -> None:
    bound = binding(case, datetime.now(UTC))
    assert len(bound.calls) == 1
    call = bound.calls[0]
    owner = case.context.owner_user_id.int
    observation = bytea(
        {
            "status_code": 404,
            "received_bytes": 0,
            "body_complete": True,
            "elapsed_ms": 20,
        }
    )
    release = bytea({"reason": "source_wait_expired"})
    failure = bytea({"reason": "gamalytic_unavailable"})
    sequences = (
        ("reserved", (), True),
        # Eligibility permits a new claim; only its publisher can seal omission.
        ("dispatched", (("dispatch", "NULL"),), True),
        ("returned", (("dispatch", "NULL"), ("observe", observation)), False),
        (
            "settled",
            (("dispatch", "NULL"), ("observe", observation), ("fail", failure)),
            True,
        ),
        ("released", (("release", release),), True),
    )
    for state, actions, allowed in sequences:
        transitions = "".join(
            f"r:=gmi.gamalytic_collection_command_internal('{call.owner_user_id}','{call.operation_id}',"
            f"'{call.sha256}',(r->>'revision')::integer,'{action}',{payload});"
            for action, payload in actions
        )
        proof.run(
            "resume-journal-" + state,
            context(case)
            + f"""DO $probe$ DECLARE r jsonb; j gmi.product_jobs; BEGIN
            r:=gmi.reserve_automatic_gamalytic_target('{call.owner_user_id}','{call.attempt_id}',
                {bytea(bound.model_dump(mode="json"))});
            {transitions}
            SELECT * INTO j FROM gmi.product_jobs WHERE {where(case)};
            IF r#>>'{{receipt,state}}'<>'{state}' OR
                gmi.product_job_resumable(j) IS DISTINCT FROM {str(allowed).lower()}
            THEN RAISE EXCEPTION 'Resume journal expectation differs'; END IF;
            RAISE EXCEPTION 'Verified journal state; rollback only'; END; $probe$""",
            owner=owner,
            error="Verified journal state; rollback only",
        )


class Observer:
    def __init__(self) -> None:
        self.observed: list[dict[str, Any]] = []
        self.budget: dict[str, Any] = {}

    def __call__(self, proof: Proof, case: Inputs) -> None:
        if not self.observed:
            self.budget = install_and_verify(proof)
            install(proof)
        plan = case.execution
        owner = case.context.owner_user_id.int
        clock = case.checkpoint.current
        assert clock
        proof.run(
            "fixture-current-policy",
            f"""UPDATE gmi.uniform_research_control SET revision={plan.policy.revision};
            DELETE FROM gmi.research_cost_control;
            INSERT INTO gmi.research_cost_control VALUES(1,true,
                convert_from({bytea(plan.root_cost.model_dump(mode="json"))},'UTF8')::jsonb);
            DELETE FROM gmi.report_translation_control;"""
            + (
                ""
                if plan.translation_cost is None
                else f"""INSERT INTO gmi.report_translation_control VALUES(1,true,
                   convert_from({bytea(plan.translation_cost.model_dump(mode="json"))},'UTF8')::jsonb);"""
            ),
            role="postgres",
        )
        before = conserved(proof, "resume-before")
        plan_binding = verify_state(
            proof,
            case.attempt.model_dump(mode="json"),
            negatives=not any(item["owner"] == owner for item in self.observed),
        )
        expected = (
            plan.version == "automatic-research-plan-v6"
            or case.attempt.original is not None
        )
        assert proof.run(
            "resume-eligibility", context(case) + eligible(case), owner=owner
        ) == ("t" if expected else "f")
        if expected:
            result = json.loads(
                proof.run(
                    "resume-entered-clock", context(case) + resume(case), owner=owner
                )
            )
            assert result["started"] is True and result["replayed"] is True
            restored = ProductAttempt.model_validate_json(json.dumps(result["attempt"]))
            assert restored == case.attempt
            completed_b = any(
                item.phase == "competition_collection"
                for item in case.checkpoint.completed
            )
            assert (result["collection_run_id"] is not None) == completed_b
            if owner == 1:
                for setting, value in (
                    ("app.password_session_id", identity(401)),
                    ("test.authentication", "deny"),
                    ("test.fees", "deny"),
                ):
                    proof.run(
                        "resume-access-denied",
                        context(case)
                        + f"SET LOCAL {setting}='{value}';"
                        + resume(case),
                        owner=owner,
                        error="P0001",
                    )
                proof.run(
                    "resume-stale-fence",
                    context(case) + resume(case, fence=2),
                    owner=owner,
                    error="P0001",
                )
                proof.run(
                    "resume-wrong-worker",
                    context(case) + resume(case, worker=501),
                    owner=owner,
                    error="P0001",
                )
        if owner == 1 and clock.phase == "commercial_target":
            journal_states(proof, case)
            for change in (
                "UPDATE gmi.uniform_research_control SET enabled=false;",
                "UPDATE gmi.research_cost_control SET enabled=false;",
                f"UPDATE gmi.research_cost_owners SET eligible=false WHERE owner_user_id='{plan.owner_user_id}';",
                "SET LOCAL test.member='deny';",
                "SET LOCAL test.fenced='deny';",
            ):
                proof.run(
                    "resume-current-authority-denied",
                    change
                    + "SET LOCAL ROLE gmi_auth_function_owner;"
                    + f"SET LOCAL app.current_user_id='{plan.owner_user_id}';"
                    + context(case)
                    + f"""DO $probe$ DECLARE j gmi.product_jobs; BEGIN
                    SELECT * INTO j FROM gmi.product_jobs WHERE {where(case)};
                    IF gmi.product_job_resumable(j) IS DISTINCT FROM false
                    THEN RAISE EXCEPTION 'Current authority unexpectedly allowed'; END IF;
                    RAISE EXCEPTION 'Verified authority denial; rollback only'; END; $probe$""",
                    role="postgres",
                    error="Verified authority denial; rollback only",
                )
        assert conserved(proof, "resume-after") == before
        self.observed.append(
            {
                "owner": owner,
                "phase": clock.phase,
                "plan_version": plan.version,
                "completed": [item.phase for item in case.checkpoint.completed],
                "eligible": expected,
                "plan_binding": plan_binding,
                "entered_clock_unchanged": True,
                "journal_risk_and_results_unchanged": True,
            }
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    observer, completion = Observer(), Completion()

    def complete(current: Proof, case: Inputs) -> Inputs:
        result = completion(current, case)
        observer(current, result)
        return result

    try:
        result = progress(
            proof,
            observe=observer,
            complete_comparisons=complete,
            prepare_allowance=lambda current: current.configure(1, True, 20),
            observe_initial=True,
        )
        assert len(observer.observed) == 11 and completion.result
        result.update(
            scope=__doc__,
            continuation=observer.observed,
            budget=observer.budget,
            commercial_completion=completion.result,
            actual_reauthorization_and_worker_takeover=False,
        )
    except Exception as error:
        result = {
            "status": "failed",
            "error_type": type(error).__name__,
            "error": str(error),
        }
        args.output.write_text(
            json.dumps({**result, "calls": proof.calls}, indent=2), encoding="utf-8"
        )
        raise
    args.output.write_text(
        json.dumps({**result, "calls": proof.calls}, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
