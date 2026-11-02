"""Commercial successors retain the independently admitted refusal receipt."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql import daily_product as storage

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, attempt, usage
    from test_product_evidence_refusal import gaps
else:
    from tests.unit.test_daily_product_usage import NOW, attempt, usage
    from tests.unit.test_product_evidence_refusal import gaps


@pytest.mark.parametrize(
    ("revision", "supports_receipt"),
    [
        ("gml-security-v44-administration-freshness", False),
        ("gml-security-v45-product-outcomes", True),
        ("gml-security-v46-commercial-product", True),
    ],
)
def test_refusal_survives_successor_without_dispatch_or_success_credit(
    monkeypatch: pytest.MonkeyPatch, revision: str, supports_receipt: bool
) -> None:
    before = attempt()
    context = ProductExecutionContext(
        before.owner_user_id, before.attempt_id, before.request_sha256
    )
    active = MagicMock()
    session = MagicMock(spec=Session)
    repository = storage.PostgresqlDailyProductRepository(
        session, before.owner_user_id, active
    )
    admission = MagicMock(return_value=revision)
    monkeypatch.setattr(storage, "admit_product_transaction", admission)
    change = MagicMock(
        side_effect=lambda _context, _action, update: update(before, NOW)
    )
    monkeypatch.setattr(repository, "_product_change", change)

    result = repository.record_evidence_refusal(context, UUID(int=81), gaps())

    active.assert_called_once_with()
    admission.assert_called_once_with(session)
    if not supports_receipt:
        assert result is None
        change.assert_not_called()
        return
    assert result is not None and result.evidence_refusal is not None
    assert change.call_args.args[:2] == (context, "evidence_refusal")
    assert result.evidence_refusal.run_id == UUID(int=81)
    assert result.evidence_refusal.observed_at == NOW
    assert result.stages == before.stages
    assert usage(result) == usage(before)
    assert result.original is None and result.result is None
    assert result.evidence_refusal.sources[0].stream == gaps()[0].stream


def test_catalog_failure_cannot_write_a_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = attempt()
    repository = storage.PostgresqlDailyProductRepository(
        MagicMock(spec=Session), before.owner_user_id, lambda: None
    )
    change = MagicMock()
    monkeypatch.setattr(repository, "_product_change", change)
    monkeypatch.setattr(
        storage,
        "admit_product_transaction",
        MagicMock(side_effect=ValueError("catalog changed")),
    )
    with pytest.raises(ValueError, match="catalog changed"):
        repository.record_evidence_refusal(
            ProductExecutionContext(
                before.owner_user_id, before.attempt_id, before.request_sha256
            ),
            UUID(int=81),
            gaps(),
        )
    change.assert_not_called()
