"""In-memory readback of the IGDB portion of a completed name response."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Never, Self

from game_market_intel.identity.game_match_models import (
    GameIdentityMatchResolveData,
    IgdbProviderIdentityRecord,
    ProviderTerminalStatus,
    WikidataProviderIdentityRecord,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

from .bff_lookup_exchange import name_result_ids

type _Pairs = tuple[tuple[int, str], ...]


def _extract(data: GameIdentityMatchResolveData) -> _Pairs:
    # Revalidate here because model_copy can bypass the wire contract. The
    # request and display fields never enter the independent result channel.
    if (
        type(data) is not GameIdentityMatchResolveData
        or type(data.provider_statuses) is not tuple
        or type(data.provider_records) is not tuple
        or any(type(s) is not ProviderTerminalStatus for s in data.provider_statuses)
        or any(
            type(r) not in (IgdbProviderIdentityRecord, WikidataProviderIdentityRecord)
            for r in data.provider_records
        )
    ):
        raise ValueError()
    checked = GameIdentityMatchResolveData.model_validate(
        data.model_dump(warnings="error")
    )
    wiki, igdb = checked.provider_statuses
    if igdb.status not in ("completed", "empty"):
        raise ValueError()
    pairs: list[tuple[int, str]] = []
    seen: set[str] = set()
    for index, row in enumerate(checked.provider_records):
        # The response preserves per-provider ordinals. The combined match
        # ranking may differ and cannot be used to reconstruct this proof.
        if row.source_candidate_id in seen:
            raise ValueError()
        seen.add(row.source_candidate_id)
        if index < wiki.record_count:
            if (
                type(row) is not WikidataProviderIdentityRecord
                or row.provider_order != index
            ):
                raise ValueError()
            continue
        if type(row) is not IgdbProviderIdentityRecord or row.provider_order != len(
            pairs
        ):
            raise ValueError()
        pairs.append((row.provider_record_id, row.source_candidate_id))
    if len(pairs) != igdb.record_count:
        raise ValueError()
    return tuple(pairs)


@dataclass(frozen=True, slots=True, init=False, repr=False)
class NameResult:
    """Only the original ordered ID pairs survive construction, even on empty."""

    _pairs: _Pairs

    def __init__(self, data: GameIdentityMatchResolveData) -> None:
        try:
            object.__setattr__(self, "_pairs", _extract(data))
            return
        except Exception:
            pass
        raise ValueError("Unverified name result.")

    @classmethod
    def from_matches(cls, data: GameIdentityMatchResolveData) -> Self:
        return cls(data)

    def __reduce__(self) -> Never:
        raise TypeError("Name result is transient.")

    def client_receipt(self, challenge: str) -> str:
        """A different domain from the original provider draw commitment."""
        if (
            type(challenge) is not str
            or challenge == "0" * 64
            or not re.fullmatch("[0-9a-f]{64}", challenge)
        ):
            raise ValueError("Invalid result challenge.")
        return digest(["gml-client-name-v1", challenge, self._pairs])

    def verify_selection(
        self, challenge: str, owner_receipt: str, *, game: int, candidate: str
    ) -> None:
        """Bind one explicit choice to the complete, independently confirmed list.

        This does not establish title eligibility or authorize a profile task.
        """
        received = self.client_receipt(challenge)
        if (
            type(owner_receipt) is not str
            or owner_receipt
            != digest(["standing-client-receipt-v1", challenge, received])
            or type(game) is not int
            or type(candidate) is not str
            or (game, candidate) not in self._pairs
            or sum(g == game for g, _ in self._pairs) != 1
            or sum(c == candidate for _, c in self._pairs) != 1
        ):
            raise ValueError("Unverified name selection.")

    def proof(self, operation: str, intent: str) -> str:
        if any(
            type(pin) is not str
            or pin == "0" * 64
            or not re.fullmatch("[0-9a-f]{64}", pin)
            for pin in (operation, intent)
        ):
            raise ValueError("Invalid result commitment.")
        return name_result_ids(operation, intent, self._pairs)
