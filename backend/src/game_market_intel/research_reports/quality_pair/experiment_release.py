"""Issuer evidence for a controlled sample, separate from IGDB status."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.igdb import IgdbIdentityAdapter, IgdbProjectionError
from game_market_intel.identity.models import IdentityCandidate, IdentityResolveRequest

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen


class ReleaseNotice(Frozen):
    """Pre-screened by the operator and pinned by the independent target license.

    The receipt references a reviewed official announcement and store mapping.
    Never use the provider response, caller confirmation or a date as this pin.
    """

    version: Literal["official-windows-release-v1"]
    subject: Hash
    receipt: Hash
    issuer: Literal["developer", "publisher", "official-store"]
    verification_count: int = Field(strict=True, gt=0)
    edition: Literal["main-game"]
    platform: Literal["Windows"]
    status: Literal["full-release"]
    released: date
    checked: datetime
    expires: datetime

    @staticmethod
    def binding(
        owner: UUID,
        study: UUID,
        approval: Hash,
        sample: UUID,
        title: str,
        steam: int,
    ) -> str:
        return digest(
            [
                "official-windows-release-v1",
                str(owner),
                str(study),
                approval,
                str(sample),
                title,
                steam,
            ]
        )

    def require(
        self, subject: Hash, approval: Hash, opens: datetime, closes: datetime
    ) -> None:
        for stamp in (self.checked, self.expires, opens, closes):
            require_utc(stamp)
        if (
            subject != self.subject
            or self.receipt in (subject, approval, "0" * 64)
            or self.released > self.checked.date()
            or not self.checked <= opens < closes < self.expires
        ):
            raise ValueError("Unverified release evidence.")

    def verify_status(self, item: IdentityCandidate) -> None:
        """Never override a contradictory status, edition or platform."""
        context = item.release_context
        dated = False
        for row in context.releases:
            if row.platform != "PC (Microsoft Windows)" or row.date is None:
                continue
            if (
                row.status == "Full Release"
                and datetime.fromtimestamp(row.date, UTC).date() != self.released
            ):
                raise ValueError("Conflicting official release dates.")
            dated |= row.date <= self.checked.timestamp()
        if item.entity_status == "unknown" and (
            not dated
            or context.first_release_date is None
            or context.first_release_date > self.checked.timestamp()
        ):
            raise ValueError("Insufficient platform evidence.")
        if item.entity_status not in ("released", "unknown"):
            raise ValueError("Conflicting structured status.")


class ScreenedIdentity(IgdbIdentityAdapter):
    """Reject an explicit unrecognized status before the projection loses it."""

    def __init__(self, steam: int) -> None:
        self._store = str(steam)

    def project_candidates(
        self,
        payload: object,
        request: IdentityResolveRequest,
        *,
        evaluation_instant: float,
    ) -> tuple[IdentityCandidate, ...]:
        projected = super().project_candidates(
            payload, request, evaluation_instant=evaluation_instant
        )
        for item in projected:
            if item.entity_status != "unknown" or not any(
                x.source.casefold() == "steam" and x.uid == self._store
                for x in item.external_ids
            ):
                continue
            if not isinstance(payload, list):
                raise IgdbProjectionError("entity_status")
            rows = [
                row
                for row in payload
                if isinstance(row, dict) and row.get("id") == item.source_game_id
            ]
            if len(rows) != 1 or rows[0].get("game_status") is not None:
                raise IgdbProjectionError("entity_status")
        return projected
