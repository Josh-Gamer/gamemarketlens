"""Unknown-at-registration results, isolated server custody and independent billing."""

import json
from datetime import UTC, datetime
from time import sleep

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.experiment_execution import (
    advance_execution,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Inputs,
    Observation,
    Stream,
)
from game_market_intel.services.experiment_responses import dispatched
from game_market_intel.storage.postgresql import experiment_registration as registry
from tests.unit.test_experiment_assessment import freeze
from tests.unit.test_experiment_responses import response
from tests.unit.test_experiment_stream import independent, offers
from tools.verification.automatic_plan_pg import transaction
from tools.verification.experiment_cases import (
    balances,
    check_release,
    denied,
    old_state,
    race,
    reconcile,
)
from tools.verification.experiment_pg import Lab, inventory, propose


class Active(Lab):
    def resume(self):
        claim = self.store.take()
        data = self.call("restore", self.body(claim), operator=True)
        run = claim.snapshot.run
        inputs = Inputs.restore(data["material"].encode(), data["sha256"], run.spec)
        replies = tuple(Observation.model_validate(x) for x in data["replies"])
        self.stream = Stream.resume(inputs, replies, run)
        self.lease = claim.lease
        self.plan.verify(inputs, self.custody, expected=self.pin, at=datetime.now(UTC))
        return claim

    def prepare(self, claim, request):
        run = claim.snapshot.run
        self.plan.check_grant(self.custody, run.grant, datetime.now(UTC))
        msg = self.body(claim) | dict(
            head=run.head, input=request.pin if request else None
        )
        assert self.call("prepare", msg, operator=True) == run.head

    def invoke(self, op, request):
        assert op.operation_id not in self.calls
        run = self.read().run
        assert run.history[-1].state == "unknown"
        invocation = dispatched(
            self.stream, run, self.lease, datetime.now(UTC), calibrated_cost_policy()
        )
        assert invocation.op == op and invocation.task.request == request
        raw = response(self.stream, invocation, self.mode)
        receipt = invocation.observe(raw)
        assert receipt.state == ("invalid" if self.mode == "invalid" else "answered")
        assert receipt.body is not None
        self.receipt = receipt
        return receipt.body

    def invoice(self, op, step):
        bill = super().invoice(op, step)
        assert self.receipt.remote.binding.operation_id == op.operation_id
        assert self.receipt.actual == self.calls[op.operation_id][0]
        assert bill == json.loads(self.receipt.bill_json)
        return bill

    def bind(self, claim, op, record, result):
        invoice = self.invoice(op, result)
        data = dict(
            bill=invoice,
            output=result.output_sha256,
            decision=result.decision,
            body=record.body,
        )
        self.call("observe", self.body(claim, op) | data, operator=True)
        if self.interrupt:
            self.interrupt = False
            raise ConnectionError("Simulated lost observation acknowledgment")

    def seal(self, claim, item):
        item.result.verify(claim.snapshot.run)
        visible = item.result.delivery.first_visible
        assert visible
        self.approved = item
        head = claim.snapshot.run.head
        b = self.body(claim) | dict(
            head=head,
            sealed=item.model_dump_json(),
            pdf=[r.edition_sha256 for r in (*item.baseline, *visible.readings)],
        )
        denied(lambda: self.call("seal", b), "42501")
        assert self.call("seal", b, operator=True) == head

    def fail(self, claim):
        assert self.read().run.history[-1].decision == "invalid"
        self.call("fail", operator=True)
        return self.read()


def cases(task, admin, migration, runtime, proofs):
    proof, other = proofs
    before = old_state(admin)

    def enroll(inputs):
        plan, custody = freeze(inputs, proof.owner, datetime.now(UTC))
        pin = plan.key
        with migration.begin() as c:
            wire = inventory(c, task, proof.owner, inputs)
        with transaction(runtime, proof) as s:
            record = registry.register(s, proof.owner, wire)
        option = propose(record)
        assert record.declaration == plan.declaration
        plan.check_grant(custody, option.grant, datetime.now(UTC))

        def issue():
            with runtime.operator_engine.begin() as c:
                return registry.authorize(c, record, option)

        waiting = Lab(runtime, proof, option.grant)
        balance = balances(admin, proof.owner)
        denied(waiting.enter, "P0002")
        for a in ("reserve", "dispatch", "publish", "pdf", "settle"):
            denied(lambda: waiting.call(a), "P0002")
        assert balances(admin, proof.owner) == balance
        grant = race(issue)
        with admin.connect() as c:
            row = c.exec_driver_sql(
                "SELECT plan,publication,replies,sealed FROM gmi.lab_runs WHERE id=%s",
                (grant.grant_id,),
            ).one()
            assert all(set(p) == {"id", "slot", "cap", "due"} for p in row[0])
            assert (
                set(row[1]) == {"material_sha256"} and row[2] == [] and row[3] is None
            )
        trial = Active(runtime, proof, grant)
        trial.plan, trial.custody, trial.pin = plan, custody, pin
        trial.enter()
        return trial

    total = 0
    for mode, count, state in [
        ("clean", 7, "completed"),
        ("mixed", 10, "partial"),
        ("number", 9, "completed"),
        ("shared", 9, "completed"),
        ("invalid", 1, "failed"),
        ("revoke", 0, "cancelled"),
        ("lost", 1, "unresolved"),
    ]:
        inputs = independent() if mode in {"clean", "shared", "lost"} else offers()
        test = enroll(inputs)
        baseline = balances(admin, proof.owner)
        test.mode = mode
        test.interrupt = mode == "mixed"
        claim = test.resume()
        req = test.stream.request()
        op = claim.snapshot.run.next_operation(
            claim.lease, claim.snapshot.run.grant.opened, req.pin
        )
        denied(lambda: test.call("prepare", test.body(claim)), "42501")
        denied(lambda: test.call("reserve", test.body(claim, op)))
        denied(lambda: test.call("publish", test.body(claim)))
        if mode in {"lost", "revoke"}:
            test.prepare(claim, req)
            test.exchange(claim, "reserve", op, None)
            if mode == "lost":
                key = test.confirm(claim, op)
                test.exchange(claim, "dispatch", op, key)
                raw = test.invoke(op, req)
                answer = test.stream.accept(
                    Observation(pin=req.pin, ordinal=1, body=raw)
                )
                test.invoice(op, answer)
                sleep(2.1)
                denied(test.resume)
                denied(lambda: test.exchange(claim, "dispatch", op, key))
                test.store.cancel()
            else:
                test.call("revoke", operator=True)
                denied(lambda: test.confirm(claim, op))
            denied(test.resume)
        else:
            if test.interrupt:
                try:
                    advance_execution(claim, test.stream, test)
                except ConnectionError:
                    assert test.read().run.history[-1].state == "bound"
                else:
                    raise AssertionError("Expected interruption")
                assert len(test.calls) == 1
                sleep(2.1)
                original = test
                old = claim

                def takeover():
                    worker = Active(runtime, proof, original.grant)
                    worker.calls = original.calls
                    worker.plan = original.plan
                    worker.custody, worker.pin = original.custody, original.pin
                    worker.mode = mode
                    worker.interrupt = False
                    return worker, worker.resume()

                test, claim = race(takeover)
                assert claim.lease.fence == 2
                denied(lambda: original.exchange(old, "settle", op, None))
            for _ in range(17):
                snap = advance_execution(claim, test.stream, test)
                reconcile(admin, test, baseline)
                if snap.closure:
                    break
                claim = claim.model_copy(update={"snapshot": snap})
        saved = test.read()
        assert saved.closure and saved.closure.status == state
        assert len(test.calls) == count
        spent, held = reconcile(admin, test, baseline)
        assert held == (op.slot.node.reserve if mode == "lost" else 0)
        total += spent
        if state in ("completed", "partial"):
            denied(
                lambda: test.call("authorize", dict(head=saved.run.head), proof=other),
                "42501",
            )
            denied(lambda: test.call("publish", test.body(claim)))
            access = test.call("access", dict(head=saved.run.head))
            independent_reader = Lab(runtime, proof, saved.run.grant)
            independent_reader.restore(dict(access=access), saved.run.spec)
            item = independent_reader.approved
            item.result.verify(saved.run)
            audit = item.result.audit
            assert audit
            if mode == "mixed":
                assert audit.ruling and len(audit.ruling.review.decisions) == 2
                assert [f.language for f in audit.corrections] == ["zh-CN"]
                assert [i + 1 for i, s in enumerate(item.result.steps) if s] == [
                    1,
                    4,
                    5,
                    6,
                    7,
                    8,
                    9,
                    10,
                    13,
                    14,
                ]
                assert (
                    item.result.delivery.first_visible.locations["progress"]["action"]
                    == "exclude"
                )
            elif mode == "number":
                assert "999 distinct" in str(audit.finals[0]) and audit.corrections
                assert item.result.delivery.raw.state == "partial"
                assert item.result.delivery.automatic.state == "complete"
                assert "999 distinct" not in str(
                    item.result.delivery.first_visible.readings
                )
            check_release(test, other)
        else:
            denied(lambda: test.call("access", dict(head=saved.run.head)))
        print(
            "OK runtime",
            mode,
            state,
            "invoices",
            count,
            "spent",
            spent,
            "held",
            held,
            flush=True,
        )
    with admin.connect() as c:
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM gmi.lab_runs WHERE closed IS NULL"
            ).scalar_one()
            == 0
        )
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM gmi.model_queue WHERE kind='experiment' "
                "AND state NOT IN ('finished','cancelled','expired')"
            ).scalar_one()
            == 0
        )
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM gmi.lab_events WHERE action='publish'"
            ).scalar_one()
            == 4
        )
        assert (
            c.exec_driver_sql(
                "SELECT count(*) FROM gmi.experiment_samples "
                "WHERE registered_by=decided_by"
            ).scalar_one()
            == 0
        )
    assert before == old_state(admin)
    print("OK dynamic sealed 4 paired results, history unchanged, total", total)
