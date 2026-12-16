"""Purpose-specific Windows release verification on a licensed official page.

The reviewed mapping is a separate server decision, never inferred from a
search hit, page title or an occurrence of a date. The sealed target and
product review accept only a matching, retained, independently read result.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

import httpx
from pydantic import Field, SecretStr

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.platform_release import ReleaseAssessment, adjudicate
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_evidence import (
    retained_official_web_excerpts,
)
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_release import (
    PageCheck,
    ReleaseNotice,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.official_web_request import OfficialWebExtract

from .official_web_collection import OfficialWebAccounting, collect_official_web
from .official_web_source_turns import OfficialWebScheduling

type Purpose = Literal["profile", "identity", "comparison", "experiment"]


class ReleaseScope(Frozen):
    """Already matched title, version, platform, store and provider identity."""

    owner: UUID
    study: UUID
    approval: Hash
    sample: UUID
    purpose: Purpose
    igdb: int = Field(strict=True, gt=0, le=2147483647)
    steam: int = Field(strict=True, gt=0, le=4294967295)
    title: str = Field(min_length=1, max_length=200, repr=False)
    identity: Hash
    closes: datetime

    @property
    def subject(self) -> str:
        return ReleaseNotice.binding(
            self.owner, self.study, self.approval, self.sample, self.title, self.steam
        )


class ReleaseReview(Frozen):
    """Independent issuer review of one exact page and its authorized use.

    The pin covers the assertion including edition, full-release date, issuer,
    host and content. Only a complete matching extract confirms this review.
    """

    version: Literal["official-release-check-v1"]
    scope: ReleaseScope
    binding: Hash
    content: Hash
    notice: ReleaseNotice
    synthetic: bool = Field(strict=True)
    maximum_nano: int = Field(strict=True, ge=0)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    def require(
        self,
        scope: ReleaseScope,
        record: OfficialWebCollectionRecord,
        at: datetime,
        approved: Hash | None,
    ) -> None:
        require_utc(at)
        row = record.binding
        query = row.request
        if (
            approved != self.key
            or self.scope != scope
            or self != ReleaseReview.model_validate_json(self.model_dump_json())
            or self.binding != row.sha256
            or scope.owner != row.owner_user_id
            or self.notice.page is not None
            or len({scope.owner, scope.study, scope.sample, UUID(int=0)}) != 4
            or not isinstance(query, OfficialWebExtract)
            or len(query.pages) != 1
            or query.search.scope.identity_sha256 != scope.identity
            or query.search.scope.game_title != scope.title
            or row.supplier_quote.synthetic != self.synthetic
            or row.supplier_quote.reserve_usd_nano > self.maximum_nano
            or record.updated_at > at
            or "0" * 64 in (scope.identity, scope.approval, self.content)
        ):
            raise PermissionError("Unrelated official release review.")
        self.notice.require(scope.subject, scope.approval, at, scope.closes)
        for grant in (row.provider_permission, row.page_permissions[0].permission):
            if (
                not grant.storage
                or grant.expires_at is None
                or scope.closes > grant.expires_at
                or scope.purpose != "experiment"
                and not grant.display
                or grant.retention_until is not None
                and scope.closes > grant.retention_until
            ):
                raise PermissionError("Release verification rights unavailable.")

    def saved(
        self,
        scope: ReleaseScope,
        record: OfficialWebCollectionRecord,
        at: datetime,
        approved: Hash | None,
    ) -> ReleaseNotice | None:
        self.require(scope, record, at, approved)
        if record.state == "finished" and record.failure is not None:
            return None
        rows = retained_official_web_excerpts(record, now=at)
        if len(rows) != 1:
            return None
        page = rows[0].page
        if page.locally_truncated or page.received_content_sha256 != self.content:
            return None
        pin = PageCheck(
            review=self.key,
            collection=rows[0].use.collection_sha256,
            igdb=scope.igdb,
            synthetic=self.synthetic,
            closes=scope.closes,
        )
        return self.notice.model_copy(update={"page": pin})

    def prepare_target(
        self,
        target: Target,
        record: OfficialWebCollectionRecord,
        at: datetime,
        approved: Hash | None,
    ) -> Target:
        """Before order sealing only. Changing the target invalidates the old order."""
        scope = self.scope
        if (
            scope.purpose != "experiment"
            or target.notice is not None
            or (target.sample, target.steam, target.title)
            != (scope.sample, scope.steam, scope.title)
        ):
            raise PermissionError("Wrong release qualification target.")
        notice = self.saved(scope, record, at, approved)
        if notice is None:
            raise ValueError("No verified release record.")
        return Target.parse(
            target.model_copy(update={"notice": notice}).model_dump_json().encode()
        )


def verified_profile(
    assessment: ReleaseAssessment,
    first: int | None,
    review: ReleaseReview,
    scope: ReleaseScope,
    record: OfficialWebCollectionRecord,
    at: datetime,
    approved: Hash | None,
) -> ReleaseAssessment:
    """Read-only evidence lookup. Ineligible and unverified results stay distinct."""
    if (
        assessment.verdict != "insufficient"
        or assessment.kind != "Main Game"
        or scope.purpose == "experiment"
    ):
        return assessment
    notice = review.saved(scope, record, at, approved)
    if notice is None:
        return assessment
    try:
        notice.check_windows_dates((), assessment.windows_full, first)
    except ValueError:
        return ReleaseAssessment.model_validate(
            dict(assessment.model_dump(), verdict="conflict", source="none")
        )
    return adjudicate(assessment, official=True)


@dataclass(frozen=True, repr=False)
class SavedRelease:
    """Server-side verifier. A profile request cannot add a page or grant."""

    review: ReleaseReview
    current: Callable[[], Hash | None]
    readback: Callable[[], OfficialWebCollectionRecord]

    def profile(
        self,
        owner: UUID,
        trial: UUID,
        igdb: int,
        title: str,
        first: int | None,
        finding: ReleaseAssessment,
        clock: Callable[[], datetime],
    ) -> ReleaseAssessment:
        scope = self.review.scope
        if (
            (owner, trial, igdb, title)
            != (scope.owner, scope.study, scope.igdb, scope.title)
            or scope.purpose != "profile"
            or finding.verdict != "insufficient"
            or finding.kind != "Main Game"
            or self.review.synthetic
        ):
            return finding
        try:
            approved = self.current()
            if approved != self.review.key or clock() >= scope.closes:
                return finding
            record = self.readback()
            current = self.current()
            at = clock()
            if current != approved or at >= scope.closes or record.state != "finished":
                return finding
            return verified_profile(
                finding, first, self.review, scope, record, at, current
            )
        except (OSError, ValueError) as exc:
            # Only this optional read can degrade. The enclosing session and
            # product permission checks must still succeed independently.
            reason = "unavailable" if isinstance(exc, OSError) else "invalid"
            logging.getLogger(__name__).warning("Release evidence %s", reason)
            return finding


async def supplement(
    assessment: ReleaseAssessment,
    scope: ReleaseScope,
    review: ReleaseReview,
    *,
    approved: Callable[[], Hash | None],
    accounting: OfficialWebAccounting,
    readback: Callable[[], OfficialWebCollectionRecord],
    turns: OfficialWebScheduling,
    api_key: Callable[[], SecretStr],
    clock: Callable[[], datetime],
    transport: httpx.AsyncBaseTransport | None = None,
) -> ReleaseNotice | None:
    """Reuse a finished journal or consume one separately authorized reservation.

    The accounting owner enforces the current grant, charge and source turn
    on dispatch. No new reservation, user URL, redispatch or settlement here.
    """
    if assessment.verdict != "insufficient" or assessment.kind != "Main Game":
        return None
    if approved() != review.key or scope != review.scope:
        raise PermissionError("Inactive release qualification.")
    review.notice.require(scope.subject, scope.approval, clock(), scope.closes)
    row = readback()
    at = clock()
    review.require(scope, row, at, approved())
    if row.state == "finished":
        return review.saved(scope, row, clock(), approved())
    if (
        row.state != "reserved"
        or row != accounting.journal
        or review.synthetic != (transport is not None)
        or row.binding.deadline_at > scope.closes
    ):
        raise PermissionError("No available release reservation.")
    accounting.require_current()

    def check() -> None:
        review.require(scope, accounting.journal, clock(), approved())

    result = await collect_official_web(
        accounting,
        turns=turns,
        api_key=api_key,
        transport=transport,
        utc_clock=clock,
        check_grant=check,
    )
    current = readback()
    if current != accounting.journal or current.binding != row.binding:
        raise PermissionError("Reconcile release verification independently.")
    if result is None:
        return None
    return review.saved(scope, current, clock(), approved())
