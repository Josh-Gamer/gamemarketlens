"""New first deliveries replay only original content and charge new language work."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

import pytest

from game_market_intel.research_reports.quality_pair import (
    after_final_manifest as prior,
)
from game_market_intel.research_reports.quality_pair import blind_manifest as original
from game_market_intel.research_reports.quality_pair import (
    prepublication_manifest as batch,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.services import blind_study
from game_market_intel.services import prepublication_study as study
from game_market_intel.services.cohort_study import ValleyWork

if TYPE_CHECKING:
    from test_after_final_study import OWNER, closed
else:
    from tests.unit.test_after_final_study import OWNER, closed


def test_no_content_or_reused_final_is_billable() -> None:
    assert (
        batch.ROOT == "ca46838dc3ac5d1126a15496b2bb2b31db12d2baed5d7ac575dac1ca249d2214"
    )
    assert set(range(229, 247)) == batch.BY_ORDINAL.keys()
    assert set(batch.PREVIEWS) == {247, 248}
    assert not (
        {n.operation for n in batch.NODES} & {n.operation for n in original.NODES}
    )
    assert len({n.operation for n in batch.NODES}) == 18
    for source in original.SAMPLES:
        sample = batch.sample(source, source.claims)
        assert sample.nodes[:3] == source.nodes[:3]
        finals = sample.nodes[3:6]
        assert [f.language for f in finals] == ["en", "zh-CN", "zh-TW"]
        for f, r, v in zip(finals, sample.nodes[6::2], sample.nodes[7::2], strict=True):
            assert (r.gate, v.gate) == (f.ordinal, r.ordinal)
            assert f.language == r.language == v.language
    assert sum(n.reserve for n in batch.NODES if n.gate is None) == 1_456_728_000
    assert (
        sum(n.reserve for n in batch.NODES) == batch.MAXIMUM_NANO_USD == 4_443_912_000
    )


@pytest.mark.parametrize("group", (prior.GROUPS[0], prior.GROUPS[1]))
@pytest.mark.parametrize(
    "drift",
    (
        None,
        "request",
        "closed",
        "interrupted",
        "other_report",
        "unfinished",
        "missing_edition",
        "missing_ballot",
    ),
)
def test_replay_sealed_prefix_once_and_guard_each_new_ballot(
    group: prior.Group, drift: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    history = closed(group, monkeypatch)
    app = MagicMock()
    app.node_for.side_effect = lambda i: next(
        n for n in (*original.NODES, *batch.NODES) if n.ordinal == i
    )
    ledger = app.factory.return_value.__enter__.return_value.paired_followup
    ledger.history.return_value = history
    monkeypatch.setattr(study, "OWNER_SHA256", sha256(str(OWNER).encode()).hexdigest())
    work = ValleyWork()
    deadline = datetime.now(UTC) + timedelta(minutes=5)
    first = batch.FIRST_LANGUAGE[group.sample]
    prefix = history.parents[:-2]

    def stream(
        *args: Any, before_delivery: bool
    ) -> Generator[Awaiting, Answer, tuple[ValleyWork, dict[str, Any]]]:
        assert before_delivery and args[-2] is work and args[-1] in original.PREVIEWS
        for i, row in enumerate(prefix):
            if i == 1 and drift == "interrupted":
                return work, {}
            packet = MagicMock(
                fingerprint=("f" * 64 if drift == "request" and i == 1 else row.request)
            )
            answer = yield Awaiting(row.ordinal, packet)
            assert answer.response_id == row.response
        work["review_progress"] = {}
        yield Awaiting(first, MagicMock())
        if drift == "other_report":
            yield Awaiting(
                batch.FIRST_LANGUAGE[
                    next(s for s in original.SAMPLES if s != group.sample)
                ],
                MagicMock(),
            )
        if drift != "unfinished":
            del work["review_progress"]
        languages = ("en", "zh-CN", "zh-TW")
        work["candidate"] = dict.fromkeys(
            languages[:2] if drift == "missing_edition" else languages
        )
        return work, {
            "final": dict.fromkeys(
                languages[:2] if drift == "missing_ballot" else languages
            )
        }

    monkeypatch.setattr(blind_study, "resume", stream)
    app.receipt_answer.side_effect = lambda node, row, *args: Answer(
        row.request, row.response, {}
    )
    guard = MagicMock()
    idx = (
        first
        if drift == "closed"
        else next(k for k, s in batch.PREVIEWS.items() if s == group.sample)
    )
    flow = study.resume(app, OWNER, deadline, MagicMock(), guard, work, idx)
    if drift in {"request", "closed", "interrupted"}:
        with pytest.raises(ValueError):
            next(flow)
        assert app.receipt_answer.call_count == (0 if drift == "closed" else 1)
        return
    assert next(flow).ordinal == first
    assert [call.args[0].ordinal for call in app.receipt_answer.call_args_list] == [
        r.ordinal for r in prefix
    ]
    app.ledger.assert_not_called()
    pending = Answer("0" * 64, "resp_test", {})
    if drift:
        with pytest.raises(ValueError):
            flow.send(pending)
    else:
        with pytest.raises(StopIteration) as done:
            flow.send(pending)
        assert done.value.value == (
            work,
            {"final": dict.fromkeys(("en", "zh-CN", "zh-TW"))},
        )
    assert guard.call_count >= len(prefix) + 3
