"""Isolated original-only authority, replay, model accounting and recovery."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    prepare_original,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.automatic_collection_install import (
    install_components,
)
from game_market_intel.storage.postgresql.automatic_original import REGISTER
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_model_cases import verify as model_cases
from tools.verification.automatic_plan_fixture import canonical, prepare
from tools.verification.automatic_plan_pg import (
    BIND,
    CONFIGURE,
    insert_parent,
    product,
    transaction,
)
from tools.verification.automatic_root_fixture import complete_root
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_fixtures import request_for


def verify(resources, output):
    proofs, originals, policy, cost, admission = prepare(resources, output)
    policy = policy.model_copy(
        update=dict(
            profile_permission=None,
            history_permission=None,
            maximum_comparisons=0,
            source_charge=None,
        )
    )
    admin, runtime, url, roles, *_ = resources
    passed = []
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    before = snapshot_data(admin)
    try:
        with migration.connect() as c:
            tx = c.begin()
            install_components(c)
            tx.rollback()
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM pg_tables WHERE schemaname='gmi' "
                        "AND tablename='automatic_strategy_originals'"
                    )
                )
                == 0
            )
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            install_components(c)
    finally:
        migration.dispose()
    after = snapshot_data(admin)
    assert all(after[name] == rows for name, rows in before.items())
    assert after["automatic_strategy_originals"] == []
    passed.append("atomic installation rollback preserves predecessor data")
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=canonical(policy), enabled=True))
    admission(True)
    proof = proofs[0]

    def new(game, *, wrong_run=False):
        raw = originals[game]
        original = JointReportExport.model_validate_json(raw)
        run = uuid4()
        with transaction(runtime, proof) as s:
            now = s.scalar(text("SELECT clock_timestamp()"))
            context = ProductExecutionContext(proof.owner, uuid4(), "a" * 64)
            execution = compile_research_plan(
                policy,
                context,
                original.descriptor.scope.research_object,
                cost,
                translation_cost=None,
                authorization=proof,
                now=now,
            )
            assert (
                s.scalar(BIND, dict(o=proof.owner, p=canonical(execution)))
                == execution.sha256
            )
            parent = product(execution)
            insert_parent(s, parent)
        raw = complete_root(admin, runtime, proof, parent, raw, wrong_run=wrong_run)
        original = JointReportExport.model_validate_json(raw)
        with transaction(runtime, proof) as s:
            now = s.scalar(text("SELECT clock_timestamp()"))
            assert s.scalar(
                text("SELECT gmi.daily_product_operation(:o,:a,:h,'strategy',:r,true)"),
                dict(
                    o=proof.owner, a=context.attempt_id, h=context.request_sha256, r=run
                ),
            )
        target = bind_target_collection(
            execution,
            context,
            policy,
            report_id=original.report.report_id,
            original_sha256=hashlib.sha256(raw).hexdigest(),
            original_bytes=raw,
            now=now,
        )
        request = request_for((raw,), now)
        prepared = prepare_original(execution, target, request, raw, now=now)
        args = dict(
            owner=proof.owner,
            attempt=execution.attempt_id,
            run=run,
            binding=canonical(target),
            subject=canonical(original.descriptor.scope.research_object),
            bundle=prepared.bundle.model_dump_json(),
        )
        return prepared, run, args

    def register(args, active_proof=proof):
        with transaction(runtime, active_proof) as s:
            return s.scalar(REGISTER, args)

    def rejected(label, action, *, states=("P0001",)):
        before = snapshot_data(admin)
        try:
            action()
        except DBAPIError as error:
            assert error.orig.sqlstate in states, (label, error.orig.sqlstate)
        else:
            raise AssertionError(label + " accepted")
        assert snapshot_data(admin) == before, label
        passed.append(label)

    _, _, other_run = new(2, wrong_run=True)
    rejected("root publication belongs to another run", lambda: register(other_run))
    single, run, args = new(2)
    assert len(single.original.report.source_records) == 1
    old = JointReportExport.model_validate_json(originals[2])
    old_target = bind_target_collection(
        single.execution,
        ProductExecutionContext(
            proof.owner, single.execution.attempt_id, single.execution.request_sha256
        ),
        policy,
        report_id=old.report.report_id,
        original_sha256=hashlib.sha256(originals[2]).hexdigest(),
        original_bytes=originals[2],
        now=single.request.as_of,
    )
    old_prepared = prepare_original(
        single.execution,
        old_target,
        request_for((originals[2],), single.request.as_of),
        originals[2],
        now=single.request.as_of,
    )
    rejected(
        "same-owner same-game historical original is not this product",
        lambda: register(
            {
                **args,
                "binding": canonical(old_target),
                "bundle": old_prepared.bundle.model_dump_json(),
            }
        ),
    )
    for field, value in (
        ("owner", proofs[1].owner),
        ("attempt", uuid4()),
        ("run", uuid4()),
        ("subject", b"{}"),
    ):
        rejected("changed " + field, lambda: register({**args, field: value}))
    rejected("cross-owner registration", lambda: register(args, proofs[1]))
    for change in ("empty", "invented", "cutoff", "history", "subject", "unpermitted"):
        bundle = json.loads(args["bundle"])
        if change == "empty":
            bundle["evidence"] = []
        elif change == "invented":
            bundle["evidence"][0]["statement"] = "Fabricated evidence"
        elif change == "cutoff":
            bundle["scope"].pop("as_of")
        elif change == "history":
            bundle["scope"]["history_days"] += 1
        elif change == "subject":
            bundle["scope"]["subjects"][0]["original_sha256"] = "b" * 64
        else:
            for row in bundle["evidence"]:
                row["model_allowed"] = False
        rejected(
            "invalid evidence " + change,
            lambda: register({**args, "bundle": json.dumps(bundle)}),
        )
    with transaction(runtime, proof) as s:
        repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
        assert repo.register_automatic_original(single, run) == single.target.sha256
    passed.append("one substantive source registers without a collection row")
    barrier = Barrier(2)
    before = snapshot_data(admin)

    def replay(_):
        barrier.wait(timeout=10)
        return register(args)

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert tuple(workers.map(replay, range(2))) == (single.target.sha256,) * 2
    assert snapshot_data(admin) == before
    passed.append("concurrent exact replay changes no rows or deadlines")
    changed = deepcopy(args)
    bundle = json.loads(changed["bundle"])
    bundle["limitations"].append("Changed replay")
    changed["bundle"] = json.dumps(bundle)
    rejected("changed replay", lambda: register(changed))
    multiple, second, second_args = new(0)
    assert len(multiple.original.report.source_records) == 2
    assert register(second_args) == multiple.target.sha256
    passed.append("multiple substantive sources use the same original path")

    def direct(statement):
        with transaction(runtime, proof) as s:
            return s.scalar(text(statement))

    for statement in (
        "SELECT count(*) FROM gmi.automatic_strategy_originals",
        "SELECT gmi.automatic_product_original(NULL,NULL,NULL,NULL)",
        "DELETE FROM gmi.automatic_strategy_originals",
        "UPDATE gmi.automatic_strategy_originals SET bundle_digest=repeat('a',64)",
    ):
        rejected(
            "runtime table access denied: " + statement.split()[0],
            lambda: direct(statement),
            states=("42501",),
        )
    with admin.connect() as c:
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_runs")) == 0
        )
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.automatic_strategy_originals")) == 2
        )

    passed.extend(
        model_cases(
            admin,
            runtime,
            proof,
            single.execution,
            single.target,
            run,
            admission,
            original=single,
        )
    )
    before = snapshot_data(admin)
    assert register(args) == single.target.sha256
    assert snapshot_data(admin) == before
    passed.append("closed policy preserves exact binding replay without new work")
    result = dict(
        cases=passed,
        production_sql=0,
        live_calls=0,
        normal_http_orchestration="NOT VERIFIED",
        successor_schema_adoption="NOT IMPLEMENTED",
    )
    (output / "automatic-original.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
