"""Narrow, content-free reference to an independently verified final review."""

from __future__ import annotations

from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_field_review import KEY_ORDER


class Recovery(Frozen):
    """SC145 settlement identity and verification pins. Never a paid request."""

    ticket: UUID
    seal: Hash
    head: Hash
    operation: UUID
    response: Hash
    consumed: int = Field(strict=True, gt=0)
    request: Hash
    protocol: Hash
    product: Hash
    output: Hash
    decision: Literal["usable", "returned", "disputed"]
    observation: Hash

    @model_validator(mode="after")
    def check(self) -> Self:
        pins = {
            self.seal,
            self.head,
            self.response,
            self.request,
            self.protocol,
            self.product,
            self.output,
            self.observation,
        }
        if (
            not self.ticket.int
            or not self.operation.int
            or self.operation == self.ticket
            or self.protocol != KEY_ORDER
            or len(pins) != 8
            or "0" * 64 in pins
        ):
            raise ValueError("Unbound historical key order verification.")
        return self

    @property
    def key(self) -> Hash:
        return digest(["review-key-order-v1", self.model_dump(mode="json")])
