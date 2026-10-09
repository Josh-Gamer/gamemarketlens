"""Accounted identity lifecycle without mutating immutable provider exceptions."""

from contextlib import AbstractAsyncContextManager
from types import TracebackType

from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.service import IdentityResolverService


class IdentityDiscoverySession(
    AbstractAsyncContextManager[tuple[IdentityResolverService, TrialIdentityTransport]]
):
    def __init__(
        self, transport: TrialIdentityTransport, resolver: IdentityResolverService
    ) -> None:
        self.transport, self.resolver = transport, resolver
        self.entered = False

    async def __aenter__(
        self,
    ) -> tuple[IdentityResolverService, TrialIdentityTransport]:
        if self.entered:
            raise RuntimeError("An identity session cannot be entered twice.")
        self.entered = True
        await self.transport.begin()
        return self.resolver, self.transport

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if exc_type is None and self.transport.failure is not None:
                raise self.transport.failure
        finally:
            await self.transport.close()
