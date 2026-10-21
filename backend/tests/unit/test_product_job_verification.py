"""Expired safety observations are isolated from product dispatch and other owners."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.authentication.password_revalidation_scope import (
    checking_session,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.services.product_job_claim import ProductJobVerification
from game_market_intel.storage.persistence_errors import PersistenceError

if TYPE_CHECKING:
    from test_bff_product_job_worker import setup
    from test_product_job_claim import WORKER, receipt
    from test_product_job_worker import store
    from test_strategy_core import NOW
else:
    from tests.unit.test_bff_product_job_worker import setup
    from tests.unit.test_product_job_claim import WORKER, receipt
    from tests.unit.test_product_job_worker import store
    from tests.unit.test_strategy_core import NOW


def verification_receipt() -> dict[str, object]:
    original = receipt()
    keys = {
        "owner_user_id",
        "request_id",
        "session_id",
        "credential_digest",
        "session_policy",
        "session_deadline",
        "session_idle_deadline",
    }
    return {k: original[k] for k in keys} | dict(verification_required=True, revision=2)


def test_refresh_receipt_is_not_a_claim_and_commits_before_exposure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw = verification_receipt()
    service, _, _, _, _, committed = store(monkeypatch, [raw, NOW])
    candidate = service.claim(WORKER)
    assert isinstance(candidate, ProductJobVerification)
    assert committed == [True] and candidate.revision == 2
    assert candidate.authorization.admission_deadline == NOW + timedelta(hours=1)
    assert not hasattr(candidate, "lease") and not hasattr(candidate, "stored")
    assert str(raw["credential_digest"]) not in repr(candidate)


@pytest.mark.parametrize(
    "change",
    [
        {"verification_required": 1},
        {"revision": True},
        {"revision": 0},
        {"owner_user_id": str(UUID(int=0))},
        {"session_id": str(UUID(int=0))},
        {"session_deadline": NOW.isoformat()},
        {"session_idle_deadline": NOW.isoformat()},
        {"command_hex": "00"},
        {"credential_digest": "bad"},
    ],
)
def test_invalid_refresh_receipt_never_grants_authority(
    change: dict[str, object],
) -> None:
    with pytest.raises(ValueError, match="verification is unavailable"):
        ProductJobVerification.decode(verification_receipt() | change, now=NOW)


@pytest.mark.parametrize("operation", ["claim", "resume"])
def test_unknown_refresh_commit_is_not_repeated(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    raw = verification_receipt()
    service, engine, connection, transaction, _, _ = store(monkeypatch, [raw, NOW])
    transaction.__exit__.side_effect = SQLAlchemyError("PRIVATE-COMMIT")
    if operation == "resume":
        service._clock = lambda: NOW
        # An obsolete receipt may legitimately return null. Commit still matters.
        connection.scalar.side_effect = [None]
    with pytest.raises(PersistenceError) as caught:
        if operation == "claim":
            service.claim(WORKER)
        else:
            service.resume_verified(ProductJobVerification.decode(raw, now=NOW))
    engine.begin.assert_called_once()
    assert "PRIVATE-COMMIT" not in str(caught.value)


@pytest.mark.parametrize("failure", [False, True])
def test_slow_or_failed_refresh_does_not_block_another_owner(
    failure: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def run() -> None:
        worker, storage, jobs, requests, operation, claim, _ = setup()
        proof = replace(claim.authorization, owner=UUID(int=901))
        candidate = ProductJobVerification(UUID(int=902), 2, proof)
        entered, release, completed = Event(), Event(), Event()

        def check(owner: UUID) -> None:
            assert owner == proof.owner
            assert current_authorization() == proof
            assert checking_session() == (owner, proof.session, proof.credential_digest)
            assert current_product_job_execution(owner) is None
            entered.set()
            assert release.wait(4)
            if failure:
                raise RuntimeError("PRIVATE-PROVIDER")

        async def execute(*_args: object) -> None:
            assert await asyncio.to_thread(entered.wait, 2)
            assert not release.is_set()

        requests.close_unfinished.side_effect = lambda _context: completed.set()
        worker._revalidate = check
        storage.claim.side_effect = [candidate, claim, None, None]
        operation.side_effect = execute
        worker.start()
        try:
            assert await asyncio.to_thread(completed.wait, 3)
            jobs.start_report.assert_called_once_with(claim)
            requests.close_unfinished.assert_called_once_with(claim.context)
        finally:
            release.set()
            active = tuple(worker._active)
            if active:
                await asyncio.wait_for(asyncio.gather(*active), timeout=3)
            await worker.aclose()
        if failure:
            storage.resume_verified.assert_not_called()
        else:
            storage.resume_verified.assert_called_once_with(candidate)
        storage.reject_unstarted.assert_not_called()
        assert current_authorization() is None and checking_session() is None

    asyncio.run(run())
    assert "PRIVATE-PROVIDER" not in caplog.text


@pytest.mark.parametrize("mode", ["expired", "revoked", "shutdown"])
def test_refusal_or_shutdown_cannot_resume_or_dispatch(mode: str) -> None:
    async def run() -> None:
        worker, storage, jobs, requests, operation, claim, _ = setup()
        proof = claim.authorization
        if mode == "expired":
            proof = replace(proof, idle_deadline=NOW)
        candidate = ProductJobVerification(UUID(int=902), 2, proof)
        check = Mock()
        worker._revalidate = check
        if mode == "revoked":
            check.side_effect = RuntimeError("Synthetic revoked session")
        elif mode == "shutdown":
            worker._stopping = True
        await worker._verify(candidate, Event())
        storage.resume_verified.assert_not_called()
        jobs.start_report.assert_not_called()
        operation.assert_not_called()
        requests.close_unfinished.assert_not_called()
        if mode == "revoked":
            check.assert_called_once_with(proof.owner)
        else:
            check.assert_not_called()
        await worker.aclose()

    asyncio.run(run())


def test_heartbeat_verifies_before_renewal_and_refusal_never_renews() -> None:
    async def run() -> None:
        worker, storage, _, _, _, claim, _ = setup()
        order: list[str] = []

        def check(owner: UUID) -> None:
            assert owner == claim.authorization.owner
            assert checking_session() == (
                owner,
                claim.authorization.session,
                claim.authorization.credential_digest,
            )
            order.append("verified")

        def renew(_claim: object) -> object:
            order.append("renewed")
            return claim.lease

        worker._revalidate = check
        storage.renew.side_effect = renew
        assert worker._renew(claim) == claim.lease
        assert order == ["verified", "renewed"]
        worker._revalidate = Mock(side_effect=RuntimeError("Synthetic revoked session"))
        with pytest.raises(RuntimeError):
            worker._renew(claim)
        storage.renew.assert_called_once()
        await worker.aclose()

    asyncio.run(run())
