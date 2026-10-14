"""Isolated target registration acceptance; no provider/model or production IO."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.automatic_collection import (
    REGISTER,
    register_target,
)
from game_market_intel.storage.postgresql.automatic_collection_install import (
    install_components,
)
from game_market_intel.storage.postgresql.competition_collection_registration import (
    REGISTER_SIGNATURE,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_candidate_cases import verify as candidate_cases
from tools.verification.automatic_candidate_publication import verify_history_only
from tools.verification.automatic_collection_cases import legacy
from tools.verification.automatic_collection_cases import verify as source_cases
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


def verify(
    resources,
    output,
    *,
    history_only=False,
    manual_retention=False,
    continuing_policy=False,
):
    proofs, originals, policy, cost, admission = prepare(resources, output)
    historical = originals[0]
    originals = list(originals)
    if history_only:
        policy = policy.model_copy(
            update=dict(profile_permission=None, maximum_comparisons=0)
        )
    admin, runtime, url, roles, *_ = resources
    passed = []
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    before = snapshot_data(admin)
    try:
        with migration.connect() as c:
            previous = body(c, REGISTER_SIGNATURE)
            c.rollback()
            tx = c.begin()
            install_components(c)
            tx.rollback()
            assert body(c, REGISTER_SIGNATURE) == previous
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM pg_tables WHERE schemaname='gmi' "
                        "AND tablename='automatic_collection_targets'"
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
    assert after["automatic_collection_targets"] == []
    passed.append("atomic installation rollback and existing data preservation")
    if manual_retention:
        from tools.verification.report_retention_cases import install_and_validate

        policy = install_and_validate(resources, policy, passed)
    if continuing_policy:
        from tools.verification.continuing_policy_cases import install_and_validate

        policy = install_and_validate(resources, policy, passed)

    def rejected(label, action, *, states=("P0001",), message=None):
        prior = snapshot_data(admin)
        try:
            action()
        except DBAPIError as error:
            assert error.orig.sqlstate in states, (label, error.orig.sqlstate)
            if message:
                assert message in str(error.orig), (label, str(error.orig))
        else:
            raise AssertionError(label + " was accepted")
        assert snapshot_data(admin) == prior, label
        passed.append(label)

    def configure(enabled):
        with runtime.operator_engine.begin() as c:
            assert c.scalar(CONFIGURE, dict(p=canonical(policy), enabled=enabled))

    configure(True)
    admission(True)

    def new(proof=proofs[0], game=0, *, wrong_run=False):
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
        originals[game] = raw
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
        assert target.plan
        rows = [
            CollectionReceipt(call=c).model_dump(mode="json") for c in target.plan.calls
        ]
        return (
            execution,
            target,
            dict(
                owner=proof.owner,
                attempt=execution.attempt_id,
                run=run,
                binding=canonical(target),
                receipts=json.dumps(rows),
                subject=canonical(original.descriptor.scope.research_object),
                history=canonical(target.plan.histories[0].request)
                if target.plan.histories
                else None,
            ),
        )

    def submit(args, proof=proofs[0]):
        with transaction(runtime, proof) as s:
            return s.scalar(REGISTER, args)

    _, _, other_run = new(wrong_run=True)
    rejected("root publication belongs to another run", lambda: submit(other_run))
    execution, target, args = new()
    old = JointReportExport.model_validate_json(historical)
    old_target = bind_target_collection(
        execution,
        ProductExecutionContext(
            proofs[0].owner, execution.attempt_id, execution.request_sha256
        ),
        policy,
        report_id=old.report.report_id,
        original_sha256=hashlib.sha256(historical).hexdigest(),
        original_bytes=historical,
        now=execution.created_at,
    )
    rejected(
        "same-owner same-game historical original is not this product",
        lambda: submit(args | dict(binding=canonical(old_target))),
    )
    if history_only:
        passed.extend(
            verify_history_only(
                admin, runtime, proofs[0], execution, target, originals[0], args["run"]
            )
        )
        passed.extend(
            model_cases(
                admin, runtime, proofs[0], execution, target, args["run"], admission
            )
        )
        result = dict(cases=passed, production_sql=0, live_calls=0)
        (output / "automatic-history-only.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
        return
    for field, value in (
        ("owner", proofs[1].owner),
        ("attempt", uuid4()),
        ("subject", b"{}"),
        ("history", None),
        ("receipts", "[]"),
        ("run", None),
    ):
        rejected("reject changed " + field, lambda: submit(args | {field: value}))
    for field, value in (
        ("execution_sha256", "b" * 64),
        ("original_sha256", "b" * 64),
        ("original_report_id", "report-ffffffffffff"),
        ("phase", "candidates"),
        ("parent_sha256", "b" * 64),
    ):
        binding = json.loads(args["binding"])
        binding[field] = value
        rejected(
            "reject target " + field,
            lambda: submit(args | dict(binding=json.dumps(binding).encode())),
        )
    for field in ("profiles", "histories"):
        binding = json.loads(args["binding"])
        binding["plan"][field] = []
        rejected(
            "reject omitted " + field,
            lambda: submit(args | dict(binding=json.dumps(binding).encode())),
        )
    altered = json.loads(args["receipts"])
    altered[0]["state"] = "dispatched"
    rejected(
        "no premature dispatch",
        lambda: submit(args | dict(receipts=json.dumps(altered))),
    )
    rejected(
        "session binding cannot be substituted",
        lambda: submit(args, replace(proofs[0], session=uuid4())),
    )
    with admin.connect() as c:
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_control"))
            == 0
        )

    def too_late():
        with transaction(runtime, proofs[0]) as s:
            s.execute(
                text(
                    "SELECT set_config('app.password_deadline',"
                    "(clock_timestamp()+interval '10 minutes')::text,true)"
                )
            )
            return s.scalar(REGISTER, args)

    rejected(
        "shortened password deadline cannot substitute session authority",
        too_late,
        message="Automatic collection identity unavailable.",
    )
    # No target or collection row from any rejected transaction survives.
    with transaction(runtime, proofs[0]) as s:
        registered = register_target(s, execution, target, originals[0], args["run"])
    assert registered.automatic_budget == execution.budget
    assert registered.deadline_at - registered.created_at == timedelta(
        seconds=execution.budget.collection_seconds
    )
    assert len(registered.plan.profiles) == 1 and execution.budget.profiles == 4
    passed.append("target-only registration preserves full frozen inventory deadline")

    baseline = snapshot_data(admin)
    assert (
        AutomaticCollectionRun.model_validate_json(json.dumps(submit(args)))
        == registered
    )
    assert snapshot_data(admin) == baseline
    passed.append("lost acknowledgement replay creates no row or renewed deadline")
    bad_replay = deepcopy(args)
    changed = json.loads(bad_replay["receipts"])
    changed[0]["call"]["request_sha256"] = "b" * 64
    bad_replay["receipts"] = json.dumps(changed)
    rejected("changed replay is refused", lambda: submit(bad_replay))

    def close(proof, receipt):
        with transaction(runtime, proof) as s:
            repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
            return repo.collection_command(
                receipt.report_id,
                receipt.run_id,
                "fail",
                binding=receipt.binding_sha256,
                plan=receipt.plan,
            )

    closed = close(proofs[0], registered)
    assert closed.state == "failed"
    assert closed.deadline_at == registered.deadline_at
    assert all(r.state == "released" for r in closed.collection_receipts)
    assert close(proofs[0], closed) == closed
    passed.append("idempotent unused-call release preserves the deadline")
    _, _, pending = new()

    # Isolated fixture only: give the other synthetic owner the same original
    # report IDs, proving that ownership is part of every bound reference.
    with admin.begin() as c:
        for table in ("automatic_reports", "automatic_report_artifacts"):
            c.execute(
                text(
                    f"INSERT INTO gmi.{table} SELECT (jsonb_populate_record("
                    f"NULL::gmi.{table},to_jsonb(r)||jsonb_build_object("
                    "'owner_user_id',CAST(:other AS uuid)))).* "
                    f"FROM gmi.{table} r WHERE owner_user_id=:owner"
                ),
                dict(other=proofs[1].owner, owner=proofs[0].owner),
            )
    inputs = [new(proofs[0], 1), new(proofs[1], 0)]
    barrier = Barrier(2)

    def concurrent(index):
        plan, binding, values = inputs[index]
        barrier.wait(10)
        with transaction(runtime, proofs[index]) as s:
            return register_target(
                s, plan, binding, originals[1 - index], values["run"]
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        receipts = tuple(pool.map(concurrent, range(2)))
    assert receipts[0].owner_user_id != receipts[1].owner_user_id
    assert receipts[0].report_id != receipts[1].report_id
    passed.append("concurrent owners and games do not share or overwrite catalogs")
    barrier = Barrier(2)
    replay_before = snapshot_data(admin)

    def replay(_):
        barrier.wait(10)
        return AutomaticCollectionRun.model_validate_json(
            json.dumps(submit(inputs[1][2], proofs[1]))
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert tuple(pool.map(replay, range(2))) == (receipts[1], receipts[1])
    assert snapshot_data(admin) == replay_before
    passed.append("concurrent exact replay has one binding and unchanged receipts")
    rejected(
        "cross-owner registration replay",
        lambda: submit(inputs[1][2], proofs[0]),
    )
    for table in ("automatic_collection_targets", "automatic_research_plans"):
        for operation in ("SELECT * FROM", "DELETE FROM"):

            def direct():
                with transaction(runtime, proofs[0]) as s:
                    s.execute(text(f"{operation} gmi.{table}"))

            rejected(
                "runtime ACL " + operation + " " + table, direct, states=("42501",)
            )
    passed.extend(candidate_cases(admin, runtime, proofs, originals, new, close))
    passed.extend(source_cases(admin, runtime, proofs[0], receipts[0], configure))
    rejected("disabled uniform policy rejects registration", lambda: submit(pending))
    for r, proof, values in zip(receipts, proofs, inputs, strict=True):
        assert (
            AutomaticCollectionRun.model_validate_json(
                json.dumps(submit(values[2], proof))
            )
            == r
        )
        failed = close(proof, r)
        assert failed.state == "failed" and failed.deadline_at == r.deadline_at
        assert all(row.state == "released" for row in failed.collection_receipts)
        assert close(proof, failed) == failed
    passed.append("policy closure permits exact inspect and idempotent failure close")
    rejected("cannot reopen policy over unfinished work", lambda: configure(True))
    with admin.connect() as c:
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_control"))
            == 0
        )
        assert c.scalar(text("SELECT count(*) FROM gmi.model_executions")) == 0
    passed.append("automatic path needs no per-account catalog or model dispatch")
    passed.append(legacy(runtime, proofs[0], execution, target))
    rejected(
        "disabled automatic attempt cannot fall back to an enabled legacy catalog",
        lambda: submit(pending),
    )
    result = dict(
        cases=passed,
        production_sql=0,
        live_calls=0,
        candidate_append="PERSISTED IN ISOLATED COMPONENT",
        manual_retention=manual_retention,
        continuing_policy=continuing_policy,
        normal_product_integration="NOT EXERCISED BY THIS COMPONENT VERIFIER",
    )
    (output / "automatic-collection.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
