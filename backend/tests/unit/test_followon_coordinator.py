"""SC174 Coordinator handoff with synthetic clocks, catalogs and connections."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import pytest
import test_standing_extension as extension
import test_standing_intake as intake
from alembic.config import Config
from test_database_plan import TARGET, hosted
from test_panel_retirement import AFTER as BEFORE
from test_standing_followon import _decision, _record
from test_standing_upgrade import _connection, _Writer

from alembic import command
from game_market_intel.storage.postgresql import standing_followon_catalog as sc174
from game_market_intel.storage.postgresql import standing_followon_upgrade as upgrade
from tools import database_standing_followon as installer
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_migration import (
    STANDING_FOLLOWON,
    Catalog,
    Coordinator,
    StandingFollowOnUpgrade,
    StandingFollowOnWrite,
    adapter_pin,
)
from tools.database_plan import digest

_AFTER = Catalog(
    sc174.REVISION,
    sc174.CONTRACT,
    sc174.FULL_SHA256,
    sc174.COMPACT_SHA256,
    digest("standing successor privileges"),
)
_CUTS = ("conservation", "readiness", "final")
_WRITES = ["pause", "suspend", "upgrade", "resume", "restore"]


@pytest.mark.parametrize("old_second", [False, True])
@pytest.mark.parametrize("visible", [False, None, True])
def test_readback_stays_on_independent_login(
    monkeypatch: pytest.MonkeyPatch, old_second: bool, visible: bool | None
) -> None:
    plan = _decision(old_second=old_second)
    row = _record(plan)
    c = _connection()
    c.execute.return_value.scalar_one.return_value = visible
    predecessor, fetch = Mock(), Mock(return_value=row)
    monkeypatch.setattr(installer, "_predecessor", predecessor)
    monkeypatch.setattr(installer, "_fetch", fetch)

    def clock(statement: str) -> Mock:
        # The independent audit login has no membership in the writer roles.
        assert statement == "SELECT clock_timestamp()"
        result = Mock()
        result.scalar_one.return_value = row.recorded + timedelta(seconds=1)
        return result

    c.exec_driver_sql.side_effect = clock
    if visible is True:
        assert installer.readback(c, plan, reviewed=plan.evidence) == row
        predecessor.assert_called_once_with(c, plan)
        fetch.assert_called_once_with(c, plan, plan.evidence)
    else:
        with pytest.raises(Denied):
            installer.readback(c, plan, reviewed=plan.evidence)
        predecessor.assert_not_called()
        fetch.assert_not_called()
        c.exec_driver_sql.assert_not_called()
    c.execute.assert_called_once()
    query, params = c.execute.call_args.args
    assert query is installer._AUDIT
    tables = set(params["tables"])
    assert len(tables) == params["expected"] == (16 if old_second else 13)
    assert {"provider_followons", "provider_decision_stops"} <= tables
    assert ("provider_tasks" in tables) == old_second
    c.commit.assert_not_called()
    c.rollback.assert_not_called()


@pytest.mark.parametrize(
    ("fault", "old_second", "reads", "accepted"),
    [
        ("", False, 3, 3),
        ("", True, 3, 3),
        ("conservation", False, 1, 0),
        ("readiness", False, 2, 1),
        ("final", True, 3, 2),
        ("replay", True, 2, 2),
    ],
)
def test_followon_owner_handoff(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    old_second: bool,
    reads: int,
    accepted: int,
) -> None:
    # Shift the synthetic inputs before issuance, never the authority clock.
    now = datetime.now(UTC)
    origin = now - timedelta(days=10)
    monkeypatch.setattr(intake, "NOW", origin)
    monkeypatch.setattr(extension, "NOW", origin)
    monkeypatch.setattr(extension, "_LATER", origin + timedelta(days=3))
    grant = _decision(old_second=old_second)
    row = _record(grant)
    drift = replace(row, recorded=row.recorded + timedelta(microseconds=1))
    assert row.previous_until < now < row.until_at
    grant.readback(row, now)
    grant.readback(drift, now)  # Independently valid, inconsistent across cuts.
    history = upgrade.History(
        digest("sources"),
        digest("risks"),
        row.original,
        row.predecessor,
        row.decision,
        row.evidence,
    )

    c = _connection()
    migration = (TARGET.database, TARGET.migration, True)
    c.exec_driver_sql.return_value.one.return_value = (*migration, BEFORE.revision)
    config = Config()
    config.attributes["connection"] = c
    appended, checked, reader = Mock(), Mock(), Mock()
    monkeypatch.setattr(installer, "install", appended)
    monkeypatch.setattr(upgrade, "require_installed", checked)
    monkeypatch.setattr(installer, "readback", reader)

    def stamp(cfg: Config, revision: str) -> None:
        assert cfg is config and revision == _AFTER.revision
        change = cfg.attributes.pop(STANDING_FOLLOWON)
        assert type(change) is StandingFollowOnWrite
        change.append(c)
        with pytest.raises(Denied):
            change.append(c)
        c.exec_driver_sql.return_value.one.return_value = (*migration, revision)

    monkeypatch.setattr(command, "upgrade", stamp)

    def write(action: str, ticket: UUID, until: datetime) -> None:
        if action == "upgrade":
            plan.apply_followon(
                config, auth, TARGET, ticket, until, grant, grant.previous
            )
            checked.assert_called_once_with(c, history, until)
            with pytest.raises(Denied):
                auth.followon_record(TARGET, until, grant, digest("not Owner"))

    writer = _Writer(write)
    base = hosted(BEFORE, _AFTER, adapter_pin(writer))
    plan = StandingFollowOnUpgrade(**vars(base), history=history)
    auth = writer.bind(tmp_path / "followon.jsonl", plan)
    proofs: dict[UUID, tuple[str, datetime, str]] = {}
    closed: list[str] = []
    rejected: list[str] = []
    finish = auth.finish

    def close(ticket: UUID, outcome: Outcome) -> None:
        finish(ticket, outcome)
        if ticket in proofs:
            step, until, proof = proofs[ticket]
            assert not auth.revoked
            assert not auth.observed_renewal(ticket, step, grant.evidence, proof)
            with pytest.raises(Denied):
                auth.followon_record(TARGET, until, grant, proof)
            closed.append(step)

    monkeypatch.setattr(auth, "finish", close)

    def owner(step: str, until: datetime) -> str:
        ticket, current = auth.in_flight(TARGET, Role.OWNER, until)
        assert current == step == _CUTS[len(proofs)]
        other = digest("wrong proof")
        previous = next(iter(proofs.values()))[2] if proofs else other
        take = auth.followon_record
        with pytest.raises(Denied):
            take(TARGET, until, grant, previous)
        observer = _connection()
        sql = observer.exec_driver_sql.return_value
        sql.one.return_value = (TARGET.database, TARGET.owner, True, _AFTER.revision)
        sql.scalar_one.side_effect = ("on", True)
        reader.return_value = replace(row)
        if step == fault:
            reader.return_value = (
                replace(row, evidence=other) if step == "conservation" else drift
            )
            with pytest.raises(Denied) as caught:
                plan.confirm_followon(observer, auth, TARGET, until, grant)
            reader.assert_called_with(observer, grant, reviewed=grant.evidence)
            with pytest.raises(Denied):
                take(TARGET, until, grant, previous)
            rejected.append(step)
            raise caught.value
        proof = plan.confirm_followon(observer, auth, TARGET, until, grant)
        reader.assert_called_with(observer, grant, reviewed=grant.evidence)
        with pytest.raises(Denied):
            take(TARGET, until, grant, previous)
        with pytest.raises(Denied):
            take(TARGET, until, replace(grant, authority=other), proof)
        with pytest.raises(Denied):
            take(replace(TARGET, branch="br-other"), until, grant, proof)
        with pytest.raises(Denied):
            take(TARGET, until - timedelta(microseconds=1), grant, proof)
        assert take(TARGET, until, grant, proof) == row
        with pytest.raises(Denied):
            plan.confirm_followon(observer, auth, TARGET, until, grant)
        proofs[ticket] = (step, until, proof)
        return previous if fault == "replay" and step == "readiness" else proof

    writer.confirm = owner
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    if fault:
        with pytest.raises(Denied):
            asyncio.run(run.run())
        assert auth.events[-1].action == _CUTS[reads - 1]
        assert auth.events[-1].outcome is Outcome.DENIED
    else:
        assert asyncio.run(run.run()).connections == 10
    assert rejected == ([fault] if fault in _CUTS else [])
    assert closed == list(_CUTS[:accepted])
    assert len({item[2] for item in proofs.values()}) == accepted
    assert reader.call_count == reads
    assert writer.writes == _WRITES[: reads + 2]
    assert auth.revoked and auth.followon_bound and not auth.renewal_bound
    appended.assert_called_once_with(
        c, grant, reviewed=grant.evidence, previous=grant.previous
    )
    c.commit.assert_not_called()
