"""Pure preparation and explicit transaction outcomes for owned report history."""

from __future__ import annotations

import copy
import dataclasses
from datetime import UTC, datetime, timedelta
from typing import Any, Final, cast
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.published_results import (
    EligibleAutomaticReportOperation,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
    publication_matches,
    validate_active_report,
    validate_prepared_publication,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceOperationError,
    PersistenceValidationError,
)
from game_market_intel.storage.report_history_ports import (
    AutomaticReportPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCommitUncertainError,
    AutomaticReportPostCommitCloseError,
    AutomaticReportRegenerationUnavailableError,
    OwnedAutomaticReportDeletionResult,
    OwnedAutomaticReportPublicationResult,
)
from tools.verification.postgresql_foundation import (
    LEGACY_REPORT_OPERATIONS,
    _report_fixture,
    _report_request,
)

_OPERATION: Final = "research_report_igdb_game_profile_run"
_REPORT_ID = "report-0123456789ab"
_NOW = datetime(2026, 9, 10, tzinfo=UTC)


def _service(
    owner: UUID,
) -> tuple[OwnedAutomaticReportHistoryService, MagicMock, MagicMock]:
    uow = MagicMock(spec=AutomaticReportPersistenceUnitOfWork)
    uow.owner_user_id = owner
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    factory = MagicMock(return_value=uow)
    return OwnedAutomaticReportHistoryService(factory, clock=lambda: _NOW), uow, factory


@pytest.mark.parametrize("operation", LEGACY_REPORT_OPERATIONS)
def test_all_seven_families_prepare_and_validate_exact_stored_bytes(
    operation: EligibleAutomaticReportOperation,
) -> None:
    owner = uuid4()
    request = _report_request(operation, _REPORT_ID)
    prepared = prepare_automatic_report_publication(request)
    validate_prepared_publication(prepared)
    fixture = _report_fixture(owner, _REPORT_ID, operation)
    detail = validate_active_report(fixture.row, fixture.artifacts, owner)
    assert publication_matches(prepared, detail)
    assert detail.report_markdown_bytes is fixture.artifacts[0]["content"]
    assert detail.report_json_bytes is fixture.artifacts[1]["content"]
    assert repr(prepared) == "PreparedAutomaticReportPublication()"
    assert request.rendered_markdown not in repr(detail)


def test_preparation_detaches_nested_input_and_contains_only_immutable_values() -> None:
    request = _report_request(_OPERATION, _REPORT_ID)
    prepared = prepare_automatic_report_publication(request)
    original = copy.deepcopy(prepared)
    request.json_export.__dict__["markdown"] = "mutated private content"
    request.regeneration_descriptor.__dict__["igdb_id"] = 999
    request.operation_metadata.__dict__["igdb_source_id"] = "999"
    request.lineage.__dict__["refinement_note"] = "mutated private note"
    assert prepared == original
    assert all(
        type(getattr(prepared, field.name)) in (str, bytes, datetime, int, type(None))
        for field in dataclasses.fields(prepared)
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(prepared, "scope_sha256", "f" * 64)
    validate_prepared_publication(prepared)


@pytest.mark.parametrize(
    "update",
    [
        {"rendered_markdown": "private invalid content"},
        {"operation": "unsupported"},
        {"regeneration_descriptor": None},
        {"json_export": {"private": "malformed"}},
    ],
)
def test_invalid_request_is_rejected_before_factory(update: dict[str, object]) -> None:
    owner = uuid4()
    service, _, factory = _service(owner)
    request = _report_request(_OPERATION, _REPORT_ID).model_copy(update=update)
    with pytest.raises(PersistenceValidationError) as caught:
        service.publish(owner, request)
    factory.assert_not_called()
    assert "private" not in str(caught.value)


@pytest.mark.parametrize("field", ["markdown_sha256", "json_sha256", "scope_sha256"])
def test_forged_preparation_is_rejected(field: str) -> None:
    prepared = prepare_automatic_report_publication(
        _report_request(_OPERATION, _REPORT_ID)
    )
    changes: dict[str, Any] = {field: "f" * 64}
    forged = dataclasses.replace(prepared, **changes)
    with pytest.raises(PersistenceValidationError):
        validate_prepared_publication(forged)


def test_publish_returns_only_after_commit_and_clean_close() -> None:
    owner = uuid4()
    service, uow, factory = _service(owner)
    fixture = _report_fixture(owner, _REPORT_ID, _OPERATION)
    detail = validate_active_report(fixture.row, fixture.artifacts, owner)
    provisional = OwnedAutomaticReportPublicationResult("created", detail.report, None)
    uow.automatic_reports.stage_publication.return_value = provisional
    events: list[str] = []
    uow.commit.side_effect = lambda: events.append("commit")

    def close(*args: object) -> bool:
        events.append("close")
        return False

    uow.__exit__.side_effect = close
    result = service.publish(owner, _report_request(_OPERATION, _REPORT_ID))
    assert events == ["commit", "close"]
    assert result.committed and not provisional.committed
    factory.assert_called_once_with(owner)
    uow.rollback.assert_not_called()
    args = uow.automatic_reports.stage_publication.call_args.args
    assert args[1] == _NOW


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        ("commit_before", AutomaticReportCommitUncertainError),
        ("commit_after", AutomaticReportCommitUncertainError),
        ("close_after_commit", AutomaticReportPostCommitCloseError),
        ("operation", PersistenceOperationError),
    ],
)
def test_failure_categories_never_return_success_or_retry(
    failure: str,
    expected: type[Exception],
) -> None:
    owner = uuid4()
    service, uow, factory = _service(owner)
    request = _report_request(_OPERATION, _REPORT_ID)
    fixture = _report_fixture(owner, _REPORT_ID, _OPERATION)
    detail = validate_active_report(fixture.row, fixture.artifacts, owner)
    uow.automatic_reports.stage_publication.return_value = (
        OwnedAutomaticReportPublicationResult("created", detail.report, None)
    )
    private_error = RuntimeError("private SQL parameters and connection material")
    if failure.startswith("commit"):
        uow.commit.side_effect = private_error
    elif failure == "close_after_commit":
        uow.__exit__.side_effect = private_error
    else:
        uow.automatic_reports.stage_publication.side_effect = private_error
    with pytest.raises(expected) as caught:
        service.publish(owner, request)
    assert "private" not in str(caught.value)
    factory.assert_called_once()
    uow.automatic_reports.stage_publication.assert_called_once()
    if failure == "operation":
        uow.rollback.assert_called_once()
        uow.commit.assert_not_called()


def test_owner_binding_mismatch_is_rejected_before_entry() -> None:
    owner = uuid4()
    service, uow, _ = _service(owner)
    uow.owner_user_id = uuid4()
    with pytest.raises(PersistenceValidationError):
        service.list(owner)
    uow.__enter__.assert_not_called()


def test_reads_rollback_close_and_reconciliation_is_read_only() -> None:
    owner = uuid4()
    service, uow, factory = _service(owner)
    fixture = _report_fixture(owner, _REPORT_ID, _OPERATION)
    detail = validate_active_report(fixture.row, fixture.artifacts, owner)
    uow.automatic_reports.read_active_snapshot.return_value.validate.return_value = (
        detail
    )
    uow.automatic_reports.list_active_snapshot.return_value.validate.return_value = (
        detail.report,
    )
    uow.automatic_reports.read_reconciliation_state.return_value = detail
    request = _report_request(_OPERATION, _REPORT_ID)
    assert service.read(owner, _REPORT_ID) == detail
    assert service.list(owner) == (detail.report,)
    assert service.read_regeneration_context(owner, _REPORT_ID).scope_sha256
    assert service.reconcile_publication(owner, request).outcome == "present_exact"
    changed = request.model_copy(
        update={
            "lineage": request.lineage.model_copy(
                update={"refinement_note": "new note"}
            )
        }
    )
    assert service.reconcile_publication(owner, changed).outcome == "present_conflict"
    uow.automatic_reports.read_reconciliation_state.return_value = None
    assert service.reconcile_publication(owner, request).outcome == "indeterminate"
    assert factory.call_count == uow.rollback.call_count == uow.__exit__.call_count == 6
    uow.commit.assert_not_called()
    uow.automatic_reports.stage_publication.assert_not_called()
    uow.automatic_reports.stage_user_delete.assert_not_called()


def test_legacy_is_readable_but_has_no_regeneration_context() -> None:
    owner = uuid4()
    service, uow, _ = _service(owner)
    fixture = _report_fixture(owner, _REPORT_ID, _OPERATION, legacy=True)
    detail = validate_active_report(fixture.row, fixture.artifacts, owner)
    uow.automatic_reports.read_active_snapshot.return_value.validate.return_value = (
        detail
    )
    assert service.read(owner, _REPORT_ID).metadata_version == 1
    with pytest.raises(AutomaticReportRegenerationUnavailableError):
        service.read_regeneration_context(owner, _REPORT_ID)
    assert uow.rollback.call_count == 2


def test_delete_noop_still_requires_commit_and_clean_close() -> None:
    owner = uuid4()
    service, uow, _ = _service(owner)
    uow.automatic_reports.stage_user_delete.return_value = (
        OwnedAutomaticReportDeletionResult("no_op", _REPORT_ID)
    )
    assert service.delete(owner, _REPORT_ID).committed
    uow.commit.assert_called_once()
    uow.__exit__.assert_called_once()


@pytest.mark.parametrize("kind", ("multibyte_artifact", "note_nul"))
def test_storage_incompatible_input_is_rejected_before_factory(kind: str) -> None:
    owner = uuid4()
    service, _, factory = _service(owner)
    request = _report_request(_OPERATION, _REPORT_ID)
    if kind == "multibyte_artifact":
        request = request.model_copy(update={"rendered_markdown": "中" * 400_000})
    else:
        request = request.model_copy(
            update={
                "lineage": request.lineage.model_copy(
                    update={"refinement_note": "invalid\x00note"}
                )
            }
        )
    with pytest.raises(PersistenceValidationError):
        service.publish(owner, request)
    factory.assert_not_called()


def test_jsonb_projection_bounds_and_literal_escape_are_distinct() -> None:
    from game_market_intel.research_reports.report_history_validation import (
        validate_projection_bounds,
    )

    validate_projection_bounds({"provider_summary": {"text": r"\u0000"}})
    for value in (
        {"provider_summary": {"text": "\x00"}},
        {"provider_summary": {"text": "中" * 90_000}},
        {
            "provider_summary": {"text": "a" * 150_000},
            "retention_metadata": {"text": "b" * 150_000},
        },
    ):
        with pytest.raises(PersistenceValidationError):
            validate_projection_bounds(value)


def test_preparation_needs_no_filesystem_or_session_io(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import builtins
    from pathlib import Path

    from sqlalchemy.orm import Session

    request = _report_request(_OPERATION, _REPORT_ID)
    blocked = MagicMock(side_effect=AssertionError("Preparation attempted storage IO."))
    with monkeypatch.context() as isolated:
        isolated.setattr(builtins, "open", blocked)
        for name in ("open", "read_text", "read_bytes", "write_text", "write_bytes"):
            isolated.setattr(Path, name, blocked)
        isolated.setattr(Session, "__init__", blocked)
        prepared = prepare_automatic_report_publication(request)
        validate_prepared_publication(prepared)
    blocked.assert_not_called()


def test_invalid_owner_report_id_and_clock_are_bounded() -> None:
    owner = uuid4()
    service, uow, factory = _service(owner)
    with pytest.raises(PersistenceValidationError):
        service.read(owner, "private invalid ID")
    with pytest.raises(PersistenceValidationError):
        service.list(cast(UUID, "private owner"))
    factory.assert_not_called()
    bad_clock = OwnedAutomaticReportHistoryService(
        factory, clock=lambda: _NOW.replace(tzinfo=None) + timedelta(seconds=1)
    )
    with pytest.raises(PersistenceValidationError):
        bad_clock.publish(owner, _report_request(_OPERATION, _REPORT_ID))
    factory.assert_not_called()
    uow.commit.assert_not_called()
