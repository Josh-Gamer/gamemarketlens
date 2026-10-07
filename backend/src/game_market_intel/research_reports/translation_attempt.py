"""Finite receipts; only verified storage isolation can permit a new attempt."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.sources.itad_projection import Closed

type TranslationProgress = Literal[
    "reserved",
    "dispatched",
    "settled",
    "completed",
    "failed_before_dispatch",
    "failed_after_settlement",
    "uncertain",
]

_TRANSITIONS: dict[TranslationProgress, frozenset[TranslationProgress]] = {
    "reserved": frozenset(
        {"dispatched", "completed", "failed_before_dispatch", "uncertain"}
    ),
    "dispatched": frozenset({"settled", "uncertain"}),
    "settled": frozenset({"completed", "failed_after_settlement", "uncertain"}),
    "completed": frozenset(),
    "failed_before_dispatch": frozenset(),
    "failed_after_settlement": frozenset(),
    "uncertain": frozenset(),
}


class TranslationAttempt(Closed):
    """A receipt, not a session credential, lock or model-dispatch permission.

    A storage owner must atomically compare the previous receipt under the same
    owner/report lock. This pure contract cannot establish a database commit.
    """

    attempt_id: UUID
    binding: TranslationBinding
    created_at: datetime
    updated_at: datetime
    progress: TranslationProgress = "reserved"
    # Read-time storage proof only; every new reservation rechecks independently.
    replacement_allowed: bool = False
    dispatched_at: datetime | None = None
    settled_usd_nano: int | None = Field(default=None, ge=0, le=MAX_MONEY)
    artifact_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    _utc = field_validator("created_at", "updated_at")(utc)

    @field_validator("dispatched_at")
    @classmethod
    def dispatch_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def coherent_receipt(self) -> Self:
        if self.updated_at < self.created_at or (
            self.dispatched_at is not None
            and not self.created_at <= self.dispatched_at <= self.updated_at
        ):
            raise ValueError("Translation receipt time is inconsistent.")
        progress, dispatched = self.progress, self.dispatched_at is not None
        if self.replacement_allowed and progress != "uncertain":
            raise ValueError("Replacement proof requires a retained uncertain attempt.")
        if progress in {"reserved", "failed_before_dispatch"} and (
            dispatched or self.settled_usd_nano is not None
        ):
            raise ValueError("Undispatched receipt cannot claim usage.")
        if (
            progress in {"dispatched", "settled", "failed_after_settlement"}
            and not dispatched
        ):
            raise ValueError("Translation receipt lacks confirmed dispatch.")
        if progress == "dispatched" and self.settled_usd_nano is not None:
            raise ValueError("Dispatched receipt cannot claim settlement.")
        if progress in {"settled", "failed_after_settlement", "completed"} and (
            self.settled_usd_nano is None
        ):
            raise ValueError("Translation receipt lacks known settlement.")
        if not dispatched and self.settled_usd_nano not in (None, 0):
            raise ValueError("Undispatched receipt cannot claim nonzero usage.")
        if (progress == "completed") != (self.artifact_sha256 is not None):
            raise ValueError("Completed translation requires its exact artifact.")
        return self

    @property
    def allows_explicit_retry(self) -> bool:
        """Only a new authenticated author action can start a separate attempt."""
        return self.progress in {
            "failed_before_dispatch",
            "failed_after_settlement",
        } or (self.progress == "uncertain" and self.replacement_allowed)

    def advance(
        self,
        progress: TranslationProgress,
        *,
        now: datetime,
        settled_usd_nano: int | None = None,
        artifact_sha256: str | None = None,
    ) -> TranslationAttempt:
        utc(now)
        if now < self.updated_at or progress not in _TRANSITIONS[self.progress]:
            raise ValueError("Translation transition is not permitted.")
        if settled_usd_nano is not None and (
            progress != "settled"
            and not (
                self.progress == "reserved"
                and progress == "completed"
                and settled_usd_nano == 0
            )
        ):
            raise ValueError("Settlement requires its confirmed stage transition.")
        if artifact_sha256 is not None and progress != "completed":
            raise ValueError("Artifact publication requires completed translation.")
        return TranslationAttempt(
            attempt_id=self.attempt_id,
            binding=self.binding,
            created_at=self.created_at,
            updated_at=now,
            progress=progress,
            dispatched_at=now if progress == "dispatched" else self.dispatched_at,
            settled_usd_nano=(
                settled_usd_nano
                if settled_usd_nano is not None
                else self.settled_usd_nano
            ),
            artifact_sha256=artifact_sha256,
        )
