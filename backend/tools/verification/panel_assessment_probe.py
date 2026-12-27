"""SC172. Run the actual two-day maintenance entry against a fresh PG18 mirror.

Keep catalog admission, advisory locks, current role and the transfer intact.
Only the controlled fixture's *data* schema is projected. Unlike the legacy
one-plus-four exercise this route never supplies the inner SQL by itself.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, event
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import evaluation_panel_assessment as risk
from game_market_intel.storage.postgresql import panel_renewal_catalog as catalog
from game_market_intel.storage.postgresql import panel_renewal_upgrade
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards

Call = Callable[[Connection, UUID, tuple[risk.Original, ...]], None]
Setup = Callable[[], tuple[Engine, Call]]
_binding: ContextVar[Setup | None] = ContextVar("assessment_fixture", default=None)


@contextmanager
def registered(prepare: Setup) -> Iterator[None]:
    """The enclosing role fixture supplies the exact controlled adapter."""
    attest_offline_cli_guards()
    if _binding.get() is not None or not __debug__:
        raise PermissionError("Unexpected assessment fixture.")
    token = _binding.set(prepare)
    try:
        yield
    finally:
        _binding.reset(token)


def prepared(admin: Engine) -> tuple[Engine, Call]:
    attest_offline_cli_guards()
    setup = _binding.get()
    if setup is None or not __debug__:
        raise PermissionError("Missing SC172 fixture.")
    actor, entry = setup()
    assert actor.url.host == admin.url.host == "127.0.0.1"
    assert actor.url.database == admin.url.database
    assert actor.url.username and actor.url.username != admin.url.username
    with actor.connect() as c:
        role, session, privileged = c.exec_driver_sql(
            "SELECT current_user,session_user,rolsuper OR rolbypassrls "
            "FROM pg_roles WHERE rolname=current_user"
        ).one()
        assert role == session == actor.url.username and not privileged
        catalog.verify_upgrade(c)
    return actor, entry


def invoke(
    c: Connection,
    owner: UUID,
    payload: list[list[str]],
    *,
    entry: Call,
) -> None:
    attest_offline_cli_guards()
    assert c.engine.url.host == "127.0.0.1" and c.in_transaction()
    rows = tuple(
        risk.Original(UUID(op), date.fromisoformat(day), UUID(contact), seal, decision)
        for op, day, contact, seal, decision in payload
    )
    calls: list[str] = []

    def project(
        conn: Connection,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        many: bool,
    ) -> tuple[str, Any]:
        # Do not rewrite metadata, advisory locks or a different command.
        assert c is conn and not many
        if statement == risk._TRANSFER:
            calls.append("transfer")
            assert calls == ["controls", "holds", "transfer"]
            statement = _local(statement).replace(
                "'panel_fixture.transfer_", "'gmi.transfer_"
            )
        elif "WITH origin AS MATERIALIZED" in statement and "held_origin" in statement:
            calls.append("holds")
            statement = _local(statement)
        elif statement.startswith("SET LOCAL timezone='UTC'; SET LOCAL jit=off; "):
            calls.append("controls")
            statement = _local(statement)
        return statement, parameters

    event.listen(c, "before_cursor_execute", project, retval=True)
    try:
        entry(c, owner, rows)
        assert calls == ["controls", "holds", "transfer"]
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) in ("B1721", "B1722", "B1723", "B1724"):
            assert calls == ["controls", "holds", "transfer"]
        raise
    except panel_renewal_upgrade.HeldProofRejected:
        assert calls == ["controls", "holds"]
        raise
    finally:
        event.remove(c, "before_cursor_execute", project)
