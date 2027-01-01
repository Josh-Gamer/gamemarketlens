"""SC189 migration controls with synthetic tickets, connections and catalog checks."""

import asyncio
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
import test_standing_expired_control as prior
from alembic.config import Config
from test_database_plan import TARGET, Transition, hosted
from test_standing_upgrade import _connection

from alembic import command
from game_market_intel.storage.postgresql import standing_replacement_catalog as catalog
from game_market_intel.storage.postgresql import standing_replacement_upgrade as upgrade
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    STANDING_EXPIRED,
    STANDING_REPLACEMENT,
    Catalog,
    Coordinator,
    Observation,
    StandingExpiredObservation,
    StandingExpiredUpgrade,
    StandingReplacementObservation,
    StandingReplacementUpgrade,
    StandingReplacementWrite,
    adapter_pin,
)
from tools.database_plan import digest

_AFTER = Catalog(
    catalog.REVISION,
    catalog.CONTRACT,
    catalog.FULL_SHA256,
    catalog.COMPACT_SHA256,
    digest("standing replacement access"),
)
_DISABLED = replace(
    _AFTER, full=catalog.DISABLED.full, compact=catalog.DISABLED.compact
)


def _plan(writer: Transition) -> StandingReplacementUpgrade:
    lab = hosted(prior._LAB_AFTER, _DISABLED, adapter_pin(writer))
    return StandingReplacementUpgrade(
        **vars(replace(lab, before=prior._AFTER, after=_AFTER)), history=prior._HISTORY
    )


def test_only_sc188_can_install_replacement(tmp_path: Path) -> None:
    writer = Transition()
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "valid", plan)
    assert plan.before.revision == "r6ex0219"
    assert plan.after.contract == "gml-security-v189-standing-replacement"
    assert auth.scope.successor == plan.after.revision == "r6rp0220"
    assert STANDING_REPLACEMENT == "gmi_standing_replacement"
    plan.validate(auth)
    drift = replace(plan.history, continuity=digest("changed stopped history"))
    with pytest.raises(Denied):
        replace(plan, history=drift).validate(auth)
    old = prior._plan(writer)
    for i, wrong in enumerate(
        (
            StandingExpiredUpgrade(**vars(plan)),
            replace(plan, before=old.before),
            replace(plan, before=prior._LAB_AFTER),
            replace(plan, after=_DISABLED),
            replace(plan, lifecycle=old.lifecycle),
            replace(plan, compatibility=old.compatibility),
        )
    ):
        other = writer.bind(tmp_path / f"wrong-{i}", wrong)
        with pytest.raises(Denied):
            Coordinator(TARGET, other, wrong, writer, scope_pin=other.scope.key)
        assert not other.events
    assert not writer.reads and not writer.writes


@pytest.mark.parametrize(
    "fault", ["none", "revoked", "lost_ack", "old", "stale", "session"]
)
def test_single_install_and_owner_readback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    conn = _connection()
    login = TARGET.database, TARGET.migration, True
    identity = conn.exec_driver_sql.return_value.one
    identity.return_value = (*login, prior._AFTER.revision)
    cfg = Config()
    cfg.attributes["connection"] = conn
    installed, verified = Mock(), Mock()
    monkeypatch.setattr(upgrade, "require_installed", installed)
    monkeypatch.setattr(upgrade, "verify_readback", verified)
    proofs: list[str] = []

    def stamp(config: Config, revision: str) -> None:
        assert config is cfg and revision == _AFTER.revision
        change = config.attributes.pop(STANDING_REPLACEMENT)
        assert type(change) is StandingReplacementWrite and change.plan is plan
        with pytest.raises(Denied):
            change.consume(_connection())
        change.consume(conn)
        with pytest.raises(Denied):
            change.consume(conn)
        identity.return_value = (*login, revision)

    monkeypatch.setattr(command, "upgrade", stamp)

    class Writer(Transition):
        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            if action == "upgrade":
                apply = plan.apply_standing_replacement
                with pytest.raises(Denied):
                    auth.finish(ticket, Outcome.ACK)
                with pytest.raises(Denied):
                    apply(cfg, auth, TARGET, uuid4(), until)
                cfg.attributes[STANDING_EXPIRED] = None
                with pytest.raises(Denied):
                    apply(cfg, auth, TARGET, ticket, until)
                del cfg.attributes[STANDING_EXPIRED]
                conn.exec_driver_sql.assert_not_called()
                if fault == "revoked":
                    auth.revoke()
                apply(cfg, auth, TARGET, ticket, until)
                installed.assert_called_once_with(conn, prior._HISTORY, until)
                assert auth.standing_replacement_checked(ticket)
                with pytest.raises(Denied):
                    apply(cfg, auth, TARGET, ticket, until)
            return await super().change(action, ticket, previous, until)

        async def observe(self, role: Role, until: datetime) -> Observation:
            row = await super().observe(role, until)
            ticket, step = auth.in_flight(TARGET, role, until)
            if step not in ("conservation", "readiness", "final"):
                return row
            assert role is Role.OWNER
            reader = _connection()
            reader.exec_driver_sql.return_value.one.return_value = (
                TARGET.database,
                TARGET.owner,
                True,
                "repeatable read",
                "on",
                80 if fault == "session" else 80 + len(proofs),
                _AFTER.revision,
            )
            with pytest.raises(Denied):
                auth.finish(ticket, Outcome.OK)
            proof = plan.confirm_standing_replacement(reader, auth, TARGET, until)
            verified.assert_called_with(reader, prior._HISTORY, until, step)
            with pytest.raises(Denied):
                plan.confirm_standing_replacement(reader, auth, TARGET, until)
            assert proof not in proofs
            proofs.append(proof)
            if fault == "old":
                return StandingExpiredObservation(
                    **vars(row), standing_expired_proof=proof
                )
            return StandingReplacementObservation(
                **vars(row),
                standing_replacement_proof=proofs[0] if fault == "stale" else proof,
            )

    writer = Writer("upgrade" if fault == "lost_ack" else "")
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "first", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    if fault == "none":
        assert asyncio.run(run.run()).connections == 10
        assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
        assert verified.call_count == len(proofs) == 3
    else:
        with pytest.raises(Denied):
            asyncio.run(run.run())
        if fault == "revoked":
            assert not auth.standing_replacement_bound
            conn.exec_driver_sql.assert_not_called()
            verified.assert_not_called()
        elif fault == "lost_ack":
            assert run.uncertain == "upgrade"
            assert auth.events[-1].action == "reconcile"
            assert auth.events[-1].outcome is Outcome.OK
            verified.assert_not_called()
        else:
            step = "conservation" if fault == "old" else "readiness"
            assert auth.events[-1].action == step
            assert auth.events[-1].outcome is Outcome.DENIED
    assert auth.revoked and not auth.standing_expired_bound
    attempts = 0 if fault == "revoked" else 1
    assert installed.call_count == writer.writes.count("upgrade") == attempts
    assert cfg.attributes == {"connection": conn}
    retry = Transition()
    again = _plan(retry)
    other = retry.bind(tmp_path / "again", again)
    next_run = Coordinator(TARGET, other, again, retry, scope_pin=other.scope.key)
    with pytest.raises(Denied):
        asyncio.run(next_run.run())
    assert other.events[-1].action == "controls" and not retry.writes
