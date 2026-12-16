"""Migration capability never crosses into the read-only GUI."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import psycopg
import pytest

from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_plan import Authority, Purpose, digest
from tools.database_session import Permit, Reason, Session, Target

if TYPE_CHECKING:
    from test_database_plan import PLAN, scope
else:
    from tests.unit.test_database_plan import PLAN, scope


SUFFIX = "a00d1cd001ab"
LOCAL = Target(
    "isolated",
    "br-" + SUFFIX,
    "ep-example.test.neon.tech",
    "gmi_g16w_" + SUFFIX,
    "gmi_g16k_migration_" + SUFFIX,
    "gmi_g16k_operator_" + SUFFIX,
    "gmi_g16w_admin_" + SUFFIX,
)


def test_no_transfer_or_escalation() -> None:
    for target in (
        replace(LOCAL, operator=LOCAL.migration, migration=LOCAL.operator),
        replace(LOCAL, branch="br-other"),
        replace(LOCAL, host="ep-other.test.neon.tech"),
        replace(LOCAL, project="another"),
    ):
        with pytest.raises(Denied):
            Session(
                target,
                Authority(replace(scope(), target_hash=digest(vars(target)))),
                upgrade=PLAN,
            )
    signed = replace(scope(), target_hash=digest(vars(LOCAL)))
    with pytest.raises(Denied):
        Session(LOCAL, Authority(signed))
    read = replace(
        signed,
        purpose=Purpose.READ,
        revision=PLAN.after.revision,
        contract=PLAN.after.contract,
    )
    with pytest.raises(Denied):
        Session(LOCAL, Authority(read), upgrade=PLAN)
    with pytest.raises(Denied):
        asyncio.run(Session(LOCAL, Authority(read)).migrate())
    with pytest.raises(Denied):
        Session(
            LOCAL, Authority(signed), upgrade=replace(PLAN, plan=digest("different"))
        )


def test_scoped_auxiliary_ticket() -> None:
    auth = Authority(replace(scope(), target_hash=digest(vars(LOCAL))))
    end = datetime.now(UTC) + timedelta(seconds=45)
    use = Purpose.MIGRATE
    with pytest.raises(Denied):
        auth.issue(LOCAL, Role.OWNER, use, end, "audit_read")
    write = auth.issue(LOCAL, Role.OPERATOR, use, end, "pause")
    with pytest.raises(Denied):
        auth.issue(LOCAL, Role.MIGRATION, use, end, "catalog_read")
    auth.finish(write, Outcome.ACK)
    primary = auth.issue(LOCAL, Role.MIGRATION, use, end, "precheck")
    with pytest.raises(Denied):
        auth.issue(LOCAL, Role.OWNER, use, end + timedelta(seconds=1), "audit_read")
    ticket = auth.issue(LOCAL, Role.OWNER, use, end, "audit_read")
    assert auth.in_flight(LOCAL, Role.OWNER, end) == (ticket, "audit_read")
    with pytest.raises(Denied):
        auth.in_flight(LOCAL, Role.MIGRATION, end)
    auth.finish(ticket, Outcome.OK)
    with pytest.raises(Denied):
        auth.in_flight(LOCAL, Role.OWNER, end)
    auth.finish(primary, Outcome.OK)


def test_migration_login_failure_keeps_only_driver_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tools.database_diagnostics import Stage, collect_diagnostics
    from tools.verification.offline_isolation import installed_offline_cli_guards

    auth = Authority(
        replace(scope(), target_hash=digest(vars(LOCAL))), tmp_path / "denied.jsonl"
    )
    keeper = Session(LOCAL, auth, upgrade=PLAN)
    for role in Role:
        keeper.supply(
            role,
            f"postgresql://{LOCAL.login(role)}:simulation-{role}@{LOCAL.host}/{LOCAL.database}",
        )

    def reject(**kwargs: object) -> None:
        raise psycopg.errors.InvalidPassword("private-marker")

    monkeypatch.setattr(psycopg, "connect", reject)
    with installed_offline_cli_guards(), collect_diagnostics() as events:
        with pytest.raises(Denied):
            asyncio.run(keeper.migrate())
    (failure,) = events
    assert (failure.stage, failure.code) == (Stage.CONNECT, "28P01")
    assert not keeper.loaded(Role.OWNER)
    assert keeper.loaded(Role.MIGRATION) and keeper.loaded(Role.OPERATOR)
    assert "private-marker" not in failure.safe() + repr(keeper.connect_traces)


def test_manual_preflight_reconnect(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # The connector fails before opening a socket.
    from tools.verification.offline_isolation import installed_offline_cli_guards

    record = tmp_path / "isolated.jsonl"
    auth = Authority(replace(scope(), target_hash=digest(vars(LOCAL))), record)
    keeper = Session(LOCAL, auth, upgrade=PLAN)
    for role in Role:
        keeper.supply(
            role,
            f"postgresql://{LOCAL.login(role)}:simulation-{role}@{LOCAL.host}/{LOCAL.database}",
        )
    with pytest.raises(Denied):
        asyncio.run(keeper.run(Permit(LOCAL, Role.OWNER, auth.scope.valid_until)))
    attempts = []

    def lose(**kwargs: object) -> None:
        attempts.append((kwargs["user"], kwargs["connect_timeout"]))
        raise psycopg.OperationalError("server closed the connection simulation-Owner")

    monkeypatch.setattr(psycopg, "connect", lose)
    with installed_offline_cli_guards():
        with pytest.raises(Denied):
            asyncio.run(keeper.migrate())
        assert attempts == [(LOCAL.owner, 15)]
        assert all(keeper.loaded(role) for role in Role)
        with pytest.raises(Denied):
            asyncio.run(keeper.migrate(20, Reason.CONNECT))
        assert attempts == [(LOCAL.owner, 15), (LOCAL.owner, 20)]
        assert len(keeper.connect_traces) == 2
        assert all(
            "connection_lost" in s
            and "sql_started=False" in s
            and "simulation" not in s
            for s in keeper.connect_traces
        )
        assert "measured_connect" in keeper.connect_traces[-1]
        fresh = replace(
            auth.scope,
            valid_from=datetime.now(UTC),
            valid_until=auth.scope.valid_until + timedelta(minutes=5),
        )
        different = replace(fresh, fee_receipt=digest("another budget"))
        with pytest.raises(Denied):
            keeper.adopt_rehearsal(different, different.key)
        with pytest.raises(Denied):
            keeper.adopt_rehearsal(fresh, auth.scope.key)
        successor = keeper.adopt_rehearsal(fresh, fresh.key)
        assert all(keeper.loaded(role) for role in Role)
        with pytest.raises(Denied):
            auth.issue(
                LOCAL, Role.OWNER, Purpose.MIGRATE, auth.scope.valid_until, "baseline"
            )
        with pytest.raises(Denied):
            keeper.adopt_rehearsal(fresh, fresh.key)
        opened = successor.issue(
            LOCAL, Role.OPERATOR, Purpose.MIGRATE, fresh.valid_until, "pause"
        )
        successor.finish(opened, Outcome.UNKNOWN)
        later = replace(
            fresh,
            valid_from=fresh.valid_from + timedelta(microseconds=1),
            valid_until=fresh.valid_until + timedelta(minutes=5),
        )
        with pytest.raises(Denied):
            keeper.adopt_rehearsal(later, later.key)
        keeper.forget(Role.OPERATOR)
        with pytest.raises(Denied):
            asyncio.run(keeper.migrate())
        assert len(attempts) == 2
    keeper.close()
    assert "simulation" not in record.read_text(encoding="ascii")
    assert [row.action for row in auth.events] == ["baseline"] * 4
    with pytest.raises(Denied):
        asyncio.run(keeper.migrate())
