"""Registered SC124/125 rehearsal only. Fake credentials, simulated hosting."""

# ruff: noqa: E501
from __future__ import annotations

import asyncio
import contextlib
import io
import json
import sys
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.pool import NullPool

from game_market_intel.storage.postgresql import coverage_editions_catalog as new
from game_market_intel.storage.postgresql import reading_recovery_catalog as old
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.database_diagnostics import (
    Denied,
    Outcome,
    Role,
    Stage,
    capture,
    collect_diagnostics,
)
from tools.database_migration import Catalog, Observation, Upgrade
from tools.database_plan import Authority, Purpose, Scope, digest
from tools.database_session import Session, Target
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)

BEFORE = Catalog(
    old.REVISION, old.CONTRACT, old.FULL_SHA256, old.COMPACT_SHA256, old.FULL_SHA256
)
AFTER = Catalog(
    new.REVISION, new.CONTRACT, new.FULL_SHA256, new.COMPACT_SHA256, new.FULL_SHA256
)
PLAN = Upgrade(
    BEFORE,
    AFTER,
    digest("simulated-local"),
    digest("local-recovery"),
    digest("prior"),
    digest("local-synthetic"),
    digest("new flow"),
)


def clock():
    return datetime.now(UTC)


def check(ok, label):
    if not ok:
        print("CHECK failed", label, flush=True)
        raise ValueError


OP = "gmi_operator_runtime"
MG = "gmi_schema_owner"
QKEYS = {
    "accepting",
    "claiming",
    "revision",
    "accepted_per_minute",
    "accepted_per_owner_minute",
    "maximum_nonterminal",
    "maximum_progress",
    "lease_seconds",
    "wait_seconds",
    "recovery_batch",
}


def session_flags(c, ro):
    d = c.exec_driver_sql
    if ro:
        d("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    else:
        d("SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ WRITE")
    for v in (
        "statement_timeout='10s'",
        ("lock_timeout='1500ms'" if ro else "lock_timeout='3s'"),
        "idle_in_transaction_session_timeout='12s'",
        "transaction_timeout='70s'",
        "row_security=on",
        "TimeZone='UTC'",
        "DateStyle='ISO, MDY'",
        "bytea_output='hex'",
        "search_path=pg_catalog,public",
    ):
        d("SET LOCAL " + v)
    row = d("""SELECT current_setting('transaction_read_only')='on', current_setting('row_security')='on',
      current_setting('server_version_num')::integer BETWEEN 180000 AND 189999,session_user=current_user,
      current_role=session_user,pg_is_in_recovery(),clock_timestamp()""").one()
    check(tuple(row[:6]) == (ro, True, True, True, True, False), "bad_session_flags")
    check(abs((clock() - row[6]).total_seconds()) < 12, "clock_skew")
    return row[6]


def principal(c, group):
    check(group in (OP, MG), "kind")
    login = c.execute(
        sa.text("""SELECT current_user=session_user,r.rolcanlogin,
      not (r.rolsuper or r.rolreplication or r.rolbypassrls or r.rolcreaterole or r.rolcreatedb),
      (SELECT count(*)=1 FROM pg_auth_members a JOIN pg_roles g ON g.oid=a.roleid
        WHERE a.member=r.oid and g.rolname=CAST(:role AS text)
        AND NOT a.admin_option AND a.inherit_option=(:role='gmi_operator_runtime')
        AND a.set_option=(:role='gmi_schema_owner')),
      (SELECT count(*)=1 FROM pg_auth_members WHERE member=r.oid),
      r.oid=(SELECT relowner FROM pg_class WHERE oid='public.gmi_alembic_version'::regclass),
      not has_table_privilege((SELECT oid FROM pg_class WHERE relnamespace='gmi'::regnamespace AND relname='research_cost_control'),'UPDATE'),
      not has_table_privilege((SELECT oid FROM pg_class WHERE relnamespace='gmi'::regnamespace AND relname='product_queue_control'),'UPDATE')
      FROM pg_roles r WHERE r.rolname=current_user"""),
        {"role": group},
    ).one()
    check(
        tuple(login) == (True, True, True, True, True, group == MG, True, True),
        "role_admission",
    )
    if group == OP:
        access = c.exec_driver_sql("""SELECT
         has_function_privilege('gmi.configure_research_cost(jsonb,bigint,integer,boolean,uuid,bigint,integer,boolean)','execute'),
         has_function_privilege('gmi.configure_product_queue_control(uuid,integer,jsonb)','execute'),
         has_function_privilege('gmi.read_product_queue_control(uuid)','execute'),
         has_table_privilege('gmi.research_cost_control','select'),
         has_table_privilege('gmi.product_queue_control','select')""").one()
        check(tuple(access) == (True, True, True, True, False), "operator_access")
    return True


CONTROL_SQL = """SELECT enabled, active_count,held_units,spent_units,assessed_units,
   encode(sha256(convert_to((to_jsonb(c)-'enabled')::text,'UTF8')),'hex') AS protected_hash,
   encode(sha256(convert_to(policy::text,'UTF8')),'hex') AS policy_hash
   FROM gmi.research_cost_control c WHERE singleton=1"""


def control(c, op):
    if op:
        q = c.execute(
            sa.text("SELECT gmi.read_product_queue_control(:request)"),
            {"request": uuid4()},
        ).scalar_one()
    else:
        q = c.exec_driver_sql(
            "SELECT to_jsonb(c)-'singleton' FROM gmi.product_queue_control c WHERE singleton=1"
        ).scalar_one()
    site = dict(c.exec_driver_sql(CONTROL_SQL).mappings().one())
    check(
        type(q) is dict
        and q.keys() == QKEYS
        and all(
            type(v) is bool for v in (q["accepting"], q["claiming"], site["enabled"])
        ),
        "queue_format",
    )
    check(
        all(
            type(q[k]) is int and 1 <= q[k] <= 2147483647
            for k in QKEYS - {"accepting", "claiming"}
        )
        and q["revision"] < 2147483645,
        "finite_control_bounds",
    )
    check(
        site["active_count"] == site["held_units"] == 0
        and site["spent_units"] >= 0
        and site["assessed_units"] >= 0,
        "unsettled_cost",
    )
    return {"queue": q, "cost": site}


def target(previous, initial, restore):
    q = initial["queue"]
    if restore:
        check(
            previous == target(initial, initial, False), "no_restore_outside_prior_hold"
        )
    else:
        check(
            previous == initial
            and q["accepting"]
            and q["claiming"]
            and initial["cost"]["enabled"],
            "not_original_live_flags",
        )
    return {
        "queue": {
            **q,
            "revision": previous["queue"]["revision"] + 1,
            "accepting": q["accepting"] if restore else False,
            "claiming": q["claiming"] if restore else False,
        },
        "cost": {
            **initial["cost"],
            "enabled": initial["cost"]["enabled"] if restore else False,
        },
    }


def toggle(c, before, initial, receipt, restore):
    check(type(receipt) is UUID and receipt.version == 4, "event_id")
    principal(c, OP)
    check(control(c, True) == before, "unexpected_starting_control")
    desired = target(before, initial, restore)
    got = c.execute(
        sa.text(
            "SELECT gmi.configure_product_queue_control(:event,CAST(:rev AS integer),CAST(:cfg AS jsonb))"
        ),
        dict(
            event=receipt,
            rev=before["queue"]["revision"],
            cfg=json.dumps(desired["queue"], separators=(",", ":")),
        ),
    ).scalar_one()
    check(got == desired["queue"], "queue_receipt")
    cost = c.execute(
        sa.text("""SELECT gmi.configure_research_cost(c.policy,c.limit_units,c.max_active,:enabled,
            NULL::uuid,0::bigint,1::integer,false) FROM gmi.research_cost_control c
            WHERE c.singleton=1 AND c.active_count=0 AND c.held_units=0 AND c.enabled=:previous AND
              encode(sha256(convert_to((to_jsonb(c)-'enabled')::text,'UTF8')),'hex')=:expected"""),
        dict(
            enabled=desired["cost"]["enabled"],
            previous=before["cost"]["enabled"],
            expected=before["cost"]["protected_hash"],
        ),
    ).scalar_one()
    check(cost is True and control(c, True) == desired, "operator_control_mismatch")
    return desired


def packed(ctrl):
    norm = json.loads(json.dumps(ctrl))
    norm["queue"].pop("revision")
    return digest(norm)


def snapshot(engine):
    data = snapshot_data(engine)
    check(len(data) == 158, "inventory")
    ctrl = data.pop("product_queue_control")[0]
    site = data.pop("research_cost_control")[0]
    events = data.pop("product_job_events")
    check(
        site["active_count"] == site["held_units"] == 0
        and site["enabled"] == ctrl["accepting"] == ctrl["claiming"],
        "exposure",
    )
    check(not any(j["closed_at"] is None for j in data["product_jobs"]), "jobs")
    reports = {k: v for k, v in data.items() if "report" in k}
    return (
        digest(data),
        digest({k: v for k, v in site.items() if k != "enabled"}),
        digest(reports),
        digest(events),
    )


class FixtureAdapter:
    """Only the fixed Session.migrate path can supply scoped connections."""

    def __init__(
        self,
        bound: Target,
        authority: Authority,
        plan: Upgrade,
        connect: Callable[[Role, datetime], psycopg.Connection[tuple[object, ...]]],
    ) -> None:
        attest_offline_cli_guards()
        plan.validate(authority)
        self.bound = bound
        self.auth = authority
        self.plan = plan
        self.connect = connect
        self.initial = None
        self.active = None
        self.online = True
        self.pids: set[int] = set()

    @contextlib.contextmanager
    def channel(self, role, until, *, auxiliary=False, write=False):
        token = None
        if auxiliary:
            action = "catalog_read" if role == Role.MIGRATION else "audit_read"
            token = self.auth.issue(self.bound, role, Purpose.MIGRATE, until, action)
        engine = sa.create_engine(
            "postgresql+psycopg://",
            poolclass=NullPool,
            hide_parameters=True,
            creator=lambda: self.connect(role, until),
        )
        result = Outcome.DENIED
        try:
            with capture(Stage.CONNECT):
                connection = engine.connect()
            with connection as c:
                with capture(Stage.IDENTITY):
                    session_flags(c, not write)
                    actual = c.exec_driver_sql(
                        "select current_database(),session_user,host(inet_server_addr()),pg_backend_pid(),current_setting('default_transaction_read_only')"
                    ).one()
                    check(
                        tuple(actual[:3])
                        == (self.bound.database, self.bound.login(role), "127.0.0.1"),
                        "role",
                    )
                    check(
                        actual[3] not in self.pids
                        and actual[4] == ("off" if write else "on"),
                        "fresh scoped connection",
                    )
                    self.pids.add(actual[3])
                    if role != Role.OWNER:
                        principal(c, MG if role == Role.MIGRATION else OP)
                    else:
                        check(not write, "owner audit")
                # The coordinator distinguishes preflight, readback and
                # reconciliation. Do not override its active phase here.
                yield c
                with capture(Stage.PREFLIGHT):
                    check(clock() < until, "time")
                if write:
                    with capture(Stage.COMMIT):
                        c.commit()
                else:
                    with capture(Stage.ROLLBACK):
                        c.rollback()
            result = Outcome.OK
        finally:
            engine.dispose()
            if token:
                self.auth.finish(token, result)

    async def observe(self, role: Role, until: datetime) -> Observation:
        if role == Role.OPERATOR:
            with self.channel(role, until) as c:
                ctrl = control(c, True)
                check(ctrl == self.active, "operator switches")
        with self.channel(Role.OWNER, until, auxiliary=role != Role.OWNER) as c:
            rev = c.exec_driver_sql(
                "select version_num from public.gmi_alembic_version"
            ).scalar_one()
            check(rev in (old.REVISION, new.REVISION), "revision")
            ctrl = control(c, False)
            if self.initial is None:
                self.initial = self.active = ctrl
            check(ctrl == self.active, "conservation")

            class Current:
                def connect(self):
                    return contextlib.nullcontext(c)

            protected, fees, history, audit = snapshot(Current())
            peers = c.exec_driver_sql(
                "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND backend_type='client backend'"
            ).scalar_one()
        with self.channel(Role.MIGRATION, until, auxiliary=role != Role.MIGRATION) as c:
            catalog = BEFORE if rev == old.REVISION else AFTER
            check(
                catalog_fingerprint(new.snapshot(c, compact=True)) == catalog.compact,
                "compact",
            )
            check(catalog_fingerprint(new.snapshot(c)) == catalog.full, "full")
        print(
            "CHECK independent",
            role,
            rev,
            ctrl["queue"]["revision"],
            len(self.pids),
            "peer clients",
            peers,
            flush=True,
        )
        return Observation(
            uuid4(),
            self.auth.scope.target_hash,
            role,
            catalog,
            self.plan.deployment,
            packed(ctrl),
            protected,
            fees,
            history,
            audit,
            0,
            0,
            peers,
            self.online,
            self.online,
        )

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> None:
        if action in ("pause", "restore"):
            with (
                self.channel(Role.OPERATOR, until, write=True) as c,
                capture(Stage.RESTORE if action == "restore" else Stage.WRITE),
            ):
                desired = toggle(
                    c, self.active, self.initial, ticket, action == "restore"
                )
            self.active = desired
        elif action in ("suspend", "resume"):
            check(not self.active["queue"]["accepting"], "pause required")
            self.online = action == "resume"
        else:
            check(
                not self.online and action == "upgrade" and previous.catalog == BEFORE,
                "admission",
            )
            with (
                self.channel(Role.MIGRATION, until, write=True) as c,
                contextlib.redirect_stderr(io.StringIO()),
            ):
                with capture(Stage.BEFORE):
                    old.admit_catalog(c)
                with capture(Stage.UPGRADE):
                    pg.command.upgrade(pg._alembic_config(c), new.REVISION)
                with capture(Stage.AFTER):
                    check(c.in_transaction(), "caller transaction")
                    new.admit_catalog(c)
        print("OK applied", action, flush=True)


def run_fixture(task, admin, migration, operator):
    suffix = task.hex[:12]
    assert admin.url.host == "127.0.0.1" and admin.url.database == "gmi_g16w_" + suffix
    op = operator
    with capture(Stage.SETUP), op.begin() as c:
        session_flags(c, False)
        principal(c, OP)
        cfg = c.execute(
            text("select gmi.read_product_queue_control(:id)"), {"id": uuid4()}
        ).scalar_one()
        assert cfg["revision"] == 1 and cfg["maximum_progress"] is None
        initial = dict(
            cfg,
            revision=2,
            maximum_nonterminal=20,
            maximum_progress=6,
            wait_seconds=1800,
            lease_seconds=30,
            recovery_batch=10,
            accepting=True,
            claiming=True,
            accepted_per_minute=10,
            accepted_per_owner_minute=1,
        )
        assert (
            c.execute(
                text(
                    "SELECT gmi.configure_product_queue_control(:id,CAST(:rev AS integer),CAST(:cfg AS jsonb))"
                ),
                {"id": uuid4(), "rev": cfg["revision"], "cfg": json.dumps(initial)},
            ).scalar_one()
            == initial
        )
        assert c.execute(
            text("""SELECT gmi.configure_research_cost(c.policy,c.limit_units,c.max_active,:enabled,
           NULL::uuid,0::bigint,1::integer,false) FROM gmi.research_cost_control c WHERE singleton=1"""),
            {"enabled": True},
        ).scalar_one()
    with capture(Stage.READBACK):
        with op.connect() as c:
            session_flags(c, True)
            start = control(c, True)
        baseline = snapshot(admin)
    planned = replace(PLAN, paused_controls=packed(target(start, start, False)))
    mapped = Target(
        "isolated",
        "br-" + suffix,
        "ep-example.test.neon.tech",
        admin.url.database,
        migration.url.username,
        operator.url.username,
        admin.url.username,
    )
    signed = Scope(
        "GameMarketLens/Goal-2",
        "isolated",
        digest(vars(mapped)),
        Purpose.MIGRATE,
        old.REVISION,
        old.CONTRACT,
        tuple(Role),
        digest("namespace " + suffix),
        digest(asdict(planned)),
        baseline[1],
        clock() - timedelta(minutes=1),
        clock() + timedelta(minutes=40),
    )
    expired = replace(
        signed,
        valid_from=clock() - timedelta(hours=1),
        valid_until=clock() - timedelta(seconds=1),
    )
    prior = Authority(expired, Path("/tmp") / (suffix + ".jsonl"))
    session = Session(mapped, prior, upgrade=planned)
    try:
        for role, engine in (
            (Role.OWNER, admin),
            (Role.OPERATOR, operator),
            (Role.MIGRATION, migration),
        ):
            session.supply(
                role,
                "postgresql://"
                + engine.url.username
                + ":"
                + engine.url.password
                + "@"
                + mapped.host
                + "/"
                + mapped.database,
            )
            engine.dispose()
        try:
            asyncio.run(session.migrate())
        except Denied:
            assert not prior.events and not session.connect_traces
            assert all(session.loaded(r) for r in Role)
        else:
            raise AssertionError("Expired authority")
        auth = session.adopt_rehearsal(signed, signed.key)
        print("OK expired plan denied before connect, three roles retained")
        report = asyncio.run(session.migrate())
        assert len(session.connect_traces) == 25
        assert all("verified" in t and "://" not in t for t in session.connect_traces)
        assert (
            report.connections == 10
            and report.scope == signed.key
            and report.after != report.before
            and report.protected == baseline[0]
            and report.fees == baseline[1]
        )
        assert all(session.loaded(r) for r in Role)
        assert len(auth.events) == len({e.ticket for e in auth.events}) * 2
        journal = (Path("/tmp") / (signed.key + ".jsonl")).read_text(encoding="ascii")
        for engine in (admin, operator, migration):
            assert engine.url.password not in journal
        assert "://" not in journal
        print(
            "RESULT single session three inputs, 10 observations, 158 relations, tickets",
            len(auth.events) // 2,
            flush=True,
        )
    finally:
        session.close()
    try:
        session.loaded(Role.OWNER)
    except Denied:
        print("OK closed and revoked")
    else:
        raise AssertionError("Window did not close")


def verify(task: UUID) -> None:
    from tools.verification.automatic_plan_fixture import prepare
    from tools.verification.r6_browser_database import database, namespace_suffix

    if not __debug__:
        raise RuntimeError("Assertions required.")
    name = "gmi-r6-" + task.hex[:12]
    suffix = namespace_suffix(name, task)
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        with database(name, namespace_task=task, server_version=180007) as fixture:
            admin, runtime, url, roles, *_ = fixture
            assert url.host == "127.0.0.1" and url.database == "gmi_g16w_" + suffix
            migration = pg.create_postgresql_engine(
                pg._role_specific_url(url, pg._principal(roles, "migration"))
            )
            try:

                def deploy(*args):
                    with migration.begin() as c:
                        pg._run_alembic(c, "upgrade", old.REVISION)

                prepare(
                    fixture,
                    Path("/tmp") / suffix,
                    schema_preparation=deploy,
                    approved_costs=True,
                )
                with capture(Stage.BEFORE), migration.connect() as c:
                    old.admit_catalog(c)
                operator = runtime.operator_engine
            finally:
                migration.dispose()
        # Exit bootstrap before the quiescence gate: the fixture owns another
        # migration pool until __exit__. No peers may be ignored or killed.
        try:
            run_fixture(task, admin, migration, operator)
        finally:
            operator.dispose()
            migration.dispose()
            admin.dispose()


def main(argv: list[str]) -> int:
    with collect_diagnostics() as failures:
        try:
            with capture(Stage.SETUP):
                verify(UUID(argv[0]))
        except Exception:
            # The coordinator can replace a driver error with a bounded denial.
            # Keep first failure and independent readback in observation order.
            for failure in failures:
                print(failure.safe(), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
