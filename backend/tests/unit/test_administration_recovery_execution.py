"""No retries or provider IO before a committed, correctly bound manual lease."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.administration_recovery import (
    ManualRecoveryReceipt,
    ManualRecoveryRequest,
)
from game_market_intel.administration_recovery_execution import (
    ManualRecoveryStatus,
    execute_manual_review,
)
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_administration_recovery import NOW, RECEIPT, REQUEST
    from test_automatic_model_recovery import Lookup
    from test_postgresql_administration import PROOF, fixture
else:
    from tests.unit.test_administration_recovery import NOW, RECEIPT, REQUEST
    from tests.unit.test_automatic_model_recovery import Lookup
    from tests.unit.test_postgresql_administration import PROOF, fixture

LEASE_ID = UUID(int=101)


def lease() -> RecoveryLease:
    policy = ResearchCostPolicy.model_validate(
        dict(current_cost_policy(synthetic=True).model_dump(), translation_output=32768)
    )
    return RecoveryLease(
        lease_id=LEASE_ID,
        kind=RECEIPT.target.operation_kind,
        binding=ModelRequestBinding(
            operation_id=RECEIPT.target.operation_id,
            stage=RECEIPT.target.stage,
            model=policy.model,
            request_sha256="a" * 64,
        ),
        policy=policy,
        response_id="resp_synthetic_manual",
        attempt=1,
        expires_at=NOW + timedelta(seconds=60),
        deadline=RECEIPT.expires_at,
    )


class Store:
    def __init__(self) -> None:
        self.claimed = False
        self.failure: str | None = None
        self.check: RecoveryCheck | None = None

    def request_recovery(self, request: ManualRecoveryRequest) -> ManualRecoveryReceipt:
        assert request == REQUEST
        return RECEIPT

    def claim_recovery(self, receipt: ManualRecoveryReceipt) -> RecoveryLease | None:
        assert receipt == RECEIPT
        if self.claimed:
            return None
        self.claimed = True
        if self.failure == "claim":
            raise PersistenceOperationError()
        return lease()

    def finish_recovery(
        self,
        receipt: ManualRecoveryReceipt,
        selected: RecoveryLease,
        check: RecoveryCheck,
    ) -> bool:
        assert receipt == RECEIPT and selected == lease()
        if self.failure == "finish":
            raise PersistenceOperationError()
        self.check = check
        return True

    def read_recovery_status(self, request_id: UUID) -> ManualRecoveryStatus:
        assert request_id == RECEIPT.request_id
        return ManualRecoveryStatus(
            receipt=RECEIPT,
            observed_at=NOW,
            state="finished" if self.check is not None else "checking",
            outcome=None if self.check is None else self.check.result,
        )


def test_committed_request_replay_and_passive_read_do_not_repeat_get() -> None:
    store, lookup = Store(), Lookup(TimeoutError("PRIVATE"))
    closed: list[bool] = []

    def factory() -> tuple[Lookup, Callable[[], None]]:
        return lookup, lambda: closed.append(True)

    result = execute_manual_review(store, REQUEST, factory, clock=lambda: NOW)
    assert result.outcome == "transport_unavailable"
    assert len(lookup.calls) == 1 and closed == [True]
    assert execute_manual_review(store, REQUEST, factory, clock=lambda: NOW) == result
    assert store.read_recovery_status(RECEIPT.request_id) == result
    assert len(lookup.calls) == 1


@pytest.mark.parametrize("phase,calls", [("claim", 0), ("finish", 1)])
def test_unknown_commit_consumes_authority_without_retry(
    phase: str, calls: int
) -> None:
    store, lookup = Store(), Lookup(TimeoutError("PRIVATE"))
    store.failure = phase

    def factory() -> tuple[Lookup, Callable[[], None]]:
        return lookup, lambda: None

    with pytest.raises(PersistenceOperationError):
        execute_manual_review(store, REQUEST, factory, clock=lambda: NOW)
    assert len(lookup.calls) == calls
    execute_manual_review(store, REQUEST, factory, clock=lambda: NOW)
    assert len(lookup.calls) == calls


def test_expired_lease_never_reaches_provider() -> None:
    store, lookup = Store(), Lookup({})
    result = execute_manual_review(
        store,
        REQUEST,
        lambda: (lookup, lambda: None),
        clock=lambda: NOW + timedelta(seconds=60),
    )
    assert result.outcome == "local_deadline" and not lookup.calls


@pytest.mark.parametrize(
    "changes",
    [
        {"state": "finished"},
        {"outcome": "not_found"},
        {"observed_at": NOW - timedelta(microseconds=1)},
        {"observed_at": RECEIPT.expires_at},
    ],
)
def test_status_cannot_fabricate_completion_or_extend_authority(
    changes: dict[str, Any],
) -> None:
    value = dict(receipt=RECEIPT, observed_at=NOW, state="requested", outcome=None)
    with pytest.raises(ValidationError):
        ManualRecoveryStatus.model_validate({**value, **changes})


@pytest.mark.parametrize(
    "wrong", ["lease_id", "operation", "stage", "kind", "attempt", "deadline", "policy"]
)
def test_adapter_rejects_wrong_claim_before_commit(
    monkeypatch: pytest.MonkeyPatch, wrong: str
) -> None:
    value = lease().model_dump(mode="json")
    if wrong == "operation":
        value["binding"]["operation_id"] = str(UUID(int=999))
    elif wrong == "stage":
        value["binding"]["stage"] = "extraction"
    elif wrong == "policy":
        value["policy"].pop("translation_output")
    else:
        value[wrong] = {
            "lease_id": str(UUID(int=999)),
            "kind": "research",
            "attempt": 2,
            "deadline": (RECEIPT.expires_at + timedelta(seconds=1)).isoformat(),
        }[wrong]
    adapter, _, session = fixture(value)
    monkeypatch.setattr(
        "game_market_intel.storage.postgresql.administration.uuid4", lambda: LEASE_ID
    )
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        adapter.claim_recovery(RECEIPT)
    assert (
        session.begin.return_value.__exit__.call_args.args[0]
        is PersistenceOperationError
    )


def test_adapter_validates_status_request_binding() -> None:
    status = ManualRecoveryStatus(
        receipt=RECEIPT, observed_at=NOW, state="requested", outcome=None
    )
    adapter, _, session = fixture(status.model_dump(mode="json"))
    with authorization_scope(PROOF), pytest.raises(PersistenceOperationError):
        adapter.read_recovery_status(UUID(int=999))
    assert (
        session.begin.return_value.__exit__.call_args.args[0]
        is PersistenceOperationError
    )
