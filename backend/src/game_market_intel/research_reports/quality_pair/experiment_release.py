"""Issuer evidence for a controlled sample, separate from IGDB status."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.igdb import (
    IgdbIdentityAdapter,
    IgdbProjectionError,
    project_igdb_candidates,
)
from game_market_intel.identity.models import IdentityCandidate, IdentityResolveRequest
from game_market_intel.identity.platform_release import adjudicate

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen


class PageCheck(Frozen):
    """Additional restrictions on a newly verified extraction."""

    review: Hash
    collection: Hash
    igdb: int = Field(strict=True, gt=0, le=2147483647)
    synthetic: bool = Field(strict=True)
    closes: datetime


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
    page: PageCheck | None = Field(default=None, exclude_if=lambda value: value is None)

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
        if self.page is not None:
            require_utc(self.page.closes)
            if closes > self.page.closes:
                raise ValueError("Release page license expires before use.")
        if (
            subject != self.subject
            or self.receipt in (subject, approval, "0" * 64)
            or self.released > self.checked.date()
            or not self.checked <= opens < closes < self.expires
        ):
            raise ValueError("Unverified release evidence.")

    def check_windows_dates(
        self, dates: tuple[int, ...], expected: int, first: int | None
    ) -> None:
        """Another platform may debut before Windows."""
        day = (self.released - date(1970, 1, 1)).days
        if (first is not None and first // 86400 > day) or any(
            stamp // 86400 != day for stamp in dates
        ):
            raise ValueError("Conflicting official release dates.")
        if len(dates) < expected:
            raise ValueError("Incomplete official date comparison.")

    def verify_status(self, item: IdentityCandidate) -> None:
        """Never override a contradictory status, edition or platform."""
        context = item.release_context
        if self.page and item.source_game_id != self.page.igdb:
            raise ValueError("Unrelated official page identity.")
        windows = tuple(
            (row.date, row.status)
            for row in context.releases
            if row.platform == "PC (Microsoft Windows)" and row.date is not None
        )
        self.check_windows_dates(
            tuple(t for t, status in windows if status == "Full Release"),
            context.assessment.windows_full if context.assessment else 0,
            # A sealed v1 observation has no assessment. Its original date
            # check used the verification time, never the new debut rule.
            context.first_release_date if context.assessment is not None else None,
        )
        dated = any(t <= self.checked.timestamp() for t, _ in windows)
        if item.entity_status == "unknown" and (
            not dated
            or context.first_release_date is None
            or context.first_release_date > self.checked.timestamp()
        ):
            raise ValueError("Insufficient platform evidence.")
        if item.entity_status not in ("released", "unknown"):
            raise ValueError("Conflicting structured status.")


def release_receipt(
    item: IdentityCandidate, notice: ReleaseNotice | None, *, archived: bool = False
) -> Hash | None:
    """Return the required issuer pin after the lookup has verified its scope.

    The observation already binds the assessment. Reconstruct older signatures
    only when checking a completed collection, never for a fresh selection.
    """
    if notice is not None:
        notice.verify_status(item)
    context = item.release_context
    evidence = context.assessment
    if evidence is None:
        if archived and item.entity_status == "released":
            return None
        if archived and notice is not None and item.entity_status == "unknown":
            return notice.receipt
        raise ValueError("Unconfirmed game release.")
    if (
        evidence.source == "official"
        or evidence.retained != len(context.releases)
        or item.entity_status not in ("released", "unknown")
    ):
        raise ValueError("Invalid provider release evidence.")
    decision = adjudicate(evidence, official=notice is not None)
    if decision.verdict != "supported":
        raise ValueError("Unconfirmed game release.")
    return notice.receipt if notice and decision.source == "official" else None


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
        projected = project_igdb_candidates(
            payload,
            request,
            evaluation_instant=evaluation_instant,
            unique_store=self._store,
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
