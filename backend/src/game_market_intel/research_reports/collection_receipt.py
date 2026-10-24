"""Closed per-call states; returned metadata is not a publication or retry permit."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.competition_plan import CollectionCall
from game_market_intel.sources.itad_projection import Closed

type ResponseCollectionState = Literal[
    "reserved", "dispatched", "returned", "settled", "released"
]
type HistoryTransportState = Literal["transport_timeout", "transport_failure"]
type CollectionState = ResponseCollectionState | HistoryTransportState
COLLECTION_TERMINAL = frozenset(
    {"settled", "released", "transport_timeout", "transport_failure"}
)


class CollectionObservation(Closed):
    """No URL, credentials, token hash or provider body enters an accounting row."""

    status_code: int = Field(ge=100, le=599)
    received_bytes: int = Field(ge=0, le=1_048_576)
    body_complete: bool
    elapsed_ms: int = Field(ge=0, le=300_000)


class CollectionReceipt(Closed):
    call: CollectionCall
    state: CollectionState = "reserved"
    observation: CollectionObservation | None = None
    spent_usd_nano: Literal[0] | None = None

    @model_validator(mode="after")
    def coherent(self) -> Self:
        transport_failed = self.state in {"transport_timeout", "transport_failure"}
        if (
            (self.state in {"returned", "settled"}) != (self.observation is not None)
            or (transport_failed and self.call.stage != "history")
            or (self.state == "settled" or transport_failed)
            != (self.spent_usd_nano is not None)
            or (
                self.observation is not None
                and self.observation.received_bytes > self.call.response_bytes
            )
        ):
            raise ValueError("Collection receipt state or bounds mismatch.")
        return self

    def advance(
        self,
        state: CollectionState,
        *,
        observation: CollectionObservation | None = None,
    ) -> CollectionReceipt:
        """A durable owner must compare the previous state before storing this.

        No idempotent dispatch or automatic retry exists. Settlement is only the
        plan's explicit included-source price; provider acceptance, projection,
        cleanup and final publication are separate checks.
        """
        allowed: dict[CollectionState, set[CollectionState]] = {
            "reserved": {"dispatched", "released"},
            "dispatched": {"returned", "transport_timeout", "transport_failure"},
            "returned": {"settled"},
            "settled": set(),
            "released": set(),
            "transport_timeout": set(),
            "transport_failure": set(),
        }
        if state not in allowed[self.state] or (
            (state == "returned") != (observation is not None)
        ):
            raise ValueError("Collection transition is unavailable.")
        return CollectionReceipt(
            call=self.call,
            state=state,
            observation=observation if state == "returned" else self.observation,
            spent_usd_nano=0
            if state in {"settled", "transport_timeout", "transport_failure"}
            else None,
        )
