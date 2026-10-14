"""Real automatic model commands and recovery; all inputs and usage are synthetic."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification.automatic_plan_pg import CONFIGURE, transaction
from tools.verification.competition_model_cases import MODEL
from tools.verification.model_risk_cases import CONFIGURE as QUEUE
from tools.verification.native_identity_pg import snapshot_data


def verify(admin, runtime, proof, execution, target, run, admission, *, original=None):
    passed = []
    owner, report = proof.owner, target.original_report_id
    admission(False)
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(QUEUE, dict(digest=digest, active=2, unresolved=3, held=1_000_000))
    admission(True)
    # Remove only synthetic legacy configuration. Automatic admission must have
    # no dependency on these catalogs, whether they are missing or disabled.
    with admin.begin() as c:
        c.execute(
            text("DELETE FROM gmi.strategy_control WHERE owner_user_id=:o"),
            dict(o=owner),
        )
        assert (
            c.scalar(text("SELECT count(*) FROM gmi.competition_collection_control"))
            == 0
        )
    with transaction(runtime, proof) as s:
        repo = PostgresqlStrategyRepository(s, owner, lambda: None)
        if original is None:
            phase = repo.read_automatic_phase(execution, target, run)
            payload = repo.read_collection_bytes(report, run)
            assert payload
            binding = phase.receipt.binding_sha256
        else:
            payload = original.bundle.model_dump_json().encode("utf-8")
            binding = original.target.sha256
        assert repo.read_automatic_plan_bytes(
            ProductExecutionContext(
                owner, execution.attempt_id, execution.request_sha256
            )
        ) == canonical(execution)
    inputs = json.dumps(
        [dict(report_id=report, original_sha256=target.original_sha256)]
    )

    def command(s, action, *, queued=True, **changes):
        args = dict(
            o=owner,
            r=report,
            run=run,
            action=action,
            stage=None,
            binding=binding,
            plan=execution.model_plan.model_dump_json(),
            inputs=inputs if action == "reserve" else None,
            amount=None,
            payload=None,
        )
        args.update(changes)
        if action == "reserve" and queued:
            assert s.scalar(
                text("SELECT gmi.model_queue_command(:o,'strategy',:r,'enter')"),
                dict(o=args["o"], r=args["run"]),
            ) in {"ready", "queue_duplicate"}
        return s.scalar(MODEL, args)

    def case(label, call, *, reject=False):
        before = snapshot_data(admin)
        try:
            with transaction(runtime, proof) as s:
                result = call(s)
                if reject:
                    raise AssertionError(label + " accepted")
                s.rollback()
        except DBAPIError as error:
            if not reject:
                raise
            assert error.orig.sqlstate in {"P0001", "42501"}, label
            result = None
        assert snapshot_data(admin) == before, label
        passed.append(label)
        return result

    def complete(s, *, changed=False):
        command(s, "reserve")
        for role in ("synthesis", "review"):
            command(s, "dispatch", stage=role)
            command(s, "settle", stage=role, amount=17)
        bundle = json.loads(payload)
        if changed:
            if original is None:
                bundle["collection_limitations"] = ["Altered"]
            else:
                bundle["evidence"][0]["statement"] = "Altered"
        document = dict(
            schema_version=(
                "saved_strategic_research_v2"
                if original is None
                else "saved_strategic_research_v1"
            ),
            artifact=dict(analysis_id="strategy-" + run.hex, bundle=bundle),
        )
        raw = json.dumps(document).encode("utf-8")
        result = command(s, "complete", payload=raw)
        assert result["state"] == "completed" and result["slot_released"]
        assert result["artifact_sha256"] == hashlib.sha256(raw).hexdigest()
        return result

    case("automatic two-role completion without owner catalogs", complete)
    case(
        "missing queue permit refused",
        lambda s: command(s, "reserve", queued=False),
        reject=True,
    )
    case(
        "wrong frozen binding refused",
        lambda s: command(s, "reserve", binding="b" * 64),
        reject=True,
    )
    case(
        "changed originals refused",
        lambda s: command(s, "reserve", inputs="[]"),
        reject=True,
    )
    case(
        "changed saved bundle refused", lambda s: complete(s, changed=True), reject=True
    )
    case(
        "duplicate reservation refused",
        lambda s: (command(s, "reserve"), command(s, "reserve")),
        reject=True,
    )
    case(
        "internal automatic authority is not runtime callable",
        lambda s: s.scalar(
            text("SELECT gmi.automatic_strategy_allowed(:o,:r,:u,CAST(:p AS jsonb))"),
            dict(o=owner, r=report, u=run, p=execution.model_plan.model_dump_json()),
        ),
        reject=True,
    )

    # Verify legacy support while this owner has no active model operation.
    # Keep the catalog enabled during the later automatic revocation checks.
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
            dict(o=owner, p=execution.model_plan.model_dump_json()),
        )

    def legacy(s):
        legacy_run = uuid4()
        value = command(s, "reserve", run=legacy_run)
        assert value["state"] == "reserved"
        value = command(s, "fail", run=legacy_run)
        assert value["state"] == "failed" and value["slot_released"]

    case("separate fixed-plan model admission remains catalog-bound", legacy)
    barrier = Barrier(2)

    def reserve(_):
        barrier.wait(timeout=10)
        try:
            with transaction(runtime, proof) as s:
                command(s, "reserve")
            return "reserved"
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            return "refused"

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(reserve, range(2))) == ["refused", "reserved"]
    passed.append("concurrent reservation has one winner")

    with transaction(runtime, proof) as s:
        observed = command(s, "dispatch", stage="synthesis")
    recover = text("SELECT gmi.recover_strategy(:r,:t)")

    def rejected_recovery(label):
        before = snapshot_data(admin)
        try:
            with runtime.operator_engine.begin() as c:
                c.scalar(recover, dict(r=run, t=observed["updated_at"]))
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError(label + " accepted")
        assert snapshot_data(admin) == before
        passed.append(label)

    rejected_recovery("enabled automatic admission blocks operator recovery")
    # Disabling the common policy blocks dispatch, but never deletes a receipt.
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=canonical(execution.policy), enabled=False))
    case(
        "disabled uniform policy blocks dispatch",
        lambda s: (
            command(s, "settle", stage="synthesis", amount=17),
            command(s, "dispatch", stage="review"),
        ),
        reject=True,
    )
    rejected_recovery("unknown dispatched fee blocks operator recovery")

    def unknown(s):
        value = command(s, "fail")
        assert value["state"] == "uncertain" and not value["slot_released"]
        assert value["synthesis_state"] == "dispatched"
        assert value["review_state"] == "released"

    case("unknown automatic fee retains occupancy after policy closure", unknown)

    def known(s):
        command(s, "settle", stage="synthesis", amount=17)
        again = command(s, "settle", stage="synthesis", amount=17)
        assert again["synthesis_spent"] == 17
        value = command(s, "fail")
        assert value["state"] == "failed" and value["slot_released"]

    case("closed policy retains idempotent known settlement and failure", known)
    with transaction(runtime, proof) as s:
        observed = command(s, "settle", stage="synthesis", amount=17)
    before = snapshot_data(admin)
    with runtime.operator_engine.begin() as c:
        recovered = c.scalar(recover, dict(r=run, t=observed["updated_at"]))
    with runtime.operator_engine.begin() as c:
        assert c.scalar(recover, dict(r=run, t=observed["updated_at"])) == recovered
    with transaction(runtime, proof) as s:
        closed = command(s, "inspect")
        assert closed["state"] == "failed" and closed["slot_released"]
        assert closed["synthesis_state"] == "settled"
        assert closed["synthesis_spent"] == 17 and closed["review_state"] == "released"
    assert (
        len(snapshot_data(admin)["strategy_recoveries"])
        == len(before["strategy_recoveries"]) + 1
    )
    passed.append("disabled automatic policy permits exact idempotent known recovery")

    return passed
