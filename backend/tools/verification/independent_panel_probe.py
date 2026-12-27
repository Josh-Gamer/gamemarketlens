"""Rollback-only SC162 isolation and idle probes on a synthetic PostgreSQL 18 job.

The predecessor relations copy installed column types only. Replay the actual
migration calls in an ephemeral schema, retaining the installed advisory lock,
the isolation constraints, roles and RLS. Not a full upgrade or catalog proof.
"""

import json
import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid5

from sqlalchemy import Connection, Engine, event
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Kind,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    ORDERED_LIMIT,
    ORDERED_TOTAL,
    UNIT,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_isolation,
    evaluation_panel_start,
    independent_panel_idle,
    intake_upgrade,
)
from game_market_intel.storage.postgresql.evaluation_panel_history import LEGACY
from tools.verification.frozen_history_probe import Rows, _books, _digest, _encode
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.product_queue_linux_boundary import namespace_suffix

# Exercise the exact R4 ceiling. Distribute the full amount over 45 settlements.
_SPENT = ORDERED_TOTAL - ORDERED_LIMIT
_PIN = _digest("synthetic-isolation")


def _sample(job: UUID, *, epoch: datetime | None = None) -> tuple[Rows, str]:
    origin = epoch or datetime(2026, 1, 1, tzinfo=UTC)

    def uid(label: str) -> UUID:
        return uuid5(job, label)

    def at(seconds: int) -> datetime:
        return origin + timedelta(seconds=seconds)

    balances = _books(UNIT, _SPENT)
    owner, trial, study = uid("owner"), uid("trial"), uid("study")
    worker, ticket, op = uid("worker"), uid("panel"), uid("operation")
    amounts = dict(held_units=UNIT, spent_units=_SPENT, assessed_units=0)
    day = at(10).date()
    rows: Rows = {
        "users": [dict(user_id=owner)],
        "research_cost_control": [
            dict(singleton=1, enabled=False, active_count=1, **amounts)
        ],
        "research_cost_owners": [dict(owner_user_id=owner, active_count=1, **amounts)],
        "daily_product_days": [dict(owner_user_id=owner, day=day, usage=amounts)],
        "product_queue_control": [dict(singleton=1, accepting=False, claiming=False)],
        "model_queue": [
            dict(
                operation_id=ticket,
                kind="experiment",
                owner_user_id=owner,
                session_id=uid("session"),
                state="cancelled",
                finished_at=at(100),
                deadline=at(300),
            )
        ],
    }

    def add(table: str, **row: object) -> None:
        rows.setdefault("evaluation_" + table, []).append(row)

    budget = {"items": charges()}
    packet = json.dumps(
        {
            "order": {"rules": {"review_protocol": LEGACY}},
            "frozen": {"version": "frozen-comparison-v1"},
            "budget": budget,
        }
    ).encode()
    seal = sha256(packet).hexdigest()
    plan = dict(study=study, owner_id=owner, trial_id=trial, deadline=at(310))
    identity = dict(**plan, scope=_digest("scope"), seal=seal)
    add("plans", **identity, withdrawn=at(100))
    add("mandates", **identity, budget=budget)
    add("packets", study=study, packet=packet)
    add("decisions", study=study, lane=-2, decided=at(100))
    add(
        "rosters",
        **plan,
        stopped=at(100),
        opens=at(0),
        samples=[uid("one"), uid("two")],
        review=36 * UNIT,
        budget=budget,
    )
    for n in (1, 2):
        add("tickets", study=study, ticket=uid(str(n)), lane=n, stopped=at(n))
    binding = _digest("binding")
    add(
        "tickets",
        study=study,
        lane=0,
        ticket=ticket,
        binding=binding,
        opens=at(3),
        deadline=at(300),
        stopped=at(100),
    )
    add("leases", ticket=ticket, worker=worker, fence=1, until_at=at(63))
    prior = binding

    def append(kind: Kind, seq: int, evidence: str, content: bytes) -> Entry:
        nonlocal prior
        row = Entry(
            ticket=ticket,
            seq=seq,
            kind=kind,
            position=int(seq > 1),
            prior=prior,
            recorded=at(10 * seq),
            evidence=evidence,
            checksum=sha256(content).hexdigest(),
            head="0" * 64,
            worker=worker,
            generation=1,
            content=content,
        )
        row = row.model_copy(update={"head": row.computed_head()})
        row.check()
        add("entries", **row.model_dump())
        prior = row.head
        return row

    pin = _digest("position")
    append("panel", 1, binding, binding.encode())
    request = append("request", 2, pin, b"synthetic").checksum
    sent = append("dispatch", 3, pin, op.bytes + bytes.fromhex(request))
    add(
        "positions",
        ticket=ticket,
        operation=op,
        pin=pin,
        request=request,
        position=1,
        slot=24,
        sample=uid("one"),
    )
    add(
        "holds",
        operation=op,
        account_day=day,
        issued=at(21),
        dispatched=at(25),
        reserved_session=uid("session"),
        transition_xid="3",
    )
    add(
        "contacts",
        operation=op,
        contact=uid("contact"),
        ordinal=0,
        issued=at(31),
        checked=at(34),
        worker=worker,
        generation=1,
        head=sent.head,
        transition_xid="4",
    )
    add(
        "postings",
        operation=op,
        reason="reserve",
        account_day=day,
        held_change=UNIT,
        spent_change=0,
        prior=_books(0, _SPENT),
        balances=balances,
    )
    checks = (("admit", 4), ("reserve", 22), ("dispatch", 26), ("confirm", 33))
    for reason, stamp in checks:
        add(
            "risk_checks",
            reason=reason,
            checked=at(stamp),
            ticket=ticket,
            operation=None if reason == "admit" else op,
            exposure=(36 if reason == "admit" else 1) * UNIT,
            balances=balances,
        )
    return rows, seal


# No predecessor data is copied. Exercise the normal provider and study
# quiescence gates even though this model-only fixture has no source calls.
_EMPTY = """
evaluation_source_calls evaluation_source_results evaluation_source_windows
evaluation_drafts evaluation_projections evaluation_source_endorsements
evaluation_source_proposals evaluation_results source_turns model_recovery_jobs
product_jobs automatic_research_plans daily_product_attempts competition_collection_runs
lookup_cells lookup_orders lookup_facts research_trial_discovery_runs provider_scopes
provider_scope_stops provider_intervals provider_turn_cells provider_turn_orders
provider_turn_facts provider_search_claims provider_product_claims provider_turn_reviews
provider_draws
""".split()
_KEYS = """
users.user_id evaluation_mandates.study evaluation_plans.study evaluation_plans.seal
evaluation_tickets.ticket evaluation_tickets.binding evaluation_holds.operation
evaluation_contacts.contact evaluation_entries.head
""".split()


def _local(sql: str) -> str:
    # Keep only the installed lock routine and versioned proof settings.
    # All table references must stay inside the disposable schema.
    return re.sub(
        r"\bgmi\.(?!lock_daily_product_execution\("
        r"|(?:panel|combined|ordered)_(?:seal|decision)')",
        "panel_fixture.",
        sql,
    )


def _redirect(
    conn: Connection,
    cursor: object,
    statement: str,
    parameters: object,
    context: object,
    executemany: bool,
) -> tuple[str, object]:
    return _local(statement), parameters


def _prepare(c: Connection, rows: Rows) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL search_path=pg_catalog")
    sql("SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'")
    sql("CREATE SCHEMA panel_fixture")
    sql("GRANT CREATE, USAGE ON SCHEMA panel_fixture TO gmi_schema_owner")
    sql("GRANT USAGE ON SCHEMA panel_fixture TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_schema_owner")
    for name in (*rows, *_EMPTY):
        if not re.fullmatch("[a-z_]+", name):
            raise AssertionError("Invalid fixture name.")
        sql(
            f"CREATE TABLE panel_fixture.{name} AS "
            f"SELECT * FROM gmi.{name} WITH NO DATA"
        )
        if name in rows:
            sql(
                f"INSERT INTO panel_fixture.{name} SELECT * FROM "
                f"jsonb_populate_recordset(NULL::panel_fixture.{name}, %s::jsonb)",
                (json.dumps(rows[name], default=_encode),),
            )
        sql(f"ANALYZE panel_fixture.{name}")
    for key in _KEYS:
        table, column = key.split(".")
        sql(f"ALTER TABLE panel_fixture.{table} ADD UNIQUE ({column})")
    sql(
        "GRANT SELECT, UPDATE ON ALL TABLES IN SCHEMA panel_fixture "
        "TO gmi_auth_function_owner"
    )
    for signature in ("evaluation_tip(uuid)", "evaluation_balances(uuid,date)"):
        ddl = sql(
            "SELECT pg_get_functiondef(%s::regprocedure)", ("gmi." + signature,)
        ).scalar_one()
        if not ddl.startswith("CREATE OR REPLACE FUNCTION gmi."):
            raise AssertionError("Unexpected predecessor helper.")
        sql(_local(ddl), execution_options={"no_parameters": True})
        sql(f"REVOKE ALL ON FUNCTION panel_fixture.{signature} FROM PUBLIC")
        sql(
            f"GRANT EXECUTE ON FUNCTION panel_fixture.{signature} "
            "TO gmi_auth_function_owner"
        )
    sql(
        _local(evaluation_panel_start.STORAGE + evaluation_panel_isolation.STORAGE),
        execution_options={"no_parameters": True},
    )
    sql("SET LOCAL ROLE gmi_auth_function_owner")


_LATE = """UPDATE panel_fixture.evaluation_contacts SET
    received=checked+interval '1 second',status='completed',
    fingerprint=repeat('d',64)"""
_EXTRA = """INSERT INTO panel_fixture.evaluation_holds(operation)
    SELECT contact FROM panel_fixture.evaluation_contacts"""
_REFUSALS = {
    "active": ("UPDATE panel_fixture.evaluation_plans SET withdrawn=NULL", "P0002"),
    "running": ("UPDATE panel_fixture.model_queue SET state='ready'", "P0001"),
    "other": (_EXTRA, "P0003"),
    "late": (_LATE, "P0002"),
    "live": ("UPDATE panel_fixture.evaluation_leases SET until_at='infinity'", "P0002"),
    "check": ("UPDATE panel_fixture.evaluation_contacts SET checked=NULL", "P0002"),
    "early": (
        "UPDATE panel_fixture.evaluation_risk_checks SET checked=checked-interval "
        "'3 seconds' WHERE reason='confirm'",
        "P0002",
    ),
    "reversed": (
        "UPDATE panel_fixture.evaluation_contacts SET checked=checked-interval "
        "'2 seconds'",
        "P0002",
    ),
    "mismatch": ("UPDATE panel_fixture.research_cost_owners SET held_units=0", "P0001"),
}


def _verify(c: Connection) -> None:
    before, after, live, pin, valid, writable = c.exec_driver_sql(
        """SELECT i.before_balances,i.after_balances,
            gmi.evaluation_balances(i.owner_id,i.account_day),i.decision_pin,
            gmi.evaluation_panel_isolated(i.owner_id,i.study,i.ticket),
            has_table_privilege(current_user,'gmi.evaluation_panel_isolations','INSERT')
        FROM gmi.evaluation_panel_isolations i"""
    ).one()
    assert valid is True and writable is False and pin == _PIN
    assert before == _books(UNIT, _SPENT)
    assert after == live == [before[0][:3] + [0], before[1][:3] + [0], before[2]]
    assert c.exec_driver_sql(independent_panel_idle.STUDY_GUARD).scalar_one() is False


def _exercise(c: Connection, seal: str) -> dict[str, int]:
    intake_upgrade.lock_controls(c)
    for name, (change, expected) in _REFUSALS.items():
        c.exec_driver_sql("SAVEPOINT refusal")
        try:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            assert c.exec_driver_sql(change).rowcount == 1, name
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            try:
                evaluation_panel_isolation.isolate(c, seal, _PIN)
            except DBAPIError as error:
                state = getattr(error.orig, "sqlstate", None)
                if state != expected:
                    raise RuntimeError(
                        f"SC162 synthetic rejection {name} differed ({state})."
                    ) from None
            else:
                raise AssertionError(f"Unexpected isolation: {name}.")
        finally:
            # ROLLBACK TO leaves a subtransaction open. The isolation insert
            # must run with the top-level XID, as in the actual migration.
            c.exec_driver_sql("ROLLBACK TO refusal; RELEASE SAVEPOINT refusal")

    evaluation_panel_isolation.isolate(c, seal, _PIN)
    assert c.exec_driver_sql(independent_panel_idle._NOT_CURRENT).scalar_one() is False
    _verify(c)
    independent_panel_idle.require_idle(c)
    try:
        intake_upgrade.require_idle(c, closed_lookup=True)
    except ValueError as exc:
        assert str(exc) == "Unsettled study or provider handoff."
    else:
        raise AssertionError("Legacy migration incorrectly accepted the hold.")

    changed = (
        _LATE,
        _EXTRA,
        "UPDATE panel_fixture.evaluation_rosters SET stopped=NULL",
        "UPDATE panel_fixture.evaluation_tickets SET stopped=NULL WHERE lane=0",
        "UPDATE panel_fixture.daily_product_days SET usage='{}'::jsonb",
    )
    for patch in changed:
        c.exec_driver_sql("SAVEPOINT refusal")
        try:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            assert c.exec_driver_sql(patch).rowcount == 1
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert c.exec_driver_sql(independent_panel_idle.STUDY_GUARD).scalar_one()
            try:
                independent_panel_idle.require_idle(c)
            except ValueError as exc:
                assert str(exc) == "Unverified panel isolation or outstanding work."
            else:
                raise AssertionError("Changed ledger or reopened work was accepted.")
        finally:
            # ROLLBACK TO leaves a subtransaction open. The isolation insert
            # must run with the top-level XID, as in the actual migration.
            c.exec_driver_sql("ROLLBACK TO refusal; RELEASE SAVEPOINT refusal")
    _verify(c)
    independent_panel_idle.require_idle(c)
    return {
        "isolated": 1,
        "rejected": len(_REFUSALS),
        "idle_rejected": len(changed),
        "legacy_rejected": 1,
        "preserved_books": 3,
    }


def probe(admin: Engine, job: UUID) -> dict[str, int]:
    """Check the disconnected synthetic task before creating any fixtures."""
    if not __debug__ or not isinstance(job, UUID) or not job.int:
        raise PermissionError("Expected an isolated task with assertions enabled.")
    suffix = namespace_suffix("gmi-r6-" + job.hex[:12], job)
    login, database = "gmi_g16w_admin_" + suffix, "gmi_g16w_" + suffix
    url = admin.url
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.port not in (None, 5432)
        or url.database != database
        or url.username != login
    ):
        raise PermissionError("Expected local task administrator.")
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        rows, seal = _sample(job)
    stage = "identity"
    try:
        with admin.connect() as c:
            driver = c.connection.driver_connection
            if driver is None or driver.autocommit or driver.info.hostaddr != url.host:
                raise PermissionError("Expected local transactional task connection.")
            tx = c.begin()
            try:
                identity = c.exec_driver_sql(
                    "SELECT current_database(),session_user,current_user,"
                    "inet_server_addr()=inet '127.0.0.1',inet_server_port(),"
                    "current_setting('server_version_num')::int/10000"
                ).one()
                if tuple(identity) != (database, login, login, True, 5432, 18):
                    raise PermissionError("Unexpected task database, server or role.")
                stage = "fixture"
                _prepare(c, rows)
                event.listen(c, "before_cursor_execute", _redirect, retval=True)
                try:
                    stage = "isolation"
                    return _exercise(c, seal)
                finally:
                    event.remove(c, "before_cursor_execute", _redirect)
            finally:
                tx.rollback()
    except DBAPIError as exc:
        state = getattr(exc.orig, "sqlstate", None)
        raise RuntimeError(f"SC162 synthetic {stage} SQL failure ({state}).") from None
