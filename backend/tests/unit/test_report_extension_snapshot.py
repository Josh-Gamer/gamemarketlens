"""Reader transactions end before expensive validation; corrupt data stays closed."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.report_extension_snapshot import (
    StoredStrategyPayload,
    StoredTranslationSnapshot,
)
from tools.verification.publication_fixtures import NOW, canonical

if TYPE_CHECKING:
    from test_report_language_versions import ATTEMPT, OWNER, artifact
    from test_strategy_core import saved as strategy_fixture
    from test_strategy_provider import plan as strategy_plan_fixture
else:
    from tests.unit.test_report_language_versions import ATTEMPT, OWNER, artifact
    from tests.unit.test_strategy_core import saved as strategy_fixture
    from tests.unit.test_strategy_provider import plan as strategy_plan_fixture


@pytest.fixture(scope="module")
def original() -> bytes:
    value = json.loads(canonical("bilingual-no-image"))
    value["descriptor"]["report_language"] = "zh-CN"
    return json.dumps(value).encode()


def unit(original: bytes) -> MagicMock:
    uow = MagicMock()
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False

    def validate() -> Any:
        uow.rollback.assert_called_once()
        uow.__exit__.assert_called_once()
        return SimpleNamespace(report_json_bytes=original)

    uow.automatic_reports.read_active_snapshot.return_value.validate.side_effect = (
        validate
    )
    uow.report_translation.read_snapshot.return_value = None
    uow.report_translation.command.return_value = None
    uow.report_translation.revisions.return_value = ()
    uow.strategy.read_product_snapshot.return_value = None
    uow.strategy.command.return_value = None
    return uow


def completed(original: bytes, language: ReportLanguage = "zh-CN") -> tuple[Any, Any]:
    saved = artifact(original, language)
    payload = saved.artifact_bytes(owner=OWNER, canonical=original)
    captured = StoredTranslationSnapshot.capture(
        payload, OWNER, saved.binding.report_id, language, None
    )
    receipt = TranslationAttempt(
        attempt_id=ATTEMPT,
        binding=saved.binding,
        created_at=NOW,
        updated_at=NOW,
        progress="completed",
        settled_usd_nano=0,
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
    )
    return captured, SimpleNamespace(receipt=receipt)


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_translation_snapshots_preserve_reader_and_binding(
    original: bytes, language: ReportLanguage
) -> None:
    captured, _ = completed(original, language)
    saved = captured.validate(original)
    assert saved == artifact(original, language)
    assert "payload" not in repr(captured) and original.decode() not in repr(captured)
    for changed in (
        replace(captured, owner=UUID(int=999)),
        replace(captured, report_id="report-ffffffffffff"),
        replace(captured, language="en" if language != "en" else "zh-CN"),
        replace(captured, attempt_id=UUID(int=999)),
        replace(captured, revision=UUID(int=999)),
    ):
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            changed.validate(original)
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        captured.validate(original + b" ")


@pytest.mark.parametrize(
    "reader", ["read", "initial", "language", "revisions", "strategy"]
)
def test_no_extension_reader_validates_before_close(
    original: bytes, reader: str
) -> None:
    units: list[MagicMock] = []

    def factory(_owner: UUID) -> Any:
        value = unit(original)
        units.append(value)
        return value

    service = OwnedReportTranslationService(factory)
    report = json.loads(original)["report"]["report_id"]
    if reader == "read":
        result: Any = service.read(OWNER, report)
    elif reader == "initial":
        result = service.read_initial(OWNER, report)
    elif reader == "language":
        result = service.read_language(OWNER, report, "en")
    elif reader == "revisions":
        result = service.revisions(OWNER, report, "en")
    else:
        result = OwnedStrategyService(factory).read(OWNER, report)
    assert result is not None
    for value in units:
        value.automatic_reports.read_active.assert_not_called()
        value.commit.assert_not_called()
        value.rollback.assert_called_once()
        value.__exit__.assert_called_once()


@pytest.mark.parametrize("explicit_run", [False, True])
def test_no_strategy_attempt_closes_without_redundant_payload_query(
    original: bytes, explicit_run: bool
) -> None:
    value = unit(original)
    report = json.loads(original)["report"]["report_id"]
    service = OwnedStrategyService(MagicMock(return_value=value))
    if explicit_run:
        with pytest.raises(ResearchCostUnavailable):
            service.read(OWNER, report, run_id=UUID(int=999))
    else:
        view = service.read(OWNER, report)
        assert view.original == original and view.saved is None
        assert view.saved_receipt is None and view.latest_attempt is None
    value.strategy.command.assert_called_once_with(report, None, "inspect")
    value.strategy.read_snapshot.assert_not_called()
    value.strategy.read_product_snapshot.assert_not_called()
    value.rollback.assert_called_once()
    value.__exit__.assert_called_once()


def test_existing_strategy_attempt_never_skips_saved_payload(original: bytes) -> None:
    value = unit(original)
    report = json.loads(original)["report"]["report_id"]
    # A failed latest attempt does not remove an earlier completed artifact.
    latest = MagicMock(state="failed")
    receipt = MagicMock(state="completed", owner_user_id=OWNER)
    payload = MagicMock(reports=(report,))
    saved: SavedStrategy = MagicMock(
        spec_set=strategy_fixture()[0],
        artifact=SimpleNamespace(
            bundle=SimpleNamespace(scope=SimpleNamespace(subjects=[]))
        ),
    )

    def validate(*_args: object) -> Any:
        value.rollback.assert_called_once()
        value.__exit__.assert_called_once()
        return saved

    payload.validate.side_effect = validate
    value.strategy.command.return_value = latest
    value.strategy.read_product_snapshot.return_value = (payload, receipt)
    view = OwnedStrategyService(MagicMock(return_value=value)).read(OWNER, report)
    value.strategy.read_product_snapshot.assert_called_once_with(
        report, None, shared_read=True
    )
    assert view.saved is saved and view.saved_receipt is receipt
    assert view.latest_attempt is latest


@pytest.mark.parametrize("cleanup", ["rollback", "__exit__"])
@pytest.mark.parametrize(
    "reader", ["read", "initial", "language", "revisions", "strategy"]
)
def test_cleanup_failure_releases_no_validated_result(
    original: bytes, cleanup: str, reader: str
) -> None:
    value = unit(original)
    getattr(value, cleanup).side_effect = RuntimeError("synthetic cleanup failure")
    service = OwnedReportTranslationService(MagicMock(return_value=value))
    report = json.loads(original)["report"]["report_id"]
    with pytest.raises(RuntimeError, match="synthetic cleanup"):
        if reader == "read":
            service.read(OWNER, report)
        elif reader == "initial":
            service.read_initial(OWNER, report)
        elif reader == "language":
            service.read_language(OWNER, report, "en")
        elif reader == "revisions":
            service.revisions(OWNER, report, "en")
        else:
            OwnedStrategyService(MagicMock(return_value=value)).read(OWNER, report)
    value.automatic_reports.read_active_snapshot.return_value.validate.assert_not_called()


@pytest.mark.parametrize("legacy", [False, True])
def test_saved_translation_validation_is_detached(
    original: bytes, legacy: bool
) -> None:
    value = unit(original)
    captured, recorded = completed(original)
    value.report_translation.read_snapshot.return_value = captured
    value.report_translation.command.return_value = recorded
    service = OwnedReportTranslationService(MagicMock(return_value=value))
    validate = StoredTranslationSnapshot.validate

    def outside(item: StoredTranslationSnapshot, raw: bytes) -> Any:
        value.rollback.assert_called_once()
        value.__exit__.assert_called_once()
        return validate(item, raw)

    with patch.object(StoredTranslationSnapshot, "validate", outside):
        view = (
            service.read(OWNER, captured.report_id)
            if legacy
            else service.read_language(OWNER, captured.report_id, "zh-CN")
        )
    assert view.saved is not None and view.original == original
    assert all(
        call.args[2] == "inspect"
        for call in value.report_translation.command.call_args_list
    )
    value.commit.assert_not_called()


def test_old_revision_is_readable_after_newer_failure(original: bytes) -> None:
    value = unit(original)
    captured, recorded = completed(original)
    failed = recorded.receipt.model_copy(
        update={
            "attempt_id": UUID(int=777),
            "progress": "failed_after_settlement",
            "dispatched_at": NOW,
            "artifact_sha256": None,
        }
    )
    value.report_translation.read_snapshot.return_value = captured
    value.report_translation.command.side_effect = [
        SimpleNamespace(receipt=failed),
        recorded,
        None,
    ]
    view = OwnedReportTranslationService(MagicMock(return_value=value)).read_language(
        OWNER, captured.report_id, "zh-CN", revision=ATTEMPT
    )
    assert view.saved is not None and view.saved.attempt_id == ATTEMPT
    assert view.attempt == failed and view.latest_complete is None


@pytest.mark.parametrize("fault", ["absent", "receipt", "completed_missing"])
def test_language_pairing_stays_fail_closed(original: bytes, fault: str) -> None:
    value = unit(original)
    captured, recorded = completed(original)
    value.report_translation.read_snapshot.return_value = (
        None if fault != "receipt" else captured
    )
    value.report_translation.command.return_value = (
        recorded if fault == "completed_missing" else None
    )
    with pytest.raises(ResearchCostUnavailable):
        OwnedReportTranslationService(MagicMock(return_value=value)).read_language(
            OWNER,
            captured.report_id,
            "zh-CN",
            revision=ATTEMPT if fault == "absent" else None,
        )


def test_strategy_snapshot_checks_hash_receipt_subjects_and_figures() -> None:
    saved, _ = strategy_fixture()
    payload = saved.model_dump_json().encode()
    captured = StoredStrategyPayload.capture(payload)
    report = captured.reports[0]
    receipt = MagicMock(
        plan=strategy_plan_fixture(),
        state="completed",
        run_id=captured.selected,
        report_id=report,
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
    )
    assert captured.validate(report, receipt) == saved
    for changed in (
        replace(captured, selected=UUID(int=999)),
        replace(captured, reports=captured.reports[::-1]),
        replace(captured, payload=payload + b" "),
    ):
        with pytest.raises(ResearchCostUnavailable):
            changed.validate(report, receipt)
    altered = json.loads(payload)
    altered["figures"][1]["rows"][0]["extent"] = 999
    with pytest.raises(ValueError):
        StoredStrategyPayload.capture(json.dumps(altered).encode()).validate(
            report, receipt
        )


@pytest.mark.parametrize(
    "payload",
    [b"", b"[]", b"{}", b"x" * 1_048_577],
    ids=["empty", "array", "missing-fields", "over-byte-bound"],
)
def test_malformed_extension_bytes_never_become_readable(payload: bytes) -> None:
    with pytest.raises((ResearchCostUnavailable, ValueError)):
        StoredStrategyPayload.capture(payload)
    with pytest.raises((ResearchCostUnavailable, ValueError)):
        StoredTranslationSnapshot.capture(
            payload, OWNER, "report-000000000000", "en", None
        )
