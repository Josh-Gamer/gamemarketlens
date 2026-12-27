"""Synthetic SC164 ledger and the two independent SC165 history reads.

Exercise the deployed request builder, answer verifier, seals and tariff. SQL
uses a task-local mirror and checks the actual restricted projections. This is
separate from the host's full enrollment and migration on its disposable DB.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

from sqlalchemy import Connection
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    CITATION_LIMIT,
    CITATION_TOTAL,
    COMBINED_FEE,
    ORDERED_FEES,
    PRIOR_FEE,
    R2_LIMIT,
    UNIT,
    OrderedHistory,
)
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.storage.postgresql.citation_panel_upgrade import CONTRACT
from game_market_intel.storage.postgresql.evaluation_panel_cell import (
    OBSERVED,
    SIGNATURE,
)
from game_market_intel.storage.postgresql.evaluation_store import Scope
from tools.verification import combined_panel_probe as previous
from tools.verification import independent_panel_role_probe as roles
from tools.verification import ordered_panel_probe as ordered
from tools.verification.citation_panel_fixture import (
    _PRIOR,
    _original,
    _projection,
    ordered_rows,
)
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _SPENT

# Leave both earlier closures on the same day, before the synthetic R4 cases.
SEED_OPENED = datetime(2026, 9, 24, 7, tzinfo=UTC)


def _register(c, origin, projection, history, *, r5):
    reg = projection.registration
    order = reg.order
    study = order.rules.study
    task = uuid5(study, "r5-ticket" if r5 else "r4-ticket")
    start, end = order.opens, order.closes
    first, second = markers(reg)
    assert origin.owner == order.owner
    assert order.rules.review_protocol == (CITATION if r5 else ORDERED)
    assert first.deadline == second.deadline == end
    plan = dict(study=study, owner_id=order.owner, trial_id=reg.trial, deadline=end)
    mandate = dict(**plan, scope=reg.scope, seal=reg.seal)
    budget = reg.budget.model_dump(mode="json")
    previous._insert(
        c,
        {
            "evaluation_packets": [dict(study=study, packet=reg.pack())],
            "evaluation_plans": [mandate],
            "evaluation_mandates": [dict(**mandate, budget=budget)],
            "evaluation_rosters": [
                dict(
                    **plan,
                    samples=reg.budget.samples,
                    opens=start,
                    approval=order.approval,
                    budget=budget,
                    review=R2_LIMIT,
                )
            ],
            "evaluation_decisions": [
                dict(study=study, lane=i, decided=start) for i in (-1, 0)
            ],
            "evaluation_source_windows": [
                dict(
                    **plan,
                    sample=t.sample,
                    target=t.target,
                    approval=order.approval,
                    opens=start,
                    stopped_at=start,
                )
                for t in order.selections
            ],
            "evaluation_tickets": [
                dict(study=study, **m.model_dump()) for m in (first, second)
            ],
        },
    )
    c.exec_driver_sql(
        "INSERT INTO panel_fixture.evaluation_panel_marker_receipts "
        "(study,first_ticket,second_ticket,installed,issued_tx) "
        "VALUES (%s,%s,%s,%s,pg_current_xact_id())",
        (study, first.ticket, second.ticket, start),
    )
    inserted = c.exec_driver_sql(
        """INSERT INTO panel_fixture.evaluation_panel_r2(
            singleton,study,owner_id,ticket,old_study,old_task,seal,release,approval,
            protocol_hash,history_pin,projection_pin,deadline,research_paid,ledger_pin)
        SELECT singleton+1,%s,owner_id,%s,old_study,old_task,%s,%s,%s,%s,%s,%s,%s,
            research_paid,ledger_pin FROM panel_fixture.evaluation_panel_r2
        WHERE study=%s AND singleton=%s""",
        (
            study,
            task,
            reg.seal,
            reg.deployment,
            order.approval,
            order.rules.review_protocol,
            history,
            roles._PROJECTION if r5 else projection.pin,
            end,
            origin.study,
            3 if r5 else 2,
        ),
    )
    assert inserted.rowcount == 1
    return Scope(origin.owner, study, reg.seal, reg.deployment), task


def _closed(c, login, old, ticket, *, epoch=None):
    shared = epoch is not None
    third, _, ledger = ordered._before(c, login, old, ticket, same_day=shared)
    previous._function(c, login, ordered.SIGNATURE, ordered.OBSERVED)
    sql = c.exec_driver_sql
    trial = sql(
        "SELECT trial_id FROM panel_fixture.evaluation_plans WHERE study=%s",
        (old.study,),
    ).scalar_one()
    original = _original(old.owner, trial)
    start = (
        epoch + timedelta(hours=8)
        if shared
        else original.batch.closes + timedelta(hours=1)
    )
    projection = _projection(original, uuid5(third.study, "ordered"), start, ORDERED)
    history = _digest("r4-closed")
    scope, task = _register(c, third, projection, history, r5=False)
    daily = _SPENT + _PRIOR if shared else _PRIOR
    rows = ordered_rows(
        projection.build(),
        task,
        history=history,
        day_spent=daily,
        day_held=UNIT if shared else 0,
    )
    closed = rows["evaluation_decisions"][0]["decided"]
    assert sql("SELECT %s<clock_timestamp()", (closed,)).scalar_one()
    assert sql(
        "SELECT withdrawn<%s FROM panel_fixture.evaluation_plans WHERE study=%s",
        (start, third.study),
    ).scalar_one()
    balance = "SELECT panel_fixture.evaluation_balances(%s,%s)"
    day = (old.owner, start.date())
    before, after = rows["evaluation_postings"][0], rows["evaluation_postings"][-1]
    assert sql(balance, day).scalar_one() == json.loads(json.dumps(before["prior"]))
    previous._insert(c, rows)
    for table, field in (("plans", "withdrawn"), ("rosters", "stopped")):
        update = sql(
            f"UPDATE panel_fixture.evaluation_{table} SET {field}=%s "
            f"WHERE study=%s AND {field} IS NULL",
            (closed, scope.study),
        )
        assert update.rowcount == 1
    total = sum(ORDERED_FEES)
    for table in ("research_cost_owners", "research_cost_control"):
        change = sql(
            f"UPDATE panel_fixture.{table} SET spent_units=spent_units+%s",
            (total,),
        )
        assert change.rowcount == 1
    change = sql(
        "UPDATE panel_fixture.daily_product_days SET usage="
        "jsonb_set(usage,'{spent_units}',to_jsonb(%s::bigint)) "
        "WHERE owner_user_id=%s AND day=%s",
        (daily + total, *day),
    )
    assert change.rowcount == 1
    assert sql(balance, day).scalar_one() == json.loads(json.dumps(after["balances"]))
    assert UNIT + _PRIOR + total + 33 * UNIT == CITATION_LIMIT
    assert _SPENT + CITATION_LIMIT == CITATION_TOTAL
    return scope, task, ledger, original


def _before(c: Connection, login: str, old: Scope, ticket: UUID):
    """Use roles._seed with SEED_OPENED before this SC164-only exercise."""
    scope, task, ledger, _ = _closed(c, login, old, ticket)
    return scope, task, ledger


def _install(c, login, old, ticket):
    scope, _, ledger, original = _closed(c, login, old, ticket)
    previous._function(c, login, SIGNATURE, OBSERVED)
    start = c.exec_driver_sql(
        "SELECT clock_timestamp()-interval '1 second'"
    ).scalar_one()
    plan = _projection(original, uuid5(scope.study, "citation"), start, CITATION)
    active, task = _register(c, scope, plan, roles._HISTORY, r5=True)
    return active, task, ledger


def _facts(c, scope):
    return tuple(
        c.exec_driver_sql(
            """SELECT panel_fixture.evaluation_ordered_history(
                   owner_id,old_study,old_task),
               panel_fixture.evaluation_panel_history(owner_id,study),
               panel_fixture.evaluation_panel_markers(owner_id,study)
            FROM panel_fixture.evaluation_panel_r2
            WHERE study=%s AND owner_id=%s AND singleton=4""",
            (scope.study, scope.owner),
        ).one()
    )


def _negative(c, scope, closed, held, extra):
    ref = SimpleNamespace(
        operation=closed.entries[0].operation, study=closed.study, ticket=closed.ticket
    )
    refused = previous._negative(c, scope, ref, held, extra, facts=_facts)
    for item in closed.entries:
        with c.begin_nested() as point:
            for table, field, where in (
                ("results", "consumed", ""),
                ("postings", "spent_change", " AND reason='settle'"),
            ):
                change = c.exec_driver_sql(
                    f"UPDATE panel_fixture.evaluation_{table} SET {field}={field}+1 "
                    f"WHERE operation=%s{where}",
                    (item.operation,),
                )
                assert change.rowcount == 1
            assert _facts(c, scope) == (None, False, True)
            point.rollback()
        refused += 1
    for statement, key in (
        (
            "UPDATE panel_fixture.evaluation_results SET state='invalid' "
            "WHERE operation=%s",
            closed.entries[3].operation,
        ),
        (
            "UPDATE panel_fixture.evaluation_results SET state='answered' "
            "WHERE operation=%s",
            closed.entries[4].operation,
        ),
        (
            "UPDATE panel_fixture.evaluation_entries SET prior=head "
            "WHERE ticket=%s AND seq=11",
            closed.ticket,
        ),
        (
            "UPDATE panel_fixture.evaluation_panel_r2 SET ledger_pin=%s "
            "WHERE singleton=3",
            _digest("foreign-ledger"),
        ),
    ):
        with c.begin_nested() as point:
            assert c.exec_driver_sql(statement, (key,)).rowcount == 1
            assert _facts(c, scope) == (None, False, True)
            point.rollback()
        refused += 1
    return refused


def _check_cell(rows, closed, held):
    if TYPE_CHECKING:
        from test_experiment_progress import POLICY
    else:
        from tests.unit.test_experiment_progress import POLICY

    cell = [r for r in rows if r[0].startswith("cell_")]
    assert len(cell) == 7
    bodies = {
        (kind, index): (meta, data) for kind, n, index, meta, data in cell if not n
    }
    assert len(bodies) == 7
    assert sha256(bodies["cell_packet", 0][1]).hexdigest() == closed.seal
    for i, charge in enumerate(closed.entries[:3], 1):
        query, request = bodies["cell_request", i]
        state, answer = bodies["cell_response", i]
        assert query == state and state["operation"] == str(charge.operation)
        row = Record.model_validate_json(json.dumps(state))
        assert row.reconcile(POLICY) == (0, charge.paid)
        assert sha256(request).hexdigest() == charge.request == row.request
        assert sha256(answer).hexdigest() == charge.evidence == row.evidence
        assert json.loads(answer)["review_seal"] == charge.review_seal
    stamp, first, second, accounts = _split(
        tuple(r for r in rows if not r[0].startswith("cell_"))
    )
    assert stamp.paid == _SPENT and stamp.prior_ordered == closed
    assert stamp.excluded and stamp.excluded.paid == PRIOR_FEE
    assert stamp.prior_combined and stamp.prior_combined.paid == COMBINED_FEE
    assert all(row[1] != 0 for row in (*first, *second))
    records = [row[3]["record"] for row in accounts if row[0] == "research"]
    (pending,) = [row[3] for row in accounts if row[0] == "panel"]
    assert len({r["operation"] for r in records}) == 49
    assert sum(r["consumed"] for r in records) == _SPENT
    assert pending["unresolved"] == [str(held)] and pending["new_evidence"] is False
    assert pending["record"]["operation"] == str(held)
    assert pending["record"]["state"] is None
    assert len(pending["record"]["postings"]) == 1


def _exercise(resources, task, proof, gateway, scope, ticket, pin):
    admin, runtime = resources[:2]
    held = uuid5(task, "operation")
    with admin.begin() as c:
        before = previous._books(c)
        info, history, markers_ok = _facts(c, scope)
        assert history is True and markers_ok is True
        closed = OrderedHistory.model_validate_json(json.dumps(info))
        assert tuple(e.paid for e in closed.entries) == ORDERED_FEES
        assert all(
            (e.review_seal is not None) == (i <= 3)
            and e.operation == uuid5(closed.ticket, f"blind-v1/{i}")
            for i, e in enumerate(closed.entries, 1)
        )
        assert closed.study == uuid5(uuid5(uuid5(task, "r2"), "combined"), "ordered")
        assert closed.ticket == uuid5(closed.study, "r4-ticket")
        assert scope.study == uuid5(closed.study, "citation")
        assert ticket == uuid5(scope.study, "r5-ticket")
        refused = _negative(c, scope, closed, held, uuid5(task, "additional"))
        assert _facts(c, scope) == (info, True, True)
        assert previous._books(c) == before

    engine = runtime.authenticated_engine
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        assert not left.autocommit and not right.autocommit
        rows = roles._read(a, proof, gateway, scope, ticket, pin, bodies=True)
        _check_cell(rows, closed, held)
        for task_id, ledger in (
            (closed.ticket, pin),
            (ticket, _digest("wrong-ledger")),
        ):
            try:
                roles._read(a, proof, gateway, scope, task_id, ledger)
            except DBAPIError as exc:
                if getattr(exc.orig, "sqlstate", None) != "P0002":
                    raise
            else:
                raise AssertionError("Foreign ledger or predecessor ticket accepted.")
        readback = roles._read(b, proof, gateway, scope, ticket, pin)
        assert _fingerprint(readback, bodies=False) == _fingerprint(rows, bodies=True)
    with admin.begin() as c:
        assert previous._books(c) == before
        assert _facts(c, scope) == (info, True, True)
    return {
        "authenticated_connections": 2,
        "matching_projections": 2,
        "research_rows": 49,
        "held_rows": 1,
        "ordered_payments": 5,
        "transferable_reviews": 3,
        "history_rejections": refused,
        "binding_rejections": 2,
        "unchanged_accounting_tables": len(before),
    }


def probe(resources, task: UUID, proof: BusinessSessionAuthorization, gateway):
    """Scratch schema on an already committed isolated SC165 instance."""
    return roles._run(
        resources,
        task,
        proof,
        gateway,
        contract=CONTRACT,
        install=_install,
        exercise=_exercise,
        seed_opened=SEED_OPENED,
    )
