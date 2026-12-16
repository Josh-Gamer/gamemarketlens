"""Keep an unattributed discovery gap separate from a verified study opening.

The independent controller reads the unique missing permit under the trial
fence. The provider and application below describe the *risk boundary*. No
owner, credential or original application is inferred for the discovery.
Neither a receipt nor the joint decision can authorize a business request.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal

from pydantic import Field, StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_archive_grant import ArchivedGrant
from .research_risk import Dependency, Exposure

if TYPE_CHECKING:
    from .experiment_lookup import Release

_NULL = "0" * 64


class DiscoveryGap(Frozen):
    """Only irreversible references to the failed parent and its token permit."""

    version: Literal["discovery-cleanup-unconfirmed-v1"]
    trial: Hash
    parent: Hash
    permit: Hash
    accounting: Hash
    dispatched: datetime
    recovery_recorded: datetime
    parent_state: Literal["failed-closed"]
    issuance: Literal["unknown"]
    cleanup: Literal["unconfirmed"]
    attribution: Literal["possibly-shared"]
    maximum_nano: int = Field(strict=True, ge=0, le=0)

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    @property
    def operation(self) -> Hash:
        return digest([self.version, self.trial, self.parent, self.permit])


class JointRisk(Frozen):
    """A reviewed pair of liabilities, stable across the authorized draws."""

    version: Literal["provider-joint-risk-v1"]
    discovery: DiscoveryGap
    study: Hash
    application: Hash
    deployment: Hash
    account: Hash
    owner: Hash
    decision: Hash
    inventory: Hash
    verified: datetime
    expires: datetime
    withdrawn: StrictBool

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))

    def acceptance(self, release: Release) -> Hash:
        """Bind both findings and independent opinions to this permission."""
        case = release.case
        return digest(
            [
                self.version,
                self.key,
                release.decision.permission,
                case.security_reviewer,
                case.security,
                case.compatibility_reviewer,
                case.compatibility,
                case.applicability,
            ]
        )

    def exposure(self, fence: Hash) -> Exposure:
        gap = self.discovery
        return Exposure(
            event=gap.key,
            kind="credential-grant",
            impacted=(
                Dependency(resource="operation", identity=gap.operation),
                Dependency(resource="application", identity=self.application),
                Dependency(resource="provider", identity=digest("igdb")),
            ),
            resolution="unresolved",
            finding=None,
            evidence=self.key,
            likelihood="unknown",
            consequence="bounded",
            reversible=False,
            sensitive=False,
            maximum_nano=0,
            controlled=True,
            isolation=fence,
        )

    def check(self, release: Release, at: datetime) -> None:
        gap = self.discovery
        old = release.original
        d = release.decision
        case = release.case
        times = (gap.dispatched, gap.recovery_recorded, self.verified, self.expires)
        for stamp in (*times, at):
            require_utc(stamp)
        refs = {
            gap.trial,
            gap.parent,
            gap.permit,
            gap.accounting,
            self.inventory,
            self.decision,
        }
        if (
            not isinstance(old, ArchivedGrant)
            or JointRisk.model_validate_json(self.model_dump_json()) != self
            or release.joint != self
            or self.withdrawn
            or _NULL in refs
            or len(refs) != 6
            or refs.intersection(
                (
                    old.ticket,
                    old.admission,
                    old.quota,
                    case.incident,
                    case.security,
                    case.compatibility,
                    case.applicability,
                    d.permission,
                    d.custody,
                    d.monitoring,
                )
            )
            or gap.operation in (old.operation, case.request.operation)
            or not gap.dispatched < old.issued
            or not gap.dispatched <= gap.recovery_recorded <= self.verified
            or not old.stopped <= self.verified <= release.observation.starts
            or not at < d.until <= self.expires
            or self.study != old.evidence.incident
            or self.study != case.incident
            or self.application != case.request.application
            or self.deployment != case.request.deployment
            or self.account != case.account
            or self.owner != d.owner
            or self.acceptance(release) != d.acceptance
        ):
            raise PermissionError("Unbound or stale joint risk assessment.")
