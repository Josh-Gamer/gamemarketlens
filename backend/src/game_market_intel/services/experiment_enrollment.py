"""Independent configuration for one restricted study.

A trusted deployment supplies reviewed pins separately from the input
packet. Never accept the expected digest from a browser, a database row
or the submitting party. Loading this configuration confers no authority
to run, and the operator must still confirm the same scope independently.
"""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from typing import Literal, Self
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    Commit,
    Rules,
    Triple,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Approval, Bridge
from game_market_intel.storage.postgresql.evaluation_store import Scope


class Mandate(Frozen):
    version: Literal["controlled-enrollment-v1"]
    owner: UUID = Field(repr=False)
    trial: UUID = Field(repr=False)
    deployment: Commit
    rules: Rules = Field(repr=False)
    seal: Hash
    scope: Hash
    decision: Hash
    budget: Hash
    day: Hash | None
    reviewers: Triple = Field(repr=False)

    @classmethod
    def read(cls, raw: bytes, *, expected: Hash) -> Self:
        value = None
        if (
            type(raw) is bytes
            and 0 < len(raw) <= 8192
            and sha256(raw).hexdigest() == expected
        ):
            try:
                value = cls.model_validate_json(raw)
            except ValueError:
                pass
        if value is None or value.model_dump_json().encode() != raw:
            raise ValueError("Invalid enrollment configuration.")
        return value

    def check(
        self, registration: Registration, *, expected: Hash, at: datetime, release: str
    ) -> Approval:
        proof = self.read(self.model_dump_json().encode(), expected=expected)
        if proof != self or registration.order.approval != self.decision:
            raise ValueError("Missing independent approval.")
        authority = Approval(
            Scope(self.owner, self.rules.study, self.seal, self.deployment),
            self.trial,
            self.scope,
            self.budget,
            self.day,
            self.rules,
            self.reviewers,
        )
        authority.check(registration, at, release)
        return authority

    def stage(self, service: Bridge, *, expected: Hash) -> None:
        service.current()
        packet = service.registration
        proof = self.check(
            packet, expected=expected, at=service.clock(), release=service.release()
        )
        if proof != service.approval:
            raise ValueError("Different worker configuration.")
        args = (self.trial, self.scope, self.decision, self.day, packet.pack())
        with service.factory(proof.scope.owner) as tx:
            if tx.evaluation.apply(proof.scope, "stage", args) is not True:
                raise ValueError("Unconfirmed study enrollment.")
            tx.commit()
