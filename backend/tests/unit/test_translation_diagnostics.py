"""Content-free translation diagnostics preserve request/receipt boundaries."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api.request_diagnostics import (
    RequestDiagnostics,
    diagnostic_translation_failure,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ModelReportTranslation,
    ReportTranslation,
)

PRIVATE = "PRIVATE_ORIGINAL_MODEL_OUTPUT_COOKIE"
REQUEST_ID = "11111111-1111-4111-8111-111111111111"


def observe(error: Exception, progress: str | None) -> dict[str, object]:
    lines: list[str] = []
    sent: list[Message] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        await asyncio.to_thread(
            diagnostic_translation_failure, error, progress=progress
        )
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"unchanged"})

    async def receive() -> Message:
        raise AssertionError("Diagnostics must not read request content.")

    async def send(message: Message) -> None:
        sent.append(message)

    scope: Scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/reports/report-abcdef123456/translation",
        "query_string": PRIVATE.encode(),
        "headers": [
            (b"x-gml-request-id", REQUEST_ID.encode()),
            (b"cookie", PRIVATE.encode()),
        ],
    }
    asyncio.run(RequestDiagnostics(app, lines.append)(scope, receive, send))
    rows: list[dict[str, object]] = [json.loads(line) for line in lines]
    assert [row["event"] for row in rows] == [
        "request_started",
        "translation_failed",
        "http_send_started",
        "http_send_returned",
        "http_send_started",
        "http_send_returned",
        "request_finished",
    ]
    assert all(row["request_id"] == REQUEST_ID for row in rows)
    assert all(row["operation"] == "report_translation" for row in rows)
    assert sent[-1]["body"] == b"unchanged"
    assert PRIVATE not in "".join(lines) and "abcdef123456" not in "".join(lines)
    assert "traceback" not in "".join(lines)
    return rows[1]


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ("Translation changed a numeric source anchor.", "numeric_anchor"),
        ("Translation added digits outside protected anchors.", "unprotected_digits"),
        ("Translation changed numeric anchor boundaries.", "numeric_boundary"),
        ("Translation changed protected source anchors.", "protected_anchor"),
        ("Translation changed a source link.", "source_link"),
        ("Translation output differs from its original units.", "unit_set"),
        ("Translation no longer matches its original.", "source_hash"),
        ("Translation input exceeds its bounded request.", "input_limit"),
    ],
)
def test_suppressed_context_keeps_only_finite_reason(message: str, reason: str) -> None:
    def validate_sources() -> None:
        raise ValueError(message)

    try:
        try:
            validate_sources()
        except ValueError:
            raise RuntimeError(PRIVATE) from None
    except RuntimeError as error:
        row = observe(error, "failed_after_settlement")
    assert row["reason"] == reason
    assert row["validation_phase"] == "source_validation"
    assert row["progress"] == "failed_after_settlement"


def test_schema_error_never_logs_input_or_exception_context() -> None:
    try:
        ModelReportTranslation.model_validate({"unit_id": PRIVATE, "text": PRIVATE})
    except ValidationError as error:
        row = observe(error, "failed_after_settlement")
    assert row["reason"] == "schema_string_pattern_mismatch"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (f" {PRIVATE}", "reader_whitespace"),
        (f"{PRIVATE}\t", "reader_whitespace"),
        (f"{PRIVATE}\ttext", "reader_control"),
        (f"{PRIVATE}\u202e", "reader_direction"),
        (f"{PRIVATE}\u2066", "reader_direction"),
    ],
)
def test_plain_reader_validation_has_a_specific_safe_reason(
    text: str, reason: str
) -> None:
    try:
        try:
            ReportTranslation(
                unit_id="fact-abcdef123456", original_sha256="a" * 64, text=text
            )
        except ValidationError:
            raise RuntimeError(PRIVATE) from None
    except RuntimeError as error:
        row = observe(error, "failed_after_settlement")
    assert row["reason"] == reason
    assert row["progress"] == "failed_after_settlement"


def test_presentation_bounds_have_a_specific_safe_reason() -> None:
    translation = ReportTranslation(
        unit_id="fact-abcdef123456", original_sha256="a" * 64, text=PRIVATE
    )
    try:
        JointReportPresentation(
            language="zh-CN",
            translations=(translation, translation),
            untranslated_unit_ids=(),
            coverage="complete",
        )
    except ValidationError as error:
        row = observe(error, "failed_after_settlement")
    assert row["reason"] == "coverage_bounds"


@pytest.mark.parametrize("known_first", [True, False])
def test_private_schema_messages_cannot_replace_a_known_reason(
    known_first: bool,
) -> None:
    messages = ["Translation must be nonempty plain reader text.", PRIVATE]
    if not known_first:
        messages.reverse()
    error = ValidationError.from_exception_data(
        "PrivateModel",
        [
            {
                "type": "value_error",
                "loc": (PRIVATE,),
                "input": PRIVATE,
                "ctx": {"error": ValueError(message)},
            }
            for message in messages
        ],
    )
    assert observe(error, "failed_after_settlement")["reason"] == "plain_text"


def test_unknown_schema_message_stays_generic_without_private_content() -> None:
    error = ValidationError.from_exception_data(
        "PrivateModel",
        [
            {
                "type": "value_error",
                "loc": (PRIVATE,),
                "input": PRIVATE,
                "ctx": {
                    "error": ValueError(
                        "Translation must be nonempty plain reader text." + PRIVATE
                    )
                },
            }
        ],
    )
    assert observe(error, "failed_after_settlement")["reason"] == "schema_value_error"


def test_unknown_exception_cycle_and_unknown_progress_remain_bounded() -> None:
    error = RuntimeError(PRIVATE)
    error.__context__ = error
    row = observe(error, PRIVATE)
    assert row["reason"] == "unclassified"
    assert row["progress"] == "unknown"


@pytest.mark.parametrize(
    ("state", "message", "expected"),
    [
        ("55P03", PRIVATE, "lock_unavailable"),
        ("57014", PRIVATE, "query_cancelled"),
        ("57014", "canceling statement due to statement timeout", "statement_timeout"),
        (
            "57014",
            "canceling statement due to user request",
            "query_cancelled_by_request",
        ),
        (
            "P0002",
            "Password safety verification unavailable.",
            "password_revalidation_unavailable",
        ),
        ("P0001", PRIVATE, "contract_rejected"),
    ],
)
def test_translation_preserves_bounded_database_failure(
    state: str, message: str, expected: str
) -> None:
    class DatabaseFailure(Exception):
        sqlstate = state
        diag = SimpleNamespace(message_primary=message)

    database = DBAPIError(PRIVATE, {"password": PRIVATE}, DatabaseFailure(PRIVATE))
    error = RuntimeError(PRIVATE)
    error.__context__ = database
    row = observe(error, "uncertain")
    assert row["database_failure"] == expected
    assert row["reason"] == "unclassified"


def test_nonstring_exception_arguments_are_never_formatted() -> None:
    class PrivateObject:
        def __str__(self) -> str:
            raise AssertionError("Diagnostic must not format arbitrary objects.")

    row = observe(ValueError(PrivateObject()), None)
    assert row["reason"] == "unclassified"
