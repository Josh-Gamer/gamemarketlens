"""SC163 admission on synthetic PG18 records, without issuing a ballot.

The task-local role fixture supplies the held R1 and closed research. Add
a settled invalid R2, then a different R3 registration. Use installed SQL
and the authenticated reader against the disposable schema. This checks
metadata and accounting, not operator enrollment or a full semantic replay.
"""

import json
from datetime import timedelta
from hashlib import sha256
from uuid import UUID, uuid5

from sqlalchemy import Connection
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.quality_pair.experiment_journal import Entry
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    COMBINED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    PRIOR_FEE,
    R2_LIMIT,
    UNIT,
    ExcludedReview,
)
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.storage.postgresql.combined_panel_upgrade import CONTRACT
from game_market_intel.storage.postgresql.evaluation_panel_closed import (
    OBSERVED,
    SIGNATURE,
)
from game_market_intel.storage.postgresql.evaluation_store import Scope
from tools.verification import independent_panel_role_probe as roles
from tools.verification.frozen_history_probe import Rows, _digest, _encode
from tools.verification.independent_panel_probe import _SPENT, _local


def _insert(c: Connection, rows: Rows) -> None:
    for name, records in rows.items():
        c.exec_driver_sql(
            f"INSERT INTO panel_fixture.{name} SELECT * FROM "
            f"jsonb_populate_recordset(NULL::panel_fixture.{name}, %s::jsonb)",
            (json.dumps(records, default=_encode),),
        )


def _paid(c: Connection, old: Scope, ticket: UUID) -> None:
    sql = c.exec_driver_sql
    opened, end, sample = sql(
        "SELECT opens,deadline,samples[1] FROM panel_fixture.evaluation_rosters "
        "WHERE study=%s",
        (old.study,),
    ).one()

    def at(ms: int):
        return opened + timedelta(milliseconds=ms)

    closed = at(500)
    assert sql("SELECT clock_timestamp()>%s", (closed,)).scalar_one()
    for table, field in (("plans", "withdrawn"), ("rosters", "stopped")):
        result = sql(
            f"UPDATE panel_fixture.evaluation_{table} SET {field}=%s WHERE study=%s",
            (closed, old.study),
        )
        assert result.rowcount == 1

    # Give R2 distinct proof pins so only R3 uses the role reader's fixture pins.
    history = _digest("paid-history")
    assert (
        sql(
            "UPDATE panel_fixture.evaluation_panel_r2 SET history_pin=%s,"
            "projection_pin=%s WHERE singleton=1",
            (history, _digest("paid-projection")),
        ).rowcount
        == 1
    )
    op, worker = uuid5(ticket, "blind-v1/1"), uuid5(ticket, "worker")
    session = uuid5(ticket, "session")
    synthetic = sha256(b"synthetic panel queue").digest()
    binding, pin = _digest("paid-binding"), _digest("paid-position")
    request, invalid = b"synthetic request", b"synthetic invalid result"
    checksum, evidence = sha256(request).hexdigest(), sha256(invalid).hexdigest()
    rows: Rows = {}

    def add(table: str, **record: object) -> None:
        rows.setdefault("evaluation_" + table, []).append(record)

    prior = binding
    for seq, (kind, proof, content) in enumerate(
        (
            ("panel", binding, binding.encode()),
            ("request", pin, request),
            ("dispatch", pin, op.bytes + bytes.fromhex(checksum)),
            ("response", evidence, invalid),
        ),
        1,
    ):
        entry = Entry(
            kind=kind,
            ticket=ticket,
            seq=seq,
            position=int(seq > 1),
            prior=prior,
            recorded=at(100 * seq),
            worker=worker if seq < 4 else None,
            generation=1 if seq < 4 else None,
            evidence=proof,
            checksum=sha256(content).hexdigest(),
            content=content,
            head="0" * 64,
        )
        entry = entry.model_copy(update={"head": entry.computed_head()})
        entry.check()
        add("entries", **entry.model_dump())
        prior = entry.head

    add("decisions", study=old.study, lane=-2, decided=closed)
    add(
        "tickets",
        study=old.study,
        ticket=ticket,
        binding=binding,
        lane=0,
        opens=opened,
        deadline=end,
        stopped=closed,
    )
    add(
        "panel_starts",
        ticket=ticket,
        binding=binding,
        protocol_hash=PROTOCOL,
        history_pin=history,
        checkpoint=rows["evaluation_entries"][0]["head"],
        worker=worker,
        generation=1,
        session_pin=sha256(session.bytes + synthetic + V3.encode()).digest(),
        session_deadline=end,
        idle_deadline=end,
        accepted=at(120),
        auth_until=end,
    )
    rows["model_queue"] = [
        dict(
            kind="experiment",
            operation_id=ticket,
            owner_user_id=old.owner,
            session_id=session,
            session_policy=V3,
            credential_digest=synthetic,
            state="cancelled",
            deadline=end,
            finished_at=closed,
        )
    ]
    add(
        "positions",
        ticket=ticket,
        operation=op,
        pin=pin,
        request=checksum,
        position=1,
        slot=24,
        sample=sample,
    )
    day = at(210).date()
    add(
        "holds",
        operation=op,
        reserved_session=session,
        issued=at(210),
        dispatched=at(250),
        account_day=day,
        response_id="resp_" + op.hex,
    )
    add(
        "contacts",
        operation=op,
        contact=uuid5(op, "contact"),
        ordinal=0,
        issued=at(310),
        checked=at(330),
        received=at(350),
        worker=worker,
        generation=1,
        head=rows["evaluation_entries"][2]["head"],
        status="completed",
        fingerprint=_digest("synthetic-receipt"),
    )
    add(
        "results",
        operation=op,
        state="invalid",
        recorded=at(390),
        consumed=PRIOR_FEE,
        evidence=evidence,
        bill={"synthetic": True},
    )
    # R1's hold belongs to an earlier UTC day and takes no active worker slot.
    assert sql(
        "SELECT day<%s FROM panel_fixture.daily_product_days", (day,)
    ).scalar_one()
    current = [UNIT, _SPENT, 0, 0]
    active = [2 * UNIT, _SPENT, 0, 1]
    final = [UNIT, _SPENT + PRIOR_FEE, 0, 0]
    before = [current, current, [0, 0, 0]]
    reserve = [active, active, [UNIT, 0, 0]]
    after = [final, final, [0, PRIOR_FEE, 0]]
    for reason, delta, fee, earlier, later in (
        ("reserve", UNIT, 0, before, reserve),
        ("settle", -UNIT, PRIOR_FEE, reserve, after),
    ):
        add(
            "postings",
            operation=op,
            account_day=day,
            reason=reason,
            held_change=delta,
            spent_change=fee,
            prior=earlier,
            balances=later,
        )
    checks = (("admit", 10), ("reserve", 220), ("dispatch", 260), ("confirm", 320))
    for reason, ms in checks:
        add(
            "risk_checks",
            operation=None if reason == "admit" else op,
            ticket=ticket,
            reason=reason,
            checked=at(ms),
            exposure=R2_LIMIT if reason == "admit" else UNIT,
            balances=before if reason == "admit" else reserve,
        )
    rows["daily_product_days"] = [
        dict(
            owner_user_id=old.owner,
            day=day,
            usage=dict(held_units=0, spent_units=PRIOR_FEE, assessed_units=0),
        )
    ]
    _insert(c, rows)
    for table in ("research_cost_owners", "research_cost_control"):
        change = sql(
            f"UPDATE panel_fixture.{table} SET spent_units=spent_units+%s",
            (PRIOR_FEE,),
        )
        assert change.rowcount == 1
    assert (
        sql(
            "SELECT panel_fixture.evaluation_balances(%s,%s)", (old.owner, day)
        ).scalar_one()
        == after
    )


def _successor(c: Connection, old: Scope) -> tuple[Scope, UUID]:
    sql = c.exec_driver_sql
    packet, trial, opened = sql(
        "SELECT convert_from(k.packet,'UTF8')::jsonb,p.trial_id,clock_timestamp() "
        "FROM panel_fixture.evaluation_plans p "
        "JOIN panel_fixture.evaluation_packets k USING(study) WHERE p.study=%s",
        (old.study,),
    ).one()
    study = uuid5(old.study, "combined")
    ticket = uuid5(study, "r3-ticket")
    first = uuid5(study, "first-marker")
    release, purpose, approval = "b" * 40, _digest("r3-purpose"), _digest("r3-allow")
    end = opened + timedelta(minutes=10)
    packet.update(scope=purpose, deployment=release, continuation=dict(ticket=first))
    order = packet["order"]
    order.update(approval=approval, opens=opened, closes=end)
    order["rules"].update(study=study, review_protocol=COMBINED)
    samples = [uuid5(study, "one"), uuid5(study, "two")]
    for target, sample in zip(order["selections"], samples, strict=True):
        target["sample"] = sample
    raw = json.dumps(packet, default=_encode).encode()
    seal = sha256(raw).hexdigest()
    budget = packet["budget"]
    plan = dict(study=study, owner_id=old.owner, trial_id=trial, deadline=end)
    mandate = dict(**plan, seal=seal, scope=purpose)
    roster = dict(**plan, samples=samples, opens=opened, approval=approval)
    rows: Rows = {
        "evaluation_packets": [dict(study=study, packet=raw)],
        "evaluation_plans": [mandate],
        "evaluation_mandates": [dict(**mandate, budget=budget)],
        "evaluation_rosters": [dict(**roster, budget=budget, review=R2_LIMIT)],
        "evaluation_decisions": [
            dict(study=study, lane=lane, decided=opened) for lane in (-1, 0)
        ],
        "evaluation_source_windows": [
            dict(**plan, **target, approval=approval, opens=opened, stopped_at=opened)
            for target in order["selections"]
        ],
    }

    def pin(label: str) -> str:
        return _digest(f"sealed-panel-r3:{seal}:{label}")

    second = UUID(hex=pin("ticket")[:32])
    rows["evaluation_tickets"] = [
        dict(
            study=study,
            ticket=marker,
            binding=pin(label),
            opens=opened,
            deadline=end,
            stopped=opened,
            lane=n,
        )
        for n, marker, label in ((1, first, "first"), (2, second, "second"))
    ]
    _insert(c, rows)
    sql(
        "INSERT INTO panel_fixture.evaluation_panel_marker_receipts "
        "(study,first_ticket,second_ticket,installed,issued_tx) "
        "VALUES (%s,%s,%s,%s,pg_current_xact_id())",
        (study, first, second, opened),
    )
    sql(
        """INSERT INTO panel_fixture.evaluation_panel_r2(
            singleton,study,owner_id,ticket,old_study,old_task,seal,release,approval,
            protocol_hash,history_pin,projection_pin,deadline,research_paid,ledger_pin)
        SELECT 2,%s,owner_id,%s,old_study,old_task,%s,%s,%s,%s,%s,%s,%s,
            research_paid,ledger_pin FROM panel_fixture.evaluation_panel_r2
        WHERE singleton=1""",
        (
            study,
            ticket,
            seal,
            release,
            approval,
            COMBINED,
            roles._HISTORY,
            roles._PROJECTION,
            end,
        ),
    )
    return Scope(old.owner, study, seal, release), ticket


def _install(c: Connection, login: str, old: Scope, ticket: UUID):
    sql = c.exec_driver_sql
    sql(
        "CREATE TABLE panel_fixture.evaluation_panel_starts AS "
        "SELECT * FROM gmi.evaluation_panel_starts WITH NO DATA"
    )
    # The SC162 fixture verifies the single unmodified research pin first.
    ledger = roles._install(c, login)
    roles._check_balance(c, old.owner)
    ddl, body, allowed, direct = sql(
        "SELECT pg_get_functiondef(oid),prosrc,"
        "has_function_privilege('gmi_auth_function_owner',oid,'EXECUTE'),"
        "has_function_privilege(%s,oid,'EXECUTE') FROM pg_proc "
        "WHERE oid=%s::regprocedure",
        (login, "gmi." + SIGNATURE),
    ).one()
    assert OBSERVED in body and allowed and not direct
    sql(_local(ddl), execution_options={"no_parameters": True})
    fn = "panel_fixture." + SIGNATURE
    sql(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
    sql(f"GRANT EXECUTE ON FUNCTION {fn} TO gmi_auth_function_owner")
    _paid(c, old, ticket)
    scope, successor = _successor(c, old)
    return scope, successor, ledger


def _books(c: Connection) -> tuple[bytes, ...]:
    tables = (
        "evaluation_positions",
        "evaluation_holds",
        "evaluation_results",
        "evaluation_postings",
        "evaluation_contacts",
        "evaluation_risk_checks",
        "evaluation_panel_isolations",
        "evaluation_panel_r2",
        "evaluation_panel_starts",
        "research_cost_owners",
        "research_cost_control",
        "daily_product_days",
    )
    return tuple(
        c.exec_driver_sql(
            "SELECT sha256(convert_to(jsonb_agg(to_jsonb(r) ORDER BY to_jsonb(r))"
            f"::text,'UTF8')) FROM panel_fixture.{name} r"
        ).scalar_one()
        for name in tables
    )


def _facts(c: Connection, scope: Scope):
    return tuple(
        c.exec_driver_sql(
            """SELECT panel_fixture.evaluation_panel_excluded(
                   owner_id,old_study,old_task),
               panel_fixture.evaluation_panel_history(owner_id,study),
               panel_fixture.evaluation_panel_markers(owner_id,study)
            FROM panel_fixture.evaluation_panel_r2
            WHERE study=%s AND owner_id=%s AND singleton=2""",
            (scope.study, scope.owner),
        ).one()
    )


def _negative(c, scope, paid, held, extra):
    # Individually rolled-back changes to an otherwise admitted history.
    cases = (
        (
            "UPDATE panel_fixture.evaluation_holds SET response_id='resp_late' "
            "WHERE operation=%s AND response_id IS NULL",
            held,
        ),
        (
            "UPDATE panel_fixture.evaluation_postings SET spent_change=spent_change-1 "
            "WHERE operation=%s AND reason='settle'",
            paid.operation,
        ),
        (
            "UPDATE panel_fixture.evaluation_panel_starts "
            "SET session_pin=sha256('changed'::bytea) WHERE ticket=%s",
            paid.ticket,
        ),
        (
            "UPDATE panel_fixture.evaluation_tickets SET stopped=opens+interval '1s' "
            "WHERE study=%s AND lane=2",
            paid.study,
        ),
        (
            "UPDATE panel_fixture.evaluation_panel_starts SET checkpoint=history_pin "
            "WHERE ticket=%s",
            paid.ticket,
        ),
    )
    for statement, key in cases:
        with c.begin_nested() as point:
            assert c.exec_driver_sql(statement, (key,)).rowcount == 1
            assert _facts(c, scope) == (None, False, True)
            point.rollback()
    # A second unresolved operation outside either blind ticket. The 49
    # physical research addresses and the two R3 markers are untouched.
    with c.begin_nested() as point:
        sql = c.exec_driver_sql
        assert (
            sql(
                """INSERT INTO panel_fixture.evaluation_positions
                (operation,ticket,sample,position,slot,pin,request)
            SELECT %s,v.ticket,v.sample,24,24,%s,%s
            FROM panel_fixture.evaluation_positions v
            JOIN panel_fixture.evaluation_tickets t USING(ticket)
            JOIN panel_fixture.evaluation_panel_r2 g ON g.old_study=t.study
            WHERE t.lane=2 AND v.slot=23 AND g.singleton=1""",
                (extra, _digest("additional-pin"), _digest("additional-request")),
            ).rowcount
            == 1
        )
        assert (
            sql(
                """INSERT INTO panel_fixture.evaluation_holds
                (operation,issued,dispatched,account_day,reserved_session)
            SELECT %s,issued,dispatched,account_day,reserved_session
            FROM panel_fixture.evaluation_holds WHERE operation=%s""",
                (extra, held),
            ).rowcount
            == 1
        )
        assert _facts(c, scope) == (None, False, True)
        point.rollback()
    return len(cases) + 1


def _exercise(resources, task, proof, gateway, scope, ticket, pin):
    admin, runtime = resources[:2]
    held = uuid5(task, "operation")
    with admin.begin() as c:
        before = _books(c)
        info, history, markers = _facts(c, scope)
        assert history is True and markers is True
        paid = ExcludedReview.model_validate_json(json.dumps(info))
        assert paid.study == uuid5(task, "r2")
        assert paid.ticket == uuid5(task, "r2-ticket")
        assert paid.operation == uuid5(paid.ticket, "blind-v1/1")
        assert paid.paid == PRIOR_FEE and paid.pin == _digest("paid-position")
        assert paid.request == sha256(b"synthetic request").hexdigest()
        assert paid.response == _digest("resp_" + paid.operation.hex)
        assert (
            c.exec_driver_sql(
                "SELECT panel_fixture.evaluation_panel_history(%s,%s)",
                (scope.owner, paid.study),
            ).scalar_one()
            is False
        )
        refused = _negative(c, scope, paid, held, uuid5(task, "additional"))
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
        assert stamp.excluded == paid and stamp.paid == _SPENT
        assert all(row[1] != 0 for row in (*first, *second))
        records = [row[3]["record"] for row in accounts if row[0] == "research"]
        (pending,) = [row[3] for row in accounts if row[0] == "panel"]
        assert len({r["operation"] for r in records}) == 49
        assert sum(r["consumed"] for r in records) == _SPENT
        assert all(r["operation"] != str(paid.operation) for r in records)
        assert pending["unresolved"] == [str(held)] and pending["new_evidence"] is False
        assert pending["record"]["operation"] == str(held)
        assert pending["record"]["state"] is None
        assert len(pending["record"]["postings"]) == 1
        try:
            roles._read(a, proof, gateway, scope, ticket, _digest("wrong-ledger"))
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) != "P0002":
                raise
        else:
            raise AssertionError("Wrong synthetic ledger accepted.")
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
        "excluded_paid_invalid": 1,
        "old_study_rejected": 1,
        "history_rejections": refused,
        "wrong_pin_rejected": 1,
        "unchanged_accounting_tables": len(before),
    }


def probe(resources, task: UUID, proof: BusinessSessionAuthorization, gateway):
    """After committed SC163, with the first V3 proof and mock gateway."""
    return roles._run(
        resources,
        task,
        proof,
        gateway,
        contract=CONTRACT,
        install=_install,
        exercise=_exercise,
    )
