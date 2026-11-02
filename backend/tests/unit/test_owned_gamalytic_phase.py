"""Whole commercial phases use mock suppliers and committed per-call outcomes."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowanceReservation,
)
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticSourceWindowExpired,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.services.owned_gamalytic_phase import (
    collect_owned_gamalytic_phase,
)
from game_market_intel.sources.gamalytic_detail_source import GamalyticDetailSourceError
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_gamalytic_collection_accounting import Probe
    from test_gamalytic_collection_repository import Writer, repository
    from test_gamalytic_phase_binding import Kind, phase
else:
    from tests.unit.test_gamalytic_collection_accounting import Probe
    from tests.unit.test_gamalytic_collection_repository import Writer, repository
    from tests.unit.test_gamalytic_phase_binding import Kind, phase


class PhaseProbe(Probe):
    def __init__(self, kind: Kind = "comparisons") -> None:
        super().__init__(kind)
        self.records = {
            call.operation_id: GamalyticCollectionRecord.start(
                call,
                GamalyticAllowanceReservation.model_validate(
                    {
                        **self.saved.allowance.model_dump(),
                        "operation_id": call.operation_id,
                        "binding_sha256": call.sha256,
                    }
                ),
            )
            for call in self.phase.calls
        }
        self.unit.gamalytic_collection.bind_phase.side_effect = self.bind
        self.responses: list[int | str] = [200] * len(self.records)
        self.denied: set[UUID] = set()
        self.reservations: list[UUID] = []

    def bind(self, value: GamalyticPhaseBinding) -> GamalyticPhaseBinding:
        assert self.active and value == self.phase
        self.last = "bind"
        self.actions.append(self.last)
        return value

    def reserve(self, value: Any, operation: UUID) -> GamalyticCollectionRecord:
        self.saved = self.records[operation]
        self.pending = self.saved
        if operation in self.denied:
            call = self.saved.binding
            self.pending = GamalyticCollectionRecord.start(
                call,
                GamalyticAllowanceReservation.model_validate(
                    {
                        **self.saved.allowance.model_dump(),
                        "state": "denied",
                        "closed_at": call.created_at,
                    }
                ),
            )
        self.reservations.append(operation)
        return super().reserve(value, operation)

    def commit(self) -> None:
        try:
            super().commit()
        finally:
            self.records[self.saved.binding.operation_id] = self.saved

    def handle(self, request: httpx.Request) -> httpx.Response:
        response = self.responses[self.requests]
        if response == "timeout":
            assert not self.active and self.saved.receipt.state == "dispatched"
            self.requests += 1
            raise httpx.ReadTimeout("Synthetic one-call timeout")
        assert type(response) is int
        self.status = response
        return super().handle(request)

    async def run(self) -> GamalyticPhaseResult:
        return await collect_owned_gamalytic_phase(
            self.factory,
            self.executor,
            self.phase,
            self.gate,
            api_key=SecretStr("synthetic"),
            check=self.check,
            transport=httpx.MockTransport(self.handle),
            clock=lambda: self.now,
        )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_complete_phase_and_terminal_replay_send_no_extra_requests(kind: Kind) -> None:
    probe = PhaseProbe(kind)

    async def run() -> None:
        with probe.scope():
            result = await probe.run()
            assert len(result.snapshots) == len(probe.phase.calls)
            assert probe.requests == len(probe.phase.calls)
            repeated = await probe.run()
            assert repeated == result
            assert probe.requests == len(probe.phase.calls)
        assert (
            GamalyticPhaseResult.model_validate_json(result.model_dump_json()) == result
        )
        assert "snapshots" not in result.model_dump()
        assert result.sha256 == repeated.sha256
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("failure", [429, 503, "timeout"])
def test_one_failure_preserves_prior_and_later_independent_evidence(
    failure: int | str,
) -> None:
    probe = PhaseProbe()
    assert len(probe.phase.calls) == 3
    probe.responses = [200, failure, 200]

    async def run() -> None:
        with probe.scope():
            result = await probe.run()
        assert [s.request.steam_app_id for s in result.snapshots] == [2101, 2103]
        assert [r.receipt.state for r in result.records] == ["settled"] * 3
        assert result.records[1].receipt.outcome is not None
        assert result.records[1].snapshot is None
        assert sum(r.receipt.dispatched_request_units for r in result.records) == 3
        assert probe.reservations == [c.operation_id for c in probe.phase.calls]
        assert probe.requests == 3
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


def test_allowance_omission_does_not_discard_other_calls_or_reserve_a_batch() -> None:
    probe = PhaseProbe()
    probe.denied.add(probe.phase.calls[1].operation_id)

    async def run() -> None:
        with probe.scope():
            result = await probe.run()
        assert [s.request.steam_app_id for s in result.snapshots] == [2101, 2103]
        denied = result.records[1]
        assert denied.receipt.state == "released"
        assert denied.allowance.state == "denied"
        assert denied.receipt.dispatched_request_units == 0
        assert probe.requests == 2
        assert probe.actions == [
            "bind",
            "reserve",
            "dispatch",
            "observe",
            "publish",
            "reserve",
            "reserve",
            "dispatch",
            "observe",
            "publish",
        ]

    asyncio.run(run())


def test_all_failed_sources_are_explicit_results_not_product_success() -> None:
    probe = PhaseProbe()
    probe.responses = [503] * 3

    async def run() -> None:
        with probe.scope():
            result = await probe.run()
        assert not result.snapshots
        assert len(result.records) == 3
        assert all(r.receipt.outcome is not None for r in result.records)
        assert "complete_success" not in result.model_dump()
        assert probe.requests == 3

    asyncio.run(run())


@pytest.mark.parametrize("failure", [400, 401, 403])
def test_permission_and_request_errors_stop_before_later_dispatch(failure: int) -> None:
    probe = PhaseProbe()
    probe.responses = [200, failure, 200]

    async def run() -> None:
        with probe.scope(), pytest.raises(GamalyticDetailSourceError):
            await probe.run()
        first, second, third = (
            probe.records[c.operation_id] for c in probe.phase.calls
        )
        assert first.snapshot is not None
        assert second.receipt.state == "returned"
        assert third.receipt.state == "reserved"
        assert probe.requests == 2 and len(probe.reservations) == 2

    asyncio.run(run())


@pytest.mark.parametrize("point", ["bind", "reserve", "dispatch", "observe", "publish"])
def test_unknown_commit_stops_without_releasing_or_redispatching(point: str) -> None:
    probe = PhaseProbe()
    probe.fail_commit = point

    async def run() -> None:
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.run()
        assert probe.requests == int(point in {"observe", "publish"})
        assert len(probe.reservations) <= 1
        assert "release" not in probe.actions

    asyncio.run(run())


def test_revocation_keeps_prior_results_and_stops_remaining_calls() -> None:
    probe = PhaseProbe()
    probe.during_http = lambda: setattr(probe, "revoked", True)

    async def run() -> None:
        with probe.scope(), pytest.raises(PermissionError):
            await probe.run()
        assert probe.requests == 1 and len(probe.reservations) == 1
        assert (
            probe.records[probe.phase.calls[0].operation_id].receipt.state == "returned"
        )

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_zero_call_phase_still_registers_but_does_not_reserve_or_send(
    kind: Kind,
) -> None:
    probe = PhaseProbe(kind)
    changed = probe.phase.model_dump()
    if kind == "target":
        changed["preview"].update(collection=None, omission="missing_steam_identity")
    else:
        changed["preview"].update(subjects=(), discovery_unavailable=True)
    probe.phase = GamalyticPhaseBinding.model_validate(changed)

    async def run() -> None:
        with probe.scope():
            result = await probe.run()
        assert result.binding == probe.phase and not result.records
        assert probe.actions == ["bind"] and not probe.reservations
        assert probe.requests == 0

    asyncio.run(run())


@pytest.mark.parametrize("point", ["dispatch", "observe"])
def test_pending_prior_journal_stops_reconstruction_without_another_send(
    point: str,
) -> None:
    probe = PhaseProbe()
    probe.fail_commit = point

    async def run() -> None:
        with probe.scope():
            with pytest.raises(ResearchCostUncertain):
                await probe.run()
            previous_requests = probe.requests
            probe.fail_commit = None
            with pytest.raises(ResearchCostUncertain):
                await probe.run()
        assert probe.requests == previous_requests
        assert probe.reservations == [probe.phase.calls[0].operation_id] * 2
        assert "release" not in probe.actions

    asyncio.run(run())


def test_cancel_during_one_supplier_call_keeps_unknown_and_stops_the_phase() -> None:
    probe = PhaseProbe()

    def cancel() -> None:
        raise asyncio.CancelledError()

    probe.during_http = cancel

    async def run() -> None:
        with probe.scope(), pytest.raises(asyncio.CancelledError):
            await probe.run()
        assert probe.requests == 1 and len(probe.reservations) == 1
        saved = probe.records[probe.phase.calls[0].operation_id]
        assert saved.receipt.state == "dispatched"
        assert saved.receipt.spent_usd_nano is None
        assert saved.allowance.state == "dispatched"
        assert "release" not in probe.actions
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


def test_elapsed_phase_does_not_register_or_allocate() -> None:
    probe = PhaseProbe()

    async def run() -> None:
        with probe.scope():
            probe.now = probe.phase.preview.phase.deadline_at
            with pytest.raises(GamalyticSourceWindowExpired):
                await probe.run()
        assert not probe.actions and probe.requests == 0

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_registration_requires_exact_bytes_and_the_owned_route(kind: Kind) -> None:
    value = phase(kind)
    writer = Writer(memoryview(canonical(value)))
    assert repository(writer, value.owner_user_id).bind_phase(value) == value
    statement, parameters = writer.calls[-1]
    suffix = "target" if kind == "target" else "comparisons"
    assert statement == (
        f"SELECT gmi.bind_automatic_gamalytic_{suffix}(:owner,:attempt,:content)"
    )
    assert parameters == dict(
        owner=value.owner_user_id, attempt=value.attempt_id, content=canonical(value)
    )


@pytest.mark.parametrize("raw", [None, {}, b"", b"private-input"])
def test_missing_registration_is_never_zero_call_success(raw: object) -> None:
    value = phase("target")
    with pytest.raises(ResearchCostUnavailable):
        repository(Writer(raw), value.owner_user_id).bind_phase(value)


@pytest.mark.parametrize(
    "mutation", ["missing", "duplicate", "reorder", "unfinished", "late"]
)
def test_result_requires_every_exact_terminal_call(mutation: str) -> None:
    probe = PhaseProbe()

    async def run() -> None:
        initial = dict(probe.records)
        with probe.scope():
            result = await probe.run()
        changed = result.model_dump()
        records = list(result.records)
        if mutation == "missing":
            records.pop()
        elif mutation == "duplicate":
            records[1] = records[0]
        elif mutation == "reorder":
            records.reverse()
        elif mutation == "unfinished":
            records[0] = initial[probe.phase.calls[0].operation_id]
        else:
            changed["completed_at"] = probe.phase.preview.phase.deadline_at
        changed["records"] = records
        with pytest.raises(ValueError):
            GamalyticPhaseResult.model_validate(changed)
        # Completing one call does not reset the original phase clock.
        changed["completed_at"] = result.completed_at - timedelta(seconds=3)
        with pytest.raises(ValueError):
            GamalyticPhaseResult.model_validate(changed)

    asyncio.run(run())
