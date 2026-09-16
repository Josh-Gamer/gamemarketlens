"""Bounded R4 PG race, outcome, export and BFF scenarios; synthetic inputs only."""

from __future__ import annotations

import io
import json
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import insert, text
from sqlalchemy.engine import URL, Connection, Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel import account_export_projection as fields
from game_market_intel.account_disablement import (
    DisablementError,
    InspectionResult,
)
from game_market_intel.account_export import ReadBudget, build_bundle
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.account_disablement import (
    PostgresqlAccountDisablement,
)
from game_market_intel.storage.postgresql.account_export import (
    PostgresqlAccountExportReader,
)
from game_market_intel.storage.postgresql.auth_gateway import (
    PostgresqlAuthPersistenceGateway,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from tests.unit.test_account_export import request_for as export_request_for
from tools import account_disablement as cli
from tools.verification import postgresql_foundation as pg


def verify_races(
    admin: Engine,
    runtime: Any,
    seed: Callable[..., Any],
    request: Callable[..., Any],
    raw_disable: Callable[..., Any],
    cost: Callable[..., Any],
    disable: Callable[..., Any],
) -> None:
    def race(
        first_engine: Engine,
        first: Callable[[Connection], Any],
        second_engine: Engine,
        second: Callable[[Connection], Any],
    ) -> tuple[Any, Any]:
        with first_engine.connect() as a, second_engine.connect() as b:
            a.execute(text("SET LOCAL statement_timeout='5s'"))
            b.execute(text("SET LOCAL statement_timeout='5s'"))
            pid_a = a.execute(text("SELECT pg_backend_pid()")).scalar_one()
            pid_b = b.execute(text("SELECT pg_backend_pid()")).scalar_one()
            initial = first(a)

            def blocked() -> Any:
                try:
                    result = second(b)
                    b.commit()
                    return result
                except (SQLAlchemyError, PersistenceError):
                    b.rollback()
                    return "rejected"

            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(blocked)
                deadline = monotonic() + 3
                with admin.connect() as observer:
                    while True:
                        blocked_by_first = observer.execute(
                            text("SELECT :first=ANY(pg_blocking_pids(:second))"),
                            {"first": pid_a, "second": pid_b},
                        ).scalar_one()
                        if blocked_by_first:
                            break
                        assert not future.done(), (
                            "Expected concrete database lock wait absent"
                        )
                        assert monotonic() < deadline, (
                            "Lock synchronization deadline exceeded"
                        )
                a.commit()
                return initial, future.result(timeout=6)

    owner, _ = seed(30)
    req = request(owner)
    x, y = race(
        runtime.operator_engine,
        lambda c: raw_disable(c, req),
        runtime.operator_engine,
        lambda c: raw_disable(c, req),
    )
    assert x["replayed"] is False and y["replayed"] is True
    assert x["occurred_at"] == y["occurred_at"]
    for number, kind in enumerate(
        ("login", "rotation", "touch", "report", "reserve", "dispatch"), 40
    ):
        for disable_first in (False, True):
            n = number * 2 + int(disable_first)
            owner, identity = seed(n)
            req = request(owner)
            now = datetime.now(UTC)
            session, digest = pg._seed_sign_in_session(
                admin,
                user_id=owner,
                now=now - timedelta(minutes=10),
                token_seed=n * 100,
            )
            operation = uuid4()
            login_request = None
            if kind == "login":
                attempt = pg._consumed_activation_attempt(
                    runtime, seed=n, now=now - timedelta(minutes=2), intent="sign_in"
                )
                login_request = pg._sign_in_request(
                    attempt,
                    seed=n,
                    observed_at=now,
                    user_id=owner,
                    identity_id=identity,
                )
            if kind in ("reserve", "dispatch"):
                with runtime.operator_engine.begin() as c:
                    c.execute(
                        text(
                            "SELECT gmi.configure_research_cost("
                            "NULL,0,1,false,:owner,1000000,4,true)"
                        ),
                        {"owner": owner},
                    )
                if kind == "dispatch":
                    with runtime.authenticated_engine.begin() as c:
                        cost(c, owner, operation, "reserve")
            fixture = pg._report_fixture(
                owner,
                f"report-{n + 1000:012x}",
                "research_report_igdb_game_profile_run",
            )

            def other(c: Connection) -> str:
                if kind in ("reserve", "dispatch"):
                    return str(cost(c, owner, operation, kind)["outcome"])
                if kind == "report":
                    c.execute(
                        text("SELECT set_config('app.current_user_id',:owner,true)"),
                        {"owner": str(owner)},
                    )
                    if not c.execute(
                        text("SELECT gmi.lock_automatic_report_owner(:owner)"),
                        {"owner": owner},
                    ).scalar_one():
                        return "unavailable"
                    c.execute(insert(AutomaticReportRow), fixture.row)
                    c.execute(
                        insert(AutomaticReportArtifactRow), list(fixture.artifacts)
                    )
                    return "published"
                with Session(
                    bind=c, join_transaction_mode="create_savepoint"
                ) as session_unit:
                    gateway = PostgresqlAuthPersistenceGateway(
                        session_unit, lambda: None
                    )
                    if kind == "login":
                        sign_in = getattr(
                            gateway,
                            "sign_in_existing_binding_and_issue_application_session",
                        )
                        result = sign_in(login_request)
                    elif kind == "rotation":
                        result = gateway.rotate_application_session(
                            pg._rotation_request(
                                user_id=owner,
                                session_id=session,
                                old_digest=digest,
                                new_digest=uuid4().bytes * 2,
                                observed_at=now,
                                user_lock_key=100000 + n,
                                digest_lock_key=200000 + n,
                            )
                        )
                    else:
                        result = gateway.touch_current_application_session(
                            pg._current_session_touch_request(
                                user_id=owner,
                                session_id=session,
                                token_hash=digest,
                                lock_key=100000 + n,
                                observed_at=now,
                            )
                        )
                    session_unit.commit()
                    return str(result.outcome)

            engine = (
                runtime.auth_engine
                if kind in ("login", "rotation", "touch")
                else runtime.authenticated_engine
            )
            if disable_first:
                first, second = race(
                    runtime.operator_engine,
                    lambda c: raw_disable(c, req),
                    engine,
                    other,
                )
                assert first["outcome"] == "disabled"
                assert second in ("unavailable", "rejected", "account_unavailable"), (
                    kind,
                    second,
                )
            else:
                first, second = race(
                    engine,
                    other,
                    runtime.operator_engine,
                    lambda c: raw_disable(c, req),
                )
                expected = {
                    "login": "issued",
                    "rotation": "rotated",
                    "touch": "available",
                    "report": "published",
                    "reserve": "reserved",
                    "dispatch": "authorized",
                }
                assert first == expected[kind], (kind, first)
                assert second["outcome"] == "disabled"
            with admin.connect() as observer:
                assert (
                    observer.execute(
                        text("SELECT status FROM gmi.users WHERE user_id=:owner"),
                        {"owner": owner},
                    ).scalar_one()
                    == "disabled"
                )
                assert (
                    observer.execute(
                        text(
                            "SELECT count(*) FROM gmi.application_sessions "
                            "WHERE user_id=:owner AND revoked_at IS NULL"
                        ),
                        {"owner": owner},
                    ).scalar_one()
                    == 0
                )
            print(
                "race_"
                + kind
                + ("_disable_first" if disable_first else "_other_first")
                + ": PASS",
                flush=True,
            )


def verify_failures(
    connect: Callable[..., Any],
    request: Callable[..., Any],
    seed: Callable[..., Any],
    service: PostgresqlAccountDisablement,
    output: Path,
) -> None:
    for n, fault in enumerate(
        ("execute_after", "commit_before", "commit_after", "close"), 120
    ):
        owner, _ = seed(n)
        req = request(owner)
        calls = []

        class Proxy:
            def __init__(self) -> None:
                self.wrapped = connect()

            @property
            def autocommit(self) -> bool:
                return bool(self.wrapped.autocommit)

            def execute(self, statement: Any, *args: Any, **kwargs: Any) -> Any:
                result = self.wrapped.execute(statement, *args, **kwargs)
                calls.append(str(statement))
                if fault == "execute_after" and "SELECT gmi.disable_account(" in str(
                    statement
                ):
                    raise OSError("synthetic private failure")
                return result

            def commit(self) -> None:
                calls.append("commit")
                if fault == "commit_before":
                    raise OSError("synthetic private failure")
                self.wrapped.commit()
                if fault == "commit_after":
                    raise OSError("synthetic private failure")

            def rollback(self) -> None:
                calls.append("rollback")
                self.wrapped.rollback()

            def close(self) -> None:
                self.wrapped.close()
                calls.append("close")
                if fault == "close":
                    raise OSError("synthetic private failure")

        def fault_connect() -> Any:
            return Proxy()

        try:
            PostgresqlAccountDisablement(fault_connect).run(req, "disable")
        except DisablementError as error:
            assert (
                error.outcome
                == {
                    "execute_after": "rolled_back",
                    "commit_before": "commit_uncertain",
                    "commit_after": "commit_uncertain",
                    "close": "committed_receipt_incomplete",
                }[fault]
            )
        else:
            raise AssertionError("Fault not propagated")
        assert sum("SELECT gmi.disable_account(" in x for x in calls) == 1
        assert calls.count("commit") == (0 if fault == "execute_after" else 1)
        observed = service.run(req, "inspect")
        assert isinstance(observed, InspectionResult)
        assert observed.invariants_satisfied == (fault in ("commit_after", "close"))
        assert observed.historical_outcome == (
            "disabled" if fault in ("commit_after", "close") else "uncertain"
        )
    owner, _ = seed(130)
    req = request(owner)
    path = output / "synthetic-request.json"
    path.write_text(req.model_dump_json(), encoding="utf-8")

    class Broken(io.StringIO):
        def write(self, value: str) -> int:
            raise OSError("synthetic private failure")

    receipt_error = io.StringIO()
    with (
        patch.object(cli, "connect_operator", lambda *args: connect()),
        redirect_stdout(Broken()),
        redirect_stderr(receipt_error),
    ):
        assert (
            cli.main(
                ["disable", "--request", str(path)], password_input=lambda: "synthetic"
            )
            == 3
        )
    assert json.loads(receipt_error.getvalue())["transaction"] == "commit_confirmed"
    assert str(owner) not in receipt_error.getvalue()
    observed = service.run(req, "inspect")
    assert isinstance(observed, InspectionResult)
    assert observed.historical_outcome == "disabled"
    for mode in ("disable", "inspect"):
        out = io.StringIO()
        with (
            patch.object(cli, "connect_operator", lambda *args: connect()),
            redirect_stdout(out),
        ):
            assert (
                cli.main(
                    [mode, "--request", str(path)], password_input=lambda: "synthetic"
                )
                == 0
            )
        value = json.loads(out.getvalue())
        assert str(owner) not in out.getvalue()
        assert value["operation_id"] == str(req.operation_id)


def verify_export(
    admin: Engine,
    connect: Callable[..., Any],
    url: URL,
    roles: Any,
    output: Path,
    owner: UUID,
) -> None:
    reader = "gmi_r4_reader_" + roles.suffix
    password = "synthetic-reader-" + roles.suffix
    with admin.begin() as c:
        c.execute(
            text(f"CREATE ROLE {reader} LOGIN BYPASSRLS PASSWORD '{password}'"),
        )
        c.execute(text(f"GRANT USAGE ON SCHEMA gmi TO {reader}"))
        c.execute(
            text(f"GRANT SELECT(version_num) ON public.gmi_alembic_version TO {reader}")
        )
        for table, columns in fields.ALL_TABLE_FIELDS.items():
            c.execute(
                text(f"GRANT SELECT({','.join(columns)}) ON gmi.{table} TO {reader}")
            )

    def read_connect() -> Any:
        return psycopg.connect(
            host="127.0.0.1",
            port=url.port,
            dbname=url.database,
            user=reader,
            password=password,
            autocommit=True,
            row_factory=dict_row,
            sslmode="disable",
        )

    req = export_request_for(output, owner)
    req = req.model_copy(
        update={
            "target": req.target.model_copy(
                update={"database": url.database, "reader": reader}
            )
        }
    )
    snapshot = PostgresqlAccountExportReader(read_connect).read(
        req, ReadBudget(monotonic())
    )
    bundle = build_bundle(req, snapshot)
    assert snapshot.revision == "r4ad0015"
    assert snapshot.rows["users"][0]["status"] == "disabled"
    audit = json.loads(bundle.members["account_disablement_operations.json"])
    assert audit and all(x["owner_user_id"] == str(owner) for x in audit)
    manifest = json.loads(bundle.members["manifest.json"])
    assert manifest["source_schema_revision"] == "r4ad0015"
    assert manifest["record_counts"]["account_disablement_operations"] == len(audit)
    for artifact in snapshot.rows["automatic_report_artifacts"]:
        suffix = "md" if artifact["artifact_kind"] == "markdown" else "json"
        assert (
            bundle.members[f"artifacts/{artifact['report_id']}/report.{suffix}"]
            == artifact["content"]
        )

    # The task-only export reader is a separate maintenance identity. Restore its
    # exact temporary column grants before rechecking the ordinary runtime profile.
    with admin.begin() as c:
        for table, columns in fields.ALL_TABLE_FIELDS.items():
            c.execute(
                text(f"REVOKE SELECT({','.join(columns)}) ON gmi.{table} FROM {reader}")
            )
        c.execute(
            text(
                "REVOKE SELECT(version_num) ON public.gmi_alembic_version "
                f"FROM {reader}"
            )
        )
        c.execute(text(f"REVOKE USAGE ON SCHEMA gmi FROM {reader}"))
        c.execute(text(f"DROP ROLE {reader}"))


def verify_bff(
    admin: Engine, runtime: Any, seed: Callable[..., Any], disable: Callable[..., Any]
) -> None:
    from fastapi.testclient import TestClient

    from game_market_intel.api.bff_session_app import create_session_bff_app
    from game_market_intel.api.bff_session_runtime import (
        BffSessionHttpConfig,
        BffSessionRuntime,
        build_bff_session_runtime,
    )
    from game_market_intel.authentication.csrf import CsrfHmacKeyring
    from game_market_intel.authentication.session_security import (
        ApplicationSessionTokenCodec,
        SessionHmacKeyring,
    )
    from game_market_intel.storage.postgresql.unit_of_work import (
        PostgresqlAuthenticatedPersistenceUnitOfWork,
        PostgresqlAuthPersistenceUnitOfWork,
        PostgresqlPreAuthPersistenceUnitOfWork,
    )

    origin = "https://synthetic-session.example.invalid"
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="r4", active_key_bytes=b"x" * 32)
    )

    @asynccontextmanager
    async def resource() -> AsyncIterator[BffSessionRuntime]:
        yield build_bff_session_runtime(
            token_codec=codec,
            csrf_keyring=CsrfHmacKeyring(
                active_key_id="r4", active_key_bytes=b"y" * 32
            ),
            pre_auth_uow_factory=lambda: PostgresqlPreAuthPersistenceUnitOfWork(
                runtime.factories.pre_auth
            ),
            auth_uow_factory=lambda: PostgresqlAuthPersistenceUnitOfWork(
                runtime.factories.auth
            ),
            authenticated_uow_factory=lambda owner: (
                PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated, owner_user_id=owner
                )
            ),
            clock=lambda: datetime.now(UTC),
            uuid_factory=uuid4,
            expected_origin=origin,
        )

    tokens = []
    owners = []
    identities = []
    for n in (140, 141):
        owner, identity = seed(n)
        identities.append(identity)
        owners.append(owner)
        session, _ = pg._seed_sign_in_session(
            admin,
            user_id=owner,
            now=datetime.now(UTC) - timedelta(minutes=1),
            token_seed=n,
        )
        issued = codec.issue()
        tokens.append(issued.wire_token)
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.application_sessions SET session_token_hash=:hash "
                    "WHERE session_id=:session"
                ),
                {"hash": issued.session_digest, "session": session},
            )
    with TestClient(
        create_session_bff_app(
            BffSessionHttpConfig("auth0", origin), runtime_factory=resource
        ),
        base_url=origin,
    ) as client:

        def check(index: int) -> bool:
            client.cookies.clear()
            response = client.get(
                "/api/v1/session",
                headers={
                    "Cookie": "__Host-gmi_session=" + tokens[index],
                    "Origin": origin,
                    "Sec-Fetch-Site": "same-origin",
                },
            )
            assert response.status_code == 200
            return bool(response.json()["data"]["authenticated"])

        assert check(0) and check(1)
        disable(owners[0])
        assert not check(0) and check(1)
        now = datetime.now(UTC)
        attempt = pg._consumed_activation_attempt(
            runtime, seed=160, now=now - timedelta(minutes=1), intent="sign_in"
        )
        login_request = pg._sign_in_request(
            attempt,
            seed=141,
            observed_at=now,
            user_id=owners[1],
            identity_id=identities[1],
        )
        with Session(runtime.auth_engine) as auth_session:
            gateway = PostgresqlAuthPersistenceGateway(auth_session, lambda: None)
            result = gateway.sign_in_existing_binding_and_issue_application_session(
                login_request
            )
            assert result.outcome == "issued"
            auth_session.commit()
        assert not check(0) and check(1)
