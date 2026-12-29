"""SC175 controller contract with synthetic connections and no business writes."""

import asyncio
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from test_database_plan import TARGET, Transition, hosted
from test_standing_upgrade import _connection, _Writer

from alembic import command
from game_market_intel.storage.postgresql import review_preparation_catalog as next_db
from game_market_intel.storage.postgresql import review_preparation_upgrade as upgrade
from game_market_intel.storage.postgresql import standing_followon_catalog as prior
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    REVIEW_PREPARATION,
    STANDING_FOLLOWON,
    Catalog,
    Coordinator,
    Observation,
    ReviewPreparationObservation,
    ReviewPreparationUpgrade,
    ReviewPreparationWrite,
    adapter_pin,
)
from tools.database_plan import UPGRADE_ROLES, Purpose, digest
from tools.database_reconciliation import Reconciliation

_BEFORE = Catalog(
    prior.REVISION,
    prior.CONTRACT,
    prior.FULL_SHA256,
    prior.COMPACT_SHA256,
    digest("prior access"),
)
_AFTER = Catalog(
    next_db.REVISION,
    next_db.CONTRACT,
    next_db.FULL_SHA256,
    next_db.COMPACT_SHA256,
    digest("preparation access"),
)
_HISTORY = upgrade.History(digest("source"), digest("journal"), digest("followon"))
_LOGIN = (TARGET.database, TARGET.migration, True)


def _plan(writer: Transition) -> ReviewPreparationUpgrade:
    base = hosted(_BEFORE, _AFTER, adapter_pin(writer))
    return ReviewPreparationUpgrade(**vars(base), history=_HISTORY)


def test_exact_scope_history_and_no_replacement(tmp_path: Path) -> None:
    writer = Transition()
    base = hosted(_BEFORE, _AFTER, adapter_pin(writer))
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "review", plan)
    assert auth.scope.successor == _AFTER.revision == "r6rp0206"
    assert _BEFORE.revision == "r6sf0205"
    assert auth.upgrade_roles == UPGRADE_ROLES
    plan.validate(auth)
    different = replace(_HISTORY, journal=digest("changed"))
    with pytest.raises(Denied):
        replace(plan, history=different).validate(auth)
    for i, wrong in enumerate(
        (
            base,
            replace(plan, history=replace(_HISTORY, followon=_HISTORY.sources)),
            replace(plan, history=replace(_HISTORY, journal="0" * 64)),
            replace(plan, before=replace(_BEFORE, compact=digest("foreign"))),
            replace(plan, after=replace(_AFTER, full=digest("foreign"))),
            replace(plan, after=_BEFORE),
        )
    ):
        other = writer.bind(tmp_path / f"wrong-{i}", wrong)
        with pytest.raises(Denied):
            Coordinator(TARGET, other, wrong, writer, scope_pin=other.scope.key)
        assert not other.events
    proof = Reconciliation(*(digest(i) for i in range(8)))
    rebound = replace(plan, recovery=digest(asdict(proof)))
    other = writer.bind(tmp_path / "retry", rebound)
    with pytest.raises(Denied):
        Coordinator(
            TARGET,
            other,
            rebound,
            writer,
            scope_pin=other.scope.key,
            reconciliation=proof,
        )
    assert not other.events and not writer.reads and not writer.writes


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "omitted",
        "lost-ack",
        "generic",
        "replay",
        "session",
        "owner",
        "writable",
        "isolation",
        "replaced",
        "role-drift",
        "old-revision",
        "revoked-after-read",
        "history",
    ],
)
def test_preparation_handoff(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    c = _connection()
    identity = c.exec_driver_sql.return_value.one
    identity.return_value = (*_LOGIN, _BEFORE.revision)
    config = Config()
    config.attributes["connection"] = c
    checked = Mock()
    monkeypatch.setattr(upgrade, "require_installed", checked)
    calls: list[ReviewPreparationWrite] = []

    def stamp(cfg: Config, revision: str) -> None:
        assert cfg is config and revision == _AFTER.revision
        change = cfg.attributes.pop(REVIEW_PREPARATION)
        assert type(change) is ReviewPreparationWrite and not change.used
        assert change.plan.history == _HISTORY
        change.check(c, _BEFORE.revision)
        with pytest.raises(Denied):
            replace(change).consume(c)
        with pytest.raises(Denied):
            change.consume(_connection())
        change.consume(c)
        assert change.used and not auth.review_preparation_checked(change.ticket)
        with pytest.raises(Denied):
            change.consume(c)
        calls.append(change)
        identity.return_value = (*_LOGIN, revision)

    monkeypatch.setattr(command, "upgrade", stamp)

    def write(action: str, ticket: UUID, until: datetime) -> None:
        apply = plan.apply_review_preparation
        if action == "precheck":
            with pytest.raises(Denied):
                apply(config, auth, TARGET, ticket, until)
            assert not auth.review_preparation_bound
        if action != "upgrade" or fault == "omitted":
            return
        with pytest.raises(Denied):
            auth.finish(ticket, Outcome.ACK)
        with pytest.raises(Denied):
            auth.bind_renewal(TARGET, ticket, until)
        with pytest.raises(Denied), auth._followon(TARGET, ticket, until):
            pytest.fail("Renewal may not authorize this installation")
        with pytest.raises(Denied):
            apply(config, auth, TARGET, uuid4(), until)
        with pytest.raises(Denied):
            apply(config, auth, TARGET, ticket, until - timedelta(microseconds=1))
        config.attributes[STANDING_FOLLOWON] = None
        with pytest.raises(Denied):
            apply(config, auth, TARGET, ticket, until)
        del config.attributes[STANDING_FOLLOWON]
        c.exec_driver_sql.assert_not_called()
        apply(config, auth, TARGET, ticket, until)
        checked.assert_called_once_with(c, _HISTORY, until)
        assert auth.review_preparation_checked(ticket)
        with pytest.raises(Denied):
            apply(config, auth, TARGET, ticket, until)
        with pytest.raises(Denied):
            calls[0].check(c, _AFTER.revision)

    verified = Mock()
    monkeypatch.setattr(upgrade, "verify_readback", verified)
    proofs: list[str] = []
    cuts = ("conservation", "readiness", "final")

    class OwnerWriter(_Writer):
        async def observe(self, role: Role, until: datetime) -> Observation:
            row = await super().observe(role, until)
            ticket, step = auth.in_flight(TARGET, role, until)
            if step not in cuts:
                return row
            assert role is Role.OWNER
            with pytest.raises(Denied):
                auth.finish(ticket, Outcome.OK)
            if fault == "generic":
                return row
            reader = _connection()
            owner = TARGET.migration if fault == "owner" else TARGET.owner
            level = "read committed" if fault == "isolation" else "repeatable read"
            mode = "off" if fault == "writable" else "on"
            pid = 100 if fault == "session" else 100 + cuts.index(step)
            version = _BEFORE if fault == "old-revision" else _AFTER
            login = (TARGET.database, owner, True, level, mode, pid, version.revision)
            one = reader.exec_driver_sql.return_value.one
            one.return_value = login
            if fault == "role-drift":
                one.side_effect = [login, (*login[:2], False, *login[3:])]
            if fault == "replaced":
                verified.side_effect = lambda *_: setattr(
                    reader.get_transaction, "return_value", object()
                )
            if fault == "history":
                verified.side_effect = Denied
            check = plan.confirm_review_preparation
            with pytest.raises(Denied):
                check(reader, auth, TARGET, until - timedelta(microseconds=1))
            with pytest.raises(Denied):
                check(reader, auth, replace(TARGET, branch="br-other"), until)
            reader.exec_driver_sql.assert_not_called()
            try:
                proof = check(reader, auth, TARGET, until)
            finally:
                with pytest.raises(Denied):
                    check(_connection(), auth, TARGET, until)
            verified.assert_called_with(reader, _HISTORY, until, step)
            assert one.call_count == 2
            assert proof not in proofs
            proofs.append(proof)
            if fault == "replay":
                proof = proofs[0]
            if fault == "revoked-after-read":
                auth.revoke()
            return ReviewPreparationObservation(**vars(row), preparation_proof=proof)

        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            return await super().change(action, ticket, previous, until)

    writer = OwnerWriter(write, "upgrade" if fault == "lost-ack" else "")
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "review", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    if fault == "none":
        assert asyncio.run(run.run()).connections == 10
        assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
        assert len(proofs) == verified.call_count == 3
        assert [
            e.action
            for e in auth.events
            if e.action in cuts and e.outcome is Outcome.OK
        ] == list(cuts)
    elif fault in ("omitted", "lost-ack"):
        with pytest.raises(Denied):
            asyncio.run(run.run())
        verified.assert_not_called()
        assert run.uncertain == "upgrade"
        assert writer.writes == ["pause", "suspend", "upgrade"]
        assert auth.events[-1].action == "reconcile"
        assert auth.events[-1].role is Role.OWNER
        assert auth.events[-1].outcome is Outcome.OK
    else:
        with pytest.raises(Denied):
            asyncio.run(run.run())
        step = "readiness" if fault in ("session", "replay") else "conservation"
        assert run.uncertain is None
        assert auth.events[-1].action == step
        assert auth.events[-1].outcome is Outcome.DENIED
        assert writer.writes == ["pause", "suspend", "upgrade"] + (
            ["resume"] if step == "readiness" else []
        )
        assert verified.call_count == {
            "session": 1,
            "replay": 2,
            "replaced": 1,
            "role-drift": 1,
            "revoked-after-read": 1,
            "history": 1,
        }.get(fault, 0)
    completed = [e.outcome for e in auth.events if e.action == "upgrade" and e.outcome]
    lost = fault in ("omitted", "lost-ack")
    assert completed == [Outcome.UNKNOWN if lost else Outcome.ACK]
    assert len(calls) == checked.call_count == int(fault != "omitted")
    assert auth.review_preparation_bound == (fault != "omitted")
    assert auth.revoked and not auth.followon_bound and not auth.renewal_bound
    assert config.attributes == {"connection": c}
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
    # The same target and revision remain claimed across fresh sessions.
    retry = Transition()
    other_plan = _plan(retry)
    other = retry.bind(tmp_path / "next", other_plan)
    again = Coordinator(TARGET, other, other_plan, retry, scope_pin=other.scope.key)
    with pytest.raises(Denied):
        asyncio.run(again.run())
    assert other.events[-1].action == "controls" and not retry.writes


@pytest.mark.parametrize(
    "fault",
    [
        "role",
        "transaction",
        "not-consumed",
        "wrong-stamp",
        "changed-history",
        "bare-ticket",
        "revoked",
    ],
)
def test_failed_installation_never_rearms(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    writer = Transition()
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "review", plan)
    Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    until = auth.scope.valid_until
    for step, role in auth.upgrade_roles.items():
        if step == "pause":
            auth.claim_upgrade(TARGET, _AFTER.revision)
        ticket = auth.issue(TARGET, role, Purpose.MIGRATE, until, step)
        if step == "upgrade":
            break
        auth.finish(ticket, Outcome.ACK if step in ("pause", "suspend") else Outcome.OK)
    else:
        pytest.fail("Missing upgrade ticket")

    c = _connection()
    config = Config()
    config.attributes["connection"] = c
    identity = c.exec_driver_sql.return_value.one
    identity.return_value = (*_LOGIN, _BEFORE.revision)
    if fault == "role":
        identity.return_value = (TARGET.database, TARGET.owner, True, _BEFORE.revision)
    checked = Mock(side_effect=ValueError("changed evidence"))
    monkeypatch.setattr(upgrade, "require_installed", checked)
    calls: list[str] = []

    def stamp(cfg: Config, revision: str) -> None:
        change = cfg.attributes.pop(REVIEW_PREPARATION)
        calls.append(revision)
        change.check(c, _BEFORE.revision)
        if fault == "transaction":
            c.get_transaction.return_value = object()
        if fault == "revoked":
            auth.revoke()
        if fault != "not-consumed":
            change.consume(c)
        if fault != "wrong-stamp":
            identity.return_value = (*_LOGIN, revision)

    monkeypatch.setattr(command, "upgrade", stamp)
    apply = plan.apply_review_preparation
    if fault == "bare-ticket":
        change = ReviewPreparationWrite(
            plan, auth, TARGET, ticket, until, c, c.get_transaction()
        )
        with pytest.raises(Denied), auth._review_preparation(change):
            change.consume(c)
        assert change.used
        checked.assert_not_called()
    elif fault == "changed-history":
        with pytest.raises(ValueError, match="^changed evidence$"):
            apply(config, auth, TARGET, ticket, until)
        checked.assert_called_once_with(c, _HISTORY, until)
    else:
        with pytest.raises(Denied):
            apply(config, auth, TARGET, ticket, until)
        checked.assert_not_called()
    with pytest.raises(Denied):
        auth.finish(ticket, Outcome.ACK)
    with pytest.raises(Denied):
        apply(config, auth, TARGET, ticket, until)
    assert calls == ([] if fault in ("role", "bare-ticket") else [_AFTER.revision])
    assert config.attributes == {"connection": c}
    assert auth.review_preparation_bound and not auth.review_preparation_checked(ticket)
    auth.finish(ticket, Outcome.UNKNOWN)
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
