"""One authenticated, pre-enrolled discovery. Never accepts a client ticket."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.services.experiment_turn import Snapshot, Unconfirmed

from .bff_http_common import await_owned
from .bff_lookup_store import Store


@dataclass(frozen=True, repr=False)
class Register:
    """Bind a measured response to one turn without retaining its body."""

    store: Store
    received: int | None = None
    observation: CollectionObservation | None = None

    def _require(self, application: str) -> None:
        if application != self.store.manifest.order.application:
            raise Unconfirmed("Different application.")

    def read(self, application: str) -> Snapshot:
        self._require(application)
        return self.store.manifest.snapshot(self.store.current())

    def commit(
        self, application: str, decide: Callable[[Snapshot], Snapshot]
    ) -> Snapshot:
        self._require(application)
        if self.observation is not None:
            return self.store.commit(decide, self.received, self.observation)
        return self.store.commit(decide, self.received)

    @asynccontextmanager
    async def handoff(self, application: str) -> AsyncIterator[Snapshot]:
        """Drain cancellation and physically close the locked direct session."""
        self._require(application)
        stack = ExitStack()

        def acquire() -> Snapshot:
            return stack.enter_context(self.store.fence())

        try:
            yield await await_owned(lambda: asyncio.to_thread(acquire))
        finally:
            await await_owned(
                lambda: asyncio.to_thread(stack.close), check_cancelled=False
            )
