"""Networkless target handoff proof; synthetic upstream seals and auth/fee guards.

Actual checkpoint validation, lease fencing, atomic handoff and stored read run.
Downstream reference helpers reject unconditionally: this does not accept B/news,
full schema transition triggers, reauthorization or a production worker path.
"""

# Fixed SQL and synthetic fixtures only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as seals
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import (
    product_job_commercial_checkpoint as validation,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_handoff as handoff,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_inventory as inventory,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_reference as reference,
)
from game_market_intel.storage.postgresql import product_job_phase_schema as predecessor
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_checkpoint_postgresql import install_seal_fixture
from tools.verification.gamalytic_comparison_owned_postgresql import (
    install as install_parents,
)
from tools.verification.gamalytic_input_postgresql import context, fixture, seed
from tools.verification.gamalytic_target_postgresql import binding, bytea

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs
    from test_automatic_news_planning import attempt
    from test_gamalytic_presentation import saved
    from test_product_job_checkpoint import receipt
else:
    from tests.unit.test_automatic_gamalytic_target import Inputs
    from tests.unit.test_automatic_news_planning import attempt
    from tests.unit.test_gamalytic_presentation import saved
    from tests.unit.test_product_job_checkpoint import receipt


VALIDATE = validation.validation(
    news.TRANSFORMS[predecessor.VALIDATE_SIGNATURE](predecessor.VALIDATE)
)
SNAPSHOT = """SELECT jsonb_build_object(
    'attempts',(SELECT jsonb_agg(state ORDER BY owner_user_id) FROM gmi.daily_product_attempts),
    'plans',(SELECT jsonb_agg(to_jsonb(p) ORDER BY owner_user_id) FROM gmi.automatic_research_plans p),
    'seals',(SELECT jsonb_agg(to_jsonb(s) ORDER BY owner_user_id) FROM gmi.gamalytic_collection_phases s),
    'reports',(SELECT count(*) FROM gmi.automatic_reports),
    'operations',(SELECT count(*) FROM gmi.daily_product_operations))"""
JOBS = """SELECT jsonb_agg(jsonb_build_object(
    'owner',owner_user_id,'revision',revision,'fence',fence,'worker',worker_id,
    'lease',lease_expires_at,'state',state,'report',report_id,'phase',phase,
    'execution_deadline',execution_deadline,'reserved_units',reserved_units,
    'checkpoint',convert_from(execution_checkpoint_content,'UTF8')::jsonb,
    'checkpoint_sha256',execution_checkpoint_sha256,
    'events',(SELECT count(*) FROM gmi.product_job_events e
        WHERE e.owner_user_id=j.owner_user_id AND e.request_id=j.request_id))
    ORDER BY owner_user_id) FROM gmi.product_jobs j"""


def install(proof: Proof) -> None:
    install_parents(proof)
    rejecting = "".join(
        f"""CREATE FUNCTION gmi.product_job_{kind}_reference(gmi.product_jobs,timestamptz)
        RETURNS jsonb LANGUAGE plpgsql AS $reject$
        BEGIN RAISE EXCEPTION 'Unverified downstream fixture'; END; $reject$;"""
        for kind in ("collection", "news", "strategy", "translation")
    )
    proof.run(
        "checkpoint-fixture-definitions",
        """ALTER TABLE gmi.automatic_report_artifacts ADD COLUMN byte_count integer;
        CREATE TABLE gmi.application_sessions(session_id uuid,user_id uuid,
            idle_expires_at timestamptz,absolute_expires_at timestamptz);
        CREATE TABLE gmi.daily_product_operations(owner_user_id uuid,attempt_id uuid);
        CREATE FUNCTION gmi.password_policy_lock() RETURNS void LANGUAGE sql AS 'SELECT';
        INSERT INTO gmi.users VALUES('00000000-0000-0000-0000-000000000004');
        """
        + seals.DDL
        + inventory.INVENTORY
        + reference.REFERENCE
        + rejecting
        + VALIDATE
        + handoff.HANDOFF
        + predecessor.READ,
        role="postgres",
    )
    commands = [
        "GRANT SELECT ON gmi.application_sessions,gmi.daily_product_operations TO gmi_auth_function_owner",
        "GRANT INSERT,SELECT ON gmi.product_job_events TO gmi_auth_function_owner",
    ]
    for signature in (
        inventory.SIGNATURE,
        reference.SIGNATURE,
        predecessor.VALIDATE_SIGNATURE,
        handoff.SIGNATURE,
        predecessor.READ_SIGNATURE,
        "password_policy_lock()",
    ):
        commands += [
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
        ]
    proof.run("checkpoint-private-ownership", ";".join(commands), role="postgres")


def where(case: Inputs) -> str:
    return f"owner_user_id='{case.context.owner_user_id}' AND request_id='{case.context.attempt_id}'"


def advance(case: Inputs) -> str:
    return context(case) + (
        f"SELECT encode(gmi.handoff_product_job_commercial('{case.context.owner_user_id}',"
        f"'{case.context.attempt_id}','commercial_target'),'hex')"
    )


def validate(case: Inputs, value: dict[str, Any] | None = None) -> str:
    data = "execution_checkpoint_content" if value is None else bytea(value)
    return f"SELECT gmi.validate_product_job_checkpoint(j,{data}) FROM gmi.product_jobs j WHERE {where(case)}"


def parse(raw: str, case: Inputs) -> ProductJobCheckpoint:
    value = ProductJobCheckpoint.model_validate_json(bytes.fromhex(raw))
    value.require_bound(case.context, case.quote, case.execution, case.attempt)
    value.require_continuation(case.checkpoint)
    return value


def old_case(base: Inputs) -> Inputs:
    data = base.current_policy.model_dump()
    data.update(
        version="uniform-research-policy-v7",
        gamalytic=None,
        revision=data["revision"] + 1,
    )
    policy = UniformResearchPolicy.model_validate(data)
    plan = AutomaticResearchPlan.model_validate(
        {
            **base.execution.model_dump(),
            "version": "automatic-research-plan-v5",
            "policy": policy,
        }
    )
    quote = ProductJobQuote.automatic(plan)
    return replace(
        base,
        execution=plan,
        current_policy=policy,
        attempt=attempt(plan),
        quote=quote,
        checkpoint=receipt(plan, quote),
    )


def read(proof: Proof, case: Inputs, owner: int) -> str:
    return proof.run(
        "owned-historical-checkpoint-read",
        f"SELECT encode(gmi.read_product_job_checkpoint('{case.context.owner_user_id}',"
        f"'{case.context.attempt_id}'),'hex')",
        owner=owner,
    )


def rejected_guards(proof: Proof, case: Inputs) -> None:
    for label, alteration, message in (
        (
            "wrong-worker",
            f"SET LOCAL app.product_job_worker='{identity(501)}';",
            "lease unavailable",
        ),
        ("wrong-fence", "SET LOCAL app.product_job_fence='2';", "lease unavailable"),
        (
            "wrong-session",
            f"SET LOCAL app.password_session_id='{identity(401)}';",
            "lease unavailable",
        ),
        (
            "authentication",
            "SET LOCAL test.authentication='deny';",
            "authentication unavailable",
        ),
        ("fees", "SET LOCAL test.fees='deny';", "execution context unavailable"),
    ):
        # Override context after setting the correct baseline.
        command = context(case) + alteration + advance(case)[len(context(case)) :]
        proof.run("handoff-reject-" + label, command, owner=1, error=message)
    for label, change, message in (
        (
            "cancelled",
            "cancellation_requested_at=clock_timestamp()",
            "lease unavailable",
        ),
        (
            "expired-lease",
            "lease_expires_at=clock_timestamp()-interval '1 second'",
            "lease unavailable",
        ),
        ("missing-seal", "unused", "saved binding differs"),
    ):
        mutate = (
            f"DELETE FROM gmi.gamalytic_collection_phases WHERE owner_user_id='{case.context.owner_user_id}';"
            if label == "missing-seal"
            else f"UPDATE gmi.product_jobs SET {change} WHERE {where(case)};"
        )
        proof.run(
            "handoff-reject-" + label,
            mutate
            + "SET LOCAL ROLE gmi_auth_function_owner;"
            + f"SET LOCAL app.current_user_id='{identity(1)}';"
            + advance(case),
            role="postgres",
            error=message,
        )
    proof.run(
        "foreign-handoff", advance(case), owner=2, error="handoff execution unavailable"
    )


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    now = datetime.now(UTC) - timedelta(seconds=10)
    cases = [fixture(n, now, empty=n == 3) for n in (1, 2, 3, 4)]
    cases[3] = old_case(cases[3])
    for index, case in enumerate(cases, 1):
        seed(proof, case)
        duration = 300 if index == 3 else 7200
        proof.run(
            "synthetic-session-coverage",
            f"INSERT INTO gmi.application_sessions VALUES('{identity(400)}','{identity(index)}',"
            f"'{(now + timedelta(seconds=duration)).isoformat()}','{(now + timedelta(hours=2)).isoformat()}')",
            role="postgres",
        )
        assert json.loads(
            proof.run("initial-checkpoint-validation", validate(case), owner=index)
        ) == case.checkpoint.model_dump(mode="json")
        if index == 4:
            continue
        bound = binding(case, now)
        with patch("tests.unit.test_gamalytic_presentation.phase", return_value=bound):
            outcome = saved(states=("failure",) if index == 2 else ())
        install_seal_fixture(proof, outcome)
    old = cases[3]
    initial_old = read(proof, old, 4)
    before = proof.run("independent-before", SNAPSHOT, role="postgres")
    before_jobs = proof.run("independent-jobs-before", JOBS, role="postgres")
    normal = cases[0]
    rejected_guards(proof, normal)
    assert (
        proof.run("guard-failures-atomic-readback", JOBS, role="postgres")
        == before_jobs
    )
    for field, replacement in (
        ("version", "product-job-checkpoint-v1"),
        ("plan_sha256", "f" * 64),
        ("quote_sha256", "f" * 64),
        ("owner_user_id", identity(2)),
    ):
        value = {**normal.checkpoint.model_dump(mode="json"), field: replacement}
        proof.run(
            "checkpoint-reject-" + field,
            validate(normal, value),
            owner=1,
            error="P0001",
        )
    command = advance(normal)
    with ThreadPoolExecutor(max_workers=2) as pool:
        raced = list(
            pool.map(
                lambda _: proof.run("atomic-handoff-race", command, owner=1), range(2)
            )
        )
    assert raced[0] == raced[1]
    accepted = parse(raced[0], normal)
    assert accepted.current and accepted.current.phase == "research"
    next_deadline = accepted.current.deadline_at
    assert len(accepted.completed) == 1
    assert read(proof, normal, 1) == raced[0]
    assert proof.run("response-loss-replay", command, owner=1) == raced[0]
    # Reordering or extending even a sealed completed phase remains invalid.
    mutations: tuple[tuple[str, Callable[[dict[str, Any]], None]], ...] = (
        (
            "changed-completed-clock",
            lambda d: d["completed"][0].update(
                started_at=(now + timedelta(seconds=1)).isoformat()
            ),
        ),
        (
            "changed-result-hash",
            lambda d: d["completed"][0]["reference"].update(content_sha256="f" * 64),
        ),
        (
            "target-invented-report",
            lambda d: d["completed"][0]["reference"].update(
                report_id="report-000000000001"
            ),
        ),
        (
            "next-phase-deadline",
            lambda d: d["current"].update(
                deadline_at=(next_deadline + timedelta(seconds=1)).isoformat()
            ),
        ),
    )
    for label, mutate in mutations:
        changed = deepcopy(accepted.model_dump(mode="json"))
        mutate(changed)
        proof.run(label, validate(normal, changed), owner=1, error="P0001")
    failed = parse(
        proof.run("ordinary-source-failure-handoff", advance(cases[1]), owner=2),
        cases[1],
    )
    assert failed.current and failed.current.phase == "research"
    paused_raw = proof.run("zero-call-auth-pause", advance(cases[2]), owner=3)
    paused = parse(paused_raw, cases[2])
    assert paused.current is None and len(paused.completed) == 1
    assert paused.next_phase == "research"
    assert read(proof, cases[2], 3) == paused_raw
    proof.run(
        "paused-stale-executor-denied",
        advance(cases[2]),
        owner=3,
        error="lease unavailable",
    )
    assert read(proof, old, 4) == initial_old
    proof.run(
        "old-cannot-enter-commercial",
        advance(old),
        owner=4,
        error="requires its frozen successor",
    )
    assert (
        proof.run("independent-after-conservation", SNAPSHOT, role="postgres") == before
    )
    jobs = json.loads(proof.run("independent-jobs-after", JOBS, role="postgres"))
    for index, row in enumerate(jobs):
        original = json.loads(before_jobs)[index]
        assert row["execution_deadline"] == original["execution_deadline"]
        assert (
            row["reserved_units"] == original["reserved_units"]
            and row["report"] is None
        )
        assert row["events"] == (0 if index == 3 else 1)
        assert row["revision"] == (1 if index == 3 else 2)
        assert row["fence"] == (2 if index == 2 else 1)
        assert row["state"] == ("awaiting_auth" if index == 2 else "processing")
        assert (row["worker"] is None) == (index == 2)
        assert (row["lease"] is None) == (index == 2)
    attempt_rows = json.loads(before)["attempts"]
    for data in attempt_rows:
        stored_attempt = ProductAttempt.model_validate_json(json.dumps(data))
        usage = DailyUsage.from_attempts(
            stored_attempt.owner_user_id, stored_attempt.window, (stored_attempt,)
        )
        assert not stored_attempt.successful_report
        assert stored_attempt.original is None and stored_attempt.result is None
        assert all(stage.state == "planned" for stage in stored_attempt.stages)
        assert usage.successful_reports == 0
    return {
        "status": "passed",
        "jobs": jobs,
        "unchanged_parent_sha256": sha256(before.encode()).hexdigest(),
        "scope": "target handoff, old initial read, atomic replay, auth pause; downstream and full triggers NOT RUN",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        report = verify(proof)
    except Exception as error:
        args.output.write_text(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "calls": proof.calls,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps({**report, "calls": proof.calls}, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
