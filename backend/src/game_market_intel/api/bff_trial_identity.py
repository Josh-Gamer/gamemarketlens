"""Durable permits around the existing bounded, request-scoped IGDB adapter."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import (
    AbstractAsyncContextManager,
    AbstractContextManager,
    ExitStack,
    nullcontext,
)
from functools import partial
from typing import Literal
from uuid import UUID, uuid4, uuid5

from game_market_intel.api.bff_http_common import await_owned, await_worker
from game_market_intel.api.bff_source_scope import IdentitySourceScope
from game_market_intel.api.bff_standing_preparation import Preparation
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.identity.service import confirmed_revocation
from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityTransport,
    IdentityTransportResponseInvalidError,
    IdentityTransportUpstreamError,
)
from game_market_intel.identity.wikidata_transport import (
    WikidataHttpResponse,
    WikidataTransportTimeoutError,
    WikidataTransportUpstreamError,
)
from game_market_intel.research_reports.joint_contract import JointStop, OutcomeReason
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourcePurpose, SourceWork
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

_CAPS: dict[str, int] = {
    "token": 8192,
    "validate": 8192,
    "games": 524288,
    "revoke": 1024,
    "wikidata:search": 131072,
    "wikidata:alias_search": 131072,
    "wikidata:match_enrichment": 1572864,
}
IGDB_SOURCE_SECONDS = 24.0


class TrialIdentityTransport:
    """No retries, token cache or reset of the parent provider allowance."""

    def __init__(
        self,
        admission: ResearchTrialAdmission,
        owner: UUID,
        transport: IdentityTransport,
        *,
        isolate_provider_failures: bool = False,
        source_gate: SourceAcquisitionGate | None = None,
    ) -> None:
        self.admission, self.owner, self.transport = admission, owner, transport
        self.operation = uuid4()
        self.preparation: Preparation | None = None
        self.isolate_provider_failures = isolate_provider_failures
        self.provider_failures: dict[str, OutcomeReason] = {}
        self.source_gate = source_gate
        self.paired_search: (
            Callable[[], AbstractContextManager[Callable[[], bool]]] | None
        ) = None
        self._paired_steps: set[str] = set()
        self._request_lock = asyncio.Lock()
        self._provider_locks = {"igdb": asyncio.Lock(), "wikidata": asyncio.Lock()}
        self.failed = False
        self.token_possible = False
        self.revoked = False
        self.requests = 0
        self.failure: JointStop | SessionAuthorizationRequired | None = None

    def source_scope(
        self,
        provider: Literal["igdb", "wikidata"],
        *,
        deadline: float | None,
        purpose: SourcePurpose = "prepare",
        step: str = "primary",
    ) -> AbstractAsyncContextManager[None]:
        gate = self.source_gate
        if gate is None or not gate.scheduled:
            return nullcontext()
        if deadline is None:
            raise RuntimeError("Scheduled discovery requires the parent deadline.")
        return IdentitySourceScope(
            gate,
            SourceWork(
                self.owner,
                uuid5(self.operation, provider + ":" + step),
                provider,
                purpose,
                deadline,
                IGDB_SOURCE_SECONDS if provider == "igdb" else 16.0,
                operation=self.operation,
                step=step,
            ),
        )

    def bind_selection(self, preparation: Preparation) -> None:
        if self.preparation is not None or self.paired_search is not None:
            raise JointStop("identity_admission")
        self.operation = preparation.operation(self.owner, "wikidata")
        self.preparation = preparation

    async def begin(self) -> None:
        result = await await_worker(
            partial(self.admission.discovery, self.owner, self.operation, "begin")
        )
        if result != {"outcome": "admitted"}:
            raise JointStop("internal_contract")

    async def close(self) -> None:
        result = await await_worker(
            partial(
                self.admission.discovery,
                self.owner,
                self.operation,
                "close",
                failed=self.failed or (self.token_possible and not self.revoked),
            )
        )
        if result != {"outcome": "completed"} or (
            self.isolate_provider_failures and self.token_possible and not self.revoked
        ):
            raise JointStop("dispatch_unknown")

    async def _call[Response: (IdentityHttpResponse, WikidataHttpResponse)](
        self,
        stage: str,
        call: Callable[[], Awaitable[Response]],
    ) -> Response:
        # Legacy catalogs allow only one outstanding discovery permit. The
        # scheduled catalog keeps same-provider exclusion without serializing
        # independent providers inside one logical search.
        provider: Literal["igdb", "wikidata"] = (
            "wikidata" if stage.startswith("wikidata:") else "igdb"
        )
        gate = self.source_gate
        scheduled = gate is not None and gate.scheduled
        lock = self._provider_locks[provider] if scheduled else self._request_lock
        async with lock:
            self._require_dispatch(stage)
            if self.paired_search is not None:
                if (
                    self.failure is not None
                    or provider != "wikidata"
                    or stage not in _CAPS
                    or stage in self._paired_steps
                ):
                    if self.failure is None:
                        self.failure = JointStop("identity_admission")
                    raise JointStop("identity_admission")
                self._paired_steps.add(stage)
            return await self._perform(stage, call)

    def _require_dispatch(self, stage: str) -> None:
        if self.source_gate is not None:
            provider: Literal["igdb", "wikidata"] = (
                "wikidata" if stage.startswith("wikidata:") else "igdb"
            )
            self.source_gate.require_dispatch(
                self.owner,
                provider,
                requests=tuple(
                    uuid5(self.operation, provider + ":" + step)
                    for step in ("primary", "alias")
                ),
            )

    async def _perform[Response: (IdentityHttpResponse, WikidataHttpResponse)](
        self,
        stage: str,
        call: Callable[[], Awaitable[Response]],
    ) -> Response:
        permit = uuid4()
        try:
            if self.preparation is not None:
                self.preparation.check(
                    self.owner,
                    self.operation,
                    "wikidata",
                    stage,
                    _CAPS[stage],
                    sending=False,
                )
            try:
                result = await await_worker(
                    partial(
                        self.admission.discovery,
                        self.owner,
                        self.operation,
                        "permit",
                        permit=permit,
                        key=stage,
                        maximum_bytes=_CAPS[stage],
                    )
                )
            except JointStop as error:
                if self.preparation is not None and error.reason == "quota_exhausted":
                    self.preparation.refused(stage)
                raise
            if result == {"outcome": "optional_timeout"} and stage in {
                "wikidata:alias_search",
                "wikidata:match_enrichment",
            }:
                # No permit or HTTP request. Keep this attempt non-repeatable.
                if self.preparation is not None:
                    self.preparation.refused(stage)
                raise WikidataTransportTimeoutError
            elif result.get("outcome") != "permitted":
                raise JointStop("internal_contract")
            self.requests += 1
            try:
                paired = self.paired_search
                if paired is None:
                    self._require_dispatch(stage)
                    if self.preparation is not None:
                        self.preparation.check(
                            self.owner,
                            self.operation,
                            "wikidata",
                            stage,
                            _CAPS[stage],
                            sending=True,
                        )
                    elif stage == "token":
                        self.token_possible = True
                    response = await call()
                else:
                    stack = ExitStack()
                    try:
                        try:
                            active = await await_worker(
                                lambda: stack.enter_context(paired())
                            )
                        except Exception:
                            raise JointStop("identity_admission") from None
                        self._require_dispatch(stage)
                        # No await between local expiry and the handoff. A known
                        # refusal consumes its permit but leaves no remote risk.
                        if not active():
                            raise JointStop("identity_admission")
                        response = await call()
                    finally:
                        await await_owned(
                            lambda: asyncio.to_thread(stack.close),
                            check_cancelled=False,
                        )
                if stage == "revoke" and (
                    not isinstance(response, IdentityHttpResponse)
                    or not confirmed_revocation(response)
                ):
                    # A durable observation of this step releases provider
                    # exclusion. Finish without confirmation on any failure.
                    self.failed = True
                    if response.status_code in (401, 403):
                        raise JointStop("source_permission")
                    if (
                        response.status_code == 429
                        and result.get("remaining_requests") == 0
                    ):
                        raise JointStop("quota_exhausted")
                    raise IdentityTransportResponseInvalidError
            except BaseException:
                # Credential-free Wikidata failures consume the full reserved
                # allowance; they need no uncertain-token quarantine.
                if not self.isolate_provider_failures and not stage.startswith(
                    "wikidata:"
                ):
                    self.failed = True
                await await_worker(
                    partial(
                        self.admission.discovery,
                        self.owner,
                        self.operation,
                        "finish",
                        permit=permit,
                    )
                )
                raise
            observed = await await_worker(
                partial(
                    self.admission.discovery,
                    self.owner,
                    self.operation,
                    "observe",
                    permit=permit,
                    maximum_bytes=len(response.body),
                )
            )
            if observed != {"outcome": "completed"}:
                raise JointStop("dispatch_unknown")
            if stage == "revoke" and response.status_code == 200:
                # An HTTP result without the matching receipt is uncertain.
                self.revoked = True
            if stage == "token" and response.status_code in (400, 401, 403):
                self.token_possible = False
            if response.status_code in (401, 403):
                if not self.isolate_provider_failures or stage == "revoke":
                    raise JointStop("source_permission")
                self.provider_failures[
                    "wikidata" if stage.startswith("wikidata:") else "igdb"
                ] = "provider_permission"
            if response.status_code == 429 and result.get("remaining_requests") == 0:
                if not self.isolate_provider_failures or stage == "revoke":
                    raise JointStop("quota_exhausted")
                self.provider_failures[
                    "wikidata" if stage.startswith("wikidata:") else "igdb"
                ] = "provider_quota"
            return response
        except (JointStop, SessionAuthorizationRequired) as error:
            if (
                self.isolate_provider_failures
                and stage != "revoke"
                and isinstance(error, JointStop)
                and error.reason in {"source_permission", "quota_exhausted"}
            ):
                provider = "wikidata" if stage.startswith("wikidata:") else "igdb"
                self.provider_failures[provider] = (
                    "provider_permission"
                    if error.reason == "source_permission"
                    else "provider_quota"
                )
                if provider == "wikidata":
                    raise WikidataTransportUpstreamError from error
                raise IdentityTransportUpstreamError from error
            # Preserve the classification without retaining response frames.
            self.failure = (
                JointStop(error.reason)
                if isinstance(error, JointStop)
                else SessionAuthorizationRequired()
            )
            raise

    async def acquire_app_token(
        self, client_id: str, client_secret: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        return await self.acquire_observed_token(
            client_id, client_secret, timeout_seconds=timeout_seconds, interrupted=None
        )

    async def acquire_observed_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
        interrupted: Callable[[IdentityHttpResponse], None] | None,
    ) -> IdentityHttpResponse:
        """Return an orphan only to the current resolver's cleanup path."""
        received: IdentityHttpResponse | None = None

        async def request() -> IdentityHttpResponse:
            nonlocal received
            received = await self.transport.acquire_app_token(
                client_id, client_secret, timeout_seconds=timeout_seconds
            )
            return received

        try:
            return await self._call("token", request)
        except (Exception, asyncio.CancelledError):
            # _call has released its lock. A completed response does not
            # establish a committed observation or allow new business.
            if received is not None and received.status_code == 200:
                self.failed = True
                if self.failure is None:
                    self.failure = JointStop("dispatch_unknown")
                if interrupted is not None:
                    interrupted(received)
            raise
        finally:
            received = None

    async def validate_app_token(
        self, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        return await self._call(
            "validate",
            lambda: self.transport.validate_app_token(
                token, timeout_seconds=timeout_seconds
            ),
        )

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        return await self._call(
            "games",
            lambda: self.transport.query_games(
                client_id, token, query, timeout_seconds=timeout_seconds
            ),
        )

    async def revoke_app_token(
        self, client_id: str, token: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        return await self._call(
            "revoke",
            lambda: self.transport.revoke_app_token(
                client_id, token, timeout_seconds=timeout_seconds
            ),
        )
