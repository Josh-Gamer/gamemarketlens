"""A saved draft must reproduce the exact owner-authorized reviewer input."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest

from game_market_intel.research_reports.news_review import (
    NewsEventDraft,
    NewsRoleReceipt,
)
from game_market_intel.research_reports.saved_event_review_input import (
    SavedEventReviewGrant,
)

if TYPE_CHECKING:
    from test_event_payload_metering import setup
else:
    from tests.unit.test_event_payload_metering import setup


def test_match_saved_draft_and_reject_substitutions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = setup(monkeypatch, expanded=True, semantic_output=16_384)
    artifact = case.run()
    prior = case.client.binding
    original = case.sample.value.to_bytes()
    raw = case.transport.raw[0]
    grant = SavedEventReviewGrant(
        operation_id=uuid4(),
        owner_user_id=prior.owner_user_id,
        report_id="report-1234567890ab",
        original_sha256=hashlib.sha256(original).hexdigest(),
        source_request_id=prior.attempt_id,
        prior_binding_sha256=prior.sha256,
        draft_response_id=raw["id"],
        draft_request_sha256=raw["metadata"]["gml_request_sha256"],
        expected_request_sha256=case.transport.raw[1]["metadata"]["gml_request_sha256"],
        review_text_sha256=hashlib.sha256(
            case.transport.requests[1]["input"].encode()
        ).hexdigest(),
        review_manifest_sha256=artifact.roles[1].input_sha256,
        candidate_count=20,
    )

    def recover(
        item: SavedEventReviewGrant, **changes: Any
    ) -> tuple[NewsEventDraft, NewsRoleReceipt]:
        args: dict[str, Any] = dict(
            owner=prior.owner_user_id,
            report_id=grant.report_id,
            original=original,
            prior=prior,
            records=artifact.records,
            draft_response=raw,
            now=artifact.generated_at,
        )
        return item.recover_draft(**(args | changes))

    assert recover(grant) == (artifact.draft, artifact.roles[0])
    for changes in (
        {"owner": uuid4()},
        {"report_id": "report-000000000000"},
        {"original": b"other report"},
        {"records": artifact.records[1:]},
        {"draft_response": dict(raw, status="incomplete")},
        {"draft_response": dict(raw, id="resp_other")},
        {"draft_response": dict(raw, metadata={})},
        {"draft_response": dict(raw, output=[])},
    ):
        with pytest.raises(ValueError):
            recover(grant, **changes)
    for grant_change in (
        {"operation_id": prior.operation_id},
        {"prior_binding_sha256": "b" * 64},
        {"candidate_count": 19},
        {"review_manifest_sha256": "b" * 64},
        {"review_text_sha256": "b" * 64},
    ):
        with pytest.raises(ValueError):
            recover(grant.model_copy(update=grant_change))
    changed = json.loads(json.dumps(raw))
    msg = next(m for m in changed["output"] if m["type"] == "message")
    payload = json.loads(msg["content"][0]["text"])
    payload["events"].pop()
    msg["content"][0]["text"] = json.dumps(payload)
    with pytest.raises(ValueError):
        recover(grant, draft_response=changed)
