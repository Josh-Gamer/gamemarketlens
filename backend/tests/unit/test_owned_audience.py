"""Owned audience capture/release without later model output or new work."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.owned_commercial import OwnedCommercialService
from game_market_intel.storage.commercial_read_snapshot import (
    StoredCommercialReadPhase,
    StoredCommercialReportSnapshot,
)
from game_market_intel.storage.postgresql.commercial_report import (
    PostgresqlCommercialReportRepository,
)

if TYPE_CHECKING:
    from test_automatic_language_profile import language_document
    from test_commercial_read_snapshot import capture
    from test_owned_commercial import unit, wire
else:
    from tests.unit.test_automatic_language_profile import language_document
    from tests.unit.test_commercial_read_snapshot import capture
    from tests.unit.test_owned_commercial import unit, wire


def encoded(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode("utf-8")


def audience_capture(
    *,
    missing: bool = False,
) -> tuple[bytes, StoredCommercialReportSnapshot, dict[str, Any]]:
    data = language_document(missing=missing)
    source = AutomaticNewsInput.capture(data)
    plan = source.execution
    assert source.attempt.original is not None
    stored = StoredCommercialReportSnapshot(
        owner=plan.owner_user_id,
        report_id=source.attempt.original.report_id,
        execution_content=bytes.fromhex(data["execution"]),
        execution_sha256=plan.sha256,
        attempt=source.attempt,
        phases=(
            StoredCommercialReadPhase("commercial_target", None, None),
            StoredCommercialReadPhase("commercial_comparisons", None, None),
        ),
        comparison=None,
        audience_input=encoded(data),
    )
    return source.original_bytes, stored, data


def read_at(stored: StoredCommercialReportSnapshot) -> datetime:
    assert stored.attempt.original is not None
    # This fixture has one-day retention. Twelve hours exceeds execution expiry
    # without silently extending its deliberately finite source custody.
    return stored.attempt.original.bound_at + timedelta(hours=12)


def read(raw: bytes, stored: StoredCommercialReportSnapshot) -> Any:
    return stored.present(raw, channel="web", now=read_at(stored), check=lambda: None)


@pytest.mark.parametrize("channel", ["web", "pdf"])
@pytest.mark.parametrize("missing", [False, True])
def test_owned_audience_survives_missing_commercial_news_and_strategy_models(
    channel: Literal["web", "pdf"],
    missing: bool,
) -> None:
    raw, stored, _ = audience_capture(missing=missing)
    assert stored.attempt.original is not None
    before = stored.attempt.model_dump_json()
    units = [unit(raw, stored), unit(raw, stored)]
    factory = Mock(side_effect=units)
    result = OwnedCommercialService(factory, clock=lambda: read_at(stored)).read(
        stored.owner, stored.report_id, channel=channel, check=lambda: None
    )
    assert result.saved is not None and result.saved.audience is not None
    assert result.saved.audience.state == "saved"
    material = result.saved.audience.material
    assert material is not None
    assert material.subjects
    assert any(s.source is not None for s in material.subjects)
    for item in material.subjects:
        if item.coverage is not None:
            assert item.state == ("unavailable" if missing else "available")
            assert item.coverage.absence == "unknown_not_unsupported"
    assert all(p.state == "not_saved" for p in result.saved.phases)
    assert stored.attempt.result is None and not stored.attempt.successful_report
    assert stored.attempt.model_dump_json() == before
    assert factory.call_count == 2
    public = result.saved.model_dump_json()
    assert all(
        secret not in public
        for secret in (
            "owner_user_id",
            "attempt_id",
            "request_sha256",
            "authorization_reference",
        )
    )
    for uow in units:
        uow.commit.assert_not_called()
        uow.news_outcomes.read_report.assert_not_called()
        uow.strategy.command.assert_not_called()


def test_missing_collection_is_explicit_and_not_a_language_support_claim() -> None:
    raw, stored, _ = audience_capture()
    result = read(raw, replace(stored, audience_input=None))
    assert result.audience.state == "not_saved"
    assert result.audience.material is None


def test_old_plan_remains_byte_compatible_and_rejects_unselected_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, old = capture(monkeypatch)
    result = read(raw, old)
    assert result.audience is None and "audience" not in result.model_dump()
    _, _, data = audience_capture()
    with pytest.raises(ValueError, match="Unselected audience"):
        read(raw, replace(old, audience_input=encoded(data)))


@pytest.mark.parametrize(
    "change",
    [
        "owner",
        "attempt",
        "request",
        "original",
        "execution",
        "target",
        "candidate",
        "collection",
        "bundle",
        "run_id",
        "missing_key",
    ],
)
def test_mismatched_or_corrupt_sealed_input_never_becomes_missing(change: str) -> None:
    raw, stored, data = audience_capture()
    if change in {"owner", "attempt", "request"}:
        field = {
            "owner": "owner_user_id",
            "attempt": "attempt_id",
            "request": "request_sha256",
        }[change]
        data["attempt"][field] = (
            "f" * 64 if change == "request" else "00000000-0000-0000-0000-000000000099"
        )
    elif change in {"original", "execution", "target", "candidate", "bundle"}:
        data[change] += "20"
    elif change == "collection":
        data["collection"]["binding_sha256"] = "f" * 64
    elif change == "run_id":
        data["run_id"] = "00000000-0000-0000-0000-000000000099"
    else:
        del data["bundle"]
    with pytest.raises(ValueError):
        read(raw, replace(stored, audience_input=encoded(data)))


@pytest.mark.parametrize("change", ["missing", "revoked", "owner"])
def test_current_access_and_final_source_capture_prevent_release(change: str) -> None:
    raw, stored, _ = audience_capture()
    assert stored.attempt.original is not None
    first, last = unit(raw, stored), unit(raw, stored)
    if change == "missing":
        last.commercial_reports.read_report.return_value = replace(
            stored, audience_input=None
        )
    elif change == "owner":
        last.commercial_reports.read_report.return_value = replace(
            stored, owner=UUID(int=99)
        )
    else:
        last.commercial_reports.read_report.side_effect = ResearchCostUnavailable()
    with pytest.raises(ResearchCostUnavailable):
        OwnedCommercialService(
            Mock(side_effect=[first, last]),
            clock=lambda: read_at(stored),
        ).read(stored.owner, stored.report_id, channel="web", check=lambda: None)
    for uow in (first, last):
        uow.commit.assert_not_called()


def test_real_source_retention_expiry_is_not_extended_by_saved_read() -> None:
    raw, stored, _ = audience_capture()
    with pytest.raises(ValueError, match="retention"):
        stored.present(
            raw,
            channel="web",
            now=read_at(stored) + timedelta(days=1),
            check=lambda: None,
        )


def test_sql_capture_is_detached_and_requires_the_audience_field() -> None:
    raw, stored, data = audience_capture(missing=False)
    payload = wire(stored)
    payload["audience_input"] = data
    session = Mock()
    session.execute.return_value.scalar_one.return_value = payload
    captured = PostgresqlCommercialReportRepository(
        session, stored.owner, lambda: None
    ).read_report(stored.report_id)
    assert captured == stored
    assert read(raw, captured).audience.state == "saved"
    del payload["audience_input"]
    with pytest.raises(ValueError):
        PostgresqlCommercialReportRepository(
            session, stored.owner, lambda: None
        ).read_report(stored.report_id)
