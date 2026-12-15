"""Finite HTTP dispatches backed by committed, nonrefundable source permits."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid5

import httpx

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.joint_contract import (
    JointMissing,
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourceWaitRejected,
)
from game_market_intel.sources.joint_request_boundary import request_boundary
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)


@dataclass
class JointTransportReceipt:
    attempts: int = 0
    dispatches: int = 0
    responses: int = 0
    first_attempt: datetime | None = None
    last_response: datetime | None = None
    failure: JointStop | JointMissing | SessionAuthorizationRequired | None = None


class CollectorTransport(httpx.AsyncBaseTransport):
    """Only collectors that explicitly opt in can request website metadata."""

    include_http_candidates = False

    @property
    def official_site_metadata(self) -> bool:
        return False


class JointSourceTransport(CollectorTransport):
    """Keep the independent failure receipt when adapters sanitize exceptions."""

    def __init__(
        self,
        admission: JointSourceAdmission,
        run: JointRun,
        grant: UUID,
        stream: Stream,
        scope: JointScope,
        provider_lock: asyncio.Lock,
        *,
        execution: JointExecution,
        source_gate: SourceAcquisitionGate | None = None,
        isolate_provider_failures: bool = False,
        wikidata_entity_response_bytes: int = 524288,
        official_site_metadata: bool = False,
        include_http_candidates: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._isolate_provider_failures = isolate_provider_failures
        self.include_http_candidates = include_http_candidates
        self._official_site_metadata = official_site_metadata
        self._wikidata_entity_response_bytes = wikidata_entity_response_bytes
        self._execution = execution
        self._source_gate = source_gate
        self._source_request = uuid5(run.run_id, stream)
        self._provider = cast(
            SourceProvider, "steam" if stream.startswith("steam_") else stream
        )
        self._admission, self._run, self._grant = admission, run, grant
        self._stream, self._scope = stream, scope
        self._lock, self._clock = provider_lock, clock
        self._inner = transport or httpx.AsyncHTTPTransport(retries=0)
        self.receipt = JointTransportReceipt()
        self._closed = False

    @property
    def official_site_metadata(self) -> bool:
        return self._official_site_metadata

    async def aclose(self) -> None:
        # Each existing collector opens several clients. This run owns transport.
        return None

    async def close_owned(self) -> None:
        if not self._closed:
            self._closed = True
            await self._inner.aclose()

    def require_reviewed_turn(self) -> None:
        if (
            self._closed
            or self._stream != "igdb"
            or self._source_gate is None
            or not self._source_gate.scheduled
            or self.receipt.attempts
        ):
            raise JointStop("internal_contract")
        self._require_dispatch()

    def _require_dispatch(self) -> None:
        gate = self._source_gate
        if gate is not None:
            try:
                gate.require_dispatch(
                    self._run.owner, self._provider, requests=(self._source_request,)
                )
            except SourceWaitRejected as error:
                # A missing/expired/wrong turn after entry is a hard fence,
                # never an ordinary queue refusal or proof of zero earlier use.
                raise JointStop("internal_contract") from error

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        key: str | None = None
        try:
            key, maximum = request_boundary(
                self._stream,
                self._scope,
                request,
                wikidata_entity_response_bytes=self._wikidata_entity_response_bytes,
                official_site_metadata=self.official_site_metadata,
            )
            request.headers["Accept-Encoding"] = "identity"
            if self._closed:
                raise JointStop("internal_contract")
            # Cleanup remains possible after a source hard stop; no new business.
            if self.receipt.failure is not None and key != "revoke":
                raise self.receipt.failure
            async with self._lock:
                self._require_dispatch()
                self.receipt.attempts += 1
                self.receipt.first_attempt = self.receipt.first_attempt or self._clock()
                permit, remaining = await self._execution.run(
                    lambda: self._admission.permit(
                        self._run,
                        self._grant,
                        self._stream,
                        key,
                        maximum,
                    ),
                    cleanup=key == "revoke",
                )
                self.receipt.dispatches += 1
                # A confirmed occupation is never refunded after this point.
                try:
                    self._require_dispatch()
                    response = await self._inner.handle_async_request(request)
                except BaseException:
                    await self._execution.run(
                        lambda: self._admission.command(
                            self._run,
                            "finish",
                            permit=permit,
                        ),
                        cleanup=True,
                    )
                    raise
                self.receipt.responses += 1
                self.receipt.last_response = self._clock()
                chunks: list[bytes] = []
                received = 0
                try:
                    # Status authority precedes body validation, even on a bad body.
                    if response.status_code in (401, 403):
                        if self._isolate_provider_failures and key != "revoke":
                            raise JointMissing("provider_permission")
                        self._execution.stop()
                        raise JointStop("source_permission")
                    if response.status_code == 429 and remaining == 0:
                        if self._isolate_provider_failures and key != "revoke":
                            raise JointMissing("provider_quota")
                        self._execution.stop()
                        raise JointStop("quota_exhausted")
                    if (
                        self._stream == "steam_store"
                        and 300 <= response.status_code < 400
                    ):
                        # The Store collector classifies Location without reading or
                        # following a redirect body, including compressed age gates.
                        return httpx.Response(
                            response.status_code,
                            headers=response.headers,
                            stream=httpx.ByteStream(b""),
                            request=request,
                        )
                    encoding = response.headers.get("content-encoding", "identity")
                    if encoding.strip().lower() != "identity":
                        raise JointMissing("invalid_upstream_response")
                    if response.is_stream_consumed:
                        received = len(response.content)
                        chunks.append(response.content)
                    else:
                        async for chunk in response.aiter_raw():
                            received += len(chunk)
                            if received > maximum:
                                raise JointMissing("invalid_upstream_response")
                            chunks.append(chunk)
                    if received > maximum:
                        raise JointMissing("invalid_upstream_response")
                finally:
                    await response.aclose()
                    await self._execution.run(
                        lambda: self._admission.command(
                            self._run,
                            "observe",
                            permit=permit,
                            maximum_bytes=received if received <= maximum else None,
                        ),
                        cleanup=True,
                    )
                return httpx.Response(
                    response.status_code,
                    headers=response.headers,
                    stream=httpx.ByteStream(b"".join(chunks)),
                    request=request,
                )
        except JointMissing as error:
            if self._isolate_provider_failures:
                self.receipt.failure = error
            raise
        except (JointStop, SessionAuthorizationRequired) as error:
            if (
                self._isolate_provider_failures
                and isinstance(error, JointStop)
                and error.reason in {"source_permission", "quota_exhausted"}
                and key is not None
                and key != "revoke"
            ):
                missing = JointMissing(
                    "provider_permission"
                    if error.reason == "source_permission"
                    else "provider_quota"
                )
                self.receipt.failure = missing
                raise missing from None
            self.receipt.failure = error
            self._execution.stop()
            raise
