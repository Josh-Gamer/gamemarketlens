"""Protected capacity, exact replay and immutable historical metadata contracts."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.research_reports.published_results import (
    EligibleAutomaticReportOperation,
)
from game_market_intel.research_reports.report_history_validation import (
    HISTORICAL_RETENTION,
    RETENTION_METADATA,
    TEST_ACCOUNT_RETENTION,
    prepare_automatic_report_publication,
    validate_active_report,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.postgresql.report_history_repositories import (
    PostgresqlAutomaticReportRepository,
)
from game_market_intel.storage.report_history_page import OwnedReportCapacity
from game_market_intel.storage.report_history_ports import (
    AutomaticReportPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
    AutomaticReportIntegrityError,
)
from tools.verification.postgresql_foundation import (
    LEGACY_REPORT_OPERATIONS,
    _report_fixture,
    _report_request,
)

NOW = datetime(2026, 9, 10, tzinfo=UTC)


@pytest.mark.parametrize("operation", LEGACY_REPORT_OPERATIONS)
@pytest.mark.parametrize("count", range(6))
def test_new_publication_admits_only_zero_through_four(
    operation: EligibleAutomaticReportOperation, count: int
) -> None:
    owner = uuid4()
    fixtures = [
        _report_fixture(owner, f"report-{index:012x}", operation)
        for index in range(count)
    ]
    bundles = tuple((item.row, tuple(item.artifacts)) for item in fixtures)
    before = copy.deepcopy(bundles)
    candidate = _report_fixture(owner, "report-ffffffffffff", operation)
    prepared = prepare_automatic_report_publication(
        _report_request(operation, "report-ffffffffffff")
    )
    repository = PostgresqlAutomaticReportRepository(
        MagicMock(spec=Session), owner_user_id=owner, assert_active=lambda: None
    )
    snapshots = [(), bundles, bundles + ((candidate.row, tuple(candidate.artifacts)),)]
    with (
        patch.object(type(repository), "_lock_owner") as lock,
        patch.object(
            type(repository),
            "_product_policy",
            return_value=AccountProductPolicy(owner, False),
        ),
        patch.object(type(repository), "_snapshots", side_effect=snapshots),
        patch.object(type(repository), "_insert") as insert,
        patch.object(type(repository), "_retire") as retire,
    ):
        if count == 5:
            with pytest.raises(AutomaticReportCapacityFullError):
                repository.stage_publication(prepared, NOW)
            insert.assert_not_called()
        else:
            result = repository.stage_publication(prepared, NOW)
            assert result.outcome == "created"
            assert result.evicted_report_id is None
            assert insert.call_count == 3
            assert insert.call_args_list[0].args[1]["retention_metadata"] == json.loads(
                RETENTION_METADATA
            )
        lock.assert_called_once()
        retire.assert_not_called()
    assert bundles == before


@pytest.mark.parametrize("count", [5, 6])
def test_exact_replay_at_capacity_and_over_capacity_integrity(count: int) -> None:
    owner = uuid4()
    operation: EligibleAutomaticReportOperation = (
        "research_report_igdb_game_profile_run"
    )
    fixtures = [
        _report_fixture(owner, f"report-{index:012x}", operation)
        for index in range(count)
    ]
    bundles = tuple((item.row, tuple(item.artifacts)) for item in fixtures)
    prepared = prepare_automatic_report_publication(
        _report_request(operation, "report-000000000000")
    )
    repository = PostgresqlAutomaticReportRepository(
        MagicMock(spec=Session), owner_user_id=owner, assert_active=lambda: None
    )
    with (
        patch.object(type(repository), "_lock_owner"),
        patch.object(
            type(repository),
            "_product_policy",
            return_value=AccountProductPolicy(owner, False),
        ),
        patch.object(
            type(repository), "_snapshots", side_effect=[(bundles[0],), bundles]
        ),
        patch.object(type(repository), "_insert") as insert,
        patch.object(type(repository), "_retire") as retire,
    ):
        if count == 5:
            result = repository.stage_publication(prepared, NOW)
            assert result.outcome == "replayed"
            assert result.evicted_report_id is None
        else:
            with pytest.raises(AutomaticReportIntegrityError):
                repository.stage_publication(prepared, NOW)
        insert.assert_not_called()
        retire.assert_not_called()


@pytest.mark.parametrize(
    "policy", [HISTORICAL_RETENTION, RETENTION_METADATA, TEST_ACCOUNT_RETENTION]
)
@pytest.mark.parametrize("operation", LEGACY_REPORT_OPERATIONS)
def test_exact_old_and_new_policy_read_without_rewriting_originals(
    policy: bytes, operation: EligibleAutomaticReportOperation
) -> None:
    owner = uuid4()
    fixture = _report_fixture(owner, "report-0123456789ab", operation)
    fixture.row["retention_metadata"] = json.loads(policy)
    before = copy.deepcopy((fixture.row, fixture.artifacts))
    detail = validate_active_report(fixture.row, fixture.artifacts, owner)
    assert detail.report_markdown_bytes == fixture.artifacts[0]["content"]
    assert detail.report_json_bytes == fixture.artifacts[1]["content"]
    assert (fixture.row, fixture.artifacts) == before
    fixture.row["retention_metadata"]["unexpected"] = True
    with pytest.raises(AutomaticReportIntegrityError):
        validate_active_report(fixture.row, fixture.artifacts, owner)


@pytest.mark.parametrize("count", range(7))
def test_service_capacity_is_owner_bound_and_closes_read_uow(count: int) -> None:
    owner = uuid4()
    uow = MagicMock(spec=AutomaticReportPersistenceUnitOfWork)
    uow.owner_user_id = owner
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    capture = uow.automatic_reports.read_capacity_snapshot
    if count <= 5:
        capture.return_value.validate.return_value = OwnedReportCapacity(
            AccountProductPolicy(owner, False), count
        )
    else:
        capture.side_effect = AutomaticReportIntegrityError()
    service = OwnedAutomaticReportHistoryService(
        lambda _: cast(AutomaticReportPersistenceUnitOfWork, uow), clock=lambda: NOW
    )
    if count < 5:
        service.require_capacity(owner)
    else:
        with pytest.raises(
            AutomaticReportCapacityFullError
            if count == 5
            else AutomaticReportIntegrityError
        ):
            service.require_capacity(owner)
    uow.rollback.assert_called_once()
    uow.commit.assert_not_called()
    uow.__exit__.assert_called_once()


@pytest.mark.parametrize("result", [None, [], "0", (object(),)])
def test_unknown_capacity_fails_closed(result: Any) -> None:
    owner = uuid4()
    service = OwnedAutomaticReportHistoryService(MagicMock(), clock=lambda: NOW)
    with patch.object(service, "_execute", return_value=result):
        with pytest.raises(AutomaticReportIntegrityError):
            service.require_capacity(owner)


def test_capacity_domain_error_survives_execute_translation() -> None:
    owner = uuid4()
    uow = MagicMock(spec=AutomaticReportPersistenceUnitOfWork)
    uow.owner_user_id = owner
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.automatic_reports.stage_publication.side_effect = (
        AutomaticReportCapacityFullError()
    )
    service = OwnedAutomaticReportHistoryService(
        lambda _: cast(AutomaticReportPersistenceUnitOfWork, uow), clock=lambda: NOW
    )
    with pytest.raises(AutomaticReportCapacityFullError):
        service.publish(
            owner,
            _report_request(
                "research_report_igdb_game_profile_run", "report-ffffffffffff"
            ),
        )
    uow.rollback.assert_called_once()
    uow.commit.assert_not_called()
