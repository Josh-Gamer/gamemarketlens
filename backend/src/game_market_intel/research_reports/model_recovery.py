"""Validated provider evidence for an operator's exact, once-only reconciliation.

No provider calls, credentials, private response text or database mutation live here.
An operator must independently bind the retrieved response to the selected attempt.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)

type RecoveryKind = Literal["research", "translation", "strategy"]


class ModelUsageEvidence(BaseModel):
    """Minimal retained evidence, not a claim that a failed result was published."""

    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    version: Literal["model-cost-reconciliation-v1"] = "model-cost-reconciliation-v1"
    response_id: str = Field(pattern=r"^resp_[A-Za-z0-9_-]{1,160}$")
    response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    binding_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy: dict[str, Any]
    status: Literal["completed", "failed", "incomplete", "cancelled"]
    model: str
    service_tier: Literal["default"]
    usage: dict[str, Any]
    amount_usd_nano: int = Field(ge=0, le=4_500_000_000_000_000)


def canonical_sha256(value: object) -> str:
    """Stable UTF-8 JSON digest; input objects stay outside public diagnostics."""
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def reviewed_usage(
    policy: ResearchCostPolicy,
    stage: CostStage,
    response: object,
    *,
    request_sha256: str,
    binding_review_sha256: str,
) -> ModelUsageEvidence:
    """Validate raw counters before SDK coercion; never infer missing usage as zero.

    A successful validation establishes arithmetic only. The separately reviewed
    binding digest must document the original request comparison, exact task and
    provider identity. Time/title similarity alone is insufficient.
    """
    if not isinstance(response, dict):
        raise ResearchCostUnavailable()
    amount = policy.usage_cost(stage, response)
    if amount is None:
        raise ResearchCostUnavailable()
    # Only after validation, project the optional default-cache lifetime split
    # onto the existing SQL receipt. Unknown lifetimes must never be stripped
    # before pricing. The original response digest still covers every raw field.
    usage = dict(response["usage"])
    details = dict(usage["input_tokens_details"])
    details.pop("cache_write_tokens_details", None)
    usage["input_tokens_details"] = details
    return ModelUsageEvidence.model_validate(
        {
            "response_id": response.get("id"),
            "response_sha256": canonical_sha256(response),
            "request_sha256": request_sha256,
            "binding_review_sha256": binding_review_sha256,
            "policy_sha256": canonical_sha256(policy.model_dump(mode="json")),
            "policy": policy.model_dump(mode="json"),
            "status": response.get("status"),
            "model": response.get("model"),
            "service_tier": response.get("service_tier"),
            "usage": usage,
            "amount_usd_nano": amount,
        }
    )
