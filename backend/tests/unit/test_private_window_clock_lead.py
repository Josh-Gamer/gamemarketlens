"""A small clock lead may be awaited; no authorization deadline is relaxed."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch
from uuid import UUID

import pytest

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.trial_policy import ResearchTrialWindow
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

NOW = datetime(2026, 10, 9, tzinfo=UTC)
OWNER, TRIAL = UUID(int=1), UUID(int=2)


def window(*, lead=0.000817, private=True, closed=False, owner=OWNER):
    start = NOW + timedelta(seconds=lead)
    end = start + timedelta(hours=24)
    return ResearchTrialWindow(
        version="private-research-v2" if private else "a-only-research-trial-v1",
        trial_id=TRIAL,
        owner_user_id=owner,
        starts_at=start,
        ends_at=end,
        retention_until=None if private else end + timedelta(days=7),
        closed=closed,
    )


def test_small_private_clock_lead_waits_once_without_changing_receipt():
    receipt = window()
    clock = Mock(side_effect=[NOW, receipt.starts_at])
    wait = Mock()
    factory = Mock()
    admission = ResearchTrialAdmission(factory, TRIAL, clock=clock, wait=wait)
    with patch.object(
        admission,
        "command",
        return_value={
            "outcome": "available",
            "window": receipt.model_dump(mode="json"),
        },
    ) as command:
        assert admission.window(OWNER) == receipt
    wait.assert_called_once_with(0.000817)
    command.assert_called_once_with(OWNER, "window", "read", {})
    factory.assert_not_called()


@pytest.mark.parametrize(
    "options",
    [
        {"lead": 0.101},
        {"private": False},
        {"closed": True},
        {"owner": UUID(int=3)},
        {"lead": -86400},
    ],
)
def test_invalid_or_expired_window_remains_rejected_without_wait(options):
    receipt, wait = window(**options), Mock()
    admission = ResearchTrialAdmission(Mock(), TRIAL, clock=lambda: NOW, wait=wait)
    with patch.object(
        admission,
        "command",
        return_value={
            "outcome": "available",
            "window": receipt.model_dump(mode="json"),
        },
    ):
        with pytest.raises(JointStop):
            admission.window(OWNER)
    wait.assert_not_called()


def test_stalled_clock_still_rejected_after_one_wait():
    receipt, wait = window(), Mock()
    admission = ResearchTrialAdmission(Mock(), TRIAL, clock=lambda: NOW, wait=wait)
    with patch.object(
        admission,
        "command",
        return_value={
            "outcome": "available",
            "window": receipt.model_dump(mode="json"),
        },
    ) as command:
        with pytest.raises(JointStop):
            admission.window(OWNER)
    wait.assert_called_once()
    command.assert_called_once()
