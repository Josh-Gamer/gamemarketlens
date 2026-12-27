"""Two unresolved contacts in the SC166 role probe's disposable PG18 mirror.

Reconstruct the settled R5 predecessor, apply its SC167 projections and use
the real synthetic cell transfer and request builder. No provider or live
database. The SC168 closure uses the real roles and migration guards here,
not a substitute for the separate full catalog and lifecycle exercise.
"""

from dataclasses import replace
from datetime import timedelta
from functools import partial
from hashlib import sha256
from time import sleep
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import uuid5

from sqlalchemy import event
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    R2_LIMIT,
    UNIT,
    UnresolvedChoice,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.services import experiment_panel
from game_market_intel.services.experiment_panel_admission import _fingerprint
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.storage.postgresql import (
    evaluation_choice_isolation as isolation,
)
from game_market_intel.storage.postgresql import (
    intake_upgrade,
    panel_execution_upgrade,
)
from game_market_intel.storage.postgresql.evaluation_panel_isolation import ISOLATED
from game_market_intel.storage.postgresql.panel_execution_upgrade import Preview
from tools.verification import choice_panel_probe as prior
from tools.verification import combined_panel_probe as earlier
from tools.verification import independent_panel_role_probe as roles
from tools.verification.citation_panel_fixture import _projection
from tools.verification.frozen_history_probe import Rows, _digest
from tools.verification.independent_panel_probe import _EMPTY, _local
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)


def _journal(panel, ticket, history, balances, policy, store, *, same_day=False):
    """Three non-billable references then one checked, unresolved reservation."""
    assert policy.synthetic and panel.synthetic and panel.inherited
    reg = panel.registration
    order = reg.order
    study, owner = order.rules.study, order.owner
    assert order.rules.review_protocol == CHOICE and reg.budget.daily is None
    # Use a short lane-zero ticket, never change either real-time expiry
    # check in the migration. The confirmation still has over 30 seconds.
    end = panel.opened + timedelta(seconds=32)
    assert end < order.closes
    store.ticket = store.ticket.model_copy(
        update=dict(ticket=ticket, opens=panel.opened, deadline=end)
    )
    store.agent = uuid5(ticket, "worker")
    store.now = panel.opened
    start = experiment_panel.advance(panel, store.recover(), policy)
    assert isinstance(start, Checkpoint)
    store.mark(start)
    accepted = store.now
    rows: Rows = {}

    def add(name, **fields):
        rows.setdefault("evaluation_" + name, []).append(fields)

    for index, ref in enumerate(panel.inherited.references, 1):
        action = experiment_panel.advance(panel, store.recover(), policy)
        assert isinstance(action, Action) and action.kind == "skip"
        p = action.proposal
        assert p.proof == ref and p.position == index and p.request is None
        assert p.operation == uuid5(ticket, f"blind-v1/{index}")
        store.record(action)
        add(
            "positions",
            ticket=ticket,
            operation=p.operation,
            position=index,
            slot=p.slot,
            sample=p.sample,
            pin=ref,
        )
        add(
            "results",
            operation=p.operation,
            state="skipped",
            recorded=store.now,
            consumed=0,
            evidence=ref,
        )

    step = experiment_panel.advance(panel, store.recover(), policy)
    assert isinstance(step, Action) and step.kind == "prepare"
    request = step.proposal
    op = request.operation
    assert request.position == 4 and request.slot == 27 and request.checksum
    assert op == uuid5(ticket, "blind-v1/4")
    store.append("request", 4, request.content, request.proof)
    issued = store.now
    store.append(
        "dispatch", 4, op.bytes + bytes.fromhex(request.checksum), request.proof
    )
    sent = store.now
    checked = sent + timedelta(milliseconds=5)
    stopped = checked + timedelta(milliseconds=20)
    day = issued.date()
    assert day == checked.date() == panel.opened.date()
    assert checked + timedelta(seconds=30) < end
    session = uuid5(ticket, "session")
    credential = sha256(ticket.bytes + b"synthetic-queue").digest()
    a, b, d = balances
    assert a == b and a[0] == UNIT and a[3] == 0
    assert d[0] == (UNIT if same_day else 0)
    account = (2 * UNIT, a[1], a[2], 1)
    reserve = Posting(
        reason="reserve",
        account_day=day,
        held_change=UNIT,
        spent_change=0,
        prior=tuple(tuple(v) for v in balances),
        balances=(account, account, (d[0] + UNIT, d[1], d[2])),
    )
    record = Record(
        study=study,
        owner=owner,
        approval=order.approval,
        sample=request.sample,
        operation=op,
        slot=request.slot,
        pin=request.proof,
        request=request.checksum,
        issued=issued,
        dispatched=sent,
        response=None,
        state=None,
        consumed=None,
        evidence=None,
        bill=None,
        postings=(reserve,),
    )
    store.rows.append(record)
    store.ticket = store.ticket.model_copy(update={"stopped": stopped})
    assert record.reconcile(policy) == (UNIT, 0)
    cap = sum(d) + reg.budget.total
    checks = tuple(
        Check(
            ticket=ticket,
            operation=None if reason == "admit" else op,
            reason=reason,
            checked=at,
            policy_id="synthetic",
            ordinary=cap,
            effective=cap,
            day_receipt=None,
            owner_limit=None,
            site_limit=None,
            exposure=R2_LIMIT if reason == "admit" else UNIT,
            balances=reserve.prior if reason == "admit" else reserve.balances,
        )
        for reason, at in (
            ("admit", accepted),
            ("reserve", issued),
            ("dispatch", sent),
            ("confirm", checked),
        )
    )
    reconcile(
        order,
        reg.budget,
        store.ticket,
        tuple(store.rows),
        checks,
        seal=reg.budget.key,
        day_receipt=None,
        registration=reg,
    )
    for e in store.entries:
        e.check()
        add("entries", **e.model_dump())
    for check in checks:
        add("risk_checks", **check.model_dump())
    add("tickets", study=study, **store.ticket.model_dump())
    add("decisions", study=study, lane=-2, decided=stopped)
    add("leases", ticket=ticket, worker=store.agent, fence=1, until_at=end)
    add(
        "positions",
        ticket=ticket,
        operation=op,
        position=4,
        slot=request.slot,
        sample=request.sample,
        pin=request.proof,
        request=request.checksum,
    )
    add("postings", operation=op, **reserve.model_dump())
    add(
        "holds",
        operation=op,
        issued=issued,
        dispatched=sent,
        reserved_session=session,
        account_day=day,
    )
    add(
        "contacts",
        operation=op,
        ordinal=0,
        contact=uuid5(op, "contact"),
        checked=checked,
        issued=sent,
        head=store.tip,
        worker=store.agent,
        generation=1,
    )
    add(
        "panel_starts",
        ticket=ticket,
        binding=panel.key,
        protocol_hash=CHOICE,
        history_pin=history,
        checkpoint=store.entries[0].head,
        worker=store.agent,
        generation=1,
        session_pin=sha256(session.bytes + credential + V3.encode()).digest(),
        session_deadline=end,
        idle_deadline=end,
        auth_until=end,
        accepted=accepted,
    )
    rows["model_queue"] = [
        dict(
            kind="experiment",
            operation_id=ticket,
            owner_user_id=owner,
            session_id=session,
            session_policy=V3,
            credential_digest=credential,
            state="cancelled",
            deadline=end,
            finished_at=stopped,
        )
    ]
    unknown = UnresolvedChoice(
        study=study,
        ticket=ticket,
        seal=reg.seal,
        operation=op,
        pin=request.proof,
        request=request.checksum,
        binding=panel.key,
        decision=_digest("independent-choice-decision"),
        checked=checked,
        closed=stopped,
        held=UNIT,
    )
    return rows, unknown, end


def _close(
    admin, scope, ticket, history, original, ordered, frames, plan, *, same_day=False
):
    if TYPE_CHECKING:
        from test_experiment_progress import POLICY, Storage
    else:
        from tests.unit.test_experiment_progress import POLICY, Storage

    assert original.synthetic and admin.url.host == "127.0.0.1"
    active = plan.build()
    day = (scope.owner, active.opened.date())
    balance = "SELECT panel_fixture.evaluation_balances(%s,%s)"
    with admin.connect() as c:
        before = c.exec_driver_sql(balance, day).scalar_one()
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        start = ordered.opened - timedelta(seconds=1)
        old = _projection(original, ordered.study, start, ORDERED).build()
        cell = verify_cell(old, active, ordered, frames, POLICY)
        panel = replace(active, inherited=cell)
        store = Storage(panel.batch, 0, panel.key, registration=panel.registration)
        rows, unknown, end = _journal(
            panel, ticket, history, before, POLICY, store, same_day=same_day
        )
    assert unknown.seal == scope.seal and unknown.study == scope.study
    # Wait outside all transactions. No fixture clock or expiry substitution.
    with admin.connect() as c:
        now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    if now < unknown.closed:
        assert unknown.closed - now < timedelta(seconds=2)
        sleep((unknown.closed - now).total_seconds())
    contacts = rows.pop("evaluation_contacts")
    with admin.begin() as c:
        sql = c.exec_driver_sql
        assert sql(balance, day).scalar_one() == before
        earlier._insert(c, rows)
        held = sql(
            "UPDATE panel_fixture.evaluation_holds "
            "SET transition_xid=pg_current_xact_id() WHERE operation=%s",
            (unknown.operation,),
        )
        assert held.rowcount == 1
        for table in ("research_cost_control", "research_cost_owners"):
            changed = sql(
                f"UPDATE panel_fixture.{table} SET active_count=1,"
                "held_units=held_units+%s WHERE active_count=0 AND held_units=%s",
                (UNIT, UNIT),
            )
            assert changed.rowcount == 1
        changed = sql(
            "UPDATE panel_fixture.daily_product_days SET usage="
            "jsonb_set(usage,'{held_units}',to_jsonb(%s::bigint)) "
            "WHERE owner_user_id=%s AND day=%s",
            (before[2][0] + UNIT, *day),
        )
        if changed.rowcount == 0:
            assert not same_day
            # The synthetic R5 and R6 may straddle a UTC day boundary.
            earlier._insert(
                c,
                {
                    "daily_product_days": [
                        dict(
                            owner_user_id=scope.owner,
                            day=day[1],
                            usage=dict(
                                held_units=UNIT, spent_units=0, assessed_units=0
                            ),
                        )
                    ]
                },
            )
        else:
            assert changed.rowcount == 1
    with admin.begin() as c:
        sql = c.exec_driver_sql
        earlier._insert(c, {"evaluation_contacts": contacts})
        changed = sql(
            "UPDATE panel_fixture.evaluation_contacts "
            "SET transition_xid=pg_current_xact_id() WHERE operation=%s",
            (unknown.operation,),
        )
        assert changed.rowcount == 1
        for table, field in (("plans", "withdrawn"), ("rosters", "stopped")):
            changed = sql(
                f"UPDATE panel_fixture.evaluation_{table} SET {field}=%s "
                f"WHERE study=%s AND {field} IS NULL",
                (unknown.closed, scope.study),
            )
            assert changed.rowcount == 1
        now = sql("SELECT clock_timestamp()").scalar_one()
    if now < end:
        assert end - now < timedelta(seconds=33)
        sleep((end - now).total_seconds())
    return unknown


def _prepare(c):
    """Restore the predecessor isolation owner, check, ACLs and RLS after CTAS."""
    sql = c.exec_driver_sql
    sql("GRANT USAGE,CREATE ON SCHEMA panel_fixture TO gmi_schema_owner")
    for name in (*_EMPTY, "product_queue_control"):
        if sql("SELECT to_regclass(%s)", ("panel_fixture." + name,)).scalar_one():
            continue
        sql(
            f"CREATE TABLE panel_fixture.{name} AS SELECT * "
            f"FROM gmi.{name} WITH NO DATA"
        )
        sql(f"GRANT SELECT ON panel_fixture.{name} TO gmi_auth_function_owner")
    sql(
        "INSERT INTO panel_fixture.product_queue_control "
        "(singleton,accepting,claiming) VALUES (1,false,false)"
    )
    table = "panel_fixture.evaluation_panel_isolations"
    sql(
        f"ALTER TABLE {table} ADD PRIMARY KEY(singleton),"
        "ADD UNIQUE(operation), ADD UNIQUE(ticket), ADD UNIQUE(study),"
        "ADD UNIQUE(contact), ADD CONSTRAINT "
        "evaluation_panel_isolations_singleton_check"
        " CHECK(singleton=1)"
    )
    sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    sql(
        f"CREATE POLICY evaluation_panel_isolations_read ON {table} "
        "FOR SELECT TO gmi_auth_function_owner USING (true)"
    )
    sql(f"ALTER TABLE {table} OWNER TO gmi_schema_owner")
    func = "panel_fixture." + ISOLATED
    sql(f"ALTER FUNCTION {func} OWNER TO gmi_schema_owner")
    sql(f"GRANT EXECUTE ON FUNCTION {func} TO gmi_auth_function_owner")
    for name in (
        "research_cost_control",
        "research_cost_owners",
        "daily_product_days",
        "product_queue_control",
        "evaluation_plans",
        "evaluation_rosters",
        "evaluation_tickets",
        "evaluation_holds",
        "evaluation_contacts",
        "evaluation_leases",
    ):
        sql(f"GRANT UPDATE ON panel_fixture.{name} TO gmi_auth_function_owner")


def _redirect(conn, cursor, statement, parameters, context, executemany):
    local = _local(statement)
    for key in ("choice_decision", "choice_seal"):
        local = local.replace("'panel_fixture." + key + "'", "'gmi." + key + "'")
    return local, parameters


_REFUSALS = {
    "extra": (
        "INSERT INTO panel_fixture.evaluation_holds(operation) SELECT contact "
        "FROM panel_fixture.evaluation_contacts WHERE operation=%s",
        "P0001",
    ),
    "late": (
        "UPDATE panel_fixture.evaluation_contacts SET received=checked "
        "WHERE operation=%s",
        "P0002",
    ),
    "skipped_contact": (
        "INSERT INTO panel_fixture.evaluation_contacts(operation) "
        "SELECT skip.operation FROM panel_fixture.evaluation_positions skip "
        "JOIN panel_fixture.evaluation_positions paid USING(ticket) "
        "WHERE paid.operation=%s AND skip.position=2",
        "P0002",
    ),
    "day": (
        "UPDATE panel_fixture.evaluation_holds SET account_day=account_day-1 "
        "WHERE operation=%s",
        "P0002",
    ),
    "balance": (
        "UPDATE panel_fixture.research_cost_owners SET held_units=held_units-1 "
        "WHERE EXISTS (SELECT FROM panel_fixture.evaluation_holds WHERE operation=%s)",
        "P0001",
    ),
}


def _exercise_closure(c, unknown):
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s';SET LOCAL statement_timeout='10s'")
    intake_upgrade.lock_controls(c)
    before = earlier._books(c)
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(isolation.STORAGE, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for name, (mutation, expected) in _REFUSALS.items():
        sql("SAVEPOINT challenge")
        try:
            sql("RESET ROLE")
            assert sql(mutation, (unknown.operation,)).rowcount == 1, name
            sql("SET LOCAL ROLE gmi_auth_function_owner")
            try:
                panel_execution_upgrade._closed(c, unknown.seal, unknown.decision)
            except DBAPIError as error:
                state = getattr(error.orig, "sqlstate", None)
                if state != expected:
                    raise RuntimeError(
                        f"SC168 synthetic refusal {name} differed ({state})."
                    ) from None
            else:
                raise AssertionError(f"Unexpected SC168 admission for {name}.")
        finally:
            sql("ROLLBACK TO challenge; RELEASE SAVEPOINT challenge")
        assert earlier._books(c) == before
    panel_execution_upgrade._closed(c, unknown.seal, unknown.decision)
    after = earlier._books(c)
    # Only an isolation receipt and the two active counters may differ.
    changed = {i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b}
    assert changed == {6, 9, 10}
    sql("SAVEPOINT replay")
    try:
        panel_execution_upgrade._closed(c, unknown.seal, unknown.decision)
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) != "P0003":
            raise
    else:
        raise AssertionError("Isolated the R6 contact twice.")
    finally:
        sql("ROLLBACK TO replay; RELEASE SAVEPOINT replay")
    assert earlier._books(c) == after
    return after


def _upgrade(admin, unknown, *, same_day=False):
    with admin.begin() as c:
        _prepare(c)
        event.listen(c, "before_cursor_execute", _redirect, retval=True)
        try:
            expected = _exercise_closure(c, unknown)
        finally:
            event.remove(c, "before_cursor_execute", _redirect)
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET TRANSACTION READ ONLY")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert earlier._books(c) == expected
        readback = sql(
            """SELECT singleton,operation,seal,decision_pin,checked,withdrawn,
                panel_fixture.evaluation_balances(owner_id,account_day),
                before_balances,after_balances,
                panel_fixture.evaluation_panel_isolated(owner_id,study,ticket),
                has_table_privilege(current_user,
                    'panel_fixture.evaluation_panel_isolations','INSERT')
            FROM panel_fixture.evaluation_panel_isolations ORDER BY singleton"""
        ).all()
        first, second = readback
        assert first[0] == 1 and first[-2:] == (True, False)
        assert second[:6] == (
            2,
            unknown.operation,
            unknown.seal,
            unknown.decision,
            unknown.checked,
            unknown.closed,
        )
        assert second[-2:] == (False, False)
        for row in readback:
            a, b, d = row[6]
            assert a == b and a[0] == 2 * UNIT and a[3] == 0
            assert d[0] == (2 * UNIT if same_day else UNIT)
            before, after = row[7:9]
            assert after == [before[0][:3] + [0], before[1][:3] + [0], before[2]]
        assert second[6] == second[8]
        return sql("SELECT clock_timestamp()").scalar_one()


def _grant(task, owner, ledger, now, label, release):
    return Preview(
        owner,
        uuid5(task, label),
        _digest(label),
        release,
        uuid5(task, label + "-ticket"),
        _digest(label + "-history"),
        _digest(label + "-projection"),
        ledger,
        now + timedelta(minutes=10),
    )


def _exercise(resources, task, proof, gateway, fifth, old_ticket, details, *, follow):
    admin, runtime = resources[:2]
    ledger, original, ordered, excluded = details
    assert original.synthetic and excluded.ticket == old_ticket
    assert excluded.seal == fifth.seal and excluded.study == fifth.study
    engine = runtime.authenticated_engine
    with admin.begin() as c:
        prior._books(c, excluded)
        prior._install(c, engine.url.username)
        now = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
        grant = _grant(task, fifth.owner, ledger, now, "r6-preview", "e" * 40)
        old = prior._permit(c, fifth, grant, excluded)
    with admin.begin() as c:
        sixth, ticket, history, plan = prior._enroll(c, original, grant, old)
    pins = dict(history=history, projection=plan.pin)
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        rows = roles._read(
            a, proof, gateway, sixth, ticket, ledger, bodies=True, **pins
        )
        check = roles._read(b, proof, gateway, sixth, ticket, ledger, **pins)
        assert _fingerprint(check, bodies=False) == _fingerprint(rows, bodies=True)
    frames = tuple(r for r in rows if r[0] in ("cell_request", "cell_response"))
    unknown = _close(admin, sixth, ticket, history, original, ordered, frames, plan)
    return _resume(
        resources, task, proof, gateway, sixth, ticket, details, unknown, follow
    )


def _resume(
    resources,
    task,
    proof,
    gateway,
    sixth,
    ticket,
    details,
    unknown,
    follow,
    *,
    same_day=False,
):
    ledger, original, ordered, excluded = details
    assert unknown.request != excluded.request
    assert unknown.operation != excluded.operation
    now = _upgrade(resources[0], unknown, same_day=same_day)
    preview = _grant(task, sixth.owner, ledger, now, "sc168-preview", "f" * 40)
    preview.validate(sixth.seal, unknown.decision)
    metrics = {
        "synthetic_r6_skips": 3,
        "synthetic_r6_confirmations": 1,
        "isolation_refusals": len(_REFUSALS),
        "isolation_replay_refusals": 1,
        "isolated_contacts": 2,
        "retained_units": 2 * UNIT,
        "balance_books": 3,
    }
    if follow is None:
        return metrics
    details = ledger, original, ordered, excluded, unknown, preview
    return metrics | follow(resources, task, proof, gateway, sixth, ticket, details)


def probe(resources, task, proof, gateway, follow=None):
    """After committed SC166, before scratch cleanup. Never touch gmi data."""
    # Use the existing synthetic v2 capture and guarded PG18 role setup.
    # Substitute only the continuation passed to the SC166 fixture.
    with patch.object(prior, "_exercise", partial(_exercise, follow=follow)):
        return prior.probe(resources, task, proof, gateway)
