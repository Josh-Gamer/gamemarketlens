"""Offline journal adapter acknowledgements; no source I/O or commit."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.gamalytic_collection import (
    GamalyticAction,
    PostgresqlGamalyticCollectionRepository,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_read import Result
    from test_automatic_gamalytic_reserve import record
    from test_gamalytic_collection_receipt import DEADLINE, DONE
    from test_gamalytic_collection_record import (
        DISPATCHED,
        allowance,
        initial,
        projected,
    )
    from test_gamalytic_phase_binding import Kind, phase
else:
    from tests.unit.test_automatic_gamalytic_read import Result
    from tests.unit.test_automatic_gamalytic_reserve import record
    from tests.unit.test_gamalytic_collection_receipt import DEADLINE, DONE
    from tests.unit.test_gamalytic_collection_record import (
        DISPATCHED,
        allowance,
        initial,
        projected,
    )
    from tests.unit.test_gamalytic_phase_binding import Kind, phase


class Writer:
    def __init__(self, raw: object) -> None:
        self.raw = raw
        self.calls: list[tuple[str, object]] = []

    def execute(self, statement: object, parameters: object = None) -> Result:
        sql = str(statement)
        self.calls.append((sql, parameters))
        assert sql.startswith(("SET LOCAL", "SELECT gmi.", "SELECT set_config("))
        if isinstance(self.raw, Exception) and parameters is not None:
            raise self.raw
        return Result(self.raw)


def repository(
    writer: Writer, owner: UUID | None = None
) -> PostgresqlGamalyticCollectionRepository:
    return PostgresqlGamalyticCollectionRepository(
        cast(Session, writer), owner or UUID(int=1), lambda: None
    )


def chain() -> tuple[GamalyticCollectionRecord, ...]:
    final = projected()
    call = final.binding
    reserved = GamalyticCollectionRecord.start(call, allowance(call))
    dispatched = GamalyticCollectionRecord(
        binding=call,
        revision=2,
        receipt=initial(call).dispatch(call, DISPATCHED),
        allowance=allowance(call, "dispatched"),
        snapshot=None,
    )
    assert final.receipt.observation is not None
    returned = GamalyticCollectionRecord(
        binding=call,
        revision=3,
        receipt=dispatched.receipt.observe(final.receipt.observation, DONE),
        allowance=allowance(call, "finished"),
        snapshot=None,
    )
    return reserved, dispatched, returned, final


@pytest.mark.parametrize(
    "index,action", [(0, "dispatch"), (1, "observe"), (2, "publish")]
)
def test_exact_acknowledgements(index: int, action: GamalyticAction) -> None:
    sequence = chain()
    prior, result = sequence[index], sequence[index + 1]
    writer = Writer(result.model_dump(mode="json"))
    options: dict[str, Any] = {}
    if action == "observe":
        options["observation"] = result.receipt.observation
    elif action == "publish":
        options["snapshot"] = result.snapshot
    assert repository(writer).command(prior, action, **options) == result
    assert len(writer.calls) == 3
    assert writer.calls[-1][1] == dict(
        owner=prior.binding.owner_user_id,
        operation=prior.binding.operation_id,
        binding=prior.binding.sha256,
        revision=prior.revision,
        action=action,
        content=canonical(result.receipt.observation)
        if action == "observe" and result.receipt.observation
        else canonical(result.snapshot)
        if action == "publish" and result.snapshot
        else None,
    )


@pytest.mark.parametrize("action", ["fail", "transport_failed", "release"])
def test_exact_late_accounting(action: GamalyticAction) -> None:
    reserved, dispatched, returned, _ = chain()
    later = DEADLINE + timedelta(seconds=1)
    if action == "release":
        prior = reserved
        receipt = prior.receipt.release(prior.binding, "source_wait_expired", later)
        quota = allowance(prior.binding, "released", finished_at=later)
        reason = "source_wait_expired"
    elif action == "transport_failed":
        prior = dispatched
        receipt = prior.receipt.transport_failed(
            prior.binding, "gamalytic_timeout", later
        )
        quota = allowance(prior.binding, "finished", finished_at=later)
        reason = "gamalytic_timeout"
    else:
        prior = returned
        receipt = prior.receipt.fail(prior.binding, "gamalytic_timeout", later)
        quota = prior.allowance
        reason = "gamalytic_timeout"
    result = GamalyticCollectionRecord(
        binding=prior.binding,
        revision=prior.revision + 1,
        receipt=receipt,
        allowance=quota,
        snapshot=None,
    )
    writer = Writer(result.model_dump(mode="json"))
    assert repository(writer).command(prior, action, reason=cast(Any, reason)) == result
    assert len(writer.calls) == 3


@pytest.mark.parametrize("raw", [False, None, 1, "true", {}, []])
def test_current_check_requires_boolean_true(raw: object) -> None:
    writer = Writer(raw)
    with pytest.raises(ResearchCostUnavailable):
        repository(writer).require_current(chain()[0])
    assert len(writer.calls) == 3


def test_current_check_preserves_saved_call_binding() -> None:
    writer = Writer(True)
    prior = chain()[0]
    repository(writer).require_current(prior)
    assert writer.calls[-1][1] == dict(
        owner=prior.binding.owner_user_id,
        operation=prior.binding.operation_id,
        binding=prior.binding.sha256,
    )


@pytest.mark.parametrize(
    "field", ["version", "binding", "revision", "receipt", "allowance", "snapshot"]
)
def test_missing_acknowledgement_is_not_silently_defaulted(field: str) -> None:
    prior, sent, _, _ = chain()
    raw = sent.model_dump(mode="json")
    raw.pop(field)
    writer = Writer(raw)
    with pytest.raises(ResearchCostUnavailable):
        repository(writer).command(prior, "dispatch")


@pytest.mark.parametrize("raw", [None, [], {}, "private-response"])
def test_invalid_response_cannot_become_a_source_gap(raw: object) -> None:
    with pytest.raises(ResearchCostUnavailable) as error:
        repository(Writer(raw)).command(chain()[0], "dispatch")
    assert "private-response" not in str(error.value)


def test_different_valid_transition_cannot_acknowledge_requested_command() -> None:
    prior, _, _, final = chain()
    with pytest.raises(ResearchCostUnavailable):
        repository(Writer(final.model_dump(mode="json"))).command(prior, "dispatch")


def test_no_duplicate_dispatch_or_wrong_owner_sql() -> None:
    writer = Writer(None)
    with pytest.raises(ResearchCostUnavailable):
        repository(writer).command(chain()[1], "dispatch")
    with pytest.raises(ResearchCostUnavailable):
        repository(writer, UUID(int=9)).command(chain()[0], "dispatch")
    assert not writer.calls


def test_unknown_database_failure_propagates_without_retry() -> None:
    failure = RuntimeError("synthetic database connection ended")
    writer = Writer(failure)
    with pytest.raises(RuntimeError) as error:
        repository(writer).command(chain()[0], "dispatch")
    assert error.value is failure
    assert len(writer.calls) == 3


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("state", ["reserved", "denied", "dispatched"])
def test_reservation_preserves_exact_call_and_prior_outcome(
    kind: Kind, state: str
) -> None:
    value = phase(kind)
    saved = record(value, state)
    writer = Writer(saved.model_dump(mode="json"))
    repo = repository(writer, value.owner_user_id)
    result = repo.reserve(value, saved.binding.operation_id)
    assert result == saved
    assert len(writer.calls) == 3
    parameters = dict(
        owner=value.owner_user_id,
        attempt=value.attempt_id,
        content=canonical(value),
    )
    if kind == "comparisons":
        parameters["operation"] = saved.binding.operation_id
    assert writer.calls[-1][1] == parameters
    expected = "target" if kind == "target" else "comparison"
    assert f"reserve_automatic_gamalytic_{expected}(" in writer.calls[-1][0]


@pytest.mark.parametrize(
    "field", ["version", "binding", "revision", "receipt", "allowance", "snapshot"]
)
def test_comparison_reservation_never_defaults_missing_custody(field: str) -> None:
    value = phase("comparisons")
    saved = record(value, "reserved")
    raw = saved.model_dump(mode="json")
    raw.pop(field)
    writer = Writer(raw)
    with pytest.raises(ResearchCostUnavailable):
        repository(writer, value.owner_user_id).reserve(
            value, saved.binding.operation_id
        )
    assert len(writer.calls) == 3


def test_comparison_reservation_rejects_different_valid_record() -> None:
    value = phase("comparisons")
    foreign = record(phase("target"), "reserved")
    writer = Writer(foreign.model_dump(mode="json"))
    with pytest.raises(ResearchCostUnavailable):
        repository(writer, value.owner_user_id).reserve(
            value, value.calls[0].operation_id
        )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_reservation_rejects_wrong_owner_or_unplanned_call_before_sql(
    kind: Kind,
) -> None:
    value = phase(kind)
    writer = Writer(None)
    with pytest.raises(ResearchCostUnavailable):
        repository(writer, UUID(int=999)).reserve(value, value.calls[0].operation_id)
    with pytest.raises(ResearchCostUnavailable):
        repository(writer, value.owner_user_id).reserve(value, UUID(int=999))
    assert not writer.calls
