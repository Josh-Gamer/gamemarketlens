"""Closed, non-secret administration projection of recorded IGDB activity."""

from datetime import datetime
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


class ProviderHealth(SnapshotRecord):
    provider: Literal["igdb"]
    observed_at: datetime
    capacity_available: None
    complete_inventory: bool
    study: StudyActivity
    discovery: DiscoveryActivity
    reviewed: ReviewedActivity
    scheduled: Count

    @model_validator(mode="after")
    def check_coverage(self) -> Self:
        study, search, review = self.study, self.discovery, self.reviewed
        if (
            self.complete_inventory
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
