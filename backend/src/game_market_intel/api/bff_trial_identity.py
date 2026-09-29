"""Durable permits around the existing bounded, request-scoped IGDB adapter."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import partial
from uuid import UUID, uuid4

from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityStage,
    IdentityTransport,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

_CAPS: dict[IdentityStage, int] = {
    "token": 8192,
    "validate": 8192,
    "games": 524288,
    "revoke": 1024,
}


class TrialIdentityTransport:
    """No retries, token cache or reset of the parent provider allowance."""

    def __init__(
        self,
        admission: ResearchTrialAdmission,
        owner: UUID,
        transport: IdentityTransport,
    ) -> None:
        self.admission, self.owner, self.transport = admission, owner, transport
        self.operation = uuid4()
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
        if result != {"outcome": "completed"}:
            raise JointStop("dispatch_unknown")

    async def _call(
        self,
        stage: IdentityStage,
        call: Callable[[], Awaitable[IdentityHttpResponse]],
    ) -> IdentityHttpResponse:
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
            if result.get("outcome") != "permitted":
                raise JointStop("internal_contract")
            self.requests += 1
            if stage == "token":
                self.token_possible = True
            try:
                response = await call()
            except BaseException:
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
                raise JointStop("source_permission")
            if response.status_code == 429 and result.get("remaining_requests") == 0:
                raise JointStop("quota_exhausted")
            return response
        except (JointStop, SessionAuthorizationRequired) as error:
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
