"""Bounded provider execution evidence, independent of monetary settlement.

These values contain no prompt, generated text, credential or raw response.
Only the request owner may construct a binding; terminal observation does not
infer usage, grant a retry, refund money or publish the provider result.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal, Protocol, runtime_checkable
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256

type ExecutionKind = Literal["research", "translation", "strategy", "news"]
type RemoteStatus = Literal[
    "queued", "in_progress", "completed", "failed", "incomplete", "cancelled"
]
TERMINAL_STATUSES = frozenset({"completed", "failed", "incomplete", "cancelled"})


class ModelRequestBinding(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    operation_id: UUID
    stage: CostStage
    model: str = Field(min_length=1, max_length=128)
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ModelExecutionObservation(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")

    binding: ModelRequestBinding
    response_id: str = Field(pattern=r"^resp_[A-Za-z0-9_-]{1,160}$")
    status: RemoteStatus
    response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_interruption: Literal["max_output_tokens"] | None = Field(
        default=None, exclude_if=lambda reason: reason is None
    )

    @model_validator(mode="after")
    def incomplete_review(self) -> ModelExecutionObservation:
        if self.review_interruption is not None and (
            self.status != "incomplete" or self.binding.stage != "synthesis"
        ):
            raise ValueError("Interruption requires an incomplete independent review.")
        return self

    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES


class ModelExecutionRecorder(Protocol):
    def register(
        self, binding: ModelRequestBinding, policy: ResearchCostPolicy | None = None
    ) -> None: ...
    def invoked(self, binding: ModelRequestBinding) -> None: ...
    def abandon_before_invocation(self, binding: ModelRequestBinding) -> None: ...
    def observe(self, observation: ModelExecutionObservation) -> None: ...
    def finish(self) -> None: ...


@runtime_checkable
class ProductModelExecutionRecorder(ModelExecutionRecorder, Protocol):
    def registration_committed(self, binding: ModelRequestBinding) -> None: ...


type ModelExecutionFactory = Callable[
    [UUID, UUID, BusinessSessionAuthorization | None], ModelExecutionRecorder
]


def bound_observation(
    binding: ModelRequestBinding,
    response: object,
    *,
    response_id: str | None = None,
    event_review: bool = False,
) -> ModelExecutionObservation | None:
    """Bind the wire response and retain an explicit review limit when applicable."""
    if not isinstance(response, dict):
        return None
    identifier = response.get("id")
    status = response.get("status")
    metadata = response.get("metadata")
    if (
        type(identifier) is not str
        or re.fullmatch(r"resp_[A-Za-z0-9_-]{1,160}", identifier) is None
        or (response_id is not None and identifier != response_id)
        or type(status) is not str
        or status not in TERMINAL_STATUSES | {"queued", "in_progress"}
        or response.get("model") != binding.model
        or not isinstance(metadata, dict)
        or metadata
        != {
            "gml_operation_id": str(binding.operation_id),
            "gml_stage": binding.stage,
            "gml_request_sha256": binding.request_sha256,
        }
    ):
        return None
    try:
        digest = canonical_sha256(response)
    except (TypeError, ValueError, UnicodeError):
        return None
    return ModelExecutionObservation.model_validate(
        {
            "binding": binding,
            "response_id": identifier,
            "status": status,
            "review_interruption": (
                "max_output_tokens"
                if event_review
                and binding.stage == "synthesis"
                and status == "incomplete"
                and response.get("incomplete_details")
                == {"reason": "max_output_tokens"}
                else None
            ),
            "response_sha256": digest,
        }
    )
