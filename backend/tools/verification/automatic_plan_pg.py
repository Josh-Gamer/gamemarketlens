"""Offline request-plan SQL acceptance; not normal-flow or production adoption."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    StageCharge,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tools.verification.automatic_plan_fixture import canonical, prepare
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]
BIND = text("SELECT gmi.bind_automatic_research_plan(:o,:p)")
CONFIGURE = text("SELECT gmi.configure_uniform_research_policy(:p,:enabled)")


@contextmanager
def transaction(runtime, proof):
    with authorization_scope(proof), Session(runtime.authenticated_engine) as s:
        with s.begin():
            set_transaction_local_owner_context(s, proof.owner)
            bind_transaction_authorization(s, proof.owner)
            yield s


def product(plan):
    stages = []
    for name, cost, kind in (
        ("extraction", plan.root_cost, "extraction"),
        ("synthesis", plan.root_cost, "synthesis"),
        ("strategic_synthesis", plan.model_plan.cost, "extraction"),
        ("strategic_review", plan.model_plan.cost, "synthesis"),
    ):
        stages.append(
            StageCharge(
                stage=name,
                cost_policy=cost,
                reserved_units=cost.reserve(kind),
                state="planned",
            )
        )
    return ProductAttempt(
        owner_user_id=plan.owner_user_id,
        attempt_id=plan.attempt_id,
        request_sha256=plan.request_sha256,
        policy_version="synthetic-component-v1",
        kind="report",
        window=DailyWindow.containing(plan.created_at),
        created_at=plan.created_at,
        stages=tuple(stages),
        execution_budget=plan.budget,
    )


def insert_parent(s, value, state=None):
    # Exercise the real restricted INSERT/trigger boundary. This component test
    # does not claim repository quota admission, which requires its frozen successor.
    usage = DailyUsage.from_attempts(value.owner_user_id, value.window, [value])
    s.execute(
        text(
            "INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) "
            "VALUES(:o,:d,CAST(:u AS jsonb)) ON CONFLICT(owner_user_id,day) DO NOTHING"
        ),
        dict(o=value.owner_user_id, d=value.window.day, u=usage.model_dump_json()),
    )
    s.execute(
        text(
            "INSERT INTO gmi.daily_product_attempts("
            "owner_user_id,attempt_id,day,revision,state,created_at,updated_at) "
            "VALUES(:o,:a,:d,1,CAST(:s AS jsonb),:t,:t)"
        ),
        dict(
            o=value.owner_user_id,
            a=value.attempt_id,
            d=value.window.day,
            s=value.model_dump_json() if state is None else json.dumps(state),
            t=value.created_at,
        ),
    )


def verify(resources, output):
    proofs, originals, policy, cost, admission = prepare(resources, output)
    admin, runtime, *_ = resources
    passed = []

    def rejected(label, action, *, states=("P0001",), message=None):
        before = snapshot_data(admin)
        try:
            action()
        except DBAPIError as error:
            assert error.orig.sqlstate in states, (label, error.orig.sqlstate)
            if message:
                assert message in str(error.orig), (label, str(error.orig))
        else:
            raise AssertionError(label + " was accepted")
        assert snapshot_data(admin) == before, label
        passed.append(label)

    def configure(value, enabled=True, engine=None):
        with (engine or runtime.operator_engine).begin() as c:
            assert c.scalar(CONFIGURE, dict(p=value, enabled=enabled))

    def raw(value):
        return json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

    for field, value in (
        ("audience", "everyone"),
        ("acceptance_owners", [str(proofs[0].owner)]),
        ("revision", True),
        ("maximum_comparisons", 6),
        ("history_days", 731),
        ("source_charge", None),
    ):
        changed = policy.model_dump(mode="json")
        changed[field] = value
        rejected("invalid policy " + field, lambda: configure(raw(changed)))
    changed = policy.model_dump(mode="json")
    changed["profile_permission"]["storage"] = False
    rejected("source storage permission", lambda: configure(raw(changed)))
    configure(canonical(policy))
    configure(canonical(policy))
    with admin.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM gmi.uniform_research_events")) == 1
    for engine in (runtime.authenticated_engine, runtime.auth_engine):
        rejected(
            "runtime cannot configure policy",
            lambda: configure(canonical(policy), engine=engine),
            states=("42501",),
        )
    admission(True)

    def new_plan(s, proof, game=0):
        now = s.scalar(text("SELECT clock_timestamp()"))
        selected = JointReportExport.model_validate_json(originals[game])
        return compile_research_plan(
            policy,
            ProductExecutionContext(proof.owner, uuid4(), "a" * 64),
            selected.descriptor.scope.research_object,
            cost,
            translation_cost=None,
            authorization=proof,
            now=now,
        )

    with transaction(runtime, proofs[0]) as s:
        plan = new_plan(s, proofs[0])
        assert s.scalar(BIND, dict(o=proofs[0].owner, p=canonical(plan))) == plan.sha256
        insert_parent(s, product(plan))
    with transaction(runtime, proofs[0]) as s:
        assert s.scalar(BIND, dict(o=proofs[0].owner, p=canonical(plan))) == plan.sha256
        assert bytes(
            s.scalar(
                text("SELECT gmi.read_automatic_research_plan(:o,:a)"),
                dict(o=proofs[0].owner, a=plan.attempt_id),
            )
        ) == canonical(plan)
    before_replay = snapshot_data(admin)
    with transaction(runtime, proofs[0]) as s:
        assert s.scalar(BIND, dict(o=proofs[0].owner, p=canonical(plan))) == plan.sha256
    assert snapshot_data(admin) == before_replay
    passed.append("exact replay has no writes or refreshed deadlines")

    def bind_only(content, proof=proofs[0], owner=None):
        with transaction(runtime, proof) as s:
            s.scalar(BIND, dict(o=owner or proof.owner, p=content))

    for field, value in (
        ("request_sha256", "b" * 64),
        ("selected_object_sha256", "c" * 64),
    ):
        changed = plan.model_dump(mode="json")
        changed[field] = value
        rejected(
            "changed replay " + field,
            lambda: bind_only(raw(changed)),
            message="replay differs",
        )
    rejected(
        "wrong owner",
        lambda: bind_only(canonical(plan), owner=proofs[1].owner),
        message="identity unavailable",
    )
    with transaction(runtime, proofs[1]) as s:
        unavailable = s.scalar(
            text("SELECT gmi.read_automatic_research_plan(:o,:a)"),
            dict(o=proofs[1].owner, a=plan.attempt_id),
        )
        assert unavailable is None
        unavailable = s.scalar(
            text("SELECT gmi.read_automatic_research_plan(:o,:a)"),
            dict(o=proofs[0].owner, a=plan.attempt_id),
        )
        assert unavailable is None
    passed.append("cross-owner read isolation")

    def eligibility_failure(statement):
        # Fault injection stays inside this fresh synthetic admin transaction.
        # The candidate function itself runs with the ordinary runtime role.
        with admin.connect() as c:
            tx = c.begin()
            try:
                c.execute(text(statement), dict(o=proofs[0].owner))
                c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                with authorization_scope(proofs[0]), Session(bind=c) as s:
                    set_transaction_local_owner_context(s, proofs[0].owner)
                    bind_transaction_authorization(s, proofs[0].owner)
                    candidate = new_plan(s, proofs[0])
                    s.scalar(BIND, dict(o=proofs[0].owner, p=canonical(candidate)))
            finally:
                tx.rollback()

    for label, statement in (
        (
            "ineligible cost owner",
            "UPDATE gmi.research_cost_owners SET eligible=false WHERE owner_user_id=:o",
        ),
        (
            "disabled membership",
            "UPDATE gmi.private_research_members SET enabled=false "
            "WHERE owner_user_id=:o",
        ),
    ):
        rejected(
            label, lambda: eligibility_failure(statement), message="authority differs"
        )
    with admin.connect() as c:
        for profiles in range(7):
            for histories in range(2):
                budget = AutomaticProductBudget(
                    policy_revision=1,
                    plan_sha256="a" * 64,
                    profiles=profiles,
                    histories=histories,
                )
                seconds = c.scalar(
                    text("SELECT gmi.automatic_product_seconds(CAST(:b AS jsonb))"),
                    dict(b=budget.model_dump_json()),
                )
                assert seconds == budget.lease_seconds("report")
        deadline = c.scalar(
            text("SELECT gmi.daily_product_deadline(CAST(:s AS jsonb))"),
            dict(s=product(plan).model_dump_json()),
        )
        assert deadline == product(plan).expires_at
    passed.append("all automatic budgets agree between SQL and Python")

    for table in (
        "uniform_research_policies",
        "uniform_research_control",
        "uniform_research_events",
        "automatic_research_plans",
    ):

        def direct_read():
            with transaction(runtime, proofs[0]) as s:
                s.execute(text("SELECT * FROM gmi." + table))

        rejected(
            "no direct runtime table access " + table, direct_read, states=("42501",)
        )

    def fresh_failure(case):
        with transaction(runtime, proofs[0]) as s:
            candidate = new_plan(s, proofs[0])
            changed = candidate.model_dump(mode="json")
            if case == "root cost":
                changed["root_cost"]["input_rate"] += 1
            elif case == "model plan":
                changed["model_plan"]["model_calls"] = 1
            elif case == "stale creation":
                changed["created_at"] = (
                    candidate.created_at - timedelta(minutes=1)
                ).isoformat()
            content = raw(changed)
            s.scalar(BIND, dict(o=proofs[0].owner, p=content))
            if case == "missing parent":
                return
            value = product(candidate)
            state = value.model_dump(mode="json")
            if case == "budget hash":
                state["execution_budget"]["plan_sha256"] = "f" * 64
            elif case == "stage fee":
                state["stages"][0]["reserved_units"] += 1
            elif case == "stage inventory":
                state["stages"].pop()
            elif case == "premature execution":
                state["stages"][0]["state"] = "cancelled"
            # Deliberately bypass Python model validation to exercise SQL rejection.
            insert_parent(s, value, state)

    for case, message in (
        ("root cost", "authority differs"),
        ("model plan", "authority differs"),
        ("stale creation", "remaining time unavailable"),
        ("budget hash", "source budget differs"),
        ("stage fee", "fee plan differs"),
        ("stage inventory", "stage inventory differs"),
        ("premature execution", "must commit before execution"),
    ):
        rejected(case, lambda: fresh_failure(case), message=message)
    rejected(
        "missing parent atomic rollback",
        lambda: fresh_failure("missing parent"),
        states=("23503", "P0001"),
    )

    barrier = Barrier(3)

    def concurrent(index):
        proof = proofs[index % 2]
        with transaction(runtime, proof) as s:
            candidate = new_plan(s, proof, index % 3)
            barrier.wait(timeout=10)
            assert s.scalar(BIND, dict(o=proof.owner, p=canonical(candidate))) == (
                candidate.sha256
            )
            insert_parent(s, product(candidate))
        return candidate

    with ThreadPoolExecutor(max_workers=3) as workers:
        concurrent_plans = tuple(workers.map(concurrent, range(3)))
    assert len({p.sha256 for p in concurrent_plans}) == 3
    assert len({p.selected_object_sha256 for p in concurrent_plans}) == 3
    for candidate in concurrent_plans:
        proof = next(p for p in proofs if p.owner == candidate.owner_user_id)
        with transaction(runtime, proof) as s:
            assert bytes(
                s.scalar(
                    text("SELECT gmi.read_automatic_research_plan(:o,:a)"),
                    dict(o=proof.owner, a=candidate.attempt_id),
                )
            ) == canonical(candidate)
    passed.append("concurrent accounts and games keep independent immutable plans")
    with admin.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM gmi.automatic_research_plans")) == 4
        fixed_plans = c.scalar(
            text("SELECT count(*) FROM gmi.strategy_control WHERE owner_user_id=:o"),
            dict(o=proofs[1].owner),
        )
        assert fixed_plans == 0
    passed.append("eligible account without fixed strategic catalog can bind")
    replay_barrier = Barrier(2)
    before_replay = snapshot_data(admin)

    def replay(_):
        with transaction(runtime, proofs[0]) as s:
            replay_barrier.wait(timeout=10)
            return s.scalar(BIND, dict(o=proofs[0].owner, p=canonical(plan)))

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert tuple(workers.map(replay, range(2))) == (plan.sha256, plan.sha256)
    assert snapshot_data(admin) == before_replay
    passed.append("simultaneous same-request replay remains write-free")

    updated = policy.model_copy(update={"revision": 2})
    rejected("open admission policy replacement", lambda: configure(canonical(updated)))
    admission(False)
    rejected("active product policy replacement", lambda: configure(canonical(updated)))
    configure(canonical(policy), enabled=False)
    configure(canonical(policy), enabled=False)
    with admin.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM gmi.uniform_research_events")) == 2
    admission(True)
    with transaction(runtime, proofs[0]) as s:
        candidate = new_plan(s, proofs[0])
    rejected(
        "disabled policy new bind",
        lambda: bind_only(canonical(candidate)),
        message="authority differs",
    )
    with transaction(runtime, proofs[0]) as s:
        assert s.scalar(BIND, dict(o=proofs[0].owner, p=canonical(plan))) == plan.sha256
        active = s.scalar(
            text("SELECT gmi.read_uniform_research_policy(:o)"),
            dict(o=proofs[0].owner),
        )
        assert active is None
    passed.append("disable blocks new plans and preserves prior exact replay")
    result = dict(
        component_install_rollback=True,
        cases=passed,
        normal_product_integration="NOT IMPLEMENTED",
        production_sql=0,
        live_calls=0,
    )
    (output / "automatic-plan.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--collection-targets", action="store_true")
    parser.add_argument("--history-only", action="store_true")
    parser.add_argument("--manual-retention", action="store_true")
    parser.add_argument("--continuing-policy", action="store_true")
    parser.add_argument("--original-only", action="store_true")
    parser.add_argument("--manual-images", action="store_true")
    args = parser.parse_args()
    if args.manual_images and (args.original_only or args.collection_targets):
        parser.error("--manual-images is a separate component check")
    if args.original_only and args.collection_targets:
        parser.error("--original-only and --collection-targets are exclusive")
    if args.history_only and not args.collection_targets:
        parser.error("--history-only requires --collection-targets")
    if args.manual_retention and not args.collection_targets:
        parser.error("--manual-retention requires --collection-targets")
    if args.continuing_policy and not args.manual_retention:
        parser.error("--continuing-policy requires --manual-retention")
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.automatic_plan_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--collection-targets"] if args.collection_targets else []),
                *(["--history-only"] if args.history_only else []),
                *(["--manual-retention"] if args.manual_retention else []),
                *(["--continuing-policy"] if args.continuing_policy else []),
                *(["--original-only"] if args.original_only else []),
                *(["--manual-images"] if args.manual_images else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        if args.manual_images:
            from tools.verification.report_visual_retention_cases import (
                verify as images,
            )

            images(resources, args.output)
        elif args.original_only:
            from tools.verification.automatic_original_pg import verify as original

            original(resources, args.output)
        elif args.collection_targets:
            from tools.verification.automatic_collection_pg import verify as targets

            targets(
                resources,
                args.output,
                history_only=args.history_only,
                manual_retention=args.manual_retention,
                continuing_policy=args.continuing_policy,
            )
        else:
            verify(resources, args.output)


if __name__ == "__main__":
    main()
