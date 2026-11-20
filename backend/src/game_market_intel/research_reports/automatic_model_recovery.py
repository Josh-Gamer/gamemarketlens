"""Finite, bound response verification; never generates or publishes model output."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Final, Literal, Protocol
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelExecutionObservation,
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import (
    ModelUsageEvidence,
    canonical_sha256,
    reviewed_usage,
)

RECOVERY_VERSION: Final = "bound-model-recovery-v1"
# Absolute age from durable isolation, never reset by process restart or a read.
RECOVERY_CHECK_SECONDS = (60, 300, 1800, 7200)
RECOVERY_DEADLINE_SECONDS = 86400
RECOVERY_LEASE_SECONDS = 60
RECOVERY_HTTP_SECONDS = 20
RECOVERY_RESPONSE_BYTES = 2 * 1024 * 1024

type RecoveryResult = Literal[
    "terminal_usage",
    "terminal_usage_missing",
    "pending",
    "binding_mismatch",
    "not_found",
    "transport_unavailable",
    "invalid_response",
    "local_deadline",
]


class RecoveryLease(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    lease_id: UUID
    kind: ExecutionKind
    binding: ModelRequestBinding
    policy: ResearchCostPolicy
    response_id: str = Field(pattern=r"^resp_[A-Za-z0-9_-]{1,160}$")
    attempt: int = Field(ge=1, le=len(RECOVERY_CHECK_SECONDS))
    expires_at: AwareDatetime
    deadline: AwareDatetime

    @model_validator(mode="after")
    def exact_model(self) -> RecoveryLease:
        if self.binding.model != self.policy.model:
            raise ValueError("Recovery policy and model differ.")
        return self


class RecoveryCheck(BaseModel):
    """Only a minimal observation and verified counters cross the storage boundary."""

    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: Literal["bound-model-recovery-v1"] = RECOVERY_VERSION
    result: RecoveryResult
    observation: ModelExecutionObservation | None = None
    evidence: ModelUsageEvidence | None = None

    @model_validator(mode="after")
    def consistent(self) -> RecoveryCheck:
        if (self.result == "terminal_usage") != (self.evidence is not None):
            raise ValueError("Recovery evidence and outcome differ.")
        if self.result in {"terminal_usage", "terminal_usage_missing", "pending"}:
            if self.observation is None:
                raise ValueError("A bound observation is required.")
            if self.observation.terminal != (self.result != "pending"):
                raise ValueError("Recovery terminal status differs.")
        elif self.observation is not None:
            raise ValueError("Unverified response cannot become an observation.")
        if self.evidence is not None:
            assert self.observation is not None
            if (
                self.evidence.response_id != self.observation.response_id
                or self.evidence.response_sha256 != self.observation.response_sha256
                or self.evidence.request_sha256
                != self.observation.binding.request_sha256
                or self.evidence.status != self.observation.status
            ):
                raise ValueError("Recovery evidence binding differs.")
        return self


class ResponseLookupUnavailable(Exception):
    """Deliberately excludes provider messages, raw errors and credentials."""


class ResponseLookupMissing(Exception):
    """A missing response is not a zero-usage or termination proof."""


class ResponseLookupInvalid(Exception):
    """Oversize, invalid JSON or invalid transport content."""


class ResponseLookup(Protocol):
    def retrieve(self, response_id: str, request_id: str, timeout: float) -> object: ...


def check_response(
    lease: RecoveryLease,
    lookup: ResponseLookup,
    *,
    clock: Callable[[], datetime],
) -> RecoveryCheck:
    """One GET for this committed lease; no provider retry or model creation."""
    response = retrieve_stored_response(lease, lookup, clock=clock)
    if isinstance(response, RecoveryCheck):
        return response
    return review_stored_response(lease, response)


def retrieve_stored_response(
    lease: RecoveryLease, lookup: ResponseLookup, *, clock: Callable[[], datetime]
) -> object:
    """Return the bounded response or a classified failure without persisting it."""
    remaining = (min(lease.expires_at, lease.deadline) - clock()).total_seconds()
    if remaining <= 0:
        return RecoveryCheck(result="local_deadline")
    try:
        response = lookup.retrieve(
            lease.response_id,
            f"gml-recovery-{lease.lease_id}",
            min(float(RECOVERY_HTTP_SECONDS), remaining),
        )
    except ResponseLookupMissing:
        return RecoveryCheck(result="not_found")
    except ResponseLookupInvalid:
        return RecoveryCheck(result="invalid_response")
    except Exception:
        # A transport failure never discloses provider text or infers no charge.
        return RecoveryCheck(result="transport_unavailable")
    if clock() >= min(lease.expires_at, lease.deadline):
        return RecoveryCheck(result="local_deadline")
    return response


def review_stored_response(lease: RecoveryLease, response: object) -> RecoveryCheck:
    """Validate a single retrieved response against its original lease and policy."""
    observation = bound_observation(
        lease.binding, response, response_id=lease.response_id
    )
    if observation is None:
        return RecoveryCheck(result="binding_mismatch")
    if not observation.terminal:
        return RecoveryCheck(result="pending", observation=observation)
    review = canonical_sha256(
        {
            "version": RECOVERY_VERSION,
            "kind": lease.kind,
            "binding": lease.binding.model_dump(mode="json"),
            "response_id": lease.response_id,
            "response_sha256": observation.response_sha256,
            "policy_sha256": canonical_sha256(lease.policy.model_dump(mode="json")),
        }
    )
    try:
        evidence = reviewed_usage(
            lease.policy,
            lease.binding.stage,
            response,
            request_sha256=lease.binding.request_sha256,
            binding_review_sha256=review,
        )
    except (ResearchCostUnavailable, ValueError, TypeError):
        return RecoveryCheck(result="terminal_usage_missing", observation=observation)
    return RecoveryCheck(
        result="terminal_usage", observation=observation, evidence=evidence
    )
