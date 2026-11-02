"""Untouched expired phases require current recapture and an atomic omission seal."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, cast

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.gamalytic_collection import (
    PostgresqlGamalyticCollectionRepository,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_read import Reader, Result
    from test_expired_commercial_input import captured
    from test_gamalytic_collection_repository import Writer, repository
    from test_gamalytic_phase_binding import Kind
    from test_owned_commercial_expiry import expired
    from test_owned_commercial_phase import CoordinatorProbe
else:
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_read import Reader, Result
    from tests.unit.test_expired_commercial_input import captured
    from tests.unit.test_gamalytic_collection_repository import Writer, repository
    from tests.unit.test_gamalytic_phase_binding import Kind
    from tests.unit.test_owned_commercial_expiry import expired
    from tests.unit.test_owned_commercial_phase import CoordinatorProbe


def untouched(kind: Kind) -> CoordinatorProbe:
    probe = expired(kind)
    value, news, _ = captured(kind)
    probe.unit.gamalytic_collection.expire_phase.side_effect = lambda *_: (
        probe.persisted
    )
    probe.unit.gamalytic_collection.capture_expired.return_value = (
        snapshot(value),
        canonical(value.current_policy),
        probe.now,
    )
    probe.unit.strategy.capture_automatic_news_phase.return_value = (
        news,
        canonical(value.current_policy),
        canonical(value.checkpoint),
        probe.now,
    )

    def seal(binding: GamalyticPhaseBinding) -> GamalyticPhaseResult:
        assert binding == probe.phase
        return probe.publish(
            GamalyticPhaseResult(
                version="gamalytic-phase-result-v3",
                binding=binding,
                records=(),
                completed_at=probe.now,
            )
        )

    probe.unit.gamalytic_collection.seal_unstarted.side_effect = seal
    return probe


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_untouched_phase_seals_once_without_dispatch_or_renewing_clock(
    kind: Kind,
) -> None:
    probe = untouched(kind)
    original = probe.progress.checkpoint

    async def run() -> None:
        with probe.scope():
            result = await probe.run_owned()
            replay = await probe.run_owned()
        assert result == replay == probe.persisted
        assert result.binding.preview.phase == original.current
        assert result.completed_at == probe.now and not result.records
        assert probe.requests == 0 and not probe.reservations
        assert probe.actions == ["seal"]
        probe.unit.gamalytic_collection.capture_expired.assert_called_once()
        probe.unit.gamalytic_collection.seal_unstarted.assert_called_once()
        probe.unit.gamalytic_collection.reserve.assert_not_called()
        assert probe.progress.checkpoint == original
        assert not probe.progress.attempt.successful_report

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_unstarted_seal_commit_loss_is_unknown_and_not_retried(kind: Kind) -> None:
    probe = untouched(kind)
    probe.fail_commit = "seal"

    async def run() -> None:
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.run_owned()
        assert probe.persisted is not None
        assert probe.requests == 0 and probe.actions == ["seal"]
        probe.unit.gamalytic_collection.seal_unstarted.assert_called_once()

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize(
    "change", ["capture", "checkpoint", "policy", "revoked", "product"]
)
def test_reconstruction_changes_cannot_be_turned_into_an_omission(
    kind: Kind, change: str
) -> None:
    probe = untouched(kind)
    command = probe.unit.gamalytic_collection.capture_expired
    raw, policy, stamp = command.return_value
    raw = dict(raw)
    if change == "capture":
        command.side_effect = ResearchCostUnavailable()
    elif change == "checkpoint":
        raw["checkpoint_sha256"] = "f" * 64
    elif change == "policy":
        policy = b"{}"
    else:

        def after_read(*_: object) -> tuple[object, bytes, object]:
            if change == "revoked":
                probe.revoked = True
            else:
                probe.now = probe.progress.execution.deadline_at
            return raw, policy, stamp

        command.side_effect = after_read
    command.return_value = raw, policy, stamp

    async def run() -> None:
        with (
            probe.scope(),
            pytest.raises(
                (
                    ValueError,
                    PermissionError,
                    PersistenceConflictError,
                    ResearchCostUnavailable,
                )
            ),
        ):
            await probe.run_owned()
        assert probe.persisted is None and probe.requests == 0
        probe.unit.gamalytic_collection.seal_unstarted.assert_not_called()
        probe.unit.commit.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_expiry_during_input_capture_uses_same_untouched_closure(kind: Kind) -> None:
    probe = untouched(kind)
    probe.now -= timedelta(seconds=1)
    probe.lease = probe.lease.model_copy(update=dict(claimed_at=probe.now))
    probe.claim = replace(probe.claim, lease=probe.lease)
    method = (
        probe.unit.gamalytic_collection.capture_target
        if kind == "target"
        else probe.unit.strategy.capture_automatic_news_phase
    )
    prior = method.return_value

    def cross_deadline(*_: object) -> object:
        method.side_effect = None
        probe.now = probe.phase.preview.phase.deadline_at
        return (*prior[:-1], probe.now - timedelta(seconds=1))

    method.side_effect = cross_deadline
    if kind == "comparisons":
        # Initial active capture needs its ordinary, pre-expiry server time.
        method.return_value = (*prior[:-1], probe.phase.preview.phase.deadline_at)

    async def run() -> None:
        with probe.scope():
            result = await probe.run_owned()
        assert result == probe.persisted and probe.requests == 0
        probe.unit.gamalytic_collection.seal_unstarted.assert_called_once()

    asyncio.run(run())


class ExpiredReader(Reader):
    def execute(self, command: object, params: object = None) -> Result:
        sql = str(command)
        if sql.startswith("SELECT gmi.capture_expired_gamalytic_input("):
            self.calls.append((sql, params))
            return Result(self.document)
        return super().execute(command, params)


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_expired_repository_capture_uses_fixed_guarded_command(kind: Kind) -> None:
    value, _, binding = captured(kind)
    reader = ExpiredReader(value)
    reader.stamp = binding.preview.phase.deadline_at
    repo = PostgresqlGamalyticCollectionRepository(
        cast(Session, reader), value.context.owner_user_id, lambda: None
    )
    raw, policy, stamp = repo.capture_expired(value.execution, binding.preview.phase)
    assert raw == snapshot(value) and policy == canonical(value.current_policy)
    assert stamp == reader.stamp
    assert reader.calls[2] == (
        "SELECT gmi.capture_expired_gamalytic_input(:owner,:attempt,:execution,:phase)",
        dict(
            owner=value.context.owner_user_id,
            attempt=value.context.attempt_id,
            execution=value.execution.sha256,
            phase=binding.preview.phase.phase,
        ),
    )


def test_missing_registered_phase_is_explicit_absence_not_a_sealed_result() -> None:
    probe = expired()
    plan, clock = probe.progress.execution, probe.phase.preview.phase
    assert (
        repository(Writer(None), plan.owner_user_id).expire_phase(plan, clock) is None
    )


@pytest.mark.parametrize(
    "bad",
    [None, b"", b"{}", b" " * 524289],
    ids=["missing", "empty", "malformed", "oversize"],
)
def test_unstarted_writer_rejects_missing_or_malformed_acknowledgement(
    bad: object,
) -> None:
    probe = untouched("target")
    with pytest.raises(ResearchCostUnavailable):
        repository(Writer(bad)).seal_unstarted(probe.phase)


def test_unstarted_writer_accepts_only_exact_canonical_owned_result() -> None:
    probe = untouched("target")
    result = GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=probe.phase,
        records=(),
        completed_at=probe.now,
    )
    writer = Writer(canonical(result))
    assert repository(writer).seal_unstarted(probe.phase) == result
    assert writer.calls[-1] == (
        "SELECT gmi.seal_unstarted_gamalytic_phase(:owner,:attempt,:content)",
        dict(
            owner=probe.phase.owner_user_id,
            attempt=probe.phase.attempt_id,
            content=canonical(probe.phase),
        ),
    )
    with pytest.raises(ResearchCostUnavailable):
        repository(Writer(canonical(result) + b" ")).seal_unstarted(probe.phase)
