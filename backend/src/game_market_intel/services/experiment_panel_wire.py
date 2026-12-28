"""One synchronous-protocol ballot over cancellable, non-storing HTTP.

The BFF opens the dedicated SDK client before the journal issues a contact.
This does not enable vendor background mode, storage, polling or retries.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import AsyncIterable, Callable
from contextvars import copy_context
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from math import isfinite
from uuid import UUID, uuid4
from weakref import ReferenceType, ref

import httpx
from openai import APIConnectionError, APITimeoutError, AsyncOpenAI

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.automatic_model_lookup import (
    decode_response,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_RESPONSE_BYTES,
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.cost_provider import (
    MODEL_DISPATCH_MINIMUM_SECONDS,
)
from game_market_intel.research_reports.quality_pair.content import Row

from . import experiment_panel_error
from .experiment_panel_audit import FailureAudit, SealedId
from .experiment_timing import (
    SAMPLES_PER_RECEIPT,
    Outcome,
    blind_trace,
    margin,
    request_reference,
    wire_phase,
)

# Keep the original end-to-end deadline when reading an error.
BLIND_HTTP_SECONDS = 120.0
_SETUP_SECONDS = 30.0
_MIN_SETTLE_SECONDS = 7.0


class WireDeadline(TimeoutError):
    """One total deadline, even when the last operation still has time."""


class HeaderTimeout(TimeoutError):
    """Read timed out before the SDK handed off a response."""


class BodyTimeout(TimeoutError):
    """Read timed out inside the streaming response."""


class InterruptedBody(ConnectionError):
    """The headers were obtained but the payload was interrupted."""


class ResponseStatus(ResponseLookupInvalid):
    """Stop at non-success headers before the SDK buffers an error body."""


class ResponseTooLarge(ResponseLookupInvalid):
    """The decoded byte limit was exceeded."""


class ResponseMalformed(ResponseLookupInvalid):
    """The delivered body was not a valid unique-key JSON document."""


class ResponseEncoding(ResponseMalformed):
    """The response cannot be decoded safely."""


class ResponseStructure(ResponseMalformed):
    """Valid JSON without the required response object."""


def _tag(kind: str, value: str | UUID | None) -> str:
    """One-way lookup from independently authorized audit data, never authority."""
    if value is None:
        return "-"
    return sha256(f"panel-http-v1/{kind}/{value}".encode("ascii")).hexdigest()[:32]


# HTTP core reports failures before the SDK maps them to public exceptions.
_WIRE_FAILURES: dict[str, tuple[str, Outcome]] = {
    "WriteError": ("write_error", "transport"),
    "WriteTimeout": ("write_timeout", "timeout"),
    "ReadError": ("read_error", "transport"),
    "ReadTimeout": ("read_timeout", "timeout"),
    "RemoteProtocolError": ("protocol_error", "transport"),
    "ConnectError": ("connect_error", "transport"),
    "ConnectTimeout": ("connect_timeout", "timeout"),
    "PoolTimeout": ("pool_timeout", "timeout"),
    "TimeoutError": ("timeout", "timeout"),
    "CancelledError": ("cancelled", "cancelled"),
}


@dataclass(repr=False)
class _Progress:
    """Bounded trace of one attempt. Durations do not grant retry rights."""

    source: ReferenceType[httpx.Request] | None = None
    panel_stage: str = "unclassified"
    request_bytes: int | None = None
    processing_state: str = "no_headers"
    processing_ms: int | None = None
    task_tag: str = "-"
    operation_tag: str = "-"
    contact_tag: str = "-"
    attempt_tag: str = "-"
    client_tag: str = "-"
    provider_tag: str = "-"
    provider_id_state: str = "no_headers"
    error_labels: tuple[str, str, str] = ("off", "-", "-")
    last_ok: str = "model_fence"
    first_stage: str | None = None
    first_reason: str | None = None
    events: list[tuple[str, str, int | None]] = field(default_factory=list)
    omitted: int = 0
    size: int = 0
    stage: str = "setup"
    status: int | None = None
    received: float | None = None
    cleanup: str = "-"
    audit_cancelled: bool = False

    def note_close(self, error: BaseException, primary: BaseException | None) -> None:
        # The SDK may wrap the original exception itself.
        other = error.__cause__ if isinstance(error, APIConnectionError) else error
        if other is None or other is primary:
            return
        if (
            self.audit_cancelled
            and isinstance(other, TimeoutError)
            and isinstance(other.__cause__, asyncio.CancelledError)
        ):
            return
        self.cleanup = (
            "close_timeout"
            if isinstance(other, (TimeoutError, httpx.TimeoutException))
            else "close_error"
        )

    def bind(self, task: UUID | None, contact: UUID | None, operation: UUID) -> None:
        # A local refusal still belongs to the task, even without an HTTP attempt.
        try:
            self.task_tag = _tag("task", task)
            self.contact_tag = _tag("contact", contact)
            self.operation_tag = _tag("operation", operation)
        except Exception:
            pass

    def attempt(
        self, operation: UUID, request: httpx.Request, slot: int | None
    ) -> None:
        try:
            self.attempt_tag = _tag("attempt", uuid4())
            self.request_bytes = len(request.content)
            sent = request.headers.get_list("x-client-request-id")
            if sent == [f"gml-study-{operation}"]:
                self.client_tag = _tag("client", sent[0])
            # The independently verified journal maps each ballot triple to
            # two initial reviews and a possible ruling. Never emit the slot.
            if type(slot) is int and 24 <= slot <= 41:
                self.panel_stage = (
                    "panel_arbitration" if (slot - 23) % 3 == 0 else "panel_initial"
                )
            # Local to this exact HTTPX object. No global last-attempt state,
            # extra HTTP headers, or retention of the request by the receipt.
            self.source = ref(request)
            request.extensions["gml_panel_attempt"] = ref(self)
        except Exception:
            pass

    def response(self, headers: httpx.Headers) -> str | None:
        # Read the two allowlisted fields independently, before status handling.
        self.processing_state = "unavailable"
        try:
            durations = headers.get_list("openai-processing-ms", split_commas=True)
            if not durations:
                self.processing_state = "missing"
            elif len(durations) != 1:
                self.processing_state = "duplicate"
            elif not re.fullmatch(r"[0-9]{1,9}", durations[0]):
                self.processing_state = "invalid"
            else:
                self.processing_ms = int(durations[0])
                self.processing_state = "valid"
        except Exception:
            pass
        self.provider_id_state = "unavailable"
        try:
            values = headers.get_list("x-request-id")
            if not values:
                self.provider_id_state = "missing"
            elif len(values) != 1 or not re.fullmatch(
                r"req_[A-Za-z0-9_-]{1,160}", values[0]
            ):
                self.provider_id_state = "invalid"
            else:
                self.provider_tag = _tag(
                    "provider", self.operation_tag + "/" + values[0]
                )
                self.provider_id_state = "valid"
                return values[0]
        except Exception:
            pass
        return None

    def event(self, name: str, info: object) -> Outcome:
        prefix, _, event = name.rpartition(".")
        phase = wire_phase(prefix)
        if phase is None or event not in ("started", "complete", "failed"):
            return "failed"
        failure: Outcome = "failed"
        if event == "started":
            self.stage = phase
        elif event == "complete" and self.first_stage is None:
            self.last_ok = phase
        elif event == "failed":
            error = info.get("exception") if type(info) is dict else None
            label, failure = _WIRE_FAILURES.get(
                type(error).__name__, ("unknown", "failed")
            )
            if self.first_stage is None:
                # A reply may follow a write error. Preserve the first observation.
                self.first_stage = phase
                self.first_reason = label
        if len(self.events) >= SAMPLES_PER_RECEIPT:
            self.omitted += 1
        else:
            try:
                stamp: int | None = time.monotonic_ns()
            except Exception:
                stamp = None
            self.events.append((phase, event, stamp))
        return failure

    def _timeline(self, start: float, end: float) -> tuple[str, str]:
        # Index spans by occurrence. A new start leaves an unmatched one unknown.
        active: dict[str, tuple[int, int | None]] = {}
        spans: list[str] = []
        events: list[str] = []
        for phase, event, stamp in self.events:
            offset = remaining = "-"
            if stamp is not None:
                offset = str(max(0, stamp - round(start * 1e9)) // 1_000_000)
                remaining = str(max(0, round(end * 1e9) - stamp) // 1_000_000)
            events.append(f"{phase}:{event}:{offset}:{remaining}")
            if event == "started":
                active[phase] = len(spans), stamp
                spans.append(f"{phase}=-")
            elif phase in active:
                index, since = active.pop(phase)
                if since is not None and stamp is not None and stamp >= since:
                    spans[index] = f"{phase}={(stamp - since) // 1_000_000}"
        return ",".join(spans) or "-", ",".join(events) or "-"

    def report(
        self,
        start: float,
        end: float,
        error: BaseException | None,
        receipt: Callable[[str], None] | None = None,
    ) -> None:
        try:
            now = self.received if self.received is not None else time.monotonic()
            try:
                durations, events = self._timeline(start, end)
            except Exception:
                durations = events = "unavailable"
            outcome = (reason(error) or "unknown") if error else "read"
            first = self.first_reason
            template = (
                "study_blind_wire request_id=%s stage=%s elapsed_ms=%d limit_ms=%d "
                "remaining_ms=%d decoded_bytes=%d http=%s outcome=%s "
                "task_tag=%s operation_tag=%s contact_tag=%s attempt_tag=%s "
                "client_tag=%s provider_id_state=%s provider_tag=%s "
                "panel_stage=%s request_bytes=%s processing_state=%s processing_ms=%s "
                "error_state=%s error_type=%s error_code=%s last_ok=%s "
                "first_stage=%s first_reason=%s cleanup=%s phases_ms=%s "
                "events_ms=%s events_omitted=%d"
            )
            fields = (
                request_reference(),
                self.stage,
                int((now - start) * 1000),
                int((end - start) * 1000),
                max(0, int((end - now) * 1000)),
                self.size,
                self.status,
                outcome,
                self.task_tag,
                self.operation_tag,
                self.contact_tag,
                self.attempt_tag,
                self.client_tag,
                self.provider_id_state,
                self.provider_tag,
                self.panel_stage,
                self.request_bytes if self.request_bytes is not None else "-",
                self.processing_state,
                self.processing_ms if self.processing_ms is not None else "-",
                *self.error_labels,
                self.last_ok,
                self.first_stage or (self.stage if error else "-"),
                first if first else (outcome if error else "-"),
                self.cleanup,
                durations,
                events,
                self.omitted,
            )
            if receipt is not None:
                receipt(template % fields)
            elif error or self.cleanup != "-":
                logging.getLogger(__name__).warning(template, *fields)
            else:
                logging.getLogger(__name__).info(template, *fields)
        except Exception:
            pass


def panel_attempt(request: httpx.Request) -> dict[str, str] | None:
    """Expose only the matching local hook's non-secret fields to the BFF."""
    marker = request.extensions.get("gml_panel_attempt")
    progress = marker() if type(marker) is ReferenceType else None
    if (
        type(progress) is not _Progress
        or progress.source is None
        or progress.source() is not request
    ):
        return None
    return {
        "stage": progress.panel_stage,
        "task_tag": progress.task_tag,
        "operation_tag": progress.operation_tag,
        "contact_tag": progress.contact_tag,
        "attempt_tag": progress.attempt_tag,
        "client_tag": progress.client_tag,
    }


def reason(error: BaseException) -> str | None:
    if isinstance(error, WireDeadline):
        return "request_timeout"
    if isinstance(error, ResponseTooLarge):
        return "response_size"
    if isinstance(error, ResponseStatus):
        return "provider_status"
    if isinstance(error, ResponseEncoding):
        return "response_encoding"
    if isinstance(error, ResponseStructure):
        return "response_structure"
    if isinstance(error, ResponseMalformed):
        return "response_parse"
    if isinstance(error, HeaderTimeout):
        return "headers_timeout"
    if isinstance(error, BodyTimeout):
        return "body_timeout"
    if isinstance(error, InterruptedBody):
        return "response_interrupted"
    if isinstance(error, APITimeoutError):
        if isinstance(error.__cause__, httpx.ConnectTimeout):
            return "connect_timeout"
        if isinstance(error.__cause__, httpx.WriteTimeout):
            return "write_timeout"
        if isinstance(error.__cause__, httpx.PoolTimeout):
            return "pool_timeout"
        return None
    if isinstance(error, APIConnectionError):
        return "connection"
    if isinstance(error, PermissionError):
        return "permission"
    return None


@dataclass(frozen=True)
class BlindBudget:
    """One absolute business cutoff. Dispatch-only fences remain separate."""

    started: datetime
    until: datetime
    ceiling: float = BLIND_HTTP_SECONDS
    send_until: datetime | None = None

    def __post_init__(self) -> None:
        require_utc(self.started)
        require_utc(self.until)
        if self.send_until is not None:
            require_utc(self.send_until)
        if not MODEL_DISPATCH_MINIMUM_SECONDS <= self.ceiling <= BLIND_HTTP_SECONDS:
            raise ValueError("Invalid review timeout.")

    def allowance(self, now: datetime, deadline: datetime) -> float:
        return self.window(now, deadline)[0]

    def window(self, now: datetime, deadline: datetime) -> tuple[float, float]:
        """Separate the per-request cap from the absolute business budget."""
        require_utc(now)
        require_utc(deadline)
        elapsed = (now - self.started).total_seconds()
        # A new read, two writes and their readbacks still have to fit.
        # Use the observed authorization/issue/confirmation duration once.
        tail = max(_MIN_SETTLE_SECONDS, elapsed)
        room = (min(self.until, deadline) - now).total_seconds() - tail
        limited = min(room, self.ceiling)
        short = elapsed < 0 or limited < MODEL_DISPATCH_MINIMUM_SECONDS
        margin("model_settle_margin", tail)
        margin("model_wire_budget", limited, insufficient=short)
        if short:
            raise PermissionError("Insufficient review and settlement time.")
        return limited, room


def _remaining(end: float) -> float:
    remaining = end - time.monotonic()
    if remaining <= 0:
        raise WireDeadline()
    return remaining


async def _read(
    chunks: AsyncIterable[bytes], end: float, progress: _Progress | None = None
) -> bytearray:
    content = bytearray()
    async for chunk in chunks:
        _remaining(end)
        if progress is not None:
            progress.size += len(chunk)
        if len(content) + len(chunk) > RECOVERY_RESPONSE_BYTES:
            raise ResponseTooLarge()
        content.extend(chunk)
    received = time.monotonic()
    if received >= end:
        raise WireDeadline()
    if progress is not None:
        progress.received = received
    return content


def _decode(content: bytearray) -> object:
    try:
        value = decode_response(content)
    except UnicodeDecodeError:
        raise ResponseEncoding() from None
    except (ResponseLookupInvalid, ValueError, RecursionError):
        raise ResponseMalformed() from None
    if not isinstance(value, dict):
        raise ResponseStructure()
    return value


def _audit_unavailable() -> None:
    try:
        logging.getLogger(__name__).warning("study_failure_reference_unavailable")
    except Exception:
        pass


class BlindResponses:
    """A one-shot transport owned by the synchronous panel Worker."""

    def __init__(
        self,
        client: AsyncOpenAI,
        http: httpx.AsyncClient,
        runner: asyncio.Runner,
        *,
        receipt: Callable[[str], None] | None = None,
    ) -> None:
        if (
            str(client.base_url) != "https://api.openai.com/v1/"
            or client.max_retries != 0
            or http.follow_redirects
            or http.trust_env
        ):
            raise PermissionError("Invalid blind transport.")
        self.http = http
        self.runner = runner
        self._receipt = receipt
        self.api = client.responses.with_streaming_response
        self.used = False
        self._guard: Callable[[], None] | None = None
        self._audit: FailureAudit | None = None
        self._sealed: SealedId | None = None

    def audit_failures(self, channel: FailureAudit) -> None:
        if self._guard is not None or self.used or self._audit is not None:
            raise PermissionError("Cannot replace an audit channel.")
        self._audit = channel

    def arm(
        self,
        guard: Callable[[], None],
        *,
        until: float,
        task: UUID | None = None,
        contact: UUID | None = None,
        slot: int | None = None,
    ) -> None:
        if self._guard is not None or self.used:
            raise PermissionError("Repeated blind guard.")
        if not isfinite(until):
            raise PermissionError("Invalid absolute network cutoff.")
        self._guard = guard
        self._task = task
        self._contact = contact
        self._slot = slot if task is not None and contact is not None else None
        self._until = until

    def retrieve(self, identifier: UUID, response: str, seconds: float) -> object:
        raise PermissionError("No blind retrieval.")

    def create(self, operation: UUID, wire: Row, seconds: float) -> object:
        if (
            self.used
            or self._guard is None
            or wire.get("background") is not False
            or wire.get("store") is not False
            or wire.get("stream", False) is not False
            or not isfinite(seconds)
            or not 0 < seconds <= BLIND_HTTP_SECONDS
        ):
            raise PermissionError("Invalid or repeated blind transmission.")
        self.used = True
        start = time.monotonic()
        end = min(self._until, start + seconds)
        if self._until - start < MODEL_DISPATCH_MINIMUM_SECONDS:
            raise PermissionError("Insufficient time after dispatch preparation.")
        audit = self._audit
        if audit is not None:
            if self._contact is None or self._slot is None:
                raise PermissionError("Missing audit scope.")
            audit.check(self._task, operation, self._slot)
        try:
            return self.runner.run(
                self._post(operation, wire, start, end), context=copy_context()
            )
        finally:
            sealed, self._sealed = self._sealed, None
            if audit is not None and sealed is not None:
                try:
                    if audit.current():
                        audit.write(sealed)
                except Exception:
                    # A lost diagnostic never changes the original wire result.
                    _audit_unavailable()

    async def _post(
        self, operation: UUID, wire: Row, start: float, end: float
    ) -> object:
        guard = self._guard
        if guard is None:
            raise PermissionError("Missing blind guard.")
        expected = (
            blind_wire.request_body(wire) if blind_wire.citation_request(wire) else None
        )
        progress = _Progress()
        progress.bind(self._task, self._contact, operation)
        trace = blind_trace()

        def send_fence() -> None:
            # The trace fires before the write. Do not record a write on refusal.
            progress.stage = "send_fence"
            _remaining(end)
            guard()
            progress.stage = "setup"

        async def record(name: str, info: object) -> None:
            if name in (
                "http11.send_request_headers.started",
                "http2.send_request_headers.started",
            ):
                send_fence()
            observed: Outcome = "failed"
            try:
                observed = progress.event(name, info)
            except Exception:
                pass
            if trace is not None:
                try:
                    await trace.trace(name, None, failure=observed)
                except Exception:
                    pass

        async def observe(request: httpx.Request) -> None:
            send_fence()
            if expected is not None:
                blind_wire.require_body(expected, request.content)
            request.extensions["trace"] = record
            progress.attempt(operation, request, self._slot)

        # HTTPX closes a rejected response before it propagates a hook error.
        # Closing can itself fail or exceed the original absolute deadline.
        first_header: Exception | None = None

        async def headers(response: httpx.Response) -> None:
            nonlocal first_header
            try:
                reference = progress.response(response.headers)
            except Exception:
                reference = None
                progress.provider_id_state = "unavailable"
            progress.status = response.status_code
            progress.stage = "headers"
            try:
                _remaining(end)
                # The SDK otherwise eagerly reads arbitrary error bodies.
                if not response.is_success:
                    rejected = ResponseStatus()
                    first_header = rejected
                    if self._audit is not None and response.is_error:
                        if progress.first_stage is None:
                            progress.first_stage = "headers"
                            progress.first_reason = "provider_status"
                        if reference is not None and self._contact is not None:
                            try:
                                self._sealed = self._audit.seal(
                                    operation,
                                    self._contact,
                                    progress.attempt_tag,
                                    reference,
                                )
                            except Exception:
                                _audit_unavailable()
                        reference = None
                        progress.error_labels = ("unavailable",) * 3
                        try:
                            if self._audit.current():
                                labels = await experiment_panel_error.classify_error(
                                    response, end, self._audit.current
                                )
                                safe = experiment_panel_error.sanitize_labels(labels)
                                if self._audit.current() and time.monotonic() < end:
                                    progress.error_labels = safe
                        except asyncio.CancelledError:
                            # A diagnostic deadline does not prove a failed close.
                            progress.audit_cancelled = True
                            progress.error_labels = (
                                "interrupted",
                                "unavailable",
                                "unavailable",
                            )
                            raise
                        except Exception:
                            pass
                    raise rejected
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ResponseEncoding()
            except Exception as error:
                first_header = error
                raise
            if progress.first_stage is None:
                progress.last_ok = "headers"
            progress.stage = "body"

        self.http.event_hooks["request"].insert(0, observe)
        self.http.event_hooks["response"].append(headers)
        failure: BaseException | None = None
        content: bytearray | None = None
        first_read: Exception | None = None
        try:
            cutoff = asyncio.timeout(_remaining(end))
            try:
                async with cutoff:
                    remaining = _remaining(end)
                    short = min(_SETUP_SECONDS, remaining)
                    timeout = httpx.Timeout(
                        remaining, connect=short, pool=short, write=short
                    )
                    cancelled: asyncio.CancelledError | None = None
                    try:
                        async with self.api.create(
                            **wire,
                            timeout=timeout,
                            extra_headers={
                                "X-Client-Request-Id": f"gml-study-{operation}",
                                "Accept-Encoding": "identity",
                            },
                        ) as response:
                            try:
                                _remaining(end)
                                # Read through EOF before the SDK closes the stream.
                                stream = response.http_response.stream
                                if not isinstance(stream, httpx.AsyncByteStream):
                                    raise ResponseStructure()
                                content = await _read(stream, end, progress)
                            except asyncio.CancelledError as abort:
                                cancelled = abort
                                raise
                            except Exception as error:
                                first_read = error
                                raise
                            progress.stage = "closing"
                    except Exception as closing:
                        # Let the timeout context distinguish its own cancellation
                        # from an external one even when __aexit__ also fails.
                        if cancelled is not None:
                            try:
                                progress.note_close(closing, cancelled)
                            except Exception:
                                progress.cleanup = "unavailable"
                            raise cancelled from None
                        raise
            except Exception as cleanup:
                primary = first_header if first_header is not None else first_read
                if primary is cleanup:
                    raise
                if primary is not None or content is not None:
                    try:
                        progress.note_close(cleanup, primary)
                    except Exception:
                        progress.cleanup = "unavailable"
                if primary is not None:
                    raise primary from None
                if content is None:
                    raise
                # EOF was already confirmed. Keep cleanup separate from decoding.
            progress.stage = "parse"
            return _decode(content)
        except APIConnectionError as error:
            if isinstance(error, APITimeoutError) and isinstance(
                error.__cause__, httpx.ReadTimeout
            ):
                failure = HeaderTimeout()
                raise failure from None
            if isinstance(
                error.__cause__,
                (
                    ResponseStatus,
                    ResponseMalformed,
                    PermissionError,
                    WireDeadline,
                    blind_wire.BlindWireError,
                ),
            ):
                failure = error.__cause__
                raise failure from None
            failure = error
            raise
        except httpx.ReadTimeout:
            failure = BodyTimeout()
            raise failure from None
        except (httpx.RemoteProtocolError, httpx.ReadError) as error:
            if first_read is None:
                failure = error
                raise
            failure = InterruptedBody()
            raise failure from None
        except TimeoutError:
            failure = WireDeadline()
            raise failure from None
        except BaseException as error:
            failure = error
            raise
        finally:
            try:
                self.http.event_hooks["request"].remove(observe)
                self.http.event_hooks["response"].remove(headers)
                if trace is not None:
                    timed = isinstance(failure, APITimeoutError)
                    trace.finish(TimeoutError() if timed else failure)
            except Exception:
                pass
            progress.report(start, end, failure, self._receipt)
