"""The product cannot manufacture an observation or repeat an uncertain write."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_standing_exchange as port
from game_market_intel.api.bff_search_admission import Key
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.cited_catalog import CONTRACT as CITED
from game_market_intel.storage.postgresql.continuation_catalog import (
    CONTRACT as CONTINUATION,
)
from game_market_intel.storage.postgresql.intake_catalog import CONTRACT
from game_market_intel.storage.postgresql.reviewed_catalog import CONTRACT as REVIEWED

INTAKE_VERSIONS = (CONTRACT, CONTINUATION, CITED, REVIEWED)

if TYPE_CHECKING:
    from test_standing_connection import Setup
    from test_standing_result import _response, _rows
else:
    from tests.unit.test_standing_connection import Setup
    from tests.unit.test_standing_result import _response, _rows


def fixture(patch: pytest.MonkeyPatch) -> tuple[Setup, port.Job, MagicMock]:
    s = Setup(patch)
    h = s.db
    s.host.contract = CONTRACT
    key = Key(h.proof, h.adapter.trial, h.adapter.build, h.parent, h.search)
    job = port.Job(
        s.controller,
        key,
        h.proof.session,
        h.now + timedelta(minutes=1),
        lambda: s.running,
    )
    session = MagicMock()
    db = session.return_value.__enter__.return_value
    db.scalar.side_effect = (1, True)
    patch.setattr(port, "Session", session)
    patch.setattr(port, "bind_transaction_authorization", MagicMock())
    return s, job, db


@pytest.mark.parametrize("contract", INTAKE_VERSIONS)
def test_product_projection_once(
    monkeypatch: pytest.MonkeyPatch, contract: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = contract
    result = NameResult(_response(*_rows()))
    with authorization_scope(s.db.proof):
        note = job.submit()
        with pytest.raises(Unconfirmed):
            job.submit()
        note.receive(pin("witness"), result)
        with pytest.raises(Unconfirmed):
            note.receive(pin("witness"), result)
    first, second = db.scalar.call_args_list
    assert first.args[1]["parent"] == second.args[1]["parent"] == s.db.parent
    key = job.request
    assert isinstance(key, Key)
    op = pin(["provider-draw-v1", s.controller.window.pin, str(key.draw)])
    assert second.args[1]["receipt"] == result.proof(op, key.name)
    assert s.db.search.game_name not in repr(db.scalar.call_args_list)


@pytest.mark.parametrize("phase", ["submit", "receive"])
@pytest.mark.parametrize("contract", INTAKE_VERSIONS)
def test_missing_commit_never_replays(
    monkeypatch: pytest.MonkeyPatch, phase: str, contract: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = contract
    with authorization_scope(s.db.proof):
        note = job.submit() if phase == "receive" else None
        db.begin.return_value.__exit__.side_effect = TimeoutError("private")
        for _ in range(2):
            with pytest.raises(Unconfirmed) as failure:
                if note is None:
                    job.submit()
                else:
                    note.receive(pin("witness"), NameResult(_response(*_rows())))
            assert failure.value.__context__ is None
    assert db.scalar.call_count == (1 if phase == "submit" else 2)


@pytest.mark.parametrize(
    "fault", ["account", "session", "expiry", "revoked", "legacy", "echo", "fence"]
)
def test_submit_requires_current_login_and_restrictions(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    s, job, db = fixture(monkeypatch)
    h = s.db
    proof = h.proof
    if fault == "account":
        proof = replace(proof, owner=uuid4())
    elif fault == "session":
        job = replace(job, session=uuid4())
    elif fault == "expiry":
        h.now = job.deadline
    elif fault == "revoked":
        s.running = False
    elif fault == "legacy":
        s.host.contract = h.adapter.contract
    elif fault == "echo":
        h.engine.echo = True
    else:
        monkeypatch.setattr(igdb_maintenance, "issuance", MagicMock())
    with authorization_scope(proof), pytest.raises(Unconfirmed):
        job.submit()
    db.scalar.assert_not_called()
