"""Synthetic SC157 migration handoff. No database, credentials or deployment."""

import asyncio
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from sqlalchemy import Connection
from test_database_plan import (
    CITATION,
    DISPATCH,
    EXTENSION,
    REGISTERED,
    TARGET,
    Transition,
    hosted,
)
from test_standing_extension import _plan

from tools import database_standing_extension
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    Coordinator,
    DispatchUpgrade,
    Observation,
    RenewalObservation,
    StandingUpgrade,
    adapter_pin,
)
from tools.database_plan import digest


class _Writer(Transition):
    """Keep both pinned adapter methods in this module."""

    def __init__(
        self, handoff: Callable[[str, UUID, datetime], None], fault: str = ""
    ) -> None:
        super().__init__(fault)
        self.handoff = handoff
        self.confirm: Callable[[str, datetime], str] | None = None

    async def observe(self, role: Role, until: datetime) -> Observation:
        if role is Role.MIGRATION:
            ticket, stage = self.auth.in_flight(TARGET, role, until)
            self.handoff(stage, ticket, until)
        row = await super().observe(role, until)
        if self.confirm is not None and role is Role.OWNER:
            _, step = self.auth.in_flight(TARGET, role, until)
            if step in ("conservation", "readiness", "final"):
                proof = self.confirm(step, until)
                return RenewalObservation(**vars(row), renewal_proof=proof)
        return row

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None:
        self.handoff(action, ticket, until)
        return await super().change(action, ticket, previous, until)


def _connection() -> Mock:
    c = Mock(spec=Connection, closed=False, invalidated=False)
    c.in_transaction.return_value = True
    c.in_nested_transaction.return_value = False
    c.exec_driver_sql.return_value.one.return_value = (
        TARGET.database,
        TARGET.migration,
        True,
        EXTENSION.revision,
    )
    return c


@pytest.mark.parametrize(
    "readback", ["correct", "omitted", "binding", "replay", "computed", "lost_final"]
)
def test_only_the_reviewed_upgrade_consumes_the_renewal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, readback: str
) -> None:
    data = _plan()
    old = data.amendment.previous
    pin = data.evidence
    c = _connection()
    install = Mock()
    monkeypatch.setattr(database_standing_extension, "install", install)

    def handoff(action: str, ticket: UUID, until: datetime) -> None:
        if action != "upgrade":
            with pytest.raises(Denied):
                plan.append_renewal(c, auth, TARGET, ticket, until, data, old)
            return
        with pytest.raises(Denied):
            auth.bind_dispatch(TARGET, ticket, until)
        with pytest.raises(Denied):
            plan.append_renewal(c, auth, TARGET, uuid4(), until, data, old)
        with pytest.raises(Denied):
            late = until + timedelta(seconds=1)
            plan.append_renewal(c, auth, TARGET, ticket, late, data, old)
        with pytest.raises(Denied):
            other = replace(TARGET, branch="br-other")
            plan.append_renewal(c, auth, other, ticket, until, data, old)
        with pytest.raises(Denied):
            changed = replace(data, origin=uuid4())
            plan.append_renewal(c, auth, TARGET, ticket, until, changed, old)
        with pytest.raises(Denied):
            changed_plan = replace(plan, renewal=digest("another review"))
            changed_plan.append_renewal(c, auth, TARGET, ticket, until, data, old)
        with pytest.raises(Denied):
            withdrawn = old.model_copy(update={"withdrawn": True})
            plan.append_renewal(c, auth, TARGET, ticket, until, data, withdrawn)
        c.exec_driver_sql.assert_not_called()
        for fault in ("closed", "invalidated", "absent", "nested"):
            bad = _connection()
            bad.closed = fault == "closed"
            bad.invalidated = fault == "invalidated"
            bad.in_transaction.return_value = fault != "absent"
            bad.in_nested_transaction.return_value = fault == "nested"
            with pytest.raises(Denied):
                plan.append_renewal(bad, auth, TARGET, ticket, until, data, old)
            bad.exec_driver_sql.assert_not_called()
        for identity in (
            ("another", TARGET.migration, True, EXTENSION.revision),
            (TARGET.database, TARGET.operator, True, EXTENSION.revision),
            (TARGET.database, TARGET.migration, False, EXTENSION.revision),
            (TARGET.database, TARGET.migration, True, REGISTERED.revision),
        ):
            bad = _connection()
            bad.exec_driver_sql.return_value.one.return_value = identity
            with pytest.raises(Denied):
                plan.append_renewal(bad, auth, TARGET, ticket, until, data, old)
            bad.exec_driver_sql.assert_called_once()
        assert not auth.renewal_bound and not auth.dispatch_bound
        install.assert_not_called()
        plan.append_renewal(c, auth, TARGET, ticket, until, data, old)
        assert auth.renewal_bound and not auth.dispatch_bound
        with pytest.raises(Denied):
            plan.append_renewal(_connection(), auth, TARGET, ticket, until, data, old)

    writer = _Writer(handoff)
    base = hosted(REGISTERED, EXTENSION, adapter_pin(writer))
    plan = StandingUpgrade(**vars(base), renewal=pin)
    assert pin not in repr(plan) and digest(asdict(plan)) != digest(asdict(base))
    journal = tmp_path / "renewal.jsonl"
    auth = writer.bind(journal, plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    verified: list[str] = []
    read = Mock(return_value=Mock(evidence=pin))
    monkeypatch.setattr(database_standing_extension, "read_renewal", read)

    def owner(step: str, until: datetime) -> str:
        observer = _connection()
        row = observer.exec_driver_sql.return_value.one
        with pytest.raises(Denied):
            plan.confirm_renewal(observer, auth, TARGET, until, data)
        row.return_value = (TARGET.database, TARGET.owner, False, EXTENSION.revision)
        with pytest.raises(Denied):
            plan.confirm_renewal(observer, auth, TARGET, until, data)
        row.return_value = (TARGET.database, TARGET.owner, True, EXTENSION.revision)
        if readback == "computed" or (readback == "lost_final" and step == "final"):
            ticket, _ = auth.in_flight(TARGET, Role.OWNER, until)
            return digest(["standing-renewal-read-v1", ticket.hex, pin])
        if readback == "binding":
            read.return_value.evidence = digest("other renewal")
        result = plan.confirm_renewal(observer, auth, TARGET, until, data)
        read.assert_called_with(observer, data, reviewed=pin)
        with pytest.raises(Denied):
            plan.confirm_renewal(observer, auth, TARGET, until, data)
        verified.append(result)
        return verified[0] if readback == "replay" else result

    if readback != "omitted":
        writer.confirm = owner
    if readback != "correct":
        with pytest.raises(Denied):
            asyncio.run(run.run())
        assert ("resume" in writer.writes) == (readback in {"replay", "lost_final"})
        assert ("restore" in writer.writes) == (readback == "lost_final")
        assert auth.revoked
        if readback == "computed":
            read.assert_not_called()
        if readback == "lost_final":
            assert read.call_count == 2
        install.assert_called_once()
        return
    assert asyncio.run(run.run()).connections == 10
    assert len(set(verified)) == read.call_count == 3
    assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
    assert auth.revoked and auth.renewal_bound and not auth.dispatch_bound
    install.assert_called_once_with(c, data, reviewed=pin, previous=old)
    c.exec_driver_sql.assert_called_once()
    assert pin not in journal.read_text(encoding="utf-8")


@pytest.mark.parametrize("fault", ["omitted", "install", "upgrade"])
def test_missing_or_uncertain_renewal_stops_for_independent_readback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    data = _plan()
    old = data.amendment.previous
    c = _connection()
    consumed: list[bool] = []

    def append(*args: object, **kwargs: object) -> None:
        consumed.append(auth.renewal_bound)
        if fault == "install":
            raise TimeoutError

    install = Mock(side_effect=append)
    monkeypatch.setattr(database_standing_extension, "install", install)

    def handoff(action: str, ticket: UUID, until: datetime) -> None:
        if action != "upgrade" or fault == "omitted":
            return
        try:
            plan.append_renewal(c, auth, TARGET, ticket, until, data, old)
        finally:
            # Even a failed install consumes its position before the SQL call.
            with pytest.raises(Denied):
                plan.append_renewal(c, auth, TARGET, ticket, until, data, old)

    writer = _Writer(handoff, fault)
    base = hosted(REGISTERED, EXTENSION, adapter_pin(writer))
    plan = StandingUpgrade(**vars(base), renewal=data.evidence)
    auth = writer.bind(tmp_path / "uncertain.jsonl", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    with pytest.raises(Denied):
        asyncio.run(run.run())
    assert run.uncertain == "upgrade" and auth.revoked and not auth.dispatch_bound
    assert auth.renewal_bound == (fault != "omitted")
    assert consumed == ([] if fault == "omitted" else [True])
    assert install.call_count == int(fault != "omitted")
    assert auth.events[-3].outcome is Outcome.UNKNOWN
    assert auth.events[-1].action == "reconcile" and writer.reads[-1] is Role.OWNER
    assert writer.writes.count("upgrade") == int(fault != "install")
    assert "resume" not in writer.writes and "restore" not in writer.writes
    with pytest.raises(Denied):
        asyncio.run(run.run())


def test_renewal_cannot_relabel_another_transition_or_use_an_invalid_pin(
    tmp_path: Path,
) -> None:
    writer = Transition()
    for n, (before, after, pin) in enumerate(
        ((DISPATCH, REGISTERED, _plan().evidence), (REGISTERED, EXTENSION, "f" * 64))
    ):
        base = hosted(before, after, adapter_pin(writer))
        bad = StandingUpgrade(**vars(base), renewal=pin)
        auth = writer.bind(tmp_path / f"wrong-{n}.jsonl", bad)
        with pytest.raises(Denied):
            Coordinator(TARGET, auth, bad, writer, scope_pin=auth.scope.key)
        assert not auth.renewal_bound and not auth.dispatch_bound
        assert not auth.events and not writer.writes


def test_legacy_closeout_cannot_consume_a_renewal(tmp_path: Path) -> None:
    def handoff(action: str, ticket: UUID, until: datetime) -> None:
        if action != "upgrade":
            return
        with pytest.raises(Denied):
            auth.bind_renewal(TARGET, ticket, until)
        config = Config()
        config.attributes["connection"] = _connection()
        plan.bind_closeout(config, auth, TARGET, ticket, until)

    writer = _Writer(handoff)
    base = hosted(CITATION, DISPATCH, adapter_pin(writer))
    plan = DispatchUpgrade(**vars(base), closeout_seal=digest("closeout"))
    auth = writer.bind(tmp_path / "closeout.jsonl", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    assert asyncio.run(run.run()).connections == 10
    assert auth.revoked and auth.dispatch_bound and not auth.renewal_bound
