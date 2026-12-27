"""Task-local SC162 read through two real authenticated PG18 connections.

Only the disposable mirror gets synthetic history, signed-off marker shapes,
a test-account slot and a pinned synthetic policy. Authentication, research
membership, SQL reader, risk and marker checks run on PostgreSQL. This is not
operator enrollment, a live policy, a semantic replay or permission to vote.
"""

import json
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid5

import httpx
from sqlalchemy import Connection, event
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    R2_LIMIT,
    UNIT,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.services.experiment_panel_admission import _fingerprint, _split
from game_market_intel.storage.postgresql.evaluation_panel_read import READ
from game_market_intel.storage.postgresql.evaluation_store import Scope
from game_market_intel.storage.postgresql.independent_panel_upgrade import CONTRACT
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.frozen_history_probe import Rows, _books, _digest, _encode
from tools.verification.independent_panel_history_probe import (
    _VERSIONS,
    _history,
    _prepare,
)
from tools.verification.independent_panel_probe import _SPENT, _local
from tools.verification.issuer_cutover_pg import readmit_gateway
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.product_queue_linux_boundary import namespace_suffix

_EXTRA = """
evaluation_panel_isolations evaluation_panel_marker_receipts evaluation_leases
evaluation_mandates evaluation_prefixes evaluation_transfers evaluation_projections
evaluation_source_proposals evaluation_comparison_tasks evaluation_source_windows
evaluation_source_plan source_turns research_cost_owners research_cost_control
daily_product_days
""".split()
_POLICY = b'{"revision":39,"audience":"all_admitted","fixture":"panel-role"}'
_HISTORY = _digest("role-history")
_PROJECTION = _digest("role-projection")


def _seed(
    c: Connection,
    rows: Rows,
    task: UUID,
    owner: UUID,
    *,
    contract: str = CONTRACT,
    opened: datetime | None = None,
) -> tuple[Scope, UUID]:
    sql = c.exec_driver_sql
    trial = sql(
        "SELECT trial_id FROM gmi.private_research_members "
        "WHERE owner_user_id=%s AND "
        "gmi.private_research_member(owner_user_id,trial_id)",
        (owner,),
    ).scalar_one()
    for records in rows.values():
        for row in records:
            for key in ("owner_id", "owner_user_id"):
                if key in row:
                    row[key] = owner
            if "trial_id" in row:
                row["trial_id"] = trial

    def uid(label: str) -> UUID:
        return uuid5(task, label)

    # Fill the first predecessor's packet and supply actual byte projections.
    sealed = uid("sealed")
    first = next(r for r in rows["evaluation_plans"] if r["study"] == sealed)
    original = b'{"fixture":"sealed-first"}'
    first.update(seal=sha256(original).hexdigest(), scope=_digest("old-scope"))
    rows["evaluation_packets"].append(dict(study=sealed, packet=original))
    for entry in rows["evaluation_entries"]:
        if entry["ticket"] != uid("panel"):
            entry["content"] = str(entry["kind"]).encode()
    old = rows["evaluation_plans"][0]
    before = _books(UNIT, _SPENT)
    after = [before[0][:3] + [0], before[1][:3] + [0], before[2]]
    for name in ("research_cost_owners", "research_cost_control"):
        rows[name][0]["active_count"] = 0
    pending = rows["evaluation_contacts"][0]
    rows["evaluation_panel_isolations"] = [
        dict(
            singleton=1,
            owner_id=owner,
            study=uid("study"),
            ticket=uid("panel"),
            operation=uid("operation"),
            contact=pending["contact"],
            head=pending["head"],
            checked=pending["checked"],
            seal=old["seal"],
            withdrawn=old["withdrawn"],
            isolated_at=old["deadline"],
            account_day=rows["evaluation_holds"][0]["account_day"],
            decision_pin=_digest("isolated"),
            before_balances=before,
            after_balances=after,
        )
    ]

    # Two 500 ms closures, both in the past on one UTC day even at midnight.
    if opened is None:
        opened = sql(
            "SELECT date_trunc('minute',clock_timestamp()-interval '2 seconds')"
        ).scalar_one()
    end = opened + timedelta(minutes=10)
    study, ticket = uid("r2"), uid("r2-ticket")
    approval, release, scope = _digest("approval-r2"), "a" * 40, _digest("scope-r2")
    samples = [uid("r2-one"), uid("r2-two")]
    targets = [_digest("one"), _digest("two")]
    budget = dict(
        items=charges(),
        review=R2_LIMIT,
        total=R2_LIMIT + _SPENT,
        phases=[0] * 5 + [9 * UNIT] * 2,
    )
    order = dict(
        owner=owner,
        approval=approval,
        opens=opened,
        closes=end,
        rules=dict(study=study, review_protocol=PROTOCOL, max_seconds=600),
        selections=[
            dict(sample=s, target=t) for s, t in zip(samples, targets, strict=True)
        ],
    )
    pointer = uid("r2-pointer")
    raw = json.dumps(
        dict(
            version="paired-continuation-v1",
            trial=trial,
            scope=scope,
            deployment=release,
            budget=budget,
            order=order,
            continuation=dict(ticket=pointer),
        ),
        default=_encode,
    ).encode()
    seal = sha256(raw).hexdigest()
    plan = dict(study=study, owner_id=owner, trial_id=trial, deadline=end)
    signed = dict(**plan, seal=seal, scope=scope)
    rows["evaluation_mandates"].append(dict(**signed, budget=budget))
    rows["evaluation_plans"].append(signed)
    rows["evaluation_packets"].append(dict(study=study, packet=raw))
    rows["evaluation_rosters"].append(
        dict(
            **plan,
            samples=samples,
            approval=approval,
            opens=opened,
            budget=budget,
            review=R2_LIMIT,
        )
    )
    for lane in (-1, 0):
        rows["evaluation_decisions"].append(
            dict(study=study, lane=lane, decided=opened)
        )

    def pin(label: str) -> str:
        return _digest(f"sealed-panel-r2:{seal}:{label}")

    other = UUID(hex=pin("ticket")[:32])
    rows["evaluation_source_windows"] = []
    for n, marker in enumerate((pointer, other)):
        rows["evaluation_tickets"].append(
            dict(
                study=study,
                ticket=marker,
                lane=n + 1,
                binding=pin(("first", "second")[n]),
                opens=opened,
                deadline=end,
                stopped=opened,
            )
        )
        rows["evaluation_source_windows"].append(
            dict(
                **plan,
                approval=approval,
                sample=samples[n],
                target=targets[n],
                opens=opened,
                stopped_at=opened,
            )
        )
    rows["evaluation_panel_marker_receipts"] = [
        dict(study=study, first_ticket=pointer, second_ticket=other, installed=opened)
    ]
    rows["uniform_research_control"] = [dict(revision=39, enabled=True, singleton=1)]
    rows["uniform_research_policies"] = [
        dict(
            revision=39,
            policy=json.loads(_POLICY),
            content=_POLICY,
            sha256=sha256(_POLICY).hexdigest(),
        )
    ]
    _prepare(c, rows, contract=contract)
    for name in _EXTRA:
        sql(
            f"CREATE TABLE panel_fixture.{name} AS SELECT * "
            f"FROM gmi.{name} WITH NO DATA"
        )
        if name in rows:
            sql(
                f"INSERT INTO panel_fixture.{name} SELECT * FROM "
                f"jsonb_populate_recordset(NULL::panel_fixture.{name}, %s::jsonb)",
                (json.dumps(rows[name], default=_encode),),
            )
        sql(f"ANALYZE panel_fixture.{name}")
    sql(
        "UPDATE panel_fixture.evaluation_panel_marker_receipts "
        "SET issued_tx=pg_current_xact_id()"
    )
    sql(
        "CREATE TABLE panel_fixture.designated_test_accounts AS "
        "SELECT user_id owner_user_id,external_identity_id,issuer,subject,true enabled "
        "FROM gmi.external_identities WHERE user_id=%s "
        "AND subject='auth0|independent-931'",
        (owner,),
    )
    count = sql("SELECT count(*) FROM panel_fixture.designated_test_accounts")
    assert count.scalar_one() == 1
    sql(
        """INSERT INTO panel_fixture.evaluation_panel_r2(
            singleton,study,owner_id,ticket,old_study,old_task,seal,release,approval,
            protocol_hash,history_pin,projection_pin,deadline,research_paid,ledger_pin)
        SELECT 1,p.study,p.owner_id,%s,%s,%s,p.seal,%s,r.approval,%s,%s,%s,
            p.deadline,%s,panel_fixture.ledger(p.owner_id,%s,%s,%s)
        FROM panel_fixture.evaluation_plans p
        JOIN panel_fixture.evaluation_rosters r USING(study) WHERE p.study=%s""",
        (
            ticket,
            uid("study"),
            uid("panel"),
            release,
            PROTOCOL,
            _HISTORY,
            _PROJECTION,
            _SPENT,
            uid("study"),
            uid("panel"),
            _SPENT,
            study,
        ),
    )
    return Scope(owner, study, seal, release), ticket


def _install(c: Connection, login: str) -> str:
    sql = c.exec_driver_sql
    # Only grant the task login access to the scratch schema and its reader.
    # Preserve the installed function owner for all protected gmi calls.
    sql("REVOKE ALL ON SCHEMA panel_fixture FROM PUBLIC")
    sql("REVOKE ALL ON ALL TABLES IN SCHEMA panel_fixture FROM PUBLIC")
    sql("GRANT USAGE ON SCHEMA panel_fixture TO gmi_auth_function_owner")
    sql("GRANT SELECT ON ALL TABLES IN SCHEMA panel_fixture TO gmi_auth_function_owner")
    assert sql("SELECT panel_fixture.evaluation_policy_active()").scalar_one() is False
    for signature in (
        "evaluation_policy_active()",
        "designated_test_account(uuid)",
        "evaluation_tip(uuid)",
        "evaluation_balances(uuid,date)",
        "evaluation_panel_isolated(uuid,uuid,uuid)",
        "evaluation_panel_history(uuid,uuid)",
        "evaluation_panel_markers(uuid,uuid)",
        "evaluation_panel_prior(uuid,uuid,uuid)",
        READ,
    ):
        ddl = sql(
            "SELECT pg_get_functiondef(%s::regprocedure)", ("gmi." + signature,)
        ).scalar_one()
        assert ddl.startswith("CREATE OR REPLACE FUNCTION gmi.")
        ddl = _local(ddl)
        if signature == "evaluation_policy_active()":
            ddl = replace_once(ddl, POSTREVIEW_POLICY, sha256(_POLICY).hexdigest())
        elif signature == "designated_test_account(uuid)":
            for table in ("users", "external_identities"):
                ddl = replace_once(ddl, "panel_fixture." + table, "gmi." + table)
        elif signature == READ:
            for name in ("password_business_guard", "private_research_member"):
                ddl = replace_once(ddl, "panel_fixture." + name, "gmi." + name)
        sql(ddl, execution_options={"no_parameters": True})
        sql(
            f"ALTER FUNCTION panel_fixture.{signature} OWNER TO gmi_auth_function_owner"
        )
    sql("REVOKE ALL ON ALL FUNCTIONS IN SCHEMA panel_fixture FROM PUBLIC")
    sql(f"GRANT USAGE ON SCHEMA panel_fixture TO {login}")
    sql(f"GRANT EXECUTE ON FUNCTION panel_fixture.{READ} TO {login}")
    assert sql("SELECT panel_fixture.evaluation_policy_active()").scalar_one() is True
    pin = sql("SELECT ledger_pin FROM panel_fixture.evaluation_panel_r2").scalar_one()
    assert pin and len(pin) == 64
    return pin


def _redirect(conn, cursor, statement, parameters, context, executemany):
    prefix = "SELECT * FROM gmi.study_panel_research("
    assert not executemany and statement.startswith(prefix)
    return replace_once(statement, prefix, _local(prefix)), parameters


def _read(
    c,
    proof,
    gateway,
    scope,
    ticket,
    pin,
    *,
    bodies=False,
    lock=False,
    history=_HISTORY,
    projection=_PROJECTION,
):
    factory = AuthenticatedPostgresqlSessionFactory(
        sessionmaker(bind=c, expire_on_commit=False)
    )
    with (
        authorization_scope(proof),
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=proof.owner, revalidate=gateway.ensure
        ) as tx,
    ):
        sql = c.exec_driver_sql
        account = sql(
            "SELECT current_user,session_user,current_database(),"
            "pg_current_xact_id_if_assigned() IS NULL,"
            "has_table_privilege(current_user,"
            "'panel_fixture.evaluation_holds','SELECT')"
        ).one()
        url = c.engine.url
        assert tuple(account) == (url.username, url.username, url.database, True, False)
        if lock:
            # A second guard within this transaction already acquires an XID.
            require_transaction_authorization(tx._terminal_session(), proof.owner)
            assert sql("SELECT pg_current_xact_id_if_assigned()").scalar_one()
        event.listen(c, "before_cursor_execute", _redirect, retval=True)
        try:
            result = tx.evaluation.panel_research(
                scope, ticket, history, projection, pin, bodies=bodies
            )
        finally:
            event.remove(c, "before_cursor_execute", _redirect)
        assert sql("SELECT pg_current_xact_id_if_assigned()").scalar_one()
        return result


def _check_balance(c: Connection, owner: UUID) -> None:
    row = c.exec_driver_sql(
        "SELECT panel_fixture.evaluation_balances(owner_id,account_day),after_balances "
        "FROM panel_fixture.evaluation_panel_isolations WHERE owner_id=%s",
        (owner,),
    ).one()
    daily = [UNIT, _SPENT, 0]
    assert row[0] == row[1] == [daily + [0], daily + [0], daily]


def _exercise(resources, task, proof, gateway, scope, ticket, pin):
    admin, runtime = resources[:2]
    engine = runtime.authenticated_engine
    held = uuid5(task, "operation")
    with engine.connect() as a, engine.connect() as b:
        left, right = a.connection.driver_connection, b.connection.driver_connection
        assert left.info.backend_pid != right.info.backend_pid
        assert left.info.hostaddr == right.info.hostaddr == "127.0.0.1"
        assert not left.autocommit and not right.autocommit
        full = _read(a, proof, gateway, scope, ticket, pin, bodies=True)
        digests = _read(b, proof, gateway, scope, ticket, pin)
        expected = _fingerprint(full, bodies=True)
        assert _fingerprint(digests, bodies=False) == expected
        stamp, first, second, accounts = _split(full)
        assert stamp.paid == _SPENT
        for lane in (first, second):
            assert any(row[0] == "packet" and row[4] for row in lane)
            assert all(row[1] != 0 for row in lane)
        records = [row[3]["record"] for row in accounts if row[0] == "research"]
        (pending,) = [row[3] for row in accounts if row[0] == "panel"]
        assert len({r["operation"] for r in records}) == 49
        assert sum(r["consumed"] for r in records) == _SPENT
        assert pending["unresolved"] == [str(held)] and pending["new_evidence"] is False
        assert pending["record"]["operation"] == str(held)
        assert pending["record"]["state"] is None
        assert len(pending["record"]["postings"]) == 1

        def reject(state, reason=None, *, ledger=pin, lock=False):
            try:
                _read(a, proof, gateway, scope, ticket, ledger, lock=lock)
            except DBAPIError as exc:
                if getattr(exc.orig, "sqlstate", None) != state:
                    raise
                if reason and exc.orig.diag.message_primary != reason:
                    raise
            else:
                raise AssertionError("Invalid synthetic read accepted.")

        reject("P0001", "Independent read required", lock=True)
        reject("P0002", ledger=_digest("wrong"))
        # Change just one predicate at a time, then verify the restoration.
        for target, change, reset, reason in (
            (
                "designated_test_accounts",
                "enabled=false",
                "enabled=true",
                "Unapproved operation",
            ),
            (
                "evaluation_source_windows",
                "activated_at=opens",
                "activated_at=NULL",
                "Unverified panel history",
            ),
        ):
            with admin.begin() as c:
                c.exec_driver_sql(f"UPDATE panel_fixture.{target} SET {change}")
            reject("P0001", reason)
            with admin.begin() as c:
                c.exec_driver_sql(f"UPDATE panel_fixture.{target} SET {reset}")
            restored = _read(b, proof, gateway, scope, ticket, pin)
            assert _fingerprint(restored, bodies=False) == expected
        with admin.begin() as c:
            updated = c.exec_driver_sql(
                "UPDATE panel_fixture.evaluation_holds SET response_id='resp_late' "
                "WHERE operation=%s AND response_id IS NULL",
                (held,),
            )
            assert updated.rowcount == 1
        reject("P0001", "Unverified panel history")
        with admin.connect() as c:
            _check_balance(c, proof.owner)
    return {
        "authenticated_connections": 2,
        "matching_projections": 2,
        "research_rows": len(records),
        "held_rows": 1,
        "balance_books": 3,
        "xid_rejected": 1,
        "wrong_pin_rejected": 1,
        "disabled_slot_rejected": 1,
        "active_marker_rejected": 1,
        "late_hold_rejected": 1,
    }


def probe(resources, task: UUID, proof: BusinessSessionAuthorization, gateway):
    """After committed SC162. Reuse the first V3 fixture proof and mock gateway."""
    return _run(
        resources,
        task,
        proof,
        gateway,
        contract=CONTRACT,
        install=_reader,
        exercise=_exercise,
    )


def _reader(c, login, scope, ticket):
    pin = _install(c, login)
    _check_balance(c, scope.owner)
    return scope, ticket, pin


def _run(
    resources,
    task,
    proof,
    gateway,
    *,
    contract,
    install,
    exercise,
    seed_opened=None,
    epoch=None,
):
    """Shared task and role checks, private schema lifecycle and cleanup."""
    if not __debug__ or not isinstance(task, UUID) or not task.int:
        raise PermissionError("Expected isolated task with assertions enabled.")
    suffix = namespace_suffix("gmi-r6-" + task.hex[:12], task)
    admin, runtime, _, _, _, checker, owners = resources
    login = "gmi_g16k_authenticated_" + suffix
    root, db = "gmi_g16w_admin_" + suffix, "gmi_g16w_" + suffix
    for engine, role in (
        (admin, root),
        (runtime.authenticated_engine, login),
        (checker, "gmi_r6_checker_" + suffix),
    ):
        url = engine.url
        if (
            url.drivername != "postgresql+psycopg"
            or url.host != "127.0.0.1"
            or url.port not in (None, 5432)
            or url.database != db
            or url.username != role
            or set(url.query) - {"sslmode", "connect_timeout"}
        ):
            raise PermissionError("Unexpected isolated principal.")
    if (
        not isinstance(proof, BusinessSessionAuthorization)
        or proof.owner != owners[0]
        or proof.policy_version != V3
        or not isinstance(gateway._client._transport, httpx.MockTransport)
    ):
        raise PermissionError("Expected original synthetic authorization.")
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        rows = _history(task, epoch=epoch)
    stage = "checker"
    oid = None
    try:
        gateway = readmit_gateway(resources, gateway)
        stage = "identity"
        with admin.begin() as c:
            driver = c.connection.driver_connection
            if (
                driver is None
                or driver.autocommit
                or driver.info.hostaddr != "127.0.0.1"
            ):
                raise PermissionError("Expected local transactional connection.")
            identity = c.exec_driver_sql(
                "SELECT current_database(),session_user,current_user,"
                "inet_server_addr()=inet '127.0.0.1',inet_server_port(),"
                "current_setting('server_version_num')::int/10000,"
                "to_regnamespace('panel_fixture') IS NULL"
            ).one()
            if tuple(identity) != (db, root, root, True, 5432, 18, True):
                raise PermissionError("Unexpected server, principal or schema.")
            stage = "seed"
            original, predecessor = _seed(
                c, rows, task, proof.owner, contract=contract, opened=seed_opened
            )
            stage = "reader"
            scope, ticket, pin = install(c, login, original, predecessor)
            oid = c.exec_driver_sql(
                "SELECT 'panel_fixture'::regnamespace::oid"
            ).scalar_one()
        stage = "authenticated"
        return exercise(resources, task, proof, gateway, scope, ticket, pin)
    except DBAPIError as exc:
        state = getattr(exc.orig, "sqlstate", None)
        version = _VERSIONS.get(contract, "unknown")
        raise RuntimeError(
            f"{version} role probe {stage} SQL failure ({state})."
        ) from None
    finally:
        # Commit an isolated scratch schema so separate backends can observe
        # the marker XID. Never remove a pre-existing or replacement namespace.
        if oid is not None:
            with admin.begin() as c:
                namespace = c.exec_driver_sql(
                    "SELECT oid,pg_get_userbyid(nspowner),current_database() "
                    "FROM pg_namespace WHERE nspname='panel_fixture'"
                ).one_or_none()
                if namespace is not None:
                    if tuple(namespace) != (oid, root, db):
                        raise PermissionError("Different task schema.")
                    c.exec_driver_sql("DROP SCHEMA panel_fixture CASCADE")
            with admin.connect() as c:
                gone = c.exec_driver_sql(
                    "SELECT to_regnamespace('panel_fixture') IS NULL"
                )
                assert gone.scalar_one() is True
