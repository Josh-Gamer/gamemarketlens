"""Single closed second-lane input and cost evidence, never an executable grant."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID, uuid5

from pydantic import model_validator

from game_market_intel.daily_product_usage import require_utc

from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_budget import Amount


class FrozenTransfer(Frozen):
    """Keep the rejected eighth answer out of the executable prefix."""

    version: Literal["frozen-comparison-v1"]
    protocol: Hash
    study: UUID
    sample: UUID
    ticket: UUID
    seal: Hash
    head: Hash
    ledger: Hash
    authority: Hash
    inventory: Hash
    signature: Hash
    collection: Hash
    strategy: Hash
    inputs: Hash
    checksum: Hash
    controls: tuple[Hash, Hash, Hash, Hash]
    operations: tuple[UUID, UUID, UUID, UUID]
    failed: UUID
    requests: tuple[Hash, Hash, Hash, Hash, Hash]
    responses: tuple[Hash, Hash, Hash, Hash, Hash]
    amounts: tuple[Amount, Amount, Amount, Amount, Amount]
    history_expiry: datetime
    completed: datetime
    withdrawn: datetime

    @property
    def identities(self) -> frozenset[UUID]:
        return frozenset(
            (self.study, self.sample, self.ticket, self.failed, *self.operations)
        )

    @property
    def pins(self) -> frozenset[Hash]:
        return frozenset(
            (
                self.protocol,
                self.seal,
                self.head,
                self.ledger,
                self.authority,
                self.inventory,
                self.signature,
                self.collection,
                self.strategy,
                self.inputs,
                self.checksum,
                *self.controls,
                *self.requests,
                *self.responses,
            )
        )

    @model_validator(mode="after")
    def closed(self) -> Self:
        from .experiment_segments import SEGMENT_REVIEW

        require_utc(self.history_expiry)
        require_utc(self.completed)
        require_utc(self.withdrawn)
        if (
            self.protocol != SEGMENT_REVIEW
            or self.completed >= self.withdrawn
            or self.completed >= self.history_expiry
            or self.operations
            != tuple(uuid5(self.ticket, f"control-v1/{i}") for i in range(4, 8))
            or len(self.identities) != 8
            or any(not item.int for item in self.identities)
            or len(self.pins) != 25
            or "0" * 64 in self.pins
        ):
            raise ValueError("Invalid frozen comparison reference.")
        return self
