"""Byte-bound, result-free registration for a serial study.

The trusted caller reads the expected seal, identity and deployed build from
independent sources. The packet is restricted custody data, never a permit.
"""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import require_utc

from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_batch import Order
from .experiment_budget import Budget
from .experiment_freeze import Commit
from .experiment_target import Target

MAX_BYTES = 262144


class Registration(Frozen):
    version: Literal["paired-registration-v1"]
    budget: Budget
    trial: UUID
    deployment: Commit
    order: Order = Field(repr=False)
    targets: tuple[Target, ...] = Field(min_length=1, max_length=64, repr=False)
    # Scope contains the validated order hash, including use and screening
    # receipts. The outer digest also covers the resolved deployment and trial.
    scope: Hash

    @model_validator(mode="after")
    def exact(self) -> Self:
        order = self.order.validate_caps()
        self.budget.bind(order, expected=self.budget.key)
        if (
            not self.trial.int
            or self.trial
            in {order.rules.study, order.owner, *(t.sample for t in self.targets)}
            or self.scope != order.key
            or len(order.selections) != len(self.targets)
        ):
            raise ValueError("Wrong registration scope.")
        for target, pending in zip(self.targets, order.selections, strict=True):
            checked = Target.parse(target.model_dump_json().encode())
            checked.check_notice(
                order.owner,
                order.rules.study,
                order.approval,
                order.opens,
                order.closes,
            )
            if (checked.sample, checked.key, checked.steam) != (
                pending.sample,
                pending.target,
                pending.steam,
            ):
                raise ValueError("Mismatched registration target.")
        return self

    def pack(self) -> bytes:
        data = self.model_dump_json().encode()
        if (
            not 0 < len(data) <= MAX_BYTES
            or type(self).model_validate_json(data) != self
        ):
            raise ValueError("Invalid registration packet.")
        return data

    @property
    def seal(self) -> str:
        return sha256(self.pack()).hexdigest()

    @classmethod
    def restore(
        cls,
        raw: bytes,
        *,
        seal: str,
        owner: UUID,
        trial: UUID,
        deployment: str,
        scope: str,
    ) -> Self:
        """Also supports readback after closure. Never grants execution rights."""
        if (
            type(raw) is not bytes
            or not 0 < len(raw) <= MAX_BYTES
            or sha256(raw).hexdigest() != seal
        ):
            raise ValueError("Unverified registration.")
        try:
            value = cls.model_validate_json(raw)
            if (
                value.pack() == raw
                and value.order.owner == owner
                and value.trial == trial
                and value.scope == scope
                and value.deployment == deployment
            ):
                return value
        except ValueError:
            pass
        raise ValueError("Unverified registration.")

    def require_current(
        self,
        *,
        at: datetime,
        expected: str,
        review: str,
        control_config: str,
        candidate_config: str,
        control: str,
        candidate: str,
    ) -> None:
        """Demand independent arm and protocol receipts before opening a lane."""
        require_utc(at)
        rules = self.order.rules
        if (
            self.seal != expected
            or not self.order.opens <= at < self.order.closes
            or (
                rules.review_protocol,
                rules.control_config,
                rules.candidate_config,
                rules.control,
                rules.candidate,
            )
            != (review, control_config, candidate_config, control, candidate)
        ):
            raise ValueError("Unapproved or expired registration.")
