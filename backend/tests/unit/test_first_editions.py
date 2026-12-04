"""Fixed inputs, review settings and customer-visible reading allowances."""

from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.quality_pair import cohort_manifest
from game_market_intel.research_reports.quality_pair import (
    first_edition_manifest as trial,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.storage.postgresql.paired_report_ledger import FollowupLedger


def test_every_paid_first_edition_uses_the_pinned_postreview_policy() -> None:
    ledger = FollowupLedger(Mock(spec=Session), UUID(int=1), lambda: None)
    with patch.object(ledger, "_fixed_policy") as fixed:
        for node in trial.NODES:
            assert ledger.policy_for_node(node) is fixed.return_value
            fixed.assert_called_once_with(39, POSTREVIEW_POLICY)
            fixed.reset_mock()


def test_first_reviews_use_the_same_inputs_and_fresh_accounting_operations() -> None:
    assert trial.ROOT != cohort_manifest.ROOT
    assert len({n.operation for n in trial.NODES}) == 18
    assert {n.operation for n in trial.NODES}.isdisjoint(
        n.operation for n in cohort_manifest.NODES
    )
    assert (
        sum(n.reserve for n in trial.NODES) == trial.MAXIMUM_NANO_USD == 4_347_144_000
    )
    assert (
        sum(
            s.nodes[0].reserve + sum(n.reserve for n in s.nodes[3:])
            for s in trial.SAMPLES
        )
        == 2_895_024_000
    )
    assert tuple(trial.PREVIEWS.values()) == trial.SAMPLES
    for old, new in zip(cohort_manifest.SAMPLES, trial.SAMPLES, strict=True):
        assert (
            new.original,
            new.report_hash,
            new.shared,
            new.previous_review,
            new.receipts_sha256,
        ) == (
            old.original,
            old.report_hash,
            old.shared,
            old.previous_review,
            old.receipts_sha256,
        )
        assert not old.review_localized_findings and not new.review_localized_findings
        assert new.bind_duplicate_readings and new.review_feedback_placement
        assert (
            new.review_localized_quotes
            and new.review_standalone_feedback
            and new.attribute_critic_analysis
        )
        assert [n.language for n in new.nodes if n.ordinal in trial.FINALS] == [
            "en",
            "zh-CN",
            "zh-TW",
        ]


@pytest.mark.parametrize("arm", ["baseline", "candidate"])
def test_edition_delivery_only_accepts_registered_final_cases(arm: str) -> None:
    payload = dict(
        view="reading",
        arm=arm,
        language="en",
        confirmation="172ba3be-cce5-427f-bd53-2375fbb20a0d",
    )
    for ordinal in range(127, 148):
        if ordinal in trial.FINALS:
            cmd = ReadingCommand.model_validate({**payload, "ordinal": str(ordinal)})
            assert cmd.ordinal == str(ordinal)
        else:
            with pytest.raises(ValidationError):
                ReadingCommand.model_validate({**payload, "ordinal": str(ordinal)})
