"""Reconcile an unsent, closed reservation through its original login only."""

from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4, uuid5

import pytest

from game_market_intel.api import bff_study_config as cfg
from game_market_intel.api import render_entry
from game_market_intel.api.bff_study_host import REVISIT_PROFILE, configured_host
from game_market_intel.api.bff_study_release import Clearance, Reconciliation
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.services.experiment_control import Command
from game_market_intel.storage.postgresql.evaluation_store import Scope

if TYPE_CHECKING:
    from test_render_entry import render_inputs
else:
    from tests.unit.test_render_entry import render_inputs

NOW = datetime(2026, 12, 21, tzinfo=UTC)


def grant() -> Clearance:
    return Clearance(
        version="withdrawn-unsent-fourth-v1",
        owner=uuid4(),
        trial=uuid4(),
        study=uuid4(),
        ticket=uuid4(),
        binding="1" * 64,
        seal="2" * 64,
        issuer="a" * 40,
        execution="b" * 40,
        anchor="3" * 64,
        inventory="4" * 64,
        request="5" * 64,
        held=charges()[3],
        withdrawal="6" * 64,
        audit="7" * 64,
        authorization="8" * 64,
        security="9" * 64,
        compatibility="a" * 64,
        observed=NOW,
        until=NOW + timedelta(minutes=30),
    )


def release(g: Clearance) -> Command:
    return Command(
        experiment="controlled-pair-v1",
        action="release",
        registration=g.seal,
        ticket=g.ticket,
        expected=g.key,
    )


def test_closed_only_startup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    g = grant()
    case = {
        cfg.CLEARANCE: g.model_dump_json(),
        cfg.PIN: g.key,
        cfg.RELEASE: g.execution,
    }
    create = Mock()
    monkeypatch.setattr(render_entry, "create_protected_web_app", create)
    render_entry.prepare_render_app(render_inputs(tmp_path) | case)
    snapshot = create.call_args.args[0]
    setup = cfg.Deployment.load(snapshot)
    env = dict(snapshot)
    assert setup and setup.clearance == g and not setup.registration
    for field in case:
        assert cfg.Deployment.load({k: v for k, v in env.items() if k != field}) is None
    for field in (*case, cfg.REGISTRATION, cfg.MANIFEST, cfg.REPAIR):
        assert cfg.Deployment.load(env | {field: "mismatch"}) is None
    keys, client, factory = Mock(), Mock(), Mock()
    for now in (NOW, g.until):
        host = configured_host(
            setup,
            profiles={REVISIT_PROFILE},
            trial=g.trial,
            factory=factory,
            clock=lambda: now,
            keys=keys,
            client=client,
            continuation=None,
        )
        assert isinstance(host, Reconciliation) == (now == NOW)
    assert not keys.mock_calls and not client.mock_calls and not factory.mock_calls


@pytest.mark.parametrize("lost", [False, True])
def test_release_is_single_attempt_with_session_outside_locks(lost: bool) -> None:
    g, tx, auth = grant(), Mock(), Mock()
    factory = Mock(return_value=nullcontext(tx))
    host = Reconciliation(g, g.key, g.execution, g.trial, factory, lambda: NOW)
    session = uuid4()

    def run(cmd: Command) -> dict[str, object]:
        return host.handle(cmd, g.owner, session, auth, lambda: False)

    read = Command(experiment="controlled-pair-v1", action="read", registration=g.seal)
    assert run(read)["cursor"] == g.key
    auth.reset_mock()
    factory.assert_not_called()
    cmd = release(g)
    for wrong in (
        cmd.model_copy(update={"ticket": uuid4()}),
        cmd.model_copy(update={"expected": g.anchor}),
        cmd.model_copy(update={"registration": g.anchor}),
        cmd.model_copy(update={"action": "advance"}),
    ):
        with pytest.raises(PermissionError):
            run(wrong)
    factory.assert_not_called()
    auth.reset_mock()
    tx.evaluation.apply.return_value = g.anchor

    def commit() -> None:
        auth.assert_called_once_with()
        if lost:
            raise TimeoutError

    tx.commit.side_effect = commit
    if lost:
        with pytest.raises(TimeoutError):
            run(cmd)
    else:
        assert run(cmd) == {"status": "released"}
        assert auth.call_count == 2
    for duplicate in (read, cmd):
        with pytest.raises(PermissionError):
            run(duplicate)
    factory.assert_called_once_with(g.owner)
    tx.evaluation.apply.assert_called_once_with(
        Scope(g.owner, g.study, g.seal, g.issuer),
        "release",
        (g.ticket, g.binding, uuid5(g.ticket, "control-v1/4"), g.anchor),
    )
    tx.commit.assert_called_once_with()


def test_release_requires_fresh_review_and_rollback_on_mismatch() -> None:
    g, tx = grant(), Mock()
    factory = Mock(return_value=nullcontext(tx))
    for wrong in (
        g.model_copy(update={"until": NOW}),
        g.model_copy(update={"held": g.held + 1}),
        g.model_copy(update={"until": NOW + timedelta(minutes=31)}),
        g.model_copy(update={"compatibility": g.security}),
        g.model_copy(update={"trial": uuid4()}),
        g.model_copy(update={"execution": g.issuer}),
    ):
        host = Reconciliation(
            wrong, wrong.key, g.execution, g.trial, factory, lambda: NOW
        )
        with pytest.raises(PermissionError):
            host.handle(release(wrong), g.owner, uuid4(), Mock(), lambda: False)
    host = Reconciliation(g, g.key, g.execution, g.trial, factory, lambda: NOW)
    with pytest.raises(PermissionError):
        host.handle(release(g), uuid4(), uuid4(), Mock(), lambda: False)
    factory.assert_not_called()
    with pytest.raises(PermissionError):
        host.handle(release(g), g.owner, uuid4(), Mock(), lambda: False)
    tx.commit.assert_not_called()
