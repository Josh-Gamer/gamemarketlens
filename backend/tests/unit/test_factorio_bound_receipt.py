"""An expired dispatch budget can only reconcile the exact existing response."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    factorio_comparison as comparison,
)
from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as original,
)
from game_market_intel.services import factorio_bound_receipt as recovery
from game_market_intel.services import factorio_synthesis_finals as finals
from game_market_intel.storage.postgresql.paired_report_ledger import History
from game_market_intel.storage.postgresql.quality_study import StudyClaim

if TYPE_CHECKING:
    from test_research_cost_luna import luna_policy, luna_response
else:
    from tests.unit.test_research_cost_luna import luna_policy, luna_response

OWNER = UUID(int=612)
HASH = sha256(str(OWNER).encode()).hexdigest()


def history() -> History:
    return History(
        owner=OWNER,
        report_id=original.REPORT,
        deadline=datetime.now(UTC) - timedelta(days=4),
        response_bound=True,
        stopped=False,
        lineage=canonical_sha256([]),
        parents=(),
    )


def test_only_bound_and_authorized_receipt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recovery, "OWNER_SHA256", HASH)
    h = history()
    check = recovery._END - timedelta(seconds=1)
    row = h.model_copy(update={"deadline": check})
    assert recovery.eligible(OWNER, row, check)
    assert not recovery.eligible(OWNER, row, recovery._END)
    assert not recovery.eligible(OWNER, row, check - timedelta(seconds=1))
    assert not recovery.eligible(UUID(int=613), row, check)
    for changes in (
        {"stopped": True},
        {"response_bound": False},
        {"owner": UUID(int=3)},
        {"report_id": None},
        {"lineage": "0" * 64},
    ):
        assert not recovery.eligible(OWNER, row.model_copy(update=changes), check)


@pytest.mark.parametrize("error", ["none", "revoked", "unbound", "mismatch", "changed"])
def test_reconcile_only_after_binding_and_revalidation(
    monkeypatch: pytest.MonkeyPatch, error: str
) -> None:
    monkeypatch.setattr(recovery, "OWNER_SHA256", HASH)
    monkeypatch.setattr(recovery, "_END", datetime.now(UTC) + timedelta(hours=2))
    study, tx = Mock(), Mock()
    study.factory.side_effect = lambda owner: nullcontext(tx)
    ledger = tx.paired_followup
    h = history()
    ledger.history.side_effect = [
        h,
        h.model_copy(update={"stopped": True}) if error == "revoked" else h,
    ]
    ledger.reserve.return_value = StudyClaim(
        state="closed",
        deadline=h.deadline,
        response_id=None if error == "unbound" else "resp_bound",
    )
    ledger.policy_for_node.return_value = luna_policy(
        version="strategic-core-gpt6-v3",
        bound_method="responses-max-input-v1",
        input_ceiling=922_000,
        extraction_output=16_384,
        request_bytes=16_777_216,
    )
    node = recovery._FINAL.node
    resp = luna_response()
    resp.update(
        id="resp_bound",
        status="completed",
        metadata=dict(
            gml_operation_id=str(node.operation),
            gml_stage="synthesis",
            gml_request_sha256=recovery._REQUEST,
        ),
        output=[
            dict(
                type="message",
                status="completed",
                content=[dict(type="output_text", text=json.dumps({"v": 1}))],
            )
        ],
    )
    monkeypatch.setattr(recovery, "_OBSERVATION", canonical_sha256(resp))
    if error == "mismatch":
        resp["id"] = "resp_unrelated"
    study._retrieve.return_value = resp
    client = Mock()
    study.client_factory.return_value = nullcontext(client)
    monkeypatch.setattr(recovery, "OpenAIResponseLookup", Mock())
    pending = Mock(ordinal=186)
    pending.packet.fingerprint = "0" * 64 if error == "changed" else recovery._REQUEST
    flow = MagicMock()
    flow.__next__.return_value = pending
    flow.send.side_effect = StopIteration(({}, {"retained": {"f-player-contrast": {}}}))
    monkeypatch.setattr(recovery, "_ballot", Mock(return_value=flow))
    if error == "none":
        result = recovery.reconcile(study, OWNER, Mock(), "verified wording")
        assert result and result["accepted"] == ["f-player-contrast"]
        assert result["state"] == "settled" and result["actual_nano_usd"] > 0
        ledger.finish.assert_called_once()
        tx.commit.assert_called_once()
    else:
        with pytest.raises(ValueError):
            recovery.reconcile(study, OWNER, Mock(), "verified wording")
        ledger.finish.assert_not_called()
        tx.commit.assert_not_called()
    ledger.reserve.assert_called_once_with(node, recovery._REQUEST, h.lineage, None)
    client.responses.create.assert_not_called()


@pytest.mark.parametrize("number,ticket", [(185, None), (186, UUID(int=88))])
def test_other_cases_and_dispatch_tickets_stay_closed(
    monkeypatch: pytest.MonkeyPatch, number: int, ticket: UUID | None
) -> None:
    monkeypatch.setattr(finals, "OWNER_SHA256", HASH)
    wrapper = Mock()
    wrapper.return_value.run.return_value = {"state": "closed"}
    monkeypatch.setattr(finals, "SynthesisFinal", wrapper)
    recover = Mock()
    monkeypatch.setattr(recovery, "reconcile", recover)
    result = finals.run(Mock(), OWNER, comparison.FINALS[number], ticket, Mock())
    assert result == {"state": "closed"}
    recover.assert_not_called()
