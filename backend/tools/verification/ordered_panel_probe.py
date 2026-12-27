"""SC164 mixed liability proof on synthetic PG18 rows. No ballot or live data."""

import json
from hashlib import sha256
from uuid import UUID, uuid5

from sqlalchemy import Connection
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    COMBINED_FEE,
    ORDERED_LIMIT,
    ORDERED_TOTAL,
    PRIOR_FEE,
    R2_LIMIT,
    UNIT,
    ExcludedReview,
)
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.storage.postgresql.evaluation_panel_ordered import (
    OBSERVED,
    SIGNATURE,
)
from game_market_intel.storage.postgresql.evaluation_store import Scope
from game_market_intel.storage.postgresql.ordered_panel_upgrade import CONTRACT
from tools.verification import combined_panel_probe as previous
from tools.verification import independent_panel_role_probe as roles
from tools.verification.frozen_history_probe import _digest
from tools.verification.independent_panel_probe import _SPENT


def _books(c: Connection) -> tuple[bytes, ...]:
    return previous._books(c)


def _before(c: Connection, login: str, old: Scope, ticket: UUID, *, same_day=False):
    """Closed SC163 preimage. No dependency on an installed SC164 function."""
    scope, third, ledger = previous._install(c, login, old, ticket, same_day=same_day)
    previous._paid(c, scope, third, combined=True, same_day=same_day)
    rows = c.exec_driver_sql(
        """SELECT g.ticket,g.ledger_pin,r.stopped,r.opens,h.account_day,x.consumed
        FROM panel_fixture.evaluation_panel_r2 g
        JOIN panel_fixture.evaluation_rosters r USING(study)
        JOIN panel_fixture.evaluation_positions p USING(ticket)
        JOIN panel_fixture.evaluation_holds h USING(operation)
        JOIN panel_fixture.evaluation_results x USING(operation)
        ORDER BY g.singleton"""
    ).all()
    first, second = rows
    assert (first[0], second[0]) == (ticket, third)
    assert first[1] == second[1] == ledger and first[2] < second[3] < second[2]
    assert first[4] == second[4] and (first[5], second[5]) == (PRIOR_FEE, COMBINED_FEE)
    assert _SPENT + UNIT + first[5] + second[5] + R2_LIMIT == ORDERED_TOTAL
    return scope, third, ledger


def _install(c: Connection, login: str, old: Scope, ticket: UUID):
    closed, _, ledger = _before(c, login, old, ticket)
    previous._function(c, login, SIGNATURE, OBSERVED)
    scope, successor = previous._successor(c, closed, ordered=True)
    return scope, successor, ledger


def _facts(c, scope):
    return tuple(
        c.exec_driver_sql(
            """SELECT panel_fixture.evaluation_combined_excluded(
                   owner_id,old_study,old_task),
               panel_fixture.evaluation_panel_history(owner_id,study),
               panel_fixture.evaluation_panel_markers(owner_id,study)
            FROM panel_fixture.evaluation_panel_r2
            WHERE study=%s AND owner_id=%s AND singleton=3""",
            (scope.study, scope.owner),
        ).one()
    )


def _negative(c, scope, older, newer, held, extra):
    refused = previous._negative(c, scope, newer, held, extra, facts=_facts)
    sql = c.exec_driver_sql
    # Even internally matching result/posting pairs cannot exchange fees.
    for charge, wrong in ((older, COMBINED_FEE), (newer, PRIOR_FEE)):
        with c.begin_nested() as point:
            result = sql(
                "UPDATE panel_fixture.evaluation_results SET consumed=%s "
                "WHERE operation=%s",
                (wrong, charge.operation),
            )
            assert result.rowcount == 1
            posting = sql(
                "UPDATE panel_fixture.evaluation_postings SET spent_change=%s "
                "WHERE operation=%s AND reason='settle'",
                (wrong, charge.operation),
            )
            assert posting.rowcount == 1
            assert _facts(c, scope) == (None, False, True)
            point.rollback()
    # Cross-linking a closed ticket or changing the common research pin fails.
    for change, value in (
        ("old_task", older.ticket),
        ("ledger_pin", _digest("foreign-ledger")),
    ):
        with c.begin_nested() as point:
            linked = sql(
                f"UPDATE panel_fixture.evaluation_panel_r2 SET {change}=%s "
                "WHERE singleton=2",
                (value,),
            )
            assert linked.rowcount == 1
            assert _facts(c, scope) == (None, False, True)
            point.rollback()
    # Raise all three by one so parent agreement alone cannot pass the ceiling.
    with c.begin_nested() as point:
        raised = sql(
            "UPDATE panel_fixture.evaluation_panel_r2 SET research_paid=%s",
            (ORDERED_TOTAL - ORDERED_LIMIT + 1,),
        )
        assert raised.rowcount == 3
        assert _facts(c, scope) == (None, False, True)
        point.rollback()
    return refused + 5


def _exercise(resources, task, proof, gateway, scope, ticket, pin):
    admin, runtime = resources[:2]
    held = uuid5(task, "operation")
    with admin.begin() as c:
        before = _books(c)
        info, history, markers = _facts(c, scope)
        assert history is True and markers is True
        newer = ExcludedReview.model_validate_json(json.dumps(info))
        third = Scope(scope.owner, newer.study, newer.seal, "b" * 40)
        old, history, markers = previous._facts(c, third)
        assert history is False and markers is False
        older = ExcludedReview.model_validate_json(json.dumps(old))
        assert older.study == uuid5(task, "r2")
        assert older.ticket == uuid5(task, "r2-ticket") and older.paid == PRIOR_FEE
        assert newer.study == uuid5(older.study, "combined")
        assert newer.ticket == uuid5(newer.study, "r3-ticket")
        assert newer.paid == COMBINED_FEE and older.closed < newer.closed
        assert scope.study == uuid5(newer.study, "ordered")
        assert ticket == uuid5(scope.study, "r4-ticket")
        assert older.pins.isdisjoint(newer.pins)
        assert older.identities.isdisjoint(newer.identities)
        for charge, request in (
            (older, b"synthetic request"),
            (newer, b"synthetic combined request"),
        ):
            assert charge.operation == uuid5(charge.ticket, "blind-v1/1")
            assert charge.request == sha256(request).hexdigest()
            assert charge.response == _digest("resp_" + charge.operation.hex)
            closed = c.exec_driver_sql(
                "SELECT panel_fixture.evaluation_panel_history(%s,%s)",
                (scope.owner, charge.study),
            ).scalar_one()
            assert closed is False
        refused = _negative(c, scope, older, newer, held, uuid5(task, "additional"))
        assert _facts(c, scope) == (info, True, True)
        assert _books(c) == before

    engine = runtime.authenticated_engine
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        assert not left.autocommit and not right.autocommit
        rows = roles._read(a, proof, gateway, scope, ticket, pin)
        stamp, first, second, accounts = _split(rows)
        assert stamp.excluded == older and stamp.prior_combined == newer
        assert stamp.paid == _SPENT and all(row[1] != 0 for row in (*first, *second))
        records = [row[3]["record"] for row in accounts if row[0] == "research"]
        (pending,) = [row[3] for row in accounts if row[0] == "panel"]
        operations = {r["operation"] for r in records}
        assert len(operations) == 49
        assert operations.isdisjoint(map(str, (held, older.operation, newer.operation)))
        assert sum(r["consumed"] for r in records) == _SPENT
        assert pending["unresolved"] == [str(held)] and pending["new_evidence"] is False
        assert pending["record"]["operation"] == str(held)
        assert pending["record"]["state"] is None
        assert len(pending["record"]["postings"]) == 1
        second_scope = Scope(scope.owner, older.study, older.seal, "a" * 40)
        wrong = (
            (a, scope, ticket, _digest("wrong-ledger")),
            (a, scope, newer.ticket, pin),
            (b, scope, older.ticket, pin),
            (b, third, ticket, pin),
            (a, third, newer.ticket, pin),
            (b, second_scope, older.ticket, pin),
        )
        for conn, candidate, task_id, ledger in wrong:
            try:
                roles._read(conn, proof, gateway, candidate, task_id, ledger)
            except DBAPIError as exc:
                # A withdrawn predecessor fails the scope check before SELECT INTO
                # STRICT can reject an incorrect task or ledger on the live plan.
                state = getattr(exc.orig, "sqlstate", None)
                if candidate == scope:
                    if state != "P0002":
                        raise
                elif (
                    state != "P0001"
                    or exc.orig.diag.message_primary != "Unapproved operation"
                ):
                    raise
            else:
                raise AssertionError("Foreign or closed panel binding accepted.")
        independent = roles._read(b, proof, gateway, scope, ticket, pin)
        expected = _fingerprint(rows, bodies=False)
        assert _fingerprint(independent, bodies=False) == expected
    with admin.begin() as c:
        assert _books(c) == before
        assert _facts(c, scope) == (info, True, True)
    return {
        "authenticated_connections": 2,
        "matching_projections": 2,
        "research_rows": len(records),
        "held_rows": 1,
        "excluded_paid_invalid": 2,
        "old_study_rejected": 2,
        "history_rejections": refused,
        "wrong_pin_rejected": 1,
        "binding_rejections": len(wrong),
        "unchanged_accounting_tables": len(before),
    }


def probe(resources, task: UUID, proof: BusinessSessionAuthorization, gateway):
    """After committed SC164, with the first V3 proof and mock gateway."""
    return roles._run(
        resources,
        task,
        proof,
        gateway,
        contract=CONTRACT,
        install=_install,
        exercise=_exercise,
    )
