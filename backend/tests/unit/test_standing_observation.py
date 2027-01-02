"""Offline journal continuity and closed observation failure receipts."""

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from game_market_intel.api.bff_tenth_wait import CONTINUATION_CYCLES
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools.standing_inventory import Inventory, Lane, Phase, Unobserved
from tools.standing_observation import (
    Failure,
    Mark,
    Timer,
    reporting,
    restrict_read,
    validated,
)
from tools.standing_read_budget import PROTECTION, WRITE_MARGIN
from tools.standing_render import Plan, Reader

if TYPE_CHECKING:
    from test_standing_inventory import JOB, KEY, NOW, OBSERVED, T, payload, provision
else:
    from tests.unit.test_standing_inventory import (
        JOB,
        KEY,
        NOW,
        OBSERVED,
        T,
        payload,
        provision,
    )


NEXT = replace(OBSERVED, cycle=CONTINUATION_CYCLES.start)


def continuation(path: Path) -> tuple[Inventory, MagicMock]:
    witness = MagicMock()
    journal = replace(provision(path), retained=witness)
    seal = digest("continuation")
    (path / "authority").write_bytes(seal.encode())
    witness.verify.return_value = (seal, 1)
    return journal, witness


def test_multiple_holds_require_exact_order_and_one_witness(tmp_path: Path) -> None:
    from tools.database_diagnostics import Denied
    from tools.standing_enrolment import Admission

    journal, witness = continuation(tmp_path)
    first, second = NEXT.cycle - 1, NEXT.cycle
    witness.held_cycles = (first, second)
    seal = witness.verify.return_value[0]
    witness.verify.return_value = seal, 2
    prior, previous = MagicMock(), MagicMock()
    prior.retained = previous.retained = witness
    prior.monitor.watch.binding.cycle = first
    previous.monitor.watch.binding.cycle = second
    binding = MagicMock(cycle=second + 1)
    admission = Admission(
        MagicMock(), MagicMock(), binding, NEXT, previous, prior_tail=(prior,)
    )
    assert admission.retained_pair() is witness
    assert journal.debits() == 0 and journal.charged_pairs() == 2
    with pytest.raises(Unobserved):
        journal.sample(NEXT, "name", JOB, "before")
    with pytest.raises(Denied):
        replace(admission, prior_tail=()).retained_pair()
    with pytest.raises(Denied):
        replace(admission, prior=prior, prior_tail=(previous,)).retained_pair()
    prior.retained = MagicMock(held_cycles=(first, second))
    with pytest.raises(Denied):
        admission.retained_pair()
    prior.retained = witness
    for wrong in ((first, first), (second, first), (first, True), (first, second + 1)):
        witness.held_cycles = wrong
        with pytest.raises(Denied):
            admission.retained_pair()
    witness.held_cycles = (first, second)
    witness.verify.return_value = seal, 1
    with pytest.raises(Unobserved):
        journal.charged_pairs()
    assert not (tmp_path / "1.start").exists()
    witness.verify.return_value = seal, 2
    target = replace(NEXT, cycle=binding.cycle)
    journal.sample(target, "name", JOB, "before")
    assert journal.debits() == 1 and journal.charged_pairs() == 3


def test_permanent_hold_counts_once_without_relabeling(tmp_path: Path) -> None:
    journal, witness = continuation(tmp_path)
    assert Inventory.held_cycles(witness) == (NEXT.cycle - 1,)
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
    with pytest.raises(Unobserved) as closed:
        reader.require_current("name", JOB, "before")
    assert closed.value.observation == Failure("pair", "authority", "closed")
    assert not (tmp_path / "1.start").exists()


@pytest.mark.parametrize(
    ("fault", "expected", "sent"),
    [
        ("historical", Failure("deploy", "authority", "send"), 0),
        ("revoked", Failure("instance", "authority", "activity"), 1),
        ("final", Failure("pair", "confirm", "activity"), 2),
        ("response", Failure("deploy", "head", "response"), 1),
        ("ticket", Failure("deploy", "head", "ticket"), 1),
        ("turn", Failure("instance", "authority", "turn"), 1),
        ("ok", None, 2),
    ],
)
@pytest.mark.parametrize("lane", ["name", "profile"])
def test_slow_approval_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    lane: Lane,
    fault: str,
    expected: Failure | None,
    sent: int,
) -> None:
    # Replay measured entry, claim, dial and first approval durations.
    # Second dial, approval, receipt and completion times are synthetic.
    journal, _ = continuation(tmp_path)
    target = NEXT if fault == "historical" else replace(NEXT, cycle=NEXT.cycle + 1)
    phase: Phase = "after" if fault == "final" else "before"
    if phase == "after":
        journal.sample(target, lane, JOB, "before")
    elapsed = 0.0
    calls = 0
    marks: list[Mark] = []
    ticket = PROTECTION + (48 if fault == "ticket" else 150)
    task = WRITE_MARGIN + (70 if fault == "turn" else 123)

    def now() -> datetime:
        return NOW + timedelta(seconds=elapsed)

    def advance(seconds: float) -> None:
        nonlocal elapsed
        elapsed += seconds

    def active(*_: object) -> bool:
        nonlocal calls
        calls += 1
        advance(15.516773 if calls == 1 else 20.794846)
        return not (
            fault == "revoked" and calls == 3 or fault == "final" and calls == 4
        )

    def authorized(_: Plan) -> bool:
        restrict_read(ticket - elapsed)
        return True

    link = MagicMock()
    request = MagicMock(return_value=link)
    monkeypatch.setattr("tools.standing_render.HTTPSConnection", request)
    monkeypatch.setattr("tools.standing_render.monotonic", lambda: elapsed)
    monkeypatch.setattr("tools.standing_observation.monotonic", lambda: elapsed)
    link.connect.side_effect = lambda: advance(5.832452)

    def receive() -> MagicMock:
        advance(21 if fault == "response" else 2)
        reply = MagicMock()
        body = reply.__enter__.return_value
        body.status = 200
        body.getheader.side_effect = {"Content-Type": "application/json"}.get
        body.read.return_value = payload(link.request.call_args.args[1])
        return reply

    link.getresponse.side_effect = receive
    plan = Plan(target, tmp_path, JOB, active, now, journal.retained)
    reader = Reader(plan, KEY, authorized, now)

    def run() -> None:
        reader.sample(
            lane,
            JOB,
            phase,
            start_before=NOW + timedelta(seconds=task - WRITE_MARGIN),
            reserve=lambda: advance(3.946036),
        )

    with reporting(marks.append):
        if expected is None:
            run()
            assert calls == 4
            assert task - elapsed > WRITE_MARGIN and ticket - elapsed > PROTECTION
            assert reader.recorded(lane, JOB, "before") is not None
            for stage in ("allow_start", "proof", "allow_end"):
                assert sum(m.stage == stage for m in marks) == calls
        else:
            with pytest.raises(Unobserved) as failure:
                run()
            assert failure.value.observation == expected
            assert marks[-1].failed
            slot = 2 if phase == "after" else 1
            assert not (tmp_path / f"{slot}.done").exists()
            if fault == "final":
                assert calls == 4 and (tmp_path / "1.done").is_file()
    assert link.request.call_count == sent
    assert link.close.call_count == request.call_count
