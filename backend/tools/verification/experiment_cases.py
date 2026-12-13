"""Real SQL transactions and independent accounting for the namespace-only worker."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from threading import Barrier, Event
from time import sleep
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_experiment_reading import SavedPair, deliver
from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_protocol import SLOTS
from tests.unit.test_experiment_delivery import fixture
from tests.unit.test_experiment_input import reconstructed_sample
from tools.verification.experiment_intake_cases import admission, apply, frozen
from tools.verification.experiment_pg import Lab, inventory


def denied(call, *states):
    try:
        call()
    except DBAPIError as exc:
        assert exc.orig.sqlstate in (states or ("P0001",))
        return
    raise AssertionError("Command unexpectedly succeeded.")


def race(call):
    barrier = Barrier(2)

    def one():
        barrier.wait(5)
        try:
            return call()
        except DBAPIError as exc:
            assert exc.orig.sqlstate == "P0001"
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        tasks = [executor.submit(one) for _ in range(2)]
        results = [t.result(8) for t in tasks]
    (winner,) = (val for val in results if val is not None)
    return winner


def first(claim, lab):
    return claim.snapshot.run.next_operation(
        claim.lease, datetime.now(UTC), lab.approved.result.steps[0].input_sha256
    )


def balances(admin, owner):
    with admin.begin() as c:
        c.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        owner_row = c.execute(
            text(
                "SELECT held_units,spent_units,assessed_units,active_count "
                "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        ).one()
        site = c.exec_driver_sql(
            "SELECT held_units,spent_units,assessed_units,active_count "
            "FROM gmi.research_cost_control WHERE singleton=1"
        ).one()
        days = {
            d: (
                int(u["held_units"]),
                int(u["spent_units"]),
                int(u.get("assessed_units", 0)),
            )
            for d, u in c.execute(
                text(
                    "SELECT day,usage FROM gmi.daily_product_days "
                    "WHERE owner_user_id=:o"
                ),
                dict(o=owner),
            )
        }
    return tuple(owner_row), tuple(site), days


def reconcile(admin, lab, before):
    saved = lab.read()
    day_delta = {}
    held = spent = 0
    seen = set()
    for r in saved.run.history:
        op = r.operation
        if r.decision == "skipped":
            assert r.actual == 0 and op.operation_id not in lab.calls
            continue
        if r.state in ("bound", "settled"):
            amount, data = lab.calls[op.operation_id]
            assert digest(data) == r.observation_sha256
            assert data["operation"] == op.model_dump(mode="json")
            if r.state == "settled":
                assert amount == r.actual and r.output_sha256 == data["output"]
            seen.add(op.operation_id)
        elif r.state == "unknown" and op.operation_id in lab.calls:
            assert r.held >= lab.calls[op.operation_id][0]
            seen.add(op.operation_id)
        held += r.held
        spent += r.actual or 0
        day = day_delta.setdefault(r.day, [0, 0])
        day[0] += r.held
        day[1] += r.actual or 0
    assert seen == lab.calls.keys()
    after = balances(admin, lab.proof.owner)
    for start, end in zip(before[:2], after[:2], strict=True):
        assert tuple(y - x for x, y in zip(start, end, strict=True)) == (
            held,
            spent,
            0,
            int(held > 0),
        )
    for day in before[2].keys() | after[2].keys() | day_delta.keys():
        start = before[2].get(day, (0, 0, 0))
        end = after[2].get(day, (0, 0, 0))
        assert tuple(y - x for x, y in zip(start, end, strict=True)) == (
            *day_delta.get(day, [0, 0]),
            0,
        )
    return spent, held


def old_state(admin):
    with admin.connect() as c:
        return tuple(
            c.exec_driver_sql(
                "SELECT count(*),sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x) "
                "ORDER BY to_jsonb(x))::text,''),'UTF8')) "
                "FROM gmi." + table + " x"
            ).one()
            for table in (
                "paired_report_cases",
                "automatic_reports",
                "automatic_report_artifacts",
                "paired_followup_cases",
                "quality_study_cases",
                "saved_event_reviews",
                "research_cost_operations",
                "product_jobs",
                "daily_product_operations",
            )
        )


def check_release(lab, other):
    saved = lab.read()
    lab = Lab(lab.runtime, lab.proof, saved.run.grant)
    access = dict(access=lab.call("access", dict(head=saved.run.head)))
    denied(lambda: lab.call("restore", access), "42501")
    lab.restore(access, saved.run.spec)
    denied(lambda: lab.restore(access, saved.run.spec))
    pair = SavedPair(
        lab.approved.canonical,
        lab.approved.baseline,
        lab.approved.result,
        saved.run,
        saved.closure,
    )

    def check(owner, gid, head):
        assert owner == lab.proof.owner and gid == lab.grant.grant_id
        return lab.store.authorize(owner, gid, head)

    def claim_pdf(owner, gid, sha):
        assert (owner, gid) == (lab.proof.owner, lab.grant.grant_id)
        lab.store.claim_pdf(owner, gid, sha)

    def release(cmd):
        return deliver(
            pair,
            lab.proof.owner,
            cmd,
            authorize=check,
            claim_pdf=claim_pdf,
            cancelled=Event(),
            pdf=pdf,
        )

    denied(
        lambda: lab.call("authorize", dict(head=saved.run.head), proof=other), "42501"
    )
    denied(lambda: lab.call("authorize", dict(head="a" * 64)))
    denied(lambda: lab.call("pdf", dict(edition="b" * 64)))
    pdf = PdfEngine()
    try:
        for row in saved.closure.readings:
            cmd = ReadingCommand(view="reading", arm=row.arm, language=row.language)
            response = release(cmd)
            assert digest(json.loads(bytes(response.body))["data"]) == row.digest
        assert saved.run.spec == lab.approved.result.spec
    finally:
        pdf.close()
    sha = lab.approved.baseline[0].edition_sha256
    claim_pdf(lab.proof.owner, lab.grant.grant_id, sha)
    denied(lambda: lab.call("pdf", dict(edition=sha)), "23505")
    lab.call("revoke", operator=True)
    denied(lambda: lab.call("access", dict(head=saved.run.head)))
    denied(lambda: lab.call("authorize", dict(head=saved.run.head)))
    assert lab.read().closure == saved.closure


def cases(task, admin, migration, runtime, proofs):
    original = old_state(admin)
    first_owner, other = proofs

    def register(proof=first_owner, *, partial=False, seconds=240):
        sample = frozen(fixture(partial=partial))
        with migration.begin() as c:
            wire = inventory(c, task, proof.owner, sample)
        return apply(runtime, proof, wire, seconds)

    with admin.connect() as c:
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM pg_class WHERE relnamespace="
                "'gmi'::regnamespace AND relname IN "
                "('lab_events','lab_runs','experiment_samples') "
                "AND relrowsecurity AND relforcerowsecurity"
            ).scalar_one()
            == 3
        )
    for engine in (
        runtime.operator_engine,
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
    ):
        with engine.connect() as c:
            for table in ("lab_runs", "lab_events", "experiment_samples"):
                assert not c.scalar(
                    text(
                        "SELECT has_table_privilege(:t,"
                        "'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')"
                    ),
                    dict(t="gmi." + table),
                )
                denied(lambda: c.exec_driver_sql("SELECT 1 FROM gmi." + table), "42501")
                c.rollback()
    print("OK forced RLS and direct privilege denials")
    pair = reconstructed_sample()
    lab = admission(
        task,
        admin,
        migration,
        runtime,
        proofs,
        pair,
        frozen(fixture()),
        denied,
        race,
        balances,
    )
    assert original[1][0] > 0 and original[2][0] > 0
    sibling = register(other, partial=True)
    denied(lambda: lab.call("restore", {}, operator=True))
    assert lab.grant.spec_sha256 != sibling.grant.spec_sha256
    with migration.begin() as c:
        denied(lambda p=pair: inventory(c, task, lab.proof.owner, p), "23505")
        c.rollback()
    denied(lambda: lab.call("read", proof=other), "42501")
    denied(lambda: lab.call("read", operator=True), "42501")
    denied(lambda: lab.call("revoke"), "42501")
    denied(lambda: lab.call("enter", dict(binding=sibling.grant.binding)))
    before = balances(admin, first_owner.owner)
    lab.enter()
    denied(lab.enter)
    sibling.enter()
    denied(sibling.take)
    del pair
    leased = race(lab.take)
    expected = leased.snapshot.run.spec.original_sha256
    assert sha256(lab.approved.canonical).hexdigest() == expected
    denied(sibling.take)
    op = first(leased, lab)
    body = lab.body(leased, op)
    for k, v in (
        ("input_sha256", "f" * 64),
        ("parent_sha256", "f" * 64),
        ("grant_sha256", sibling.grant.binding),
        ("operation_id", str(uuid4())),
        ("slot", SLOTS[3].model_dump(mode="json")),
    ):
        denied(
            lambda: lab.call(
                "reserve", body | dict(operation=body["operation"] | {k: v})
            )
        )
    denied(lambda: lab.call("reserve", body | dict(extra=True)))
    denied(lambda: lab.call("reserve", body | dict(permit=str(uuid4()))))
    denied(lambda: lab.call("skip", body))
    denied(lambda: lab.call("publish", lab.body(leased)))
    denied(lambda: lab.confirm(leased, op))
    race(lambda: lab.call("reserve", body))
    denied(lambda: lab.call("confirm", body), "42501")
    denied(lambda: lab.call("dispatch", body | dict(confirmation=str(uuid4()))))
    assert reconcile(admin, lab, before) == (0, SLOTS[0].node.reserve)
    sleep(2.1)
    takeover = race(lab.take)
    assert takeover.lease.fence == 2
    denied(lambda: lab.confirm(leased, op))
    confirmation = lab.confirm(takeover, op)
    denied(lambda: lab.exchange(leased, "dispatch", op, confirmation))
    race(lambda: lab.exchange(takeover, "dispatch", op, confirmation))
    denied(lambda: lab.exchange(takeover, "settle", op, None))
    denied(
        lambda: lab.call(
            "observe",
            lab.body(takeover, op)
            | dict(bill={}, output=lab.approved.result.steps[0].output_sha256),
            operator=True,
        )
    )
    lab.observe(takeover, op, lab.approved.result.steps[0])
    assert reconcile(admin, lab, before) == (0, SLOTS[0].node.reserve)
    sleep(2.1)
    invoices = lab.calls
    lab = Lab(runtime, first_owner, lab.read().run.grant)
    lab.calls = invoices  # The independent supplier retains its own invoices.
    denied(lambda: lab.restore(lab.body(takeover), takeover.snapshot.run.spec))
    recovered = race(lab.take)
    assert lab.approved.result.spec == recovered.snapshot.run.spec
    denied(lambda: lab.exchange(takeover, "settle", op, None), "P0001")
    assert recovered.snapshot.run.history[0].state == "bound"
    # Simulate an acknowledgement lost after one real commit. Another
    # contender cannot settle it again. Continue from independent readback.
    race(lambda: lab.exchange(recovered, "settle", op, None))
    claim = recovered.model_copy(update={"snapshot": lab.read()})
    assert reconcile(admin, lab, before) == (210600, 0)
    print("OK FIFO, scope, permissions, confirmation, fence and durable recovery")

    def finish(test, claim, base, status, calls, other):
        while len(claim.snapshot.run.history) < 16:
            claim = test.step(claim)
            reconcile(admin, test, base)
        assert len(test.calls) == calls
        published = race(lambda: test.step(claim))
        saved = test.read()
        assert saved == published.snapshot and saved.closure.status == status
        assert saved.closure.head == saved.run.head
        denied(test.take)
        denied(lambda: test.call("cancel"))
        check_release(test, other)
        print(
            "OK", status, "invoices", calls, "spent held", reconcile(admin, test, base)
        )

    finish(lab, claim, before, "completed", 7, other)
    finish(
        sibling, sibling.take(), balances(admin, other.owner), "partial", 9, first_owner
    )
    for stop, status in (
        ("revoke", "cancelled"),
        ("cancel", "cancelled"),
        ("expire", "expired"),
        ("fail", "failed"),
    ):
        trial = register(seconds=1 if stop == "expire" else 240)
        base = balances(admin, first_owner.owner)
        trial.enter()
        claim = trial.take()
        op = first(claim, trial)
        trial.exchange(claim, "reserve", op, None)
        if stop == "expire":
            sleep(1.1)
            denied(trial.take)
        trial.call(stop, operator=stop != "cancel")
        saved = trial.read()
        assert saved.closure.status == status and saved.closure.head == saved.run.head
        assert saved.run.history[-1].state == "released"
        assert (saved.run.grant.revoked is not None) == (stop == "revoke")
        assert reconcile(admin, trial, base) == (0, 0)
        denied(trial.take)
        denied(lambda: trial.call("authorize", dict(head=saved.run.head)))
        denied(lambda: trial.confirm(claim, op))
    print("OK revoke, cancel, expiry and failure release only undispatched holds")
    trial = register()
    base = balances(admin, first_owner.owner)
    trial.enter()
    claim = trial.take()
    op = first(claim, trial)
    trial.exchange(claim, "reserve", op, None)
    key = trial.confirm(claim, op)
    trial.exchange(claim, "dispatch", op, key)
    # The supplier has an invoice, but its reply never reached the worker.
    trial.invoice(op, trial.approved.result.steps[0])
    assert trial.calls[op.operation_id][0] == 210600
    sleep(2.1)
    denied(trial.take)
    denied(lambda: trial.exchange(claim, "dispatch", op, key))
    stopped = trial.store.cancel()
    saved = trial.read()
    assert stopped == saved
    saved.closure.verify(saved.run, (), disposition="unresolved")
    assert reconcile(admin, trial, base) == (0, SLOTS[0].node.reserve)
    unchanged = old_state(admin)
    assert unchanged == original
    with admin.connect() as c:
        events = dict(
            c.exec_driver_sql(
                "SELECT action,count(*) FROM gmi.lab_events GROUP BY action"
            ).all()
        )
        assert events["reserve"] == 21 and events["dispatch"] == 17
        assert events["observe"] == events["settle"] == events["skip"] == 16
        assert events["restore"] == events["take"] + 2 and events["pdf"] == 2
        print("OK history counts", original[1][0], original[2][0], "events", events)
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM gmi.lab_events WHERE action='publish'"
            ).scalar_one()
            == 2
        )
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM gmi.model_queue WHERE kind='experiment' "
                "AND state IN ('ready','waiting','running','recovering')"
            ).scalar_one()
            == 0
        )
    print("OK unknown retained, queue terminal, older reports and studies unchanged")
