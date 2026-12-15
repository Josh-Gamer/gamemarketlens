"""Use a controller-bound draw only for the IGDB side of a name search."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from threading import Event
from uuid import UUID, uuid5

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.models import (
    MAX_PROJECTED_RESPONSE_BYTES,
    IdentityResolveData,
    IdentityResolveRequest,
    NameIdentityRequest,
)
from game_market_intel.identity.service import (
    IdentityServiceError,
    IdentityServiceResult,
    identity_result,
)

from .bff_http_common import await_worker
from .bff_provider_window import Discovery


@dataclass(frozen=True, repr=False)
class AuthorizedSearch:
    discovery: Discovery
    owner: UUID
    operation: UUID
    trial: UUID
    deadline: float | None

    async def resolve(self, request: IdentityResolveRequest) -> IdentityServiceResult:
        # A name permission cannot silently become an arbitrary exact lookup.
        auth = current_authorization()
        deadline = self.deadline
        if (
            deadline is None
            or self.discovery.controller.trial != self.trial
            or not auth
            or auth.owner != self.owner
            or not isinstance(request, NameIdentityRequest)
            or self.discovery.window.purpose != "name"
            or not self.operation.int
        ):
            raise IdentityServiceError(
                "identity_configuration", "IGDB discovery unavailable.", 503
            )
        loop = asyncio.get_running_loop()
        stop = Event()

        def active() -> bool:
            return (
                not stop.is_set() and loop.time() < deadline and self.discovery.active()
            )

        query = request.model_copy(deep=True)
        draw = replace(self.discovery, active=active)
        key = uuid5(self.operation, "reviewed-igdb-search-v1")
        try:
            rows = await await_worker(
                lambda: draw.run(query, key, self.owner, auth.session),
                on_cancel=stop.set,
            )
            if active():
                data = IdentityResolveData(request_mode="name", candidates=rows)
                if len(data.model_dump_json().encode()) <= MAX_PROJECTED_RESPONSE_BYTES:
                    return identity_result(data)
        except Exception:
            # No fallback to the ordinary token transport, even before admission.
            # The independent journal holds the actual outcome, including unknown.
            pass
        raise IdentityServiceError(
            "identity_upstream", "IGDB discovery did not complete.", 503
        )
