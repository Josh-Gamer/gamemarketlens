"""SC170. Optional isolated ASGI locate probe around the synthetic panel exercise.

Use exercise as a callback with run, engine and gateway supplied by the
isolated harness. Only the synthetic projection changes. The actual panel
worker, ticket, holds, independent receipts and authorization stay untouched.
"""

import asyncio
import json
import re
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import event
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

from game_market_intel.api.bff_quality_study import quality_study_request
from game_market_intel.api.bff_study_host import Continuation, Host
from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
)
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.services.experiment_bridge import Approval, Bridge
from game_market_intel.services.experiment_panel_runtime import PanelRuntime
from game_market_intel.storage.postgresql import evaluation_gateway, evaluation_snapshot
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import combined_panel_probe as books
from tools.verification import panel_execution_turn as turn
from tools.verification import panel_recovery_mirror as mirror
from tools.verification.offline_isolation import attest_offline_cli_guards
from tools.verification.panel_recovery_probe import _clock
from tools.verification.panel_recovery_service import _forbid

_TABLES = ("mandates", "plans", "rosters", "packets", "tickets")
_LOCATE = b'{"experiment":"controlled-pair-v1","action":"locate"}'


def _install(admin, login):
    assert re.fullmatch(r"gmi_g16k_authenticated_[a-z0-9_]+", login)
    with admin.begin() as c:
        sql = c.exec_driver_sql
        for name in _TABLES:
            sql(
                f"CREATE TABLE panel_fixture.locate_{name} AS TABLE "
                f"panel_fixture.evaluation_{name} WITH NO DATA"
            )
            sql(
                f"GRANT SELECT ON panel_fixture.locate_{name} "
                "TO gmi_auth_function_owner"
            )
        for signature in (evaluation_snapshot.READ, evaluation_gateway.READ):
            ddl, owner = mirror._definition(sql, signature)
            assert owner in ("gmi_schema_owner", "gmi_auth_function_owner")
            definition = turn._mirror(ddl)
            for name in _TABLES:
                definition = definition.replace(
                    "panel_fixture.evaluation_" + name, "panel_fixture.locate_" + name
                )
            sql(definition, execution_options={"no_parameters": True})
            function = "panel_fixture." + signature
            sql(f"ALTER FUNCTION {function} OWNER TO {owner}")
            sql(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
            role = (
                login
                if signature == evaluation_gateway.READ
                else "gmi_auth_function_owner"
            )
            sql(f"GRANT EXECUTE ON FUNCTION {function} TO {role}")


def _stage(admin, study, name):
    """Materialize each cut in separate committed copies of the enrollment only."""
    with admin.begin() as c:
        sql = c.exec_driver_sql
        if name in _TABLES:
            amount = sql(
                f"INSERT INTO panel_fixture.locate_{name} "
                f"SELECT * FROM panel_fixture.evaluation_{name} WHERE study=%s",
                (study,),
            ).rowcount
            assert amount == (3 if name == "tickets" else 1)
        elif name == "wrong_seal":
            assert (
                sql(
                    "UPDATE panel_fixture.locate_plans SET seal=repeat('0',64) "
                    "WHERE study=%s AND seal<>repeat('0',64)",
                    (study,),
                ).rowcount
                == 1
            )
        elif name == "withdrawn":
            assert (
                sql(
                    "UPDATE panel_fixture.locate_plans SET withdrawn=clock_timestamp() "
                    "WHERE study=%s AND withdrawn IS NULL",
                    (study,),
                ).rowcount
                == 1
            )
            assert (
                sql(
                    "UPDATE panel_fixture.locate_rosters SET stopped=clock_timestamp() "
                    "WHERE study=%s AND stopped IS NULL",
                    (study,),
                ).rowcount
                == 1
            )
        elif name == "expired":
            stamp = sql("SELECT clock_timestamp()-interval '1 second'").scalar_one()
            for table in ("mandates", "plans", "rosters"):
                assert (
                    sql(
                        f"UPDATE panel_fixture.locate_{table} SET deadline=%s "
                        "WHERE study=%s AND deadline>%s",
                        (stamp, study, stamp),
                    ).rowcount
                    == 1
                )
        elif name == "restore":
            for table in ("mandates", "plans", "rosters"):
                assert (
                    sql(
                        f"UPDATE panel_fixture.locate_{table} l "
                        "SET deadline=r.deadline "
                        f"FROM panel_fixture.evaluation_{table} r "
                        "WHERE l.study=r.study AND r.study=%s",
                        (study,),
                    ).rowcount
                    == 1
                )
            assert (
                sql(
                    "UPDATE panel_fixture.locate_plans l "
                    "SET withdrawn=r.withdrawn,seal=r.seal "
                    "FROM panel_fixture.evaluation_plans r "
                    "WHERE l.study=r.study AND r.study=%s",
                    (study,),
                ).rowcount
                == 1
            )
            assert (
                sql(
                    "UPDATE panel_fixture.locate_rosters l SET stopped=r.stopped "
                    "FROM panel_fixture.evaluation_rosters r "
                    "WHERE l.study=r.study AND r.study=%s",
                    (study,),
                ).rowcount
                == 1
            )
        else:
            raise AssertionError("Unknown synthetic state.")


def _redirect(conn, cursor, statement, params, context, many):
    assert not many and "FROM gmi.study_snapshot(" in statement
    return statement.replace(
        "FROM gmi.study_snapshot(", "FROM panel_fixture.study_snapshot("
    ), params


def _request(engine, gateway, proof, queue, panel, cmd, *, revoked):
    packet, scope = panel.registration, queue.scope
    approval = Approval(
        scope,
        queue.trial,
        packet.scope,
        packet.budget.key,
        None,
        packet.order.rules,
        panel.reviewers,
    )
    grant = SimpleNamespace(
        allocated=True, inline=True, preview=None, version="independent-panel-v6c"
    )
    metadata = SessionMutationRequestMetadata(
        "POST",
        "https://synthetic.invalid",
        None,
        "same-origin",
        "application/json",
        "synthetic",
        "synthetic",
        uuid4(),
    )
    errors = []
    calls = []

    @contextmanager
    def factory(owner):
        assert owner == proof.owner
        with engine.connect() as c:
            sessions = AuthenticatedPostgresqlSessionFactory(
                sessionmaker(bind=c, expire_on_commit=False)
            )
            with PostgresqlAuthenticatedPersistenceUnitOfWork(
                sessions, owner_user_id=owner, revalidate=gateway.ensure
            ) as tx:
                event.listen(c, "before_cursor_execute", _redirect, retval=True)
                try:
                    yield tx
                except DBAPIError as exc:
                    errors.append(getattr(exc.orig, "sqlstate", None))
                    raise
                finally:
                    event.remove(c, "before_cursor_execute", _redirect)

    class Guard:
        def authorize(self, supplied, *, business_activity):
            assert supplied is metadata and not business_activity
            assert current_authorization() == proof
            now = _clock()
            assert now < proof.admission_deadline
            context = SafeAuthenticatedSessionContext(
                proof.owner,
                "user",
                proof.session,
                now,
                now,
                proof.admission_deadline,
                proof.deadline,
                proof.credential_digest,
                proof.policy_version,
            )
            return SessionMutationAuthorizationResult(
                "authorized", "retain_cookie", context
            )

    class Reader(Bridge):
        def current(self):
            self.authorize()
            self.permit()
            self.approval.match(packet, self.release())
            assert packet.order.opens <= self.clock() < queue.deadline

        def apply(self, method, *args):
            assert method in ("panel_pending", "panel_status")
            calls.append(method)
            return cmd(method, *args)

    class Service(Host):
        def bind(self, owner, session, authorize, cancelled):
            assert (owner, session) == (proof.owner, proof.session)

            def permit():
                assert not cancelled()
                if revoked:
                    raise PermissionError("Synthetic withdrawal.")

            reader = Reader(
                factory,
                packet,
                approval,
                calibrated_cost_policy(),
                lambda: scope.release,
                authorize,
                _clock,
                permit,
            )
            return SimpleNamespace(bridge=reader)

    listener = PanelRuntime(grant, packet, queue, _clock, durable_launch=True)
    host = Service(
        SimpleNamespace(repair=None),
        packet.trial,
        factory,
        _clock,
        None,
        _forbid,
        Continuation(_forbid, _forbid),
        _forbid,
        listener,
    )
    runtime = SimpleNamespace(
        authentication=SimpleNamespace(session=SimpleNamespace(mutation_guard=Guard())),
        strategy=SimpleNamespace(controlled_study=host),
    )

    async def send():
        request_scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "path": "/api/v1/quality-study",
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
        }
        bodies = [_LOCATE]

        async def receive():
            if bodies:
                return {
                    "type": "http.request",
                    "body": bodies.pop(),
                    "more_body": False,
                }
            await asyncio.Event().wait()
            raise AssertionError("Unexpected direct receive.")

        return await quality_study_request(
            Request(request_scope, receive), runtime, metadata, len(_LOCATE)
        )

    try:
        with authorization_scope(proof):
            response = asyncio.run(send())
    finally:
        host.close()
    data = json.loads(response.body)["data"]
    if data is not None:
        if data.get("found") is True:
            assert data == {"found": True, "registration": packet.seal, "panel": True}
        else:
            assert data == {"found": False}
    return response.status_code, None if data is None else data["found"], errors, calls


def exercise(
    admin,
    reader,
    cmd,
    queue,
    proof,
    panel,
    store,
    policy,
    candidate,
    unknown,
    checkpoint,
    *,
    verified,
    verify_again,
    run,
    engine,
    gateway,
):
    """Capture the original STRICT behavior without catching arbitrary P0002."""
    attest_offline_cli_guards()
    assert __debug__ and panel.synthetic and policy.synthetic and panel.inline
    assert engine.url.host == reader.url.host == admin.url.host == "127.0.0.1"
    _install(admin, engine.url.username)
    study = queue.scope.study
    metrics = {}

    def check(label, status, found, sqlstate=None, route=None):
        actual, seen, codes, calls = _request(
            engine, gateway, proof, queue, panel, cmd, revoked=label == "revoked"
        )
        print(
            "synthetic-locate",
            label,
            actual,
            seen,
            codes[0]
            if len(codes) == 1 and codes[0] in ("P0001", "P0002", "P0003", "57014")
            else "none"
            if not codes
            else "other",
            flush=True,
        )
        assert actual == status and seen is found
        assert codes == ([sqlstate] if sqlstate else [])
        assert calls == ([route] if route else [])
        metrics["locate_" + label] = actual

    with admin.connect() as c:
        before = books._books(c)
    _stage(admin, study, "mandates")
    check("no_plan", 503, None, "P0002")
    _stage(admin, study, "plans")
    check("unregistered", 503, None, "P0002")
    _stage(admin, study, "rosters")
    check("missing_packet", 503, None, "P0002")
    _stage(admin, study, "packets")
    check("registered", 200, False)
    for fault in ("wrong_seal", "withdrawn", "expired"):
        _stage(admin, study, fault)
        check(fault, 503, None, "P0002")
        _stage(admin, study, "restore")
    _stage(admin, study, "tickets")
    check("revoked", 403, None)
    check("entered", 200, False, route="panel_pending")
    with admin.connect() as c:
        assert books._books(c) == before
    receipt = run(
        admin,
        reader,
        cmd,
        queue,
        proof,
        panel,
        store,
        policy,
        candidate,
        unknown,
        checkpoint,
        verified=verified,
        verify_again=verify_again,
    )
    with admin.connect() as c:
        settled = books._books(c)
    check("accepted", 200, True, route="panel_status")
    with admin.connect() as c:
        assert books._books(c) == settled
    return receipt | metrics
