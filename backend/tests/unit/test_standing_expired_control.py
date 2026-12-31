"""SC188 controller admission and single-use receipts on synthetic connections."""

import asyncio
from dataclasses import asdict, fields, replace
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
import test_review_preparation_coordinator as preparation
import test_standing_successions_control as prior
from alembic.config import Config
from test_database_plan import TARGET, Transition, hosted
from test_standing_upgrade import _connection

from alembic import command
from game_market_intel.storage.postgresql import standing_expired_catalog as catalog
from game_market_intel.storage.postgresql import standing_expired_upgrade as upgrade
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    STANDING_EXPIRED,
    STANDING_SUCCESSIONS,
    Catalog,
    Coordinator,
    Observation,
    StandingExpiredObservation,
    StandingExpiredUpgrade,
    StandingExpiredWrite,
    StandingSuccessionsUpgrade,
    adapter_pin,
)
from tools.database_plan import UPGRADE_ROLES, digest
from tools.database_succession_return import SuccessionReturn

_AFTER = Catalog(
    catalog.REVISION,
    catalog.CONTRACT,
    catalog.FULL_SHA256,
    catalog.COMPACT_SHA256,
    digest("standing expired access"),
)
_LAB_AFTER = replace(
    _AFTER, full=catalog.DISABLED.full, compact=catalog.DISABLED.compact
)
_HISTORY = upgrade.History(
    **asdict(preparation._HISTORY), continuity=digest("independent stopped history")
)


def _plan(writer: Transition) -> StandingExpiredUpgrade:
    lab = hosted(prior._LAB_AFTER, _LAB_AFTER, adapter_pin(writer))
    return StandingExpiredUpgrade(
        **vars(replace(lab, before=prior._AFTER, after=_AFTER)), history=_HISTORY
    )


def test_only_exact_history_catalogs_and_disabled_startups(tmp_path: Path) -> None:
    writer = Transition()
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "expired", plan)
    assert plan.before.revision == "r6su0218"
    assert plan.after.contract == "gml-security-v188-standing-expired"
    assert auth.scope.successor == plan.after.revision == "r6ex0219"
    assert auth.upgrade_roles == UPGRADE_ROLES
    assert STANDING_EXPIRED == "gmi_standing_expired"
    plan.validate(auth)
    drift = replace(_HISTORY, continuity=digest("another history"))
    with pytest.raises(Denied):
        replace(plan, history=drift).validate(auth)
    old = prior._plan(writer)
    for i, wrong in enumerate(
        (
            StandingSuccessionsUpgrade(**vars(plan)),
            StandingExpiredUpgrade(**{**vars(plan), "history": preparation._HISTORY}),
            replace(old, history=_HISTORY),
            replace(plan, before=prior._LAB_AFTER),
            replace(plan, after=_LAB_AFTER),
            replace(plan, lifecycle=old.lifecycle),
            replace(plan, compatibility=old.compatibility),
        )
    ):
        other = writer.bind(tmp_path / f"wrong-{i}", wrong)
        with pytest.raises(Denied):
            Coordinator(TARGET, other, wrong, writer, scope_pin=other.scope.key)
        assert not other.events

    recovery = SuccessionReturn(*(digest(f.name) for f in fields(SuccessionReturn)))
    wrong_plan = replace(plan, recovery=digest(asdict(recovery)))
    other = writer.bind(tmp_path / "prior-return", wrong_plan)
    with pytest.raises(Denied):
        Coordinator(
            TARGET,
            other,
            wrong_plan,
            writer,
            scope_pin=other.scope.key,
            reconciliation=recovery,
        )
    assert not writer.reads and not writer.writes and not other.events


@pytest.mark.parametrize("fault", ["none", "lost_ack", "stale", "missing", "session"])
def test_stamped_once_and_independent_owner_proofs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    connection = _connection()
    identity = connection.exec_driver_sql.return_value.one
    login = TARGET.database, TARGET.migration, True
    identity.return_value = (*login, prior._AFTER.revision)
    config = Config()
    config.attributes["connection"] = connection
    installed = Mock()
    verified = Mock()
    monkeypatch.setattr(upgrade, "require_installed", installed)
    monkeypatch.setattr(upgrade, "verify_readback", verified)
    proofs: list[str] = []
    cuts = ("conservation", "readiness", "final")

    def stamp(cfg: Config, revision: str) -> None:
        assert cfg is config and revision == _AFTER.revision
        change = cfg.attributes.pop(STANDING_EXPIRED)
        assert type(change) is StandingExpiredWrite and change.plan is plan
        with pytest.raises(Denied):
            change.consume(_connection())
        change.consume(connection)
        with pytest.raises(Denied):
            change.consume(connection)
        identity.return_value = (*login, revision)

    monkeypatch.setattr(command, "upgrade", stamp)

    class Writer(Transition):
        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            if action == "upgrade":
                apply = plan.apply_standing_expired
                with pytest.raises(Denied):
                    auth.finish(ticket, Outcome.ACK)
                with pytest.raises(Denied):
                    apply(config, auth, TARGET, uuid4(), until)
                config.attributes[STANDING_SUCCESSIONS] = None
                with pytest.raises(Denied):
                    apply(config, auth, TARGET, ticket, until)
                del config.attributes[STANDING_SUCCESSIONS]
                connection.exec_driver_sql.assert_not_called()
                apply(config, auth, TARGET, ticket, until)
                installed.assert_called_once_with(connection, _HISTORY, until)
                assert auth.standing_expired_checked(ticket)
                with pytest.raises(Denied):
                    apply(config, auth, TARGET, ticket, until)
            return await super().change(action, ticket, previous, until)

        async def observe(self, role: Role, until: datetime) -> Observation:
            row = await super().observe(role, until)
            ticket, step = auth.in_flight(TARGET, role, until)
            if step not in cuts:
                return row
            assert role is Role.OWNER
            with pytest.raises(Denied):
                auth.finish(ticket, Outcome.OK)
            if fault == "missing":
                return row
            reader = _connection()
            pid = 80 if fault == "session" else 80 + cuts.index(step)
            reader.exec_driver_sql.return_value.one.return_value = (
                TARGET.database,
                TARGET.owner,
                True,
                "repeatable read",
                "on",
                pid,
                _AFTER.revision,
            )
            proof = plan.confirm_standing_expired(reader, auth, TARGET, until)
            verified.assert_called_with(reader, _HISTORY, until, step)
            with pytest.raises(Denied):
                plan.confirm_standing_expired(reader, auth, TARGET, until)
            assert proof not in proofs
            proofs.append(proof)
            return StandingExpiredObservation(
                **vars(row),
                standing_expired_proof=proofs[0] if fault == "stale" else proof,
            )

    writer = Writer("upgrade" if fault == "lost_ack" else "")
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "primary", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    if fault == "none":
        assert asyncio.run(run.run()).connections == 10
        assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
        assert len(proofs) == verified.call_count == 3
    else:
        with pytest.raises(Denied):
            asyncio.run(run.run())
        if fault == "lost_ack":
            assert run.uncertain == "upgrade"
            assert auth.events[-1].action == "reconcile"
            assert auth.events[-1].outcome is Outcome.OK
            verified.assert_not_called()
        else:
            step = "conservation" if fault == "missing" else "readiness"
            assert auth.events[-1].action == step
            assert auth.events[-1].outcome is Outcome.DENIED
    assert installed.call_count == writer.writes.count("upgrade") == 1
    assert auth.revoked and not auth.standing_successions_bound
    assert config.attributes == {"connection": connection}
    outcomes = [e.outcome for e in auth.events if e.action == "upgrade" and e.outcome]
    assert outcomes == [Outcome.UNKNOWN if fault == "lost_ack" else Outcome.ACK]

    retry = Transition()
    again = _plan(retry)
    other = retry.bind(tmp_path / "next", again)
    run_again = Coordinator(TARGET, other, again, retry, scope_pin=other.scope.key)
    with pytest.raises(Denied):
        asyncio.run(run_again.run())
    assert other.events[-1].action == "controls" and not retry.writes
