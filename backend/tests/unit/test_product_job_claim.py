"""Claim decoding rejects altered scope without exposing private input."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
    canonical_json,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.product_job_claim import ProductJobClaim

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy
    from test_joint_game_evidence import manifest, scope
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import compile, policy
    from tests.unit.test_joint_game_evidence import manifest, scope
    from tests.unit.test_strategy_core import NOW

WORKER = UUID(int=99)


def receipt() -> dict[str, object]:
    base = compile(policy())
    context = ProductExecutionContext(base.owner_user_id, UUID(int=42), "a" * 64)
    proof = BusinessSessionAuthorization(
        context.owner_user_id,
        UUID(int=77),
        b"x" * 32,
        NOW + timedelta(hours=4),
        V3,
        NOW + timedelta(hours=1),
    )
    command = ReportJobCommand(
        identity=manifest(scope(("igdb", "steam_store"))).model_copy(
            update=dict(verified_at=NOW, expires_at=NOW + timedelta(hours=1))
        ),
        report_language=None,
    )
    stored = StoredProductCommand(command=command)
    plan = compile_research_plan(
        base.policy,
        context,
        command.identity.scope.research_object,
        base.root_cost,
        translation_cost=None,
        authorization=proof,
        now=NOW,
    )
    quote = ProductJobQuote.automatic(plan)
    lease = ProductJobLease(
        owner_user_id=context.owner_user_id,
        request_id=context.attempt_id,
        request_sha256=context.request_sha256,
        worker_id=WORKER,
        fence=1,
        claimed_at=NOW,
        expires_at=NOW + timedelta(seconds=30),
    )
    return lease.model_dump(mode="json") | dict(
        command_sha256=stored.sha256,
        command_hex=stored.encoded().hex(),
        quote_sha256=quote.sha256,
        quote_hex=canonical_json(quote.model_dump(mode="json")).hex(),
        session_id=str(proof.session),
        credential_digest=proof.credential_digest.hex(),
        session_policy=proof.policy_version,
        session_deadline=proof.deadline.isoformat(),
        session_idle_deadline=proof.admission_deadline.isoformat(),
    )


def test_claim_preserves_bound_inputs_and_original_session_deadlines() -> None:
    value = receipt()
    claim = ProductJobClaim.decode(value, worker=WORKER, now=NOW)
    assert claim.context.owner_user_id == claim.quote.owner_user_id
    assert claim.context.attempt_id == claim.quote.request_id
    assert claim.quote.kind == claim.stored.command.kind == "report"
    assert claim.authorization.admission_deadline == NOW + timedelta(hours=1)
    assert claim.authorization.deadline == NOW + timedelta(hours=4)
    assert claim.quote.sha256 == value["quote_sha256"]
    assert claim.stored.sha256 == value["command_sha256"]
    for private in (
        value["credential_digest"],
        value["command_hex"],
        value["quote_hex"],
    ):
        assert str(private) not in repr(claim)


@pytest.mark.parametrize(
    "change",
    [
        {"owner_user_id": str(UUID(int=55))},
        {"request_id": str(UUID(int=55))},
        {"request_sha256": "b" * 64},
        {"worker_id": str(UUID(int=55))},
        {"fence": True},
        {"expires_at": NOW.isoformat()},
        {"claimed_at": (NOW + timedelta(seconds=1)).isoformat()},
        {"session_id": str(UUID(int=0))},
        {"session_policy": "unknown"},
        {"session_idle_deadline": None},
        {"session_idle_deadline": NOW.isoformat()},
        {"session_deadline": NOW.isoformat()},
        {"credential_digest": "private-marker"},
        {"credential_digest": "x" * 64},
        {"command_sha256": "b" * 64},
        {"command_hex": b"private-marker".hex()},
        {"quote_sha256": "b" * 64},
        {"quote_hex": b"private-marker".hex()},
        {"extra": "private-marker"},
        {"command_hex": "x" * 750_001},
        {"quote_hex": {"private-marker": "not a scalar"}},
    ],
)
def test_altered_claim_is_refused_without_echoing_payload(
    change: dict[str, object],
) -> None:
    with pytest.raises(ValueError) as error:
        ProductJobClaim.decode(receipt() | change, worker=WORKER, now=NOW)
    assert str(error.value) == "Private product claim is unavailable."
    assert error.value.__cause__ is None


def test_missing_field_and_expired_claim_are_not_reconstructed() -> None:
    value = receipt()
    value.pop("session_idle_deadline")
    with pytest.raises(ValueError):
        ProductJobClaim.decode(value, worker=WORKER, now=NOW)
    with pytest.raises(ValueError):
        ProductJobClaim.decode(
            receipt(), worker=WORKER, now=NOW + timedelta(seconds=30)
        )


def test_renewal_cannot_retarget_or_replace_original_fence() -> None:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    renewed = claim.lease.model_dump(mode="json") | dict(
        expires_at=(NOW + timedelta(seconds=45)).isoformat()
    )
    result = claim.renewal(renewed, now=NOW + timedelta(seconds=15))
    assert result.expires_at == NOW + timedelta(seconds=45)
    assert claim.lease.expires_at == NOW + timedelta(seconds=30)
    for change in (
        dict(fence=2),
        dict(worker_id=str(UUID(int=88))),
        dict(request_id=str(UUID(int=88))),
        dict(owner_user_id=str(UUID(int=88))),
        dict(request_sha256="b" * 64),
        dict(claimed_at=(NOW + timedelta(seconds=1)).isoformat()),
        dict(expires_at=(NOW + timedelta(seconds=20)).isoformat()),
    ):
        with pytest.raises(ValueError, match="renewal is unavailable"):
            claim.renewal(renewed | change, now=NOW + timedelta(seconds=15))
