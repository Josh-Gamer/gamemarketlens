"""Independent commercial capture/release, without model or success mutation."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.owned_commercial import OwnedCommercialService
from game_market_intel.storage.commercial_read_snapshot import (
    StoredCommercialReadPhase,
    StoredCommercialReportSnapshot,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.commercial_report import (
    PostgresqlCommercialReportRepository,
)

if TYPE_CHECKING:
    from test_commercial_read_snapshot import capture
    from test_strategy_core import NOW
else:
    from tests.unit.test_commercial_read_snapshot import capture
    from tests.unit.test_strategy_core import NOW


def unit(raw: bytes, stored: StoredCommercialReportSnapshot | None) -> MagicMock:
    uow = MagicMock()
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.commercial_reports.read_report.return_value = stored

    def validated() -> Mock:
        uow.rollback.assert_called_once()
        uow.__exit__.assert_called_once()
        return Mock(report_json_bytes=raw)

    uow.automatic_reports.read_active_snapshot.return_value = Mock(
        validate=Mock(side_effect=validated)
    )
    return uow


def wire(stored: StoredCommercialReportSnapshot) -> dict[str, Any]:
    comparison = stored.comparison
    return dict(
        execution=stored.execution_content.hex(),
        audience_input=None,
        execution_sha256=stored.execution_sha256,
        attempt=stored.attempt.model_dump(mode="json"),
        phases=[
            dict(
                phase=row.phase,
                content=None if row.content is None else row.content.hex(),
                sha256=row.sha256,
            )
            for row in stored.phases
        ],
        comparison=None
        if comparison is None
        else dict(
            run_id=str(comparison.run_id),
            binding_sha256=comparison.binding_sha256,
            bundle_sha256=comparison.bundle_sha256,
            collected_at=comparison.collected_at.isoformat(),
        ),
    )


@pytest.mark.parametrize("channel", ["web", "pdf"])
@pytest.mark.parametrize("later", ["saved", "missing", "absent"])
def test_owned_read_retains_target_and_recaptures_without_success_or_execution(
    monkeypatch: pytest.MonkeyPatch,
    channel: Literal["web", "pdf"],
    later: str,
) -> None:
    raw, stored = capture(monkeypatch)
    owner, report = stored.owner, stored.report_id
    if later == "missing":
        stored = replace(
            stored,
            phases=(
                stored.phases[0],
                StoredCommercialReadPhase("commercial_comparisons", None, None),
            ),
            comparison=None,
        )
    selected = None if later == "absent" else stored
    units = [unit(raw, selected), unit(raw, selected)]
    factory, check = Mock(side_effect=units), Mock()
    before = stored.attempt.model_dump_json()
    result = OwnedCommercialService(
        factory, clock=lambda: NOW + timedelta(days=400)
    ).read(owner, report, channel=channel, check=check)
    assert result.original == raw
    assert (result.saved is None) == (later == "absent")
    if later == "missing":
        assert result.saved is not None
        assert [slot.state for slot in result.saved.phases] == ["saved", "not_saved"]
    assert factory.call_count == 2
    assert check.call_count >= 3
    assert stored.attempt.model_dump_json() == before
    assert not stored.attempt.successful_report
    for uow in units:
        uow.commit.assert_not_called()
        uow.strategy.command.assert_not_called()
        uow.news_outcomes.read_report.assert_not_called()


@pytest.mark.parametrize(
    "change", ["owner", "report", "deleted", "missing", "changed", "cleanup", "revoked"]
)
def test_final_read_rejects_lost_or_changed_custody(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    raw, stored = capture(monkeypatch, comparison=False)
    first, last = unit(raw, stored), unit(raw, stored)
    expected: type[Exception] = ResearchCostUnavailable
    if change == "owner":
        last.commercial_reports.read_report.return_value = replace(
            stored, owner=UUID(int=909)
        )
    elif change == "report":
        last.commercial_reports.read_report.return_value = replace(
            stored, report_id="report-000000000099"
        )
    elif change == "deleted":
        expected = PersistenceNotFoundError
        last.automatic_reports.read_active_snapshot.side_effect = expected()
    elif change == "missing":
        last.commercial_reports.read_report.return_value = None
    elif change == "changed":
        last.commercial_reports.read_report.return_value = replace(
            stored, phases=(StoredCommercialReadPhase("commercial_target", None, None),)
        )
    elif change == "cleanup":
        expected = RuntimeError
        last.rollback.side_effect = expected("Synthetic cleanup failure.")
    check = Mock()

    def current_access() -> None:
        if change == "revoked" and last.__exit__.called:
            raise ResearchCostUnavailable()

    check.side_effect = current_access
    with pytest.raises(expected):
        OwnedCommercialService(
            Mock(side_effect=[first, last]),
            clock=lambda: NOW + timedelta(days=400),
        ).read(stored.owner, stored.report_id, channel="web", check=check)
    first.commit.assert_not_called()
    last.commit.assert_not_called()


@pytest.mark.parametrize("empty", [False, True])
def test_repository_reads_one_fixed_owner_bound_function(
    monkeypatch: pytest.MonkeyPatch, empty: bool
) -> None:
    _, stored = capture(monkeypatch)
    session, active = Mock(), Mock()
    session.execute.return_value.scalar_one.return_value = (
        None if empty else wire(stored)
    )
    result = PostgresqlCommercialReportRepository(
        session, stored.owner, active
    ).read_report(stored.report_id)
    assert result == (None if empty else stored)
    active.assert_called_once()
    statement, parameters = session.execute.call_args.args
    assert str(statement) == "SELECT gmi.read_saved_gamalytic_report(:owner,:report)"
    assert parameters == dict(owner=stored.owner, report=stored.report_id)
    assert session.execute.call_count == 3
    session.commit.assert_not_called()


@pytest.mark.parametrize("change", ["extra", "missing", "oversize", "odd_hex", "slots"])
def test_repository_refuses_malformed_capture(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    _, stored = capture(monkeypatch, comparison=False)
    value = wire(stored)
    if change == "extra":
        value["secret"] = "synthetic"
    elif change == "missing":
        del value["execution_sha256"]
    elif change == "oversize":
        value["execution"] = "00" * 65537
    elif change == "odd_hex":
        value["phases"][0]["content"] = "a"
    else:
        value["phases"] = []
    session = Mock()
    session.execute.return_value.scalar_one.return_value = value
    with pytest.raises(ValueError):
        PostgresqlCommercialReportRepository(session, stored.owner, Mock()).read_report(
            stored.report_id
        )
    session.commit.assert_not_called()


def test_inactive_repository_stops_before_sql() -> None:
    session = Mock()
    with pytest.raises(ResearchCostUnavailable):
        PostgresqlCommercialReportRepository(
            session, UUID(int=1), Mock(side_effect=ResearchCostUnavailable())
        ).read_report("report-000000000001")
    session.execute.assert_not_called()
