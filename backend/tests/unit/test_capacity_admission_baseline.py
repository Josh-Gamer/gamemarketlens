"""Current entry ceilings are not durable twenty-account capacity acceptance."""

from contextlib import ExitStack
from uuid import UUID

import pytest

from game_market_intel.api.bff_direct_research_models import (
    ResearchError,
    ResearchErrorCode,
)
from game_market_intel.api.bff_research_admission import (
    BffResearchAdmission,
    ResearchAdmissionRejected,
)


@pytest.mark.parametrize("accounts", [20, 50, 100])
def test_current_burst_is_rejected_not_silently_queued(accounts: int) -> None:
    now = [100.0]
    admission = BffResearchAdmission(lambda: now[0], scheduled=True)
    accepted = 0
    refused = 0
    with ExitStack() as active:
        for index in range(accounts):
            try:
                active.enter_context(
                    admission.admit("generation", owner=UUID(int=index + 1))
                )
                accepted += 1
            except ResearchAdmissionRejected as error:
                assert error.status == 429
                assert error.reason == "research_rate_limited"
                refused += 1
        assert (accepted, refused) == (10, accounts - 10)
        assert admission._active["generation"] == 10
        assert len(admission._generation_owners) == 10
        # A new rate window still cannot bypass the independent active-entry cap.
        now[0] = 160.0
        for index in range(5):
            active.enter_context(
                admission.admit("generation", owner=UUID(int=1001 + index))
            )
        with pytest.raises(ResearchAdmissionRejected) as rejected:
            active.enter_context(admission.admit("generation", owner=UUID(int=2000)))
        assert rejected.value.status == 429
        assert admission._active["generation"] == 15
    assert admission._active["generation"] == 0
    assert not admission._generation_owners


@pytest.mark.parametrize("code", ["research_queue_full", "research_queue_expired"])
def test_queue_refusal_does_not_erase_prior_stage_results(
    code: ResearchErrorCode,
) -> None:
    message = ResearchError(code=code).model_dump()["message"]
    assert isinstance(message, str)
    assert "stage" in message
    assert "did not start a model call" in message
    assert "earlier results and charges are unchanged" in message
    assert "Check the research or translation status" in message
    assert "one minute" not in message
    assert "No model request was started for this submission" not in message
