"""SC182 upgrade and three distinct readbacks using synthetic roles and history."""

import asyncio
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import pytest
import test_review_preparation_coordinator as preparation
import test_standing_reentry_control as prior
from alembic.config import Config
from test_database_plan import TARGET, Transition, hosted
from test_standing_upgrade import _connection, _Writer

from alembic import command
from game_market_intel.storage.postgresql import standing_return_catalog as catalog
from game_market_intel.storage.postgresql import standing_return_upgrade as upgrade
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    STANDING_REENTRY,
    STANDING_RETURN,
    Catalog,
    Coordinator,
    Observation,
    StandingReentryObservation,
    StandingReentryUpgrade,
    StandingReturnObservation,
    StandingReturnUpgrade,
    StandingReturnWrite,
    adapter_pin,
)
from tools.database_plan import digest
from tools.database_reconciliation import Reconciliation

_AFTER = Catalog(
    catalog.REVISION,
    catalog.CONTRACT,
    catalog.FULL_SHA256,
    catalog.COMPACT_SHA256,
    digest("standing return access"),
)


def _plan(writer: Transition) -> StandingReturnUpgrade:
    base = hosted(prior._AFTER, _AFTER, adapter_pin(writer))
    return StandingReturnUpgrade(**vars(base), history=preparation._HISTORY)


def test_return_only_from_pinned_reentry(tmp_path: Path) -> None:
    writer = Transition()
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "ninth", plan)
    assert plan.before.revision == "r6re0212"
    assert plan.after.contract == "gml-security-v182-standing-return"
    assert plan.before.contract == "gml-security-v181-standing-reentry"
    assert auth.scope.successor == plan.after.revision == "r6rt0213"
    assert STANDING_RETURN == "gmi_standing_return"
    plan.validate(auth)
    for changed in (
        replace(plan.history, sources=digest("another source")),
        replace(plan.history, journal=digest("another journal")),
        replace(plan.history, followon=digest("another followon")),
    ):
        with pytest.raises(Denied):
            replace(plan, history=changed).validate(auth)
    for i, invalid in enumerate(
        (
            hosted(plan.before, _AFTER, plan.plan),
            StandingReentryUpgrade(**vars(plan)),
            StandingReturnUpgrade(**vars(prior._plan(writer))),
            replace(plan, before=replace(plan.before, compact=digest("wrong"))),
            replace(plan, before=replace(plan.before, full=digest("wrong"))),
            replace(plan, after=replace(_AFTER, compact=digest("wrong"))),
            replace(plan, after=replace(_AFTER, full=digest("wrong"))),
        )
    ):
        other = writer.bind(tmp_path / f"wrong-{i}", invalid)
        with pytest.raises(Denied):
            Coordinator(TARGET, other, invalid, writer, scope_pin=other.scope.key)
        assert not other.events
    proof = Reconciliation(*(digest(i) for i in range(8)))
    retry = replace(plan, recovery=digest(asdict(proof)))
    other = writer.bind(tmp_path / "retry", retry)
    with pytest.raises(Denied):
        Coordinator(
            TARGET,
            other,
            retry,
            writer,
            scope_pin=other.scope.key,
            reconciliation=proof,
        )
    assert not other.events and not writer.writes and not writer.reads


@pytest.mark.parametrize(
    "fault",
    ["none", "unconsumed", "replaced-transaction", "lost-ack", "old-proof", "replay"],
)
def test_ninth_requires_new_write_and_independent_receipts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    c = _connection()
    config = Config()
    config.attributes["connection"] = c
    identity = c.exec_driver_sql.return_value.one
    identity.return_value = (*preparation._LOGIN, prior._AFTER.revision)
    installed, verified = Mock(), Mock()
    monkeypatch.setattr(upgrade, "require_installed", installed)
    monkeypatch.setattr(upgrade, "verify_readback", verified)
    changes: list[StandingReturnWrite] = []
    incomplete = fault in ("unconsumed", "replaced-transaction")

    def stamp(cfg: Config, revision: str) -> None:
        assert revision == _AFTER.revision
        assert STANDING_REENTRY not in cfg.attributes
        change = cfg.attributes.pop(STANDING_RETURN)
        assert type(change) is StandingReturnWrite and change.plan is plan
        if fault != "unconsumed":
            change.consume(c)
            with pytest.raises(Denied):
                change.consume(c)
        if fault == "replaced-transaction":
            c.get_transaction.return_value = object()
        identity.return_value = (*preparation._LOGIN, revision)
        changes.append(change)

    monkeypatch.setattr(command, "upgrade", stamp)

    def handoff(action: str, ticket: UUID, until: datetime) -> None:
        if action != "upgrade":
            return
        apply = plan.apply_standing_return
        for key in (STANDING_REENTRY, STANDING_RETURN):
            config.attributes[key] = object()
            with pytest.raises(Denied):
                apply(config, auth, TARGET, ticket, until)
            del config.attributes[key]
        assert not auth.standing_return_bound and not auth.standing_reentry_bound
        c.exec_driver_sql.assert_not_called()
        with pytest.raises(Denied):
            auth.finish(ticket, Outcome.ACK)
        try:
            apply(config, auth, TARGET, ticket, until)
        except Denied:
            assert incomplete and not auth.standing_return_checked(ticket)
            with pytest.raises(Denied):
                auth.finish(ticket, Outcome.ACK)
            with pytest.raises(Denied):
                apply(config, auth, TARGET, ticket, until)
            raise
        installed.assert_called_once_with(c, preparation._HISTORY, until)
        assert auth.standing_return_checked(ticket)
        assert not auth.standing_reentry_checked(ticket)

    cuts = ("conservation", "readiness", "final")
    proofs: list[str] = []

    class OwnerWriter(_Writer):
        async def observe(self, role: Role, until: datetime) -> Observation:
            row = await super().observe(role, until)
            ticket, step = auth.in_flight(TARGET, role, until)
            if step not in cuts:
                return row
            reader = _connection()
            reader.exec_driver_sql.return_value.one.return_value = (
                TARGET.database,
                TARGET.owner,
                True,
                "repeatable read",
                "on",
                101 + cuts.index(step),
                _AFTER.revision,
            )
            with pytest.raises(Denied):
                auth.finish(ticket, Outcome.OK)
            with pytest.raises(Denied):
                prior._plan(self).confirm_standing_reentry(reader, auth, TARGET, until)
            reader.exec_driver_sql.assert_not_called()
            proof = plan.confirm_standing_return(reader, auth, TARGET, until)
            verified.assert_called_with(reader, preparation._HISTORY, until, step)
            assert auth.observed_standing_return(ticket, step, plan.receipt(), proof)
            assert not auth.observed_standing_return(
                ticket, step, digest("different plan"), proof
            )
            assert not auth.observed_standing_reentry(
                ticket, step, plan.receipt(), proof
            )
            with pytest.raises(Denied):
                plan.confirm_standing_return(reader, auth, TARGET, until)
            proofs.append(proof)
            if fault == "old-proof":
                return StandingReentryObservation(
                    **vars(row), standing_reentry_proof=proof
                )
            if fault == "replay":
                proof = proofs[0]
            return StandingReturnObservation(**vars(row), standing_return_proof=proof)

        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            return await super().change(action, ticket, previous, until)

    writer = OwnerWriter(handoff, "upgrade" if fault == "lost-ack" else "")
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "ninth", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    if fault == "none":
        assert asyncio.run(run.run()).connections == 10
        assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
        assert len(proofs) == 3
    else:
        with pytest.raises(Denied):
            asyncio.run(run.run())
        last = auth.events[-1]
        assert last.role is Role.OWNER
        if incomplete or fault == "lost-ack":
            assert run.uncertain == "upgrade" and not proofs
            assert (last.action, last.outcome) == ("reconcile", Outcome.OK)
            assert run.last_read is not None
            assert run.last_read.catalog == (plan.before if incomplete else _AFTER)
        else:
            expected = 2 if fault == "replay" else 1
            assert len(proofs) == expected and run.uncertain is None
            assert (last.action, last.outcome) == (cuts[expected - 1], Outcome.DENIED)
        expected_writes = ["pause", "suspend"]
        if not incomplete:
            expected_writes.append("upgrade")
        if fault == "replay":
            expected_writes.append("resume")
        assert writer.writes == expected_writes
    assert len(set(proofs)) == verified.call_count == len(proofs)
    assert auth.revoked and auth.standing_return_bound
    assert not auth.review_preparation_bound and not auth.standing_reentry_bound
    assert config.attributes == {"connection": c}
    assert len(changes) == 1 and changes[0].used == (fault != "unconsumed")
    assert installed.call_count == int(not incomplete)
    outcomes = [e.outcome for e in auth.events if e.action == "upgrade" and e.outcome]
    uncertain = incomplete or fault == "lost-ack"
    assert outcomes == [Outcome.UNKNOWN if uncertain else Outcome.ACK]
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
