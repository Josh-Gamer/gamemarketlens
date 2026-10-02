"""Durable permits around the existing bounded, request-scoped IGDB adapter."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from functools import partial
from uuid import UUID, uuid4

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityTransport,
    IdentityTransportUpstreamError,
)
from game_market_intel.identity.wikidata_transport import (
    WikidataHttpResponse,
    WikidataTransportTimeoutError,
    WikidataTransportUpstreamError,
)
from game_market_intel.research_reports.joint_contract import JointStop, OutcomeReason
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


class TrialIdentityTransport:
    """No retries, token cache or reset of the parent provider allowance."""

    def __init__(
        self,
        admission: ResearchTrialAdmission,
        owner: UUID,
        transport: IdentityTransport,
        *,
        isolate_provider_failures: bool = False,
    ) -> None:
        self.admission, self.owner, self.transport = admission, owner, transport
        self.operation = uuid4()
        self.isolate_provider_failures = isolate_provider_failures
        self.provider_failures: dict[str, OutcomeReason] = {}
        self._request_lock = asyncio.Lock()
        self.failed = False
        self.token_possible = False
        self.revoked = False
        self.requests = 0
        self.failure: JointStop | SessionAuthorizationRequired | None = None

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
        # Both search tasks share one durable operation. No two HTTP requests
        # can hold outstanding permits in it, even across providers.
        async with self._request_lock:
            return await self._perform(stage, call)

    async def _perform[Response: (IdentityHttpResponse, WikidataHttpResponse)](
        self,
        stage: str,
        call: Callable[[], Awaitable[Response]],
    ) -> Response:
        permit = uuid4()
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
            if result == {"outcome": "optional_timeout"} and stage in {
                "wikidata:alias_search",
                "wikidata:match_enrichment",
            }:
                # No HTTP dispatch or permit was created; retain other sources.
                raise WikidataTransportTimeoutError
            elif result.get("outcome") != "permitted":
                raise JointStop("internal_contract")
            self.requests += 1
            if stage == "token":
                self.token_possible = True
            try:
                response = await call()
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
            await await_worker(
                partial(
                    self.admission.discovery,
                    self.owner,
                    self.operation,
                    "observe",
                    permit=permit,
                    maximum_bytes=len(response.body),
                )
            )
            if stage == "revoke" and response.status_code == 200:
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
            self.failure = error
            raise

    async def acquire_app_token(
        self, client_id: str, client_secret: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        return await self._call(
            "token",
            lambda: self.transport.acquire_app_token(
                client_id, client_secret, timeout_seconds=timeout_seconds
            ),
        )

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
