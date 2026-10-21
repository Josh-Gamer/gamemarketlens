"""SC40 restricted permits; synthetic transport, cancellation and retained risk."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    CONTRACT,
    REVISION,
    admit_model_capacity_catalog,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.model_recovery_cases import response
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BUDGET = 10_000_000_000
READBACK = """
SELECT jsonb_build_object(
 'revision',(SELECT version_num FROM public.gmi_alembic_version),
 'contract',gmi.security_contract_version(),
 'cost',(SELECT to_jsonb(t) FROM gmi.research_cost_control t),
 'risk',(SELECT to_jsonb(t) FROM gmi.model_risk_control t),
 'owners',(SELECT jsonb_agg(to_jsonb(t) ORDER BY owner_user_id)
     FROM gmi.research_cost_owners t),
 'queue',coalesce((SELECT jsonb_agg(to_jsonb(t) ORDER BY created_at,operation_id)
     FROM gmi.model_queue t),'[]'::jsonb),
 'executions',coalesce((SELECT jsonb_agg(to_jsonb(t) ORDER BY operation_id,stage)
     FROM gmi.model_executions t),'[]'::jsonb),
 'isolations',coalesce((SELECT jsonb_agg(to_jsonb(t) ORDER BY operation_id)
     FROM gmi.model_risk_isolations t),'[]'::jsonb),
 'recoveries',coalesce((SELECT jsonb_agg(to_jsonb(t) ORDER BY operation_id)
     FROM gmi.model_queue_recoveries t),'[]'::jsonb),
 'reports',(SELECT count(*) FROM gmi.automatic_reports),
 'attempts',(SELECT count(*) FROM gmi.daily_product_attempts))
"""


def upgrade(resources, _output):
    _, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", REVISION)
            admit_model_capacity_catalog(c)
    finally:
        migration.dispose()


class Cases:
    def __init__(self, resources, prepared, output):
        self.admin, self.runtime, *_, self.owners = resources
        self.proofs, _, _, self.cost, _ = prepared
        self.output, self.passed = output, []
        self.rejections = []
        self.settled = 4 * self.cost.usage_cost(
            "extraction", response(self.cost, "resp_fixture")
        )
        self.queue = PostgresqlModelQueue(self.uow)
        self.admission = self.new_admission()

    def uow(self, owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            self.runtime.factories.authenticated, owner_user_id=owner
        )

    def new_admission(self):
        return ResearchCostAdmission(
            self.uow,
            availability=True,
            queue=PostgresqlModelQueue(self.uow),
            execution_factory=lambda operation, owner, proof: BoundModelExecution(
                self.uow, "research", operation, owner, proof
            ),
        )

    def snapshot(self, label):
        # Independent read-only connection; absent controls are errors.
        with self.admin.connect() as c:
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
            value = c.scalar(text(READBACK))
        assert value["revision"] == REVISION and value["contract"] == CONTRACT
        assert type(value["cost"]) is dict and type(value["risk"]) is dict
        for key in ("spent_units", "held_units", "active_count", "max_active"):
            assert type(value["cost"][key]) is int
        assert len(value["owners"]) == 5
        (self.output / (label + ".json")).write_text(
            json.dumps(value, indent=2) + "\n", encoding="utf-8"
        )
        return value

    def counters(self):
        with self.admin.connect() as c:
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control WHERE singleton=1"
                    )
                ).one()
            )

    def command(self, index, operation, action="enter"):
        with authorization_scope(self.proofs[index]):
            return self.queue._command(
                self.owners[index], "research", operation, action
            )

    def reserve(self, index, admission=None):
        with authorization_scope(self.proofs[index]):
            return (admission or self.admission).reserve(
                self.owners[index], self.cost.model
            )

    def configure(self, *, active=4, unresolved=4, held=BUDGET):
        with self.admin.begin() as c:
            assert (
                c.exec_driver_sql(
                    "UPDATE gmi.research_cost_control SET enabled=false "
                    "WHERE singleton=1 AND active_count=0"
                ).rowcount
                == 1
            )
        with self.runtime.operator_engine.begin() as c:
            digest = c.scalar(
                text(
                    "SELECT encode(sha256(convert_to(coalesce((SELECT "
                    "to_jsonb(t)::text FROM gmi.model_risk_control t "
                    "WHERE singleton=1),'null'),"
                    "'UTF8')),'hex')"
                )
            )
            result = c.scalar(
                CONFIGURE,
                dict(digest=digest, active=active, unresolved=unresolved, held=held),
            )
            assert result["max_active"] == active
        with self.admin.begin() as c:
            c.exec_driver_sql(
                "UPDATE gmi.research_cost_control SET enabled=true WHERE singleton=1"
            )

    def expire(self, operation):
        # Fault fixture only: runtime cannot edit ticket timestamps.
        with self.admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_queue SET "
                    "created_at=clock_timestamp()-interval '331 seconds',"
                    "deadline=clock_timestamp()-interval '1 second' "
                    "WHERE operation_id=:o"
                ),
                dict(o=operation),
            )

    def rejected(self, callback):
        before = self.counters()
        try:
            callback()
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            self.rejections.append(
                dict(kind=type(error.orig).__name__, sqlstate="P0001")
            )
        except (ResearchCostUnavailable, ResearchCostUncertain) as error:
            self.rejections.append(
                dict(kind=type(error).__name__, reason=getattr(error, "reason", None))
            )
        else:
            raise AssertionError("Protected operation unexpectedly admitted.")
        assert self.counters() == before

    def bind(self, operation):
        self.admission.dispatch(operation, "extraction")
        binding = ModelRequestBinding(
            operation_id=operation.operation_id,
            stage="extraction",
            model=self.cost.model,
            request_sha256="a" * 64,
        )
        operation.execution.register(binding)
        return binding

    def verify(self):
        assert self.cost.synthetic and len(self.owners) == 5
        with Session(self.runtime.operator_engine) as s:
            configure_synthetic_cost(
                s, self.cost, limit=BUDGET, concurrent=2, enabled=False
            )
            for owner in self.owners:
                configure_synthetic_cost(
                    s,
                    self.cost,
                    limit=BUDGET,
                    concurrent=2,
                    enabled=False,
                    owner=owner,
                    owner_limit=BUDGET,
                    owner_concurrent=1,
                    eligible=True,
                )
            s.commit()
        self.configure()
        baseline = self.snapshot("baseline")
        assert baseline["cost"]["max_active"] == baseline["risk"]["max_active"] == 4
        assert baseline["risk"]["max_unresolved"] == 4
        assert baseline["cost"]["limit_units"] == BUDGET
        assert baseline["risk"]["max_held_units"] == BUDGET
        assert all(owner["limit_units"] == BUDGET for owner in baseline["owners"])
        assert self.counters() == (0, 0, 0)

        for active, unresolved in ((5, 5), (4, 3)):
            self.rejected(lambda: self.configure(active=active, unresolved=unresolved))
            self.configure()
        with self.admin.connect() as c:
            try:
                c.exec_driver_sql("UPDATE gmi.model_risk_control SET max_active=5")
            except DBAPIError as error:
                assert error.orig.sqlstate == "23514"
            else:
                raise AssertionError("Constraint admitted five.")
            c.rollback()
        with self.admin.begin() as c:
            c.exec_driver_sql("UPDATE gmi.research_cost_control SET max_active=3")
        self.rejected(lambda: self.reserve(0))
        with self.admin.begin() as c:
            c.exec_driver_sql("UPDATE gmi.research_cost_control SET max_active=4")
        self.passed.append("range, unknown-count and control consistency reject")

        # Four callbacks reach the simulated-provider boundary only after real
        # restricted reservation, dispatch and durable execution registration.
        entered, release = Barrier(5), Event()
        bindings = []

        def transport(index):
            operation = self.reserve(index)
            binding = self.bind(operation)
            bindings.append((operation, binding))
            entered.wait(timeout=30)
            assert release.wait(timeout=30)
            raw = response(self.cost, "resp_" + operation.operation_id.hex)
            raw["metadata"] = dict(
                gml_operation_id=str(operation.operation_id),
                gml_stage="extraction",
                gml_request_sha256="a" * 64,
            )
            observation = bound_observation(binding, raw)
            assert observation is not None
            operation.execution.observe(observation)
            amount = self.cost.usage_cost("extraction", raw)
            assert type(amount) is int and amount > 0
            self.admission.settle(operation, "extraction", amount)
            self.admission.close(operation)

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(transport, i) for i in range(4)]
            try:
                entered.wait(timeout=30)
                occupied = self.snapshot("four-active")
                assert occupied["cost"]["active_count"] == 4
                assert sum(q["state"] == "running" for q in occupied["queue"]) == 4
                assert len(occupied["executions"]) == 4
                assert len({r["operation_id"] for r in occupied["executions"]}) == 4
                before = self.counters()
                fifth = uuid4()
                assert self.command(4, fifth) == "waiting"
                assert self.command(4, uuid4()) == "queue_duplicate"
                assert self.command(0, fifth, "cancel") == "authentication_required"
                assert self.counters() == before
                assert self.command(4, fifth, "cancel") == "cancelled"
                assert self.command(4, fifth, "claim") == "queue_expired"
                self.snapshot("fifth-cancelled")
                for operation, _ in bindings:
                    self.rejected(
                        lambda: self.admission.dispatch(operation, "extraction")
                    )
            finally:
                release.set()
            for future in futures:
                future.result(timeout=30)
        assert self.counters() == (self.settled, 0, 0)
        self.passed.append(
            "four dispatched permits; fifth waits, cancels and cannot duplicate"
        )

        # A new coordinator reads expired durable tickets. This is not an
        # OS-kill product-worker test; that separate evidence remains required.
        running = [self.reserve(i) for i in range(4)]
        fifth = uuid4()
        assert self.command(4, fifth) == "waiting"
        self.expire(fifth)
        before = self.counters()
        assert self.command(4, fifth, "claim") == "queue_expired"
        assert self.counters() == before
        self.expire(running[0].operation_id)
        recovered = self.reserve(4, self.new_admission())
        self.rejected(lambda: self.admission.dispatch(running[0], "extraction"))
        assert self.counters()[2] == 4
        state = self.snapshot("undispatched-expiry")
        receipt = next(
            r
            for r in state["recoveries"]
            if r["operation_id"] == str(running[0].operation_id)
        )
        reserve = self.cost.reserve("extraction") + self.cost.reserve("synthesis")
        assert receipt["released_undispatched"] == reserve
        assert receipt["retained_unknown"] == 0
        for operation in (*running[1:], recovered):
            self.admission.close(operation)
        assert self.counters() == (self.settled, 0, 0)
        self.passed.append(
            "expired wait and undispatched execution; new coordinator fences old permit"
        )

        unknown = self.reserve(0)
        self.bind(unknown)
        self.expire(unknown.operation_id)
        others = [self.reserve(i, self.new_admission()) for i in (1, 2, 3)]
        fifth = uuid4()
        assert self.command(4, fifth) == "waiting"
        self.rejected(lambda: self.admission.dispatch(unknown, "extraction"))
        recent = self.snapshot("unknown-plus-three")
        assert recent["cost"]["active_count"] == 3
        assert len(recent["isolations"]) == 1
        liability = self.cost.reserve("extraction")
        receipt = next(
            r
            for r in recent["recoveries"]
            if r["operation_id"] == str(unknown.operation_id)
        )
        assert receipt["retained_unknown"] == liability
        assert receipt["released_undispatched"] == self.cost.reserve("synthesis")
        assert self.command(4, fifth, "cancel") == "cancelled"
        for operation in others:
            self.admission.close(operation)
        assert self.counters() == (self.settled, liability, 0)

        self.configure(held=liability)
        self.rejected(lambda: self.reserve(4))
        self.configure()
        # The current audit projection forbids rewriting the isolation time.
        # Observe the real finite interval; no transaction or connection is held
        # while waiting, and no failed dispatch is retried.
        started = monotonic()
        while True:
            with self.admin.connect() as c:
                c.exec_driver_sql("SET TRANSACTION READ ONLY")
                remaining = c.scalar(
                    text(
                        "SELECT greatest(0,extract(epoch FROM isolated_at"
                        "+interval '60 seconds'-statement_timestamp())) "
                        "FROM gmi.model_risk_isolations WHERE operation_id=:o"
                    ),
                    dict(o=unknown.operation_id),
                )
            assert remaining is not None
            if remaining == 0:
                break
            assert monotonic() - started < 65
            sleep(min(float(remaining) + 0.05, 1))
        self.quarantine_wait_seconds = monotonic() - started
        resumed = [self.reserve(i) for i in (1, 2, 3, 4)]
        assert self.counters() == (self.settled, liability + 4 * reserve, 4)
        for operation in resumed:
            self.admission.close(operation)
        final = self.snapshot("final-independent-readback")
        assert self.counters() == (self.settled, liability, 0)
        assert len(final["isolations"]) == 1
        assert final["isolations"][0]["resolved_at"] is None
        assert final["reports"] == baseline["reports"]
        assert final["attempts"] == baseline["attempts"]
        assert not any(
            q["state"] in ("waiting", "ready", "running", "recovering")
            for q in final["queue"]
        )
        self.passed.append(
            "recent unknown plus three; budget refusal; finite quarantine retains money"
        )
        with self.admin.connect() as c:
            admit_model_capacity_catalog(c)
        return dict(
            passed=self.passed,
            rejected_operations=self.rejections,
            actual_concurrent_permits=4,
            simulated_calls=4,
            real_calls=0,
            production_operations=0,
            final_active=0,
            final_spent_units=self.settled,
            final_held_units=liability,
            quarantine_wait_seconds=self.quarantine_wait_seconds,
            persisted_reports_unchanged=True,
            product_success_accounting="not exercised by isolated model permits",
            os_kill_product_recovery="separate product tests; SC40 rerun pending",
            matched_performance="NOT RUN",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933, 934, 935)) as resources,
    ):
        attest_offline_cli_guards()
        prepared = prepare(
            resources, args.output / "foundation", schema_preparation=upgrade
        )
        cases = Cases(resources, prepared, args.output)
        try:
            result = cases.verify()
        except BaseException:
            cases.snapshot("failure-independent-readback")
            raise
        (args.output / "result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
