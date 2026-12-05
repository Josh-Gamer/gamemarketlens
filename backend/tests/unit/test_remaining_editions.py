"""The two games reuse their inputs and have six new reading claims."""

from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.quality_pair import (
    first_edition_manifest as old,
)
from game_market_intel.research_reports.quality_pair import remaining_editions as trial
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.storage.postgresql.paired_report_ledger import FollowupLedger


def test_remaining_games_bind_originals_and_new_fees() -> None:
    assert len(trial.SAMPLES) == 2
    assert trial.ROOT != old.ROOT
    assert tuple(trial.PREVIEWS) == (169, 170)
    assert tuple(trial.PREVIEWS.values()) == trial.SAMPLES
    assert set(trial.BY_ORDINAL) == set(range(157, 169))
    assert len({n.operation for n in trial.NODES}) == 12
    assert {n.operation for n in trial.NODES}.isdisjoint(n.operation for n in old.NODES)
    assert (
        sum(n.reserve for n in trial.NODES) == trial.MAXIMUM_NANO_USD == 2_898_096_000
    )
    assert (
        sum(
            s.nodes[0].reserve + sum(n.reserve for n in s.nodes[3:])
            for s in trial.SAMPLES
        )
        == 1_930_016_000
    )
    ledger = FollowupLedger(Mock(spec=Session), UUID(int=1), lambda: None)
    for previous, current in zip(old.SAMPLES[1:], trial.SAMPLES, strict=True):
        assert (
            current.original,
            current.report_hash,
            current.shared,
            current.previous_review,
            current.receipts_sha256,
        ) == (
            previous.original,
            previous.report_hash,
            previous.shared,
            previous.previous_review,
            previous.receipts_sha256,
        )
        assert current.review_localized_findings and current.review_localized_quotes
        assert current.bind_duplicate_readings and current.review_feedback_placement
        assert [n.language for n in current.nodes if n.ordinal in trial.FINALS] == [
            "en",
            "zh-CN",
            "zh-TW",
        ]
        for node in current.nodes:
            with patch.object(ledger, "_fixed_policy") as policy:
                assert ledger.policy_for_node(node) is policy.return_value
                policy.assert_called_once_with(39, POSTREVIEW_POLICY)


@pytest.mark.parametrize("ordinal", range(157, 171))
@pytest.mark.parametrize("arm", ["baseline", "candidate"])
def test_only_new_final_editions_can_be_read(ordinal: int, arm: str) -> None:
    payload = dict(
        view="reading",
        ordinal=str(ordinal),
        arm=arm,
        language="en",
        confirmation="172ba3be-cce5-427f-bd53-2375fbb20a0d",
    )
    if ordinal in trial.FINALS and arm == "candidate":
        assert ReadingCommand.model_validate(payload).ordinal == str(ordinal)
    else:
        with pytest.raises(ValidationError):
            ReadingCommand.model_validate(payload)
