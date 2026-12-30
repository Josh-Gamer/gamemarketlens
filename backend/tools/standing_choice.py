"""Ephemeral, title-free profile choice at the independent receiver.

The authenticated handoff supplies the event and observed time. These checks
verify its consistency with two commitments. They cannot identify the sender.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Never
from uuid import UUID

from game_market_intel.api.bff_lookup_exchange import name_result_ids
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import Unsettled


def _identity(row: object) -> bool:
    return (
        type(row) is tuple
        and len(row) == 2
        and type(row[0]) is int
        and 1 <= row[0] < 2**53
        and type(row[1]) is str
        and re.fullmatch("idc-[0-9a-f]{12}", row[1]) is not None
    )


@dataclass(frozen=True, slots=True, repr=False)
class WitnessedChoice:
    """One explicit selection for an already submitted profile task."""

    challenge: str
    parent: UUID
    pairs: tuple[tuple[int, str], ...]
    game: int
    candidate: str
    witnessed: datetime
    qualification: str | None = None

    def __reduce__(self) -> Never:
        raise TypeError("Transient selection.")

    def check_shape(self) -> None:
        if (
            type(self.challenge) is not str
            or type(self.parent) is not UUID
            or not self.parent.int
            or type(self.pairs) is not tuple
            or not 1 <= len(self.pairs) <= 5
            or not all(_identity(row) for row in self.pairs)
            or len({g for g, _ in self.pairs}) != len(self.pairs)
            or len({c for _, c in self.pairs}) != len(self.pairs)
            or not _identity((self.game, self.candidate))
            or self.game > 2_147_483_647
            or (self.game, self.candidate) not in self.pairs
            or self.qualification is not None
            and (
                type(self.qualification) is not str
                or not re.fullmatch("[0-9a-f]{64}", self.qualification)
                or self.qualification == "0" * 64
            )
        ):
            raise Unsettled()

    def verify(
        self,
        *,
        challenge: str,
        parent: UUID,
        operation: str,
        intent: str,
        proof: str,
        client_receipt: str,
        eligible: int,
    ) -> None:
        """Recompute both original commitments and check the exact choice."""
        self.check_shape()
        if (
            self.challenge != challenge
            or self.parent != parent
            or self.game != eligible
            or name_result_ids(operation, intent, self.pairs) != proof
        ):
            raise Unsettled()
        received = digest(["gml-client-name-v1", challenge, self.pairs])
        audited = digest(["standing-client-receipt-v1", challenge, received])
        if audited != client_receipt:
            raise Unsettled()
