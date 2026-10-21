"""PDF diagnostics retain exception types without changing safe responses."""

from typing import Any

from game_market_intel.api import bff_report_history_http
from game_market_intel.publication.engine import PdfUnavailable
from tools.verification.product_queue_capacity_observation import CapacityObserver


def test_pdf_observation_preserves_response_and_excludes_private_data() -> None:
    rows: list[dict[str, Any]] = []
    observer = CapacityObserver(
        lambda event, **fields: rows.append(dict(event=event, **fields))
    )
    original = bff_report_history_http.safe_report_error
    expected = original(503, "pdf_unavailable", clear=True)
    with observer.installed():
        try:
            try:
                raise TimeoutError("private-provider-response-do-not-record")
            except TimeoutError as cause:
                raise PdfUnavailable("private-report-do-not-record") from cause
        except PdfUnavailable:
            actual = bff_report_history_http.safe_report_error(
                503, "pdf_unavailable", clear=True
            )
        bff_report_history_http.safe_report_error(409, "pdf_busy")
    assert actual.status_code == expected.status_code
    assert actual.body == expected.body and actual.headers == expected.headers
    observed = [row for row in rows if row["event"] == "capacity_pdf_failure"]
    assert len(observed) == 1 and observed[0]["status"] == 503
    assert [e["error_type"] for e in observed[0]["chain"]] == [
        "PdfUnavailable",
        "TimeoutError",
    ]
    assert "do-not-record" not in repr(rows)
    assert bff_report_history_http.safe_report_error is original
