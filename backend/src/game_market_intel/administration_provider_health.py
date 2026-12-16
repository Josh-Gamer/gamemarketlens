"""Closed, non-secret administration projection of recorded IGDB activity."""

from datetime import datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, model_validator

from game_market_intel.administration_operation_state import SnapshotRecord

type Count = Annotated[int, Field(ge=0, le=2**53 - 1)]


class StudyActivity(SnapshotRecord):
    permits: Count
    missing_or_failed_cleanup: Count
    last_permit: datetime | None


class DiscoveryActivity(SnapshotRecord):
    model_config = ConfigDict(serialize_by_alias=True)

    permits: Count
    issue: Count
    validations: Count = Field(alias="validate")
    business: Count
    cleanup: Count
    unobserved: Count
    last_permit: datetime | None


class ReviewedActivity(SnapshotRecord):
    orders: Count
    withdrawn: Count
    open: Count
    cleanup_confirmed: Count
    destroyed: Count
    unreconciled: Count
    unknown: Count
    latest: datetime | None


class ProviderDisposition(SnapshotRecord):
    """Internal milestones only. No change to supplier facts or capacity."""

    kind: Literal["discovery", "study"]
    started: datetime
    next_at: datetime | None
    phase: Literal["pending", "reviewed", "retired"]
    revoked: bool
    held: bool
    entries: int = Field(ge=0, le=2)
    changed: datetime | None

    @model_validator(mode="after")
    def check_milestones(self) -> Self:
        # A late or suspended review keeps its original due date.
        days = (60, 90)
        if (
            self.phase != ("pending", "reviewed", "retired")[self.entries]
            or (self.changed is None) != (self.entries == 0)
            or (self.next_at is None) != (self.entries == 2)
            or (
                self.next_at is not None
                and self.next_at - self.started != timedelta(days=days[self.entries])
            )
            or (
                self.changed is not None
                and self.changed - self.started < timedelta(days=days[self.entries - 1])
            )
        ):
            raise ValueError("Inconsistent internal provider review.")
        return self


class ProviderHealth(SnapshotRecord):
    provider: Literal["igdb"]
    observed_at: datetime
    capacity_available: None
    complete_inventory: bool
    study: StudyActivity
    discovery: DiscoveryActivity
    reviewed: ReviewedActivity
    scheduled: Count
    disposition: tuple[ProviderDisposition, ...] | None = Field(
        default=None, max_length=2, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def check_coverage(self) -> Self:
        study, search, review = self.study, self.discovery, self.reviewed
        items = self.disposition or ()
        if (
            ("disposition" in self.model_fields_set and self.disposition is None)
            or len({row.kind for row in items}) != len(items)
            or any((row.changed or row.started) > self.observed_at for row in items)
            or self.complete_inventory
            or study.missing_or_failed_cleanup > study.permits
            or search.unobserved > search.permits
            or (search.issue + search.validations + search.business + search.cleanup)
            > search.permits
            or max(
                review.withdrawn,
                review.open,
                review.cleanup_confirmed + review.unreconciled,
                review.destroyed,
                review.unknown,
            )
            > review.orders
            or any(
                bool(section.permits) != (section.last_permit is not None)
                for section in (study, search)
            )
            or any(
                stamp is not None and stamp > self.observed_at
                for stamp in (study.last_permit, search.last_permit, review.latest)
            )
        ):
            raise ValueError("Inconsistent provider snapshot.")
        return self
