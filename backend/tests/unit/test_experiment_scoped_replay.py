"""SC155 synthetic checks. No live material or persistent markers."""

from dataclasses import replace
from datetime import datetime, timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
import test_experiment_dispatch_probe as dispatch
import test_experiment_dispatch_transfer as transfer

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools.experiment_source_probe import SourceProbe
from tools.experiment_source_replay import RetainedReplay, ScopedReplay
from tools.experiment_source_review import Review

pair = dispatch.pair
candidates = dispatch.candidates
case = dispatch.case
probe = dispatch.probe


@pytest.mark.parametrize("changed", [False, True])
def test_only_metadata_is_reread(probe: SourceProbe, changed: bool) -> None:
    replay, row, reference = dispatch._data(probe)
    request, end = uuid4(), probe.ticket.deadline
    order: list[str] = []

    def load() -> RetainedReplay:
        order.append("load")
        return replay

    def check(value: RetainedReplay) -> tuple[Review, int, str, datetime]:
        assert value is replay
        reader = transfer._connection()
        prior = reference
        if changed and order[-1] == "check":
            prior = (digest("other"), *reference[1:])
        order.append("check")
        reader.execute.return_value.one_or_none.side_effect = (row, prior)
        return probe.retained_review(reader, request=request, until=end, rebuild=value)

    now = probe.baseline + timedelta(seconds=17)
    with ScopedReplay(marker=lambda: order.append("mark"), clock=lambda: now) as scope:
        first = scope.use(probe, request=request, until=end, load=load, check=check)
        if changed:
            with pytest.raises(PermissionError):
                scope.use(probe, request=request, until=end, load=None, check=check)
        else:
            assert first == scope.use(
                probe, request=request, until=end, load=None, check=check
            )
        assert scope._held is None
        with pytest.raises(PermissionError):
            scope.use(probe, request=request, until=end, load=load, check=check)
    assert order == ["mark", "load", "check", "check"]
    with pytest.raises(PermissionError):
        with scope:
            pytest.fail("Reopened one-shot scope.")


@pytest.mark.parametrize("fault", ["marker", "load", "check", "exit"])
def test_interruption_never_reloads(probe: SourceProbe, fault: str) -> None:
    marker, load, check = Mock(), Mock(), Mock()
    request, end = uuid4(), probe.ticket.deadline
    check.return_value = Mock(until=end), 4, digest("worker"), end
    if fault != "exit":
        {"marker": marker, "load": load, "check": check}[fault].side_effect = OSError
    scope = ScopedReplay(marker=marker, clock=lambda: probe.baseline)
    with pytest.raises(OSError), scope:
        scope.use(probe, request=request, until=end, load=load, check=check)
        raise OSError
    assert scope._held is None
    with pytest.raises(PermissionError):
        scope.use(probe, request=request, until=end, load=load, check=check)
    marker.assert_called_once()
    assert load.call_count == int(fault != "marker")
    assert check.call_count == int(fault in ("check", "exit"))


@pytest.mark.parametrize("fault", ["request", "head", "reload", "revoked"])
def test_changed_review_stops(probe: SourceProbe, fault: str) -> None:
    marker, load, check = Mock(), Mock(), Mock()
    request, end = uuid4(), probe.ticket.deadline
    check.return_value = Mock(until=end), 4, digest("worker"), end
    with ScopedReplay(marker=marker, clock=lambda: probe.baseline) as scope:
        scope.use(probe, request=request, until=end, load=load, check=check)
        if fault == "revoked":
            check.side_effect = PermissionError
        with pytest.raises(PermissionError):
            scope.use(
                replace(probe, head=digest("other")) if fault == "head" else probe,
                request=uuid4() if fault == "request" else request,
                until=end,
                load=load if fault == "reload" else None,
                check=check,
            )
        assert scope._held is None
    assert check.call_count == (2 if fault == "revoked" else 1)
    marker.assert_called_once()
    load.assert_called_once()


@pytest.mark.parametrize("limit", ["wall", "elapsed", "prior", "lease", "rollback"])
def test_cutoff_is_exclusive_and_never_moves(probe: SourceProbe, limit: str) -> None:
    marker, load, check = Mock(), Mock(), Mock()
    request, end = uuid4(), probe.ticket.deadline
    now = probe.baseline + timedelta(seconds=2)
    short = now + timedelta(seconds=1)
    lease = short if limit == "lease" else end
    check.return_value = Mock(until=end), 4, digest("worker"), lease
    with (
        patch("tools.experiment_source_replay.monotonic", return_value=0) as ticks,
        ScopedReplay(marker=marker, clock=lambda: now) as scope,
    ):
        scope.use(
            probe,
            request=request,
            until=short if limit == "prior" else end,
            load=load,
            check=check,
        )
        if limit == "elapsed":
            ticks.return_value = 180
        elif limit == "rollback":
            now = probe.baseline
        else:
            now = now + timedelta(seconds=180) if limit == "wall" else short
        with pytest.raises(TimeoutError):
            scope.use(probe, request=request, until=end, load=None, check=check)
        assert scope._held is None
    marker.assert_called_once()
    load.assert_called_once()
    check.assert_called_once()
