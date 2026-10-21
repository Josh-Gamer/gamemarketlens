"""Decode one private database claim into existing execution inputs.

The receipt is never an HTTP response. Its session digest is a server-side
binding, not a login credential; neither it nor stored input is logged here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.product_job_commands import (
    COMMAND_BYTES,
    STEAM_PROJECTION_BYTES,
    StoredProductCommand,
    canonical_json,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import JobRecord, ProductJobLease
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash


class _ClaimReceipt(ProductJobLease):
    command_sha256: Hash = Field(repr=False)
    quote_sha256: Hash = Field(repr=False)
    command_hex: str = Field(
        min_length=2,
        max_length=2 * (COMMAND_BYTES + STEAM_PROJECTION_BYTES + 1024),
        repr=False,
    )
    quote_hex: str = Field(min_length=2, max_length=131_072, repr=False)
    session_id: UUID = Field(repr=False)
    credential_digest: Hash = Field(repr=False)
    session_policy: str = Field(min_length=1, max_length=160, repr=False)
    session_deadline: datetime = Field(repr=False)
    session_idle_deadline: datetime | None = Field(repr=False)


class _VerificationReceipt(JobRecord):
    verification_required: Literal[True]
    owner_user_id: UUID = Field(repr=False)
    request_id: UUID = Field(repr=False)
    revision: int = Field(ge=1, le=2_147_483_647)
    session_id: UUID = Field(repr=False)
    credential_digest: Hash = Field(repr=False)
    session_policy: str = Field(min_length=1, max_length=80, repr=False)
    session_deadline: datetime = Field(repr=False)
    session_idle_deadline: datetime = Field(repr=False)


@dataclass(frozen=True, slots=True, repr=False)
class ProductJobVerification:
    """One committed pause, not execution authority or a replacement login."""

    request_id: UUID
    revision: int
    authorization: BusinessSessionAuthorization

    @classmethod
    def decode(cls, value: object, *, now: datetime) -> Self:
        try:
            if (
                type(value) is not dict
                or set(value) != set(_VerificationReceipt.model_fields)
                or value["verification_required"] is not True
                or any(type(v) not in (str, int, bool) for v in value.values())
                or len(canonical_json(value)) > 2048
            ):
                raise ValueError
            receipt = _VerificationReceipt.model_validate_json(canonical_json(value))
            proof = BusinessSessionAuthorization(
                receipt.owner_user_id,
                receipt.session_id,
                bytes.fromhex(receipt.credential_digest),
                receipt.session_deadline,
                receipt.session_policy,
                receipt.session_idle_deadline,
            )
            if (
                not receipt.owner_user_id.int
                or not receipt.request_id.int
                or not receipt.session_id.int
                or proof.admission_deadline <= now
            ):
                raise ValueError
            return cls(receipt.request_id, receipt.revision, proof)
        except (ValueError, TypeError, RuntimeError, RecursionError):
            raise ValueError("Private product verification is unavailable.") from None


@dataclass(frozen=True, slots=True, repr=False)
class ProductJobClaim:
    lease: ProductJobLease
    stored: StoredProductCommand
    quote: ProductJobQuote
    authorization: BusinessSessionAuthorization

    @property
    def context(self) -> ProductExecutionContext:
        return ProductExecutionContext(
            self.lease.owner_user_id,
            self.lease.request_id,
            self.lease.request_sha256,
        )

    @classmethod
    def decode(cls, value: object, *, worker: UUID, now: datetime) -> Self:
        """Check exact shape, content, owner and current time before execution."""
        try:
            if (
                type(value) is not dict
                or set(value) != set(_ClaimReceipt.model_fields)
                or any(type(v) not in (str, int, type(None)) for v in value.values())
                or sum(len(v) for v in value.values() if type(v) is str) > 750_000
            ):
                raise ValueError
            receipt = _ClaimReceipt.model_validate_json(canonical_json(value))
            lease = ProductJobLease.model_validate(
                receipt.model_dump(include=set(ProductJobLease.model_fields))
            )
            authorization = BusinessSessionAuthorization(
                lease.owner_user_id,
                receipt.session_id,
                bytes.fromhex(receipt.credential_digest),
                receipt.session_deadline,
                receipt.session_policy,
                receipt.session_idle_deadline,
            )
            command_bytes = bytes.fromhex(receipt.command_hex)
            stored = StoredProductCommand.decode(command_bytes, receipt.command_sha256)
            quote_bytes = bytes.fromhex(receipt.quote_hex)
            quote = ProductJobQuote.model_validate_json(quote_bytes)
            claim = cls(lease, stored, quote, authorization)
            lease.require_current(claim.context, worker, now)
            if (
                quote.owner_user_id != lease.owner_user_id
                or quote.request_id != lease.request_id
                or quote.request_sha256 != lease.request_sha256
                or quote.sha256 != receipt.quote_sha256
                or canonical_json(quote.model_dump(mode="json")) != quote_bytes
                or quote.quoted_at > lease.claimed_at
                or not receipt.session_id.int
                or authorization.admission_deadline <= now
            ):
                raise ValueError
            quote.require_command(stored, now)
            return claim
        except (ValueError, TypeError, RuntimeError, RecursionError):
            raise ValueError("Private product claim is unavailable.") from None

    def renewal(self, value: object, *, now: datetime) -> ProductJobLease:
        """Accept only the same lease with a later stored expiry, not a new job."""
        try:
            renewed = ProductJobLease.model_validate_json(canonical_json(value))
            renewed.require_current(self.context, self.lease.worker_id, now)
            if (
                renewed.fence != self.lease.fence
                or renewed.claimed_at != self.lease.claimed_at
                or renewed.expires_at < self.lease.expires_at
            ):
                raise ValueError
            return renewed
        except (ValueError, TypeError, RuntimeError, RecursionError):
            raise ValueError("Product lease renewal is unavailable.") from None
