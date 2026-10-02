"""Pure, bounded operator review of uncertain discovery receipts.

This module neither changes receipts nor grants runtime recovery permission.
The database executor must recheck the same snapshot under its own locks.
"""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Microseconds = Annotated[int, Field(ge=0, le=9_000_000_000_000_000)]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Residual = Literal["no_token_dispatched", "token_cleanup_unproven"]
Provider = Literal["igdb", "wikidata", "steam", "opencritic", "itad"]
RequestKey = Literal[
    "token",
    "validate",
    "games",
    "revoke",
    "wikidata:search",
    "wikidata:alias_search",
    "wikidata:match_enrichment",
    "steam:store",
    "opencritic:search",
    "opencritic:detail",
    "itad:lookup",
    "itad:info",
    "itad:prices",
]
_CAPS: dict[RequestKey, tuple[Provider, int]] = {
    "token": ("igdb", 8192),
    "validate": ("igdb", 8192),
    "games": ("igdb", 524288),
    "revoke": ("igdb", 1024),
    "wikidata:search": ("wikidata", 131072),
    "wikidata:alias_search": ("wikidata", 131072),
    "wikidata:match_enrichment": ("wikidata", 1572864),
    "steam:store": ("steam", 1048576),
    "opencritic:search": ("opencritic", 65536),
    "opencritic:detail": ("opencritic", 262144),
    "itad:lookup": ("itad", 65536),
    "itad:info": ("itad", 262144),
    "itad:prices": ("itad", 131072),
}
CLEANUP_WINDOW_US = 24_000_000
REVIEW_LIFETIME_US = 300_000_000


class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class DiscoveryPermitReceipt(_Closed):
    permit_id: UUID
    provider: Provider
    request_key: RequestKey
    dispatched_at_us: Microseconds
    maximum_bytes: int
    completed: bool
    response_observed: bool
    received_bytes: int | None

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (self.provider, self.maximum_bytes) != _CAPS[self.request_key]:
            raise ValueError("Discovery receipt permission differs.")
        if self.response_observed:
            if (
                not self.completed
                or self.received_bytes is None
                or not 0 <= self.received_bytes <= self.maximum_bytes
            ):
                raise ValueError("Discovery observation is inconsistent.")
        elif self.received_bytes is not None:
            raise ValueError("Unobserved response has a byte count.")
        return self


class DiscoveryRecoverySnapshot(_Closed):
    version: Literal["discovery-recovery-snapshot-v1"] = (
        "discovery-recovery-snapshot-v1"
    )
    trial_id: UUID
    owner_user_id: UUID
    operation_id: UUID
    admitted_at_us: Microseconds
    closed: bool
    failed: bool
    permits: tuple[DiscoveryPermitReceipt, ...] = Field(max_length=len(_CAPS))

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if any(
            identity.int == 0
            for identity in (self.trial_id, self.owner_user_id, self.operation_id)
        ):
            raise ValueError("Discovery recovery identity is unavailable.")
        keys = [p.request_key for p in self.permits]
        identities = [p.permit_id for p in self.permits]
        if len(set(keys)) != len(keys) or len(set(identities)) != len(identities):
            raise ValueError("Discovery receipt is duplicated.")
        for permit in self.permits:
            window = CLEANUP_WINDOW_US if permit.request_key == "revoke" else 20_000_000
            if not (
                permit.permit_id.int != 0
                and self.admitted_at_us
                <= permit.dispatched_at_us
                < self.admitted_at_us + window
            ):
                raise ValueError("Discovery dispatch is outside its window.")
        return self

    @property
    def canonical_json(self) -> str:
        # SQL projections may arrive in a different order. Bind every retained
        # field while avoiding any session proof, token or provider payload.
        value = self.model_dump(mode="json")
        value["permits"] = sorted(value["permits"], key=lambda p: p["permit_id"])
        return json.dumps(
            value, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        )

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(self.canonical_json.encode("utf-8")).hexdigest()


class DiscoveryRecoveryReview(_Closed):
    version: Literal["discovery-recovery-review-v1"] = "discovery-recovery-review-v1"
    snapshot: DiscoveryRecoverySnapshot
    snapshot_sha256: Digest
    reviewed_at_us: Microseconds
    residual: Residual

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.snapshot.fingerprint != self.snapshot_sha256:
            raise ValueError("Discovery review no longer matches its receipt.")
        _require_closed_failure(self.snapshot, self.reviewed_at_us)
        if self.residual != _residual(self.snapshot):
            raise ValueError("Discovery review understates token uncertainty.")
        return self


class DiscoveryRecoveryDecision(_Closed):
    version: Literal["discovery-recovery-decision-v1"] = (
        "discovery-recovery-decision-v1"
    )
    diagnostic_id: UUID
    review: DiscoveryRecoveryReview
    confirmed_at_us: Microseconds
    accepted_residual: Residual

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (
            self.diagnostic_id.int == 0
            or self.accepted_residual != self.review.residual
            or not self.review.reviewed_at_us
            <= self.confirmed_at_us
            < self.review.reviewed_at_us + REVIEW_LIFETIME_US
        ):
            raise ValueError("Discovery recovery confirmation is unavailable.")
        return self


def _residual(snapshot: DiscoveryRecoverySnapshot) -> Residual:
    # response_observed proves receipt of bytes, not a successful revoke.
    # Historical receipts contain no status code; never infer token revocation.
    return (
        "token_cleanup_unproven"
        if any(p.request_key == "token" for p in snapshot.permits)
        else "no_token_dispatched"
    )


def _require_closed_failure(
    snapshot: DiscoveryRecoverySnapshot, observed_at_us: int
) -> None:
    if (
        not snapshot.closed
        or not snapshot.failed
        or any(not p.completed for p in snapshot.permits)
        or observed_at_us < snapshot.admitted_at_us + CLEANUP_WINDOW_US
    ):
        raise ValueError("Discovery operation is not eligible for operator review.")


def review_discovery_recovery(
    snapshot: DiscoveryRecoverySnapshot, *, observed_at_us: int
) -> DiscoveryRecoveryReview:
    """Describe one exact closed failure; this is not permission to release it."""
    return DiscoveryRecoveryReview(
        snapshot=snapshot,
        snapshot_sha256=snapshot.fingerprint,
        reviewed_at_us=observed_at_us,
        residual=_residual(snapshot),
    )


def confirm_discovery_recovery(
    review: DiscoveryRecoveryReview,
    current: DiscoveryRecoverySnapshot,
    *,
    diagnostic_id: UUID,
    accepted_residual: Residual,
    confirmed_at_us: int,
    ingress_quiesced: bool,
    active_operations: int,
) -> DiscoveryRecoveryDecision:
    """Bind explicit operator consent to an unchanged, inactive operation."""
    if (
        ingress_quiesced is not True
        or type(active_operations) is not int
        or active_operations != 0
        or current.fingerprint != review.snapshot_sha256
    ):
        raise ValueError("Discovery recovery preconditions changed.")
    _require_closed_failure(current, confirmed_at_us)
    return DiscoveryRecoveryDecision(
        diagnostic_id=diagnostic_id,
        review=review,
        confirmed_at_us=confirmed_at_us,
        accepted_residual=accepted_residual,
    )
