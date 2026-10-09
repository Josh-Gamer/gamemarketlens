"""Provider lifecycle scope before identity execution, with unchanged HTTP caps."""

from contextlib import AbstractAsyncContextManager
from types import TracebackType
from typing import Literal

from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.wikidata import WikidataIdentityServiceError
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceWaitRejected, SourceWork


class IdentitySourceScope(AbstractAsyncContextManager[None]):
    """Preserve provider-local waiting errors and frozen upstream exceptions."""

    def __init__(self, gate: SourceAcquisitionGate, work: SourceWork) -> None:
        if work.provider not in {"igdb", "wikidata"}:
            raise ValueError("An identity scope requires an identity provider.")
        self.provider = work.provider
        self.scope = gate.provider(work)

    async def __aenter__(self) -> None:
        try:
            await self.scope.__aenter__()
        except SourceWaitRejected as error:
            category: Literal[
                "identity_source_queue_busy", "identity_source_wait_expired"
            ]
            if error.reason in {
                "source_wait_expired",
                "source_budget_insufficient",
            }:
                category = "identity_source_wait_expired"
                message = (
                    "Source waiting ended before enough time remained to safely "
                    "complete this provider lookup. No new request was sent."
                )
            elif error.reason in {
                "source_queue_full",
                "source_owner_queue_full",
                "source_queue_duplicate",
            }:
                category = "identity_source_queue_busy"
                message = (
                    "This source queue cannot admit another lookup yet. "
                    "No new request was sent."
                )
            else:
                # A scope/ownership defect is not ordinary provider congestion.
                raise
            if self.provider == "igdb":
                raise IdentityServiceError(category, message, 503) from error
            raise WikidataIdentityServiceError(category, message, 503) from error

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.scope.__aexit__(exc_type, exc, traceback)
