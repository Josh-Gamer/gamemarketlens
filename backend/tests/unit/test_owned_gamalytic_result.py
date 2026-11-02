"""Commercial seal acknowledgements, authority and cancellation; no providers."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.services.owned_gamalytic_result import (
    publish_owned_gamalytic_result,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.gamalytic_collection import (
    PostgresqlGamalyticCollectionRepository,
)

if TYPE_CHECKING:
    from test_gamalytic_collection_accounting import Probe
    from test_gamalytic_collection_repository import Writer, repository
    from test_gamalytic_presentation import saved
else:
    from tests.unit.test_gamalytic_collection_accounting import Probe
    from tests.unit.test_gamalytic_collection_repository import Writer, repository
    from tests.unit.test_gamalytic_presentation import saved


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_exact_publication_and_read_bytes(kind: Any) -> None:
    result = saved(kind)
    for raw in (canonical(result), memoryview(canonical(result))):
        writer = Writer(raw)
        repo = repository(writer)
        assert repo.publish_phase_result(result) == result
        assert writer.calls[-1][1] == dict(
            owner=result.binding.owner_user_id,
            attempt=result.binding.attempt_id,
            content=canonical(result),
        )
        assert repo.read_phase_result(result.binding) == result
        assert writer.calls[-1][0] == (
            "SELECT gmi.read_automatic_gamalytic_phase_result("
            ":owner,:attempt,:phase,:binding)"
        )
        assert writer.calls[-1][1] == dict(
            owner=result.binding.owner_user_id,
            attempt=result.binding.attempt_id,
            phase=result.binding.preview.phase.phase,
            binding=result.binding.sha256,
        )
        assert len(writer.calls) == 6


@pytest.mark.parametrize(
    "raw",
    [None, True, {}, b"", b"null", b"x" * 524289],
    ids=["unsealed", "boolean", "object", "empty", "null-json", "oversize"],
)
def test_missing_or_invalid_acknowledgement_is_not_success(raw: object) -> None:
    result = saved()
    repo = repository(Writer(raw))
    with pytest.raises(ResearchCostUnavailable):
        repo.publish_phase_result(result)
    if raw is None:
        assert repo.read_phase_result(result.binding) is None
    else:
        with pytest.raises(ResearchCostUnavailable):
            repo.read_phase_result(result.binding)


def test_foreign_owner_and_constructed_incomplete_result_stop_before_sql() -> None:
    result = saved()
    writer = Writer(canonical(result))
    foreign = repository(writer, UUID(int=999))
    with pytest.raises(ResearchCostUnavailable):
        foreign.publish_phase_result(result)
    with pytest.raises(ResearchCostUnavailable):
        foreign.read_phase_result(result.binding)
    forged = result.model_copy(update={"records": ()})
    with pytest.raises(ResearchCostUnavailable):
        repository(writer).publish_phase_result(forged)
    assert writer.calls == []


@pytest.mark.parametrize(
    "change", ["noncanonical", "binding", "computed", "incomplete"]
)
def test_invalid_saved_result_does_not_become_empty_or_valid(change: str) -> None:
    result = saved()
    if change == "noncanonical":
        raw = result.model_dump_json(indent=2).encode()
    elif change == "binding":
        raw = canonical(saved("comparisons"))
    elif change == "computed":
        raw = canonical(result).replace(
            b'{"binding":', b'{"snapshots":[],"binding":', 1
        )
    else:
        raw = canonical(result.model_copy(update={"records": ()}))
    with pytest.raises(ResearchCostUnavailable):
        repository(Writer(raw)).read_phase_result(result.binding)


def test_read_rechecks_active_transaction_before_returning_content() -> None:
    result = saved()
    writer = Writer(canonical(result))

    def active() -> None:
        if writer.calls:
            raise PermissionError("Synthetic transaction ended")

    repo = PostgresqlGamalyticCollectionRepository(
        cast(Session, writer), result.binding.owner_user_id, active
    )
    with pytest.raises(PermissionError):
        repo.read_phase_result(result.binding)


class SealProbe(Probe):
    def __init__(self) -> None:
        super().__init__()
        self.result = saved()
        assert self.result.binding == self.phase
        self.now = self.result.completed_at
        self.pending_result: GamalyticPhaseResult | None = None
        self.persisted: GamalyticPhaseResult | None = None
        self.unit.gamalytic_collection.publish_phase_result.side_effect = self.publish

    def publish(self, value: GamalyticPhaseResult) -> GamalyticPhaseResult:
        assert self.active and not completing_only()
        assert value == self.result
        self.actions.append("seal")
        self.last = "seal"
        self.pending_result = value
        return value

    def commit(self) -> None:
        self.persisted = self.pending_result
        super().commit()

    async def run(self) -> GamalyticPhaseResult:
        return await publish_owned_gamalytic_result(
            self.factory,
            self.executor,
            self.result,
            check=self.check,
            clock=lambda: self.now,
        )


def test_owned_seal_commits_exact_result_without_source_or_model_work() -> None:
    probe = SealProbe()

    async def run() -> None:
        with probe.scope():
            assert await probe.run() == probe.result
        assert probe.persisted == probe.result and not probe.active
        assert probe.requests == 0 and probe.actions == ["seal"]
        probe.unit.commit.assert_called_once()
        probe.unit.gamalytic_collection.reserve.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "problem", ["missing-worker", "expired", "revoked", "wrong-request"]
)
def test_hard_stops_never_open_publication_transaction(problem: str) -> None:
    probe = SealProbe()
    expected: type[Exception] = SessionAuthorizationRequired
    if problem == "expired":
        expected = ResearchCostUnavailable
    elif problem == "revoked":
        probe.revoked = True
        expected = PermissionError
    elif problem == "wrong-request":
        probe.lease = probe.lease.model_copy(update={"request_id": UUID(int=999)})

    async def run() -> None:
        if problem == "missing-worker":
            with pytest.raises(expected):
                await probe.run()
        else:
            with probe.scope(), pytest.raises(expected):
                if problem == "expired":
                    probe.now = probe.phase.preview.phase.deadline_at
                await probe.run()
        probe.factory.assert_not_called()
        assert probe.persisted is None

    asyncio.run(run())


@pytest.mark.parametrize(
    "problem", ["refused", "mismatch", "revoked-after-write", "commit-unknown"]
)
def test_failed_or_unknown_publication_never_retries(problem: str) -> None:
    probe = SealProbe()
    expected: type[Exception] = ResearchCostUnavailable
    if problem == "refused":
        probe.unit.gamalytic_collection.publish_phase_result.side_effect = (
            ResearchCostUnavailable()
        )
    elif problem == "mismatch":
        probe.unit.gamalytic_collection.publish_phase_result.side_effect = None
        probe.unit.gamalytic_collection.publish_phase_result.return_value = (
            probe.result.model_copy(
                update={
                    "completed_at": probe.result.completed_at
                    + timedelta(microseconds=1)
                }
            )
        )
    elif problem == "revoked-after-write":
        expected = PermissionError
        original = probe.publish

        def revoke(value: GamalyticPhaseResult) -> GamalyticPhaseResult:
            outcome = original(value)
            probe.revoked = True
            return outcome

        probe.unit.gamalytic_collection.publish_phase_result.side_effect = revoke
    else:
        expected = ResearchCostUncertain
        probe.fail_commit = "seal"

    async def run() -> None:
        with probe.scope(), pytest.raises(expected):
            await probe.run()
        assert not probe.active and probe.requests == 0
        assert probe.persisted == (
            probe.result if problem == "commit-unknown" else None
        )
        assert probe.unit.commit.call_count == int(problem == "commit-unknown")
        probe.unit.gamalytic_collection.publish_phase_result.assert_called_once()
        probe.unit.gamalytic_collection.reserve.assert_not_called()

    asyncio.run(run())


def test_cancel_drains_seal_commit_without_redispatch() -> None:
    probe = SealProbe()
    probe.executor = BffWorkerExecutor()
    entered, release = Event(), Event()
    original = probe.commit

    def commit() -> None:
        entered.set()
        assert release.wait(3), "Synthetic commit release did not arrive"
        original()

    probe.unit.commit.side_effect = commit

    async def run() -> None:
        with probe.scope():
            task = asyncio.create_task(probe.run())
            try:
                async with asyncio.timeout(3):
                    while not entered.is_set():
                        await asyncio.sleep(0.005)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert probe.persisted == probe.result and not probe.active
        assert probe.requests == 0 and probe.actions == ["seal"]
        probe.unit.commit.assert_called_once()

    asyncio.run(run())
