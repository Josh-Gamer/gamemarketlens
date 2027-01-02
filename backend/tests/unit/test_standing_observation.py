"""Offline journal continuity and closed observation failure receipts."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from game_market_intel.api.bff_tenth_wait import CONTINUATION_CYCLES
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools.standing_inventory import Inventory, Unobserved
from tools.standing_observation import Failure, Mark, Timer, reporting, validated
from tools.standing_render import Plan, Reader

if TYPE_CHECKING:
    from test_standing_inventory import JOB, KEY, NOW, OBSERVED, T, provision
else:
    from tests.unit.test_standing_inventory import JOB, KEY, NOW, OBSERVED, T, provision


NEXT = replace(OBSERVED, cycle=CONTINUATION_CYCLES.start)


def continuation(path: Path) -> tuple[Inventory, MagicMock]:
    witness = MagicMock()
    journal = replace(provision(path), retained=witness)
    seal = digest("continuation")
    (path / "authority").write_bytes(seal.encode())
    witness.verify.return_value = (seal, 1)
    return journal, witness


def test_permanent_hold_counts_once_without_relabeling(tmp_path: Path) -> None:
    journal, witness = continuation(tmp_path)
    assert journal.debits() == 0
    assert journal.charged_pairs() == 1
    assert journal.recorded(NEXT, "name", JOB, "before") is None
    previous = tuple(
        replace(
            T,
            cycle=n,
            scope=digest(["scope", n]),
            boot=digest(["boot", n]),
            start=T.start - timedelta(seconds=NEXT.cycle - n),
            created=T.start - timedelta(minutes=5),
        )
        for n in range(2, NEXT.cycle)
    )
    assert (
        journal.preflight(
            NEXT,
            NOW,
            previous=previous[-1],
            verified=(),
            planned=4,
            second=previous[0],
            third=previous[1],
            fourth=previous[2],
            fifth=previous[3],
            sixth=previous[4],
            seventh=previous[5],
            eighth=previous[6],
            ninth=previous[7],
            tenth=previous[8],
            tail=previous[9:-1],
        )
        == 66
    )
    for index in range(16):
        key = digest(["request", index])
        assert journal.sample(NEXT, "name", key, "before").sequence == index * 2 + 1
        assert journal.sample(NEXT, "name", key, "after").sequence == index * 2 + 2
    assert journal.sample(NEXT, "name", JOB, "before").sequence == 33
    assert journal.debits() == 33 and journal.charged_pairs() == 34
    with pytest.raises(Unobserved):
        journal.sample(NEXT, "name", JOB, "after")
    assert not (tmp_path / "34.start").exists()
    assert len(list(tmp_path.iterdir())) == 1 + 33 * 3
    witness.verify.assert_called_with(tmp_path, T.decision, T.service)


def test_no_crossing_segments_before_claim(tmp_path: Path) -> None:
    journal, _ = continuation(tmp_path)
    with pytest.raises(Unobserved):
        journal.sample(T, "name", JOB, "before")
    assert not (tmp_path / "1.start").exists()
    journal = replace(journal, retained=None)
    (tmp_path / "authority").write_bytes(
        journal.identity(T.decision, T.service).encode()
    )
    with pytest.raises(Unobserved):
        journal.sample(NEXT, "name", JOB, "before")
    assert not (tmp_path / "1.start").exists()


@pytest.mark.parametrize("fault", ["omit", "root", "old", "zero", "bool", "extra"])
def test_continuation_requires_exact_hold(tmp_path: Path, fault: str) -> None:
    journal, witness = continuation(tmp_path)
    seal = witness.verify.return_value[0]
    if fault == "omit":
        journal = replace(journal, retained=None)
    elif fault == "extra":
        (tmp_path / "1.start").write_bytes(b"")
    elif fault == "old":
        original = journal.identity(T.decision, T.service)
        witness.verify.return_value = original, 1
        (tmp_path / "authority").write_bytes(original.encode())
    elif fault == "root":
        witness.verify.return_value = digest("wrong"), 1
    else:
        witness.verify.return_value = seal, True if fault == "bool" else 0
    with pytest.raises(Unobserved):
        journal.debits()
    with pytest.raises(Unobserved):
        journal.sample(NEXT, "name", JOB, "before")
    assert not (tmp_path / "1.done").exists()


def test_first_error_survives_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 10.0
    monkeypatch.setattr("tools.standing_observation.monotonic", lambda: now)
    marks: list[Mark] = []
    timer = Timer(now, 30, now)
    with reporting(marks.append):
        timer.step("connect", "deploy")
        timer.restrict("send", 14)
        timer.restrict("target", 15)
        now = 14
        with pytest.raises(TimeoutError):
            timer.remaining()
        timer.finish(TimeoutError("private"))
        stopped = Unobserved.sanitized(BrokenPipeError("private"), timer)
        assert stopped.observation == Failure("deploy", "connect", "send")
        assert marks[-1] == Mark(
            "deploy", "connect", "send", 4000000, 4000000, 0, False, True
        )
        assert len(marks) == 2
    assert validated(Failure("deploy", "connect", "private")) is None
    assert not stopped.args and stopped.__context__ is None


def test_turn_and_authority_have_distinct_causes(tmp_path: Path) -> None:
    provision(tmp_path)
    plan = Plan(T, tmp_path, JOB, lambda *_: True, lambda: NOW)
    approved = MagicMock(return_value=True)
    reader = Reader(plan, KEY, approved, lambda: NOW)
    approved.return_value = False
    assert not reader.current("name", JOB, "before")
    with pytest.raises(Unobserved) as denied:
        reader.require_current("name", JOB, "before")
    assert denied.value.observation == Failure("pair", "authority", "approval")
    approved.return_value = True
    with pytest.raises(Unobserved) as late:
        reader.sample("name", JOB, "before", start_before=NOW - timedelta(seconds=1))
    assert late.value.observation == Failure("pair", "claim", "turn_clock")
    assert not (tmp_path / "1.start").exists()
    with pytest.raises(Unobserved) as closed:
        reader.require_current("name", JOB, "before")
    assert closed.value.observation == Failure("pair", "authority", "closed")
