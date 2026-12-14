"""Synthetic worker handover at the source commit boundary."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_preparation import Need
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_comparison import compare
from game_market_intel.services.experiment_steps import Document
from game_market_intel.storage.postgresql.evaluation_store import Method

if TYPE_CHECKING:
    from test_experiment_comparison import Comparisons, upstream
    from test_experiment_custody import ready
else:
    from tests.unit.test_experiment_comparison import Comparisons, upstream
    from tests.unit.test_experiment_custody import ready


class Interrupted(BaseException):
    pass


@pytest.mark.parametrize("interrupt", [1, 14, 5, 9, 10])
def test_takeover_and_reconstruction(
    monkeypatch: pytest.MonkeyPatch, interrupt: int
) -> None:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    lookup = guard.scope.lookup
    commit = Bridge.apply
    written: list[int] = []
    recovered: list[int] = []

    def apply(self: Bridge, method: Method, *args: object) -> object:
        value = commit(self, method, *args)
        if method == "source_save":
            doc = Document.model_validate_json(bytes_arg(args[-1]))
            written.append(doc.slot)
            assert doc.slot not in written[:-1]
            if doc.slot == interrupt:
                raise Interrupted
        if method == "source_read":
            recovered.append(Document.model_validate_json(bytes_arg(value)).slot)
        return value

    monkeypatch.setattr(Bridge, "apply", apply)
    with pytest.raises(Interrupted):
        asyncio.run(run.root(lookup, ()))
    assert written[-1] == interrupt and interrupt not in recovered
    with pytest.raises(JointStop):
        asyncio.run(run.root(lookup, ()))
    assert provider.search == 1
    takeover = replace(run, custody=replace(guard))
    root = asyncio.run(takeover.root(lookup, ()))
    assert written == [1, 14, 5, 9, 10] == recovered[-5:]
    assert issued == [1, 2, 3, 4, 14, 15, 16, *range(5, 14)]
    provider.at += timedelta(seconds=1)
    repeated = replace(takeover, custody=replace(guard))
    assert asyncio.run(repeated.root(lookup, ())) == root
    assert len(issued) == 16 and provider.search == 1 and len(written) == 5
    assert all(r.confirmed and r.cost_nano == 0 for r in root.trace.receipts)


def bytes_arg(value: object) -> bytes:
    assert isinstance(value, bytes)
    return value


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "revoke",
        "expire",
        "window",
        "ticket",
        "sample",
        "receipt",
        "content",
        "owner",
        "study",
        "denied",
        "lost_ack",
    ],
)
def test_stop_without_reissue(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    lookup = guard.scope.lookup
    commit = Bridge.apply
    saves = reads = 0

    def apply(self: Bridge, method: Method, *args: object) -> object:
        nonlocal saves, reads
        if method == "source_save" and args[6] == 1:
            saves += 1
            if fault == "missing":
                raise Interrupted
            if fault == "denied":
                raise PermissionError
            commit(self, method, *args)
            if fault == "lost_ack":
                raise ConnectionResetError
            raise Interrupted
        if method != "source_read" or args[6] != 1:
            return commit(self, method, *args)
        reads += 1
        if fault == "missing":
            return None
        raw = bytes_arg(commit(self, method, *args))
        doc = Document.model_validate_json(raw)
        if fault in ("ticket", "sample"):
            return doc.model_copy(update={fault: uuid4()}).pack()
        if fault == "receipt":
            return doc.model_copy(update={"receipts": digest("other")}).pack()
        if fault == "content":
            return raw + b" "
        return raw

    monkeypatch.setattr(Bridge, "apply", apply)
    if fault == "lost_ack":
        root = asyncio.run(run.root(lookup, ()))
        assert len(root.trace.receipts) == 16 == len(set(issued))
        assert (provider.search, saves, reads) == (1, 1, 1)
        return
    if fault == "denied":
        with pytest.raises(PermissionError):
            asyncio.run(run.root(lookup, ()))
        assert issued == [1, 2, 3, 4] and not reads
        return
    with pytest.raises(Interrupted):
        asyncio.run(run.root(lookup, ()))
    if fault == "revoke":
        provider.revoked = True
    if fault == "expire":
        provider.at += timedelta(seconds=120)
    if fault == "window":
        provider.at = lookup.closes
        with pytest.raises(ValueError, match="Inactive or unrelated lookup"):
            asyncio.run(replace(run, custody=replace(guard)).root(lookup, ()))
        assert issued == [1, 2, 3, 4] and not reads
        return
    if fault in {"owner", "study"}:
        original = Worker.trace
        substitute = uuid4()

        def wrong(self: Worker, *, strategy: bool = False) -> Trace:
            trace = original(self, strategy=strategy)
            return trace.model_copy(update={fault: substitute})

        monkeypatch.setattr(Worker, "trace", wrong)
    next_run = replace(run, custody=replace(guard))
    with pytest.raises((PermissionError, JointStop)):
        asyncio.run(next_run.root(lookup, ()))
    assert issued == [1, 2, 3, 4] and saves == provider.search == 1
    assert reads == int(fault not in ("expire", "revoke"))


def test_no_dispatch_from_an_unknown_identity_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch, maximum=3)
    commit = Bridge.apply

    def lose(self: Bridge, method: Method, *args: object) -> object:
        if method == "source_result" and len(issued) == 3:
            raise Interrupted
        return commit(self, method, *args)

    monkeypatch.setattr(Bridge, "apply", lose)
    with pytest.raises(Interrupted):
        asyncio.run(run.root(guard.scope.lookup, ()))
    assert provider.search == 1
    calls = issued.copy()
    trace = run.worker.trace()
    assert not trace.receipts[2].confirmed and trace.receipts[2].cost_nano is None
    with pytest.raises(JointStop):
        asyncio.run(replace(run, custody=replace(guard)).root(guard.scope.lookup, ()))
    assert provider.search == 1 and calls == issued and run.worker.trace() == trace


def test_no_duplicate_profiles_or_histories(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    root = asyncio.run(run.root(guard.scope.lookup, ()))
    run.head = digest("after joint synthesis")
    run.worker = replace(
        run.worker, lease=run.worker.lease.model_copy(update={"head": run.head})
    )
    mock = Comparisons(provider)
    run.resources = replace(run.resources, transport_factory=mock.transport)
    need = Need("strategy", run.head, upstream(root)[2])
    first = asyncio.run(compare(run, need, root, (), guard))
    provider.at += timedelta(seconds=1)
    other = replace(guard)
    second = replace(run, custody=other)
    assert asyncio.run(compare(second, need, root, (), other)) == first
    assert len(set(issued)) == len(issued) == 41
    assert all(r.confirmed and r.cost_nano == 0 for r in first.trace.receipts)
