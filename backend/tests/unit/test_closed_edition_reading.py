"""Closed studies replay their exact receipts under a separate, revocable read grant."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    prepublication_manifest as batch,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.services import first_edition_reading as reader
from game_market_intel.services.paired_report_study import Flow, PairedReportStudy
from game_market_intel.storage.postgresql.paired_report_ledger import History, Parent


def receipts(owner: UUID, end: datetime) -> History:
    rows = tuple(
        Parent(
            ordinal=n.ordinal,
            operation=n.operation,
            request=canonical_sha256(["request", n.ordinal]),
            response=f"resp_fixture_{n.ordinal}",
            observation=canonical_sha256(["response", n.ordinal]),
            parsed=canonical_sha256(["decision", n.ordinal]),
            verdict="usable",
            next_ordinal=n.ordinal + 1 if n.ordinal < 237 else None,
        )
        for n in batch.NODES
        if n.ordinal <= 237
    )
    return History(
        owner=owner,
        deadline=end,
        stopped=True,
        response_bound=True,
        report_id=batch.REDELIVERY_SAMPLE.report,
        lineage="0" * 64,
        parents=rows[:-1],
        settled_self=rows[-1],
    )


@pytest.mark.parametrize("ordinal", (229, 230, 231))
@pytest.mark.parametrize(
    "drift",
    (
        None,
        "no_grant",
        "revoked",
        "expired",
        "changed_answer",
        "reordered",
        "same_response",
        "wrong_owner",
        "wrong_report",
    ),
)
def test_closed_study_delivers_only_the_bound_language_and_receipts(
    ordinal: int, drift: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = UUID(int=17)
    end = datetime.now(UTC) + timedelta(minutes=20)
    history = receipts(owner, end - timedelta(hours=5))
    assert history.settled_self is not None
    rows = (*history.parents, history.settled_self)
    expected = canonical_sha256(
        [
            [
                r.ordinal,
                str(r.operation),
                r.request,
                r.observation,
                r.parsed,
                r.verdict,
                r.next_ordinal,
            ]
            for r in rows
        ]
    )
    monkeypatch.setattr(batch, "REDELIVERY_CHAIN", expected)
    monkeypatch.setattr(reader, "OWNER_SHA256", sha256(str(owner).encode()).hexdigest())
    if drift == "changed_answer":
        history = history.model_copy(
            update={
                "parents": (
                    rows[0].model_copy(update={"parsed": "f" * 64}),
                    *rows[1:-1],
                )
            }
        )
    elif drift == "reordered":
        history = history.model_copy(
            update={"parents": tuple(reversed(history.parents))}
        )
    elif drift == "same_response":
        history = history.model_copy(
            update={
                "settled_self": rows[-1].model_copy(
                    update={"response": rows[0].response}
                )
            }
        )
    elif drift == "wrong_owner":
        history = history.model_copy(update={"owner": UUID(int=18)})
    elif drift == "wrong_report":
        history = history.model_copy(update={"report_id": "report-000000000000"})
    app = MagicMock()
    app.followup = True
    app.node_for.side_effect = lambda i: next(n for n in batch.NODES if n.ordinal == i)
    ledger = app.factory.return_value.__enter__.return_value.paired_followup
    ledger.history.return_value = history
    app.replay_parents.side_effect = lambda *args: PairedReportStudy.replay_parents(
        app, *args
    )
    lookups: list[str] = []

    def grant() -> datetime:
        if drift == "revoked" and lookups:
            raise ValueError("Delivery stopped.")
        return history.deadline if drift == "expired" else end

    def lookup(
        node: Any, row: Parent, expires: datetime, _client: Any, check: Any
    ) -> Answer:
        check()
        assert expires == end and node.operation == row.operation
        lookups.append(row.response)
        return Answer(row.request, row.response, {})

    def flow(
        _owner: UUID,
        expires: datetime,
        _client: Any,
        check: Any,
        work: Any,
        *,
        ordinal: int,
    ) -> Flow:
        assert (
            _owner == owner
            and expires == end
            and batch.PREVIEWS[ordinal] == batch.REDELIVERY_SAMPLE
        )
        work.canonical = b"test body"
        work.material.update(units=[], evidence={})
        for row in rows:
            check()
            answer = yield Awaiting(row.ordinal, MagicMock(fingerprint=row.request))
            assert answer.response_id == row.response
        return work, {}

    app.initial_flow.side_effect = flow
    app.receipt_answer.side_effect = lookup
    monkeypatch.setattr(reader, "JointReportExport", MagicMock())
    project = MagicMock()
    monkeypatch.setattr(reader, "project_reading", project)

    def read() -> Any:
        return reader.rebuild_pair(
            app,
            owner,
            ordinal,
            end,
            MagicMock(),
            MagicMock(),
            check_delivery=None if drift == "no_grant" else grant,
        )

    if drift:
        with pytest.raises(ValueError):
            read()
        assert len(lookups) == (1 if drift == "revoked" else 0)
        project.assert_not_called()
    else:
        result = read()
        assert result[0] == b"test body" and result[-1] == end
        assert lookups == [r.response for r in rows]
        assert [(c.args[2], c.args[3]) for c in project.call_args_list] == [
            (arm, app.node_for(ordinal).language) for arm in ("baseline", "candidate")
        ]
    app.run.assert_not_called()
    app.factory.return_value.__enter__.return_value.paired_followup.reserve.assert_not_called()
