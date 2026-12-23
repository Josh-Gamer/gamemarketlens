"""Content-free request correlation at the protected HTTP boundary."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import get_args
from uuid import uuid4

from pydantic import ValidationError
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from game_market_intel.api.product_job_diagnostics import current_product_job_trace
from game_market_intel.identity.discovery_observation import (
    reset_discovery_observer,
    set_discovery_observer,
)
from game_market_intel.publication.visual_diagnostics import (
    reset_visual_observer,
    set_visual_observer,
)
from game_market_intel.research_reports.cost_provider import (
    ModelResponseWaitExpired,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.joint_contract import (
    JointStop,
    StopReason,
)
from game_market_intel.research_reports.translation_anchors import (
    TranslationUnitFailure,
)
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_label,
)
from game_market_intel.sources.failure_diagnostics import source_failure_trace

HEADER = b"x-gml-request-id"
SCOPE_KEY = "gmi.request_diagnostic"
_ID = re.compile(
    rb"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
)
_PHASES = frozenset(
    {
        "request",
        "visual_configuration",
        "visual_preparation",
        "visual_release",
        "strategy_original_read",
        "strategy_session_recheck",
        "strategy_validated_read",
        "strategy_release",
    }
)
_current: ContextVar[RequestTrace | None] = ContextVar(
    "gmi_request_trace", default=None
)


def _stderr(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


@dataclass
class RequestTrace:
    request_id: str
    operation: str
    started: float
    sink: Callable[[str], None]
    phase: str = "request"
    release: str | None = None

    def emit(self, event: str, **values: object) -> None:
        # Fixed labels only; never serialize request/response/exception objects.
        record = {
            "receipt": "gml-http-v1",
            "event": event,
            "request_id": self.request_id,
            "operation": self.operation,
            "phase": self.phase,
            "utc": datetime.now(UTC).isoformat(),
            "elapsed_ms": max(0, round((time.monotonic() - self.started) * 1000)),
            **values,
        }
        try:
            self.sink(json.dumps(record, separators=(",", ":")))
        except Exception:
            # Observation failure cannot change authorization or replay a request.
            pass


def request_reference() -> dict[str, str]:
    trace = _current.get()
    return {} if trace is None else {"request_id": trace.request_id}


def diagnostic_provider_response(metadata: ProviderResponseMetadata) -> None:
    """Correlate an observed provider window with its job or HTTP request.

    The existing provider timer starts at create invocation, after admission.
    It includes polling and execution-receipt work, but excludes later result
    parsing and fee settlement. The separate transport fields exclude receipt
    writes; response_received marks JSON return before those writes. Neither
    timer proves GPU execution, remote termination, or a model-permit interval.
    """
    trace = current_product_job_trace() or _current.get()
    if trace is not None:
        trace.emit(
            "openai_response",
            model_stage=metadata.stage,
            response_id=metadata.response_id,
            provider_request_id=metadata.provider_request_id,
            storage_requested=metadata.storage_requested,
            storage_observed=metadata.storage_observed,
            cost_operation_id=metadata.cost_operation_id,
            model=metadata.model,
            policy_version=metadata.policy_version,
            client_request_id=metadata.client_request_id,
            request_sha256=metadata.request_sha256,
            started_at=metadata.started_at,
            provider_elapsed_ms=metadata.elapsed_ms,
            provider_invoked_at=metadata.invoked_at,
            provider_transport_started_at=metadata.transport_started_at,
            provider_transport_finished_at=metadata.transport_finished_at,
            provider_transport_elapsed_ms=metadata.transport_elapsed_ms,
            provider_transport_total_ms=metadata.transport_total_ms,
            provider_response_received_at=metadata.response_received_at,
            provider_response_received_elapsed_ms=metadata.response_received_elapsed_ms,
            provider_http_status=metadata.http_status,
            transport_outcome=metadata.transport_outcome,
            provider_remote_status=metadata.remote_status,
            provider_operation=metadata.transport_operation,
            provider_poll_count=metadata.poll_count,
            provider_error_code=metadata.provider_error_code,
            provider_error_type=metadata.provider_error_type,
            execution_evidence=metadata.execution_evidence,
        )


@contextmanager
def diagnostic_capacity_read() -> Iterator[None]:
    """Time the pre-dispatch capacity read without changing its result."""
    trace = _current.get()
    started = time.monotonic()
    outcome, reason = "interrupted", None
    if trace is not None:
        trace.emit("report_capacity_read", outcome="started")
    try:
        yield
    except Exception as error:
        outcome = "failed"
        reason = database_failure_label(error) or "unclassified"
        raise
    else:
        outcome = "available"
    finally:
        if trace is not None:
            trace.emit(
                "report_capacity_read",
                outcome=outcome,
                reason=reason,
                capacity_elapsed_ms=max(0, round((time.monotonic() - started) * 1000)),
            )


def diagnostic_session_confirmation(stage: str, outcome: str) -> None:
    """Finite read/refusal labels; no cookie, identity, intent or error content."""
    if type(stage) is not str or stage not in {
        "http_boundary",
        "authorization",
        "stored_confirmation",
        "execution",
    }:
        return
    if type(outcome) is not str or outcome not in {
        "pending",
        "empty",
        "forbidden",
        "authentication_required",
        "unavailable",
        "invalid_request",
    }:
        return
    trace = _current.get()
    if trace is not None:
        trace.emit("session_confirmation_check", check_stage=stage, outcome=outcome)


def diagnostic_stage(phase: str) -> None:
    """Advance a validated, finite HTTP operation phase."""
    if phase not in _PHASES:
        raise ValueError("Invalid diagnostic stage.")
    trace = _current.get()
    if trace is not None:
        trace.phase = phase
        trace.emit("request_stage")


_RESULT_REASONS = {
    "First edition has no available terminal receipt.": "study_terminal_unavailable",
    "Missing the earlier review of a scoped alternate.": "earlier_review_missing",
    "Cannot bind the omitted passage to its content review.": "earlier_review_mismatch",
    "Earlier language reading has different source evidence.": "prior_source_mismatch",
    "Joint selection contains duplicate fact identifiers.": "fact_selection_duplicate",
    "Joint selection contains unknown fact identifiers.": "fact_selection_unknown",
    "Duplicate joint critic selection.": "critic_duplicate",
    "Joint critic selections must reference joint facts.": "critic_id_format",
    "Critic original was changed.": "critic_original_mismatch",
    "Critic entry has no original.": "critic_original_absent",
    "Critic selection has no retained entry.": "critic_entry_absent",
    "Critic quote selection is duplicated.": "critic_duplicate",
    "Critic quote selection is outside its candidates.": "critic_candidate_mismatch",
    "Critic quote selection has an ineligible candidate.": "critic_ineligible",
    "Critic quote selection is outside its supplier band.": "critic_band_mismatch",
    "Critic opinion references are invalid.": "critic_opinion_references",
    "Critic opinion failed its bounded trust filter.": "critic_opinion_filter",
}
_RESULT_PHASES = {
    "_unique_subset": "fact_selection",
    "synthesize_joint": "joint_result",
    "validate_selection": "critic_selection",
    "validate_facts": "critic_fact_integrity",
    "_parse": "model_output",
    "_publish": "report_publication",
}


def diagnostic_result_failure(error: Exception) -> None:
    """Emit finite validation labels, never exception text or model/source input."""
    trace = _current.get()
    if trace is None:
        return
    phase, reason, kind = "result_validation", "unclassified", "other"
    current: BaseException | None = error
    seen: set[int] = set()
    for _ in range(8):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        frame = current.__traceback__
        while frame is not None:
            phase = _RESULT_PHASES.get(frame.tb_frame.f_code.co_name, phase)
            frame = frame.tb_next
        if isinstance(current, ValidationError):
            kind = "schema_validation"
            for issue in current.errors(
                include_input=False, include_url=False, include_context=False
            ):
                code, message = issue.get("type"), issue.get("msg")
                known = (
                    _RESULT_REASONS.get(message.removeprefix("Value error, "))
                    if code == "value_error" and type(message) is str
                    else None
                )
                if known is not None:
                    reason = known
                elif reason == "unclassified" and code in {
                    "too_long",
                    "too_short",
                    "string_too_long",
                    "string_too_short",
                    "missing",
                    "extra_forbidden",
                    "literal_error",
                    "string_pattern_mismatch",
                    "value_error",
                }:
                    reason = "schema_" + str(code)
        elif type(current) is ValueError and len(current.args) == 1:
            kind = "value_validation"
            message = current.args[0]
            if type(message) is str:
                reason = _RESULT_REASONS.get(message, reason)
        current = current.__cause__ or current.__context__
    trace.emit(
        "result_validation_failed",
        validation_phase=phase,
        validation_kind=kind,
        reason=reason,
    )


def diagnostic_translation_failure(
    error: Exception, *, progress: str | None = None
) -> None:
    """Classify a bounded exception chain without retaining its private content."""
    trace = _current.get()
    if trace is None:
        return
    reasons = {
        "Translation output differs from its original units.": "unit_set",
        "Translation changed a numeric source anchor.": "numeric_anchor",
        "Translation added digits outside protected anchors.": "unprotected_digits",
        "Translation changed numeric anchor boundaries.": "numeric_boundary",
        "Translation changed protected source anchors.": "protected_anchor",
        "Translation changed a source link.": "source_link",
        "Translation no longer matches its original.": "source_hash",
        "Translation must cover exactly the permitted reader units.": "coverage",
        "Translation must be nonempty plain reader text.": "plain_text",
        "Translation has surrounding whitespace.": "reader_whitespace",
        "Translation contains control characters.": "reader_control",
        "Translation contains direction controls.": "reader_direction",
        "Invalid translation coverage or bounds.": "coverage_bounds",
        "Translation has too many reader units.": "unit_limit",
        "Translation input exceeds its bounded request.": "input_limit",
        "Eligible translation requires an admitted model client.": "model_missing",
    }
    phases = {
        "execute": "translation_execution",
        "translate_joint_report": "translation_validation",
        "validate_sources": "source_validation",
        "_parse": "model_output",
        "command": "translation_storage",
        "artifact_bytes": "artifact_binding",
        "reader_view": "translation_readback",
        "_record": "execution_receipt",
        "settle": "cost_settlement",
        "_locked": "product_accounting",
    }
    known_progress = {
        "reserved",
        "dispatched",
        "settled",
        "completed",
        "failed_before_dispatch",
        "failed_after_settlement",
        "uncertain",
    }
    phase, reason = "translation_execution", "unclassified"
    unit: dict[str, object] = {}
    current: BaseException | None = error
    visited: set[int] = set()
    for _ in range(8):
        if current is None or id(current) in visited:
            break
        visited.add(id(current))
        if type(current) is TranslationUnitFailure:
            unit_id = current.unit_id
            index = current.unit_index
            if (
                type(unit_id) is str
                and re.fullmatch(r"(?:fact|claim)-[0-9a-f]{12}", unit_id)
                and type(index) is int
                and 0 <= index < 64
            ):
                unit = {"unit_id": unit_id, "unit_index": index}
                for key in (
                    "anchors_expected",
                    "anchors_missing",
                    "anchors_extra",
                    "unprotected_digits",
                    "malformed_prefixes",
                ):
                    value = current.counts.get(key)
                    if type(value) is int and 0 <= value <= 262_144:
                        unit[key] = value
        frame = current.__traceback__
        while frame is not None:
            phase = phases.get(frame.tb_frame.f_code.co_name, phase)
            frame = frame.tb_next
        if isinstance(current, ValidationError):
            for issue in current.errors(
                include_input=False, include_url=False, include_context=False
            ):
                code = issue.get("type")
                # Pydantic wraps our ValueError validators in a schema error.
                # Match only exact application-owned messages; never emit them.
                message = issue.get("msg")
                known = (
                    reasons.get(message.removeprefix("Value error, "))
                    if code == "value_error" and type(message) is str
                    else None
                )
                if known is not None:
                    reason = known
                elif reason in {"unclassified", "schema_value_error"} and code in {
                    "too_long",
                    "too_short",
                    "string_too_long",
                    "string_too_short",
                    "missing",
                    "extra_forbidden",
                    "literal_error",
                    "string_pattern_mismatch",
                    "value_error",
                }:
                    reason = "schema_" + str(code)
        elif type(current) is ValueError and len(current.args) == 1:
            message = current.args[0]
            if type(message) is str:
                reason = reasons.get(message, reason)
        # Suppressed provider exceptions still retain an in-process context.
        # Never serialize that context, message, input, path or traceback.
        current = current.__cause__ or current.__context__
    trace.emit(
        "translation_failed",
        validation_phase=phase,
        reason=reason,
        database_failure=database_failure_label(error),
        progress=progress
        if type(progress) is str and progress in known_progress
        else "unknown",
        **unit,
    )


def diagnostic_research_failure(error: Exception) -> None:
    """Classify admission/composition failures using content-free labels."""
    trace = _current.get()
    if trace is None:
        return
    reason = (
        "model_response_wait_expired"
        if isinstance(error, ModelResponseWaitExpired)
        else error.reason
        if isinstance(error, JointStop)
        and type(error.reason) is str
        and error.reason in get_args(StopReason)
        else "unclassified"
    )
    trace.emit(
        "research_boundary_failed",
        reason=reason,
        locations=source_failure_trace(error),
    )
    database_reason = database_failure_label(error)
    if database_reason is not None:
        trace.emit("research_database_failed", reason=database_reason)
    elif reason == "internal_contract":
        diagnostic_result_failure(error)


# Public labels only. No access decisions, account details or server messages.
# Status by itself (notably 403) cannot identify the failed check.
_REFUSALS = {
    "anonymous": (401, "authentication_required", "authentication"),
    "invalid_session": (401, "session_invalid", "authentication"),
    "account_unavailable": (401, "session_invalid", "authentication"),
    "deletion_pending": (401, "session_invalid", "authentication"),
    "enrollment_mismatch": (403, "binding_mismatch", "enrollment"),
    "account_denied": (403, "account_denied", "access"),
    "authorization_denied": (403, "authorization_denied", "authorization"),
    "selection_not_supported": (409, "precondition", "selection"),
    "comparison_not_ready": (403, "precondition", "execution"),
    "source_identity_mismatch": (409, "precondition", "identity"),
    "reauthentication_conflict": (409, "conflict", "confirmation"),
    "research_queue_duplicate": (409, "conflict", "queue"),
    "provider_authentication": (503, "provider_authentication", "source"),
    "source_queue_busy": (503, "unavailable", "queue"),
    "service_unavailable": (503, "unavailable", "service"),
    "research_attempt_uncertain": (503, "outcome_unknown", "settlement"),
    "search_recovery_required": (503, "outcome_unknown", "dispatch"),
    "execution_unconfirmed": (503, "outcome_unknown", "execution"),
}


def refusal(response: Response, evidence: str) -> Response:
    """Attach only locally established facts. Never infer commit from refusal."""
    item = _REFUSALS.get(evidence) if type(evidence) is str else None
    if item is None or item[0] != response.status_code:
        return response
    status, category, stage = item
    response.headers["X-GML-Error-Class"] = category
    trace = _current.get()
    if trace is not None:
        mismatch = evidence == "enrollment_mismatch"
        trace.emit(
            "operation_refused",
            protocol="gml-refusal-v1",
            release=trace.release,
            reason=category,
            check=stage,
            status=status,
            reached_service=True,
            business_write="not_started" if mismatch else "unknown",
            dispatch="not_started" if mismatch else "unknown",
            cost="not_started" if mismatch else "unknown",
        )
    return response


def response_reference(scope: Scope) -> list[tuple[bytes, bytes]]:
    trace = scope.get(SCOPE_KEY)
    return (
        []
        if not isinstance(trace, RequestTrace)
        else [(HEADER, trace.request_id.encode("ascii"))]
    )


def _operation(path: str) -> str:
    fixed = {
        "/api/v1/game-identities/matches/resolve": "identity_search",
        "/api/v1/game-identities/trial/prepare": "identity_prepare",
        "/api/v1/game-identities/trial/presentation": "preparation_presentation",
        "/api/v1/reports": "report_list",
        "/api/v1/session": "session",
        "/api/v1/quality-study": "quality_study",
        "/api/v1/sessions/revocation-intent": "session_confirmation",
    }
    if path in fixed:
        return fixed[path]
    if re.fullmatch(r"/api/v1/reports/report-[0-9a-f]{12}/presentation", path):
        return "report_presentation"
    if re.fullmatch(r"/api/v1/reports/report-[0-9a-f]{12}/translation", path):
        return "report_translation"
    if re.fullmatch(r"/api/v1/reports/report-[0-9a-f]{12}/pdf", path):
        return "report_pdf"
    if path.startswith("/api/v1/administration/"):
        return "administration"
    if path.startswith("/api/v1/research-reports/"):
        return "research"
    if path.startswith("/api/v1/reports/"):
        return "report"
    return "other_api"


def _edge_reference(scope: Scope) -> dict[str, str]:
    # Rndr-Id is an untrusted correlation hint, never an identity or permission.
    # Hash the bounded opaque value so malformed/private header text is not logged.
    values = [v for k, v in scope.get("headers", []) if k.lower() == b"rndr-id"]
    if not values:
        return {"render_id_state": "absent"}
    if len(values) != 1 or re.fullmatch(rb"[!-~]{1,128}", values[0]) is None:
        return {"render_id_state": "invalid"}
    return {
        "render_id_state": "hashed",
        "render_id_sha256": hashlib.sha256(values[0]).hexdigest(),
    }


class RequestDiagnostics:
    """Pure ASGI observation; no body reads, extra requests or durable storage."""

    def __init__(
        self,
        app: ASGIApp,
        sink: Callable[[str], None] = _stderr,
        *,
        release: str | None = None,
    ) -> None:
        self.app, self.sink = app, sink
        self.release = (
            release
            if type(release) is str and re.fullmatch("[0-9a-f]{40}", release)
            else None
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope.get("path", "").startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return
        # A request label has no authentication/authorization meaning. Duplicates
        # and malformed values are never reflected or logged.
        ids = [v for k, v in scope.get("headers", []) if k.lower() == HEADER]
        request_id = (
            ids[0].decode("ascii")
            if len(ids) == 1 and _ID.fullmatch(ids[0]) is not None
            else str(uuid4())
        )
        trace = RequestTrace(
            request_id,
            _operation(scope["path"]),
            time.monotonic(),
            self.sink,
            release=self.release,
        )
        scope[SCOPE_KEY] = trace
        token = _current.set(trace)
        visual_token = set_visual_observer(
            lambda fields: trace.emit("visual_diagnostic", **fields)
        )
        discovery_token = set_discovery_observer(
            lambda fields: trace.emit("identity_discovery", **fields)
        )
        status: int | None = None
        disconnected = False
        complete = False
        failed = False
        cancelled = False
        start_returned = False
        trailers_expected = False

        async def observed_receive() -> Message:
            nonlocal disconnected
            message = await receive()
            if message["type"] == "http.disconnect" and not disconnected:
                disconnected = True
                trace.emit("http_disconnect_observed")
            return message

        async def observed_send(message: Message) -> None:
            nonlocal status, complete, start_returned, trailers_expected
            kind = {
                "http.response.start": "response_start",
                "http.response.body": "body_chunk"
                if message.get("more_body", False)
                else "final_body",
                "http.response.trailers": "trailers_chunk"
                if message.get("more_trailers", False)
                else "final_trailers",
            }.get(message["type"], "other")
            milestone = kind in {"response_start", "final_body", "final_trailers"}
            if message["type"] == "http.response.start":
                trailers_expected = bool(message.get("trailers", False))
                status = message["status"]
                message = {
                    **message,
                    "headers": [
                        (k, v)
                        for k, v in message.get("headers", [])
                        if k.lower() != HEADER
                    ]
                    + response_reference(scope),
                }
            if milestone:
                trace.emit("http_send_started", message_kind=kind, status=status)
            try:
                await send(message)
            except BaseException as error:
                trace.emit(
                    "http_send_failed",
                    message_kind=kind,
                    failure_kind="cancelled"
                    if isinstance(error, asyncio.CancelledError)
                    else "os_error"
                    if isinstance(error, OSError)
                    else "other",
                )
                raise
            if kind == "response_start":
                start_returned = True
            elif kind == "final_body":
                complete = start_returned and not trailers_expected
            elif kind == "final_trailers":
                complete = start_returned and trailers_expected
            if milestone:
                trace.emit("http_send_returned", message_kind=kind, status=status)

        trace.emit("request_started", **_edge_reference(scope))
        try:
            await self.app(scope, observed_receive, observed_send)
        except BaseException as error:
            failed = True
            cancelled = isinstance(error, asyncio.CancelledError)
            raise
        finally:
            trace.emit(
                "request_finished",
                status=status,
                outcome="exception"
                if failed
                else "response_sent"
                if complete
                else "incomplete",
                # ASGI send returning does not acknowledge delivery by the browser.
                asgi_send_complete=complete,
                browser_delivery="unknown",
                application_cancelled=cancelled,
                disconnect_observed=disconnected,
            )
            reset_discovery_observer(discovery_token)
            reset_visual_observer(visual_token)
            _current.reset(token)  # Observers are request-local.
