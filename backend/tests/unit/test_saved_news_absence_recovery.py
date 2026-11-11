"""Preserve exact custody checks while canonicalizing absent-event receipts."""

import pytest

from game_market_intel.storage.postgresql.event_absence_publication import REFERENCE
from game_market_intel.storage.postgresql.saved_news_recovery import absence_reference


def test_absence_canonicalizes_only_receipt_timestamp_projection() -> None:
    after = absence_reference(REFERENCE)
    before_checks = REFERENCE[REFERENCE.index("    IF saved.run_id IS NULL") :]
    after_checks = after[after.index("    IF saved.run_id IS NULL") :]
    assert after_checks == before_checks
    assert "gmi.news_binding_time((r->>'updated_at')::timestamptz)" in after
    assert "ORDER BY ord" in after
    assert "jsonb_array_elements(run.collection_receipts)" in after
    assert after.count("RETURN") == REFERENCE.count("RETURN")
    with pytest.raises(ValueError):
        absence_reference(after)
    with pytest.raises(ValueError):
        absence_reference(
            REFERENCE.replace("news-collection-run-v1", "news-collection-run-v0")
        )
