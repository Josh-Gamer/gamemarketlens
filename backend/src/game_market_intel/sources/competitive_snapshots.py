"""Closed retained IGDB discovery data with independent current-purpose custody."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.identity.platform_release import RELEASE_LIMIT, ReleaseAssessment
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.igdb_competitive_profile import (
    CompetitiveIgdbProfile,
    IgdbCompetitionCandidate,
)
from game_market_intel.sources.igdb_game_profile import (
    PROJECTED_CONTENT_CHARACTERS,
    PROJECTED_LIST_CAP,
    validate_canonical_igdb_game_url,
)
from game_market_intel.sources.itad_projection import Closed

Name = Annotated[str, Field(min_length=1, max_length=200)]
Names = Annotated[tuple[Name, ...], Field(max_length=12)]


class ProfileParent(Closed):
    id: int = Field(gt=0, le=2_147_483_647)
    name: Name


class ProfileRelease(Closed):
    date: int | None = Field(gt=0, le=253_402_300_799)
    human: Name | None
    platform: Name | None
    region: Name | None
    status: Name | None


class ProfileFields(Closed):
    """The existing bounded canonical projection, not an untyped provider body."""

    schema_version: Literal["igdb_game_profile_source_v1"]
    source_game_id: int = Field(gt=0, le=2_147_483_647)
    canonical_title: Name
    canonical_url: str
    summary: str | None = Field(max_length=2000)
    storyline: str | None = Field(max_length=2000)
    genres: Names
    game_modes: Names
    themes: Names
    player_perspectives: Names
    platforms: Names
    developers: Names
    publishers: Names
    game_type: Name | None
    game_status: Name | None
    parent_game: ProfileParent | None
    version_parent: ProfileParent | None
    version_title: Name | None
    first_release_date: int | None = Field(gt=0, le=253_402_300_799)
    release_dates: tuple[ProfileRelease, ...] = Field(max_length=RELEASE_LIMIT)
    projection_limitations: tuple[Annotated[str, Field(max_length=1600)], ...] = Field(
        max_length=32
    )
    _url = field_validator("canonical_url")(validate_canonical_igdb_game_url)


class CompetitiveProfileContent(Closed):
    schema_version: Literal["igdb_competitive_profile_v1"]
    profile: ProfileFields
    candidates: tuple[IgdbCompetitionCandidate, ...] = Field(max_length=20)
    similar_field_state: Literal["not_returned", "returned"]
    similar_received_count: int = Field(ge=0, le=128)
    similar_omitted_count: int = Field(ge=0, le=108)
    provider_updated_at: datetime | None
    retrieved_at: datetime
    release_assessment: ReleaseAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    _utc = field_validator("retrieved_at")(utc)

    @field_validator("provider_updated_at")
    @classmethod
    def update_utc(cls, value: datetime | None) -> datetime | None:
        return None if value is None else utc(value)

    @model_validator(mode="after")
    def bounded_identity(self) -> Self:
        count = len(self.profile.release_dates)
        if self.release_assessment is None:
            if count > PROJECTED_LIST_CAP:
                raise ValueError("Legacy profile exceeds its release row limit.")
        elif (
            self.release_assessment.retained != count
            or len(self.profile.model_dump_json()) > PROJECTED_CONTENT_CHARACTERS
        ):
            raise ValueError("Mismatched release evidence or profile size.")
        ids = [row.igdb_id for row in self.candidates]
        if (
            len(set(ids)) != len(ids)
            or self.profile.source_game_id in ids
            or len(ids) != min(20, self.similar_received_count)
            or self.similar_omitted_count != max(0, self.similar_received_count - 20)
            or (
                self.similar_field_state == "not_returned"
                and self.similar_received_count
            )
            or any(
                row.locator != f"/similar_games/{index}"
                for index, row in enumerate(self.candidates)
            )
            or (
                self.provider_updated_at is not None
                and self.provider_updated_at > self.retrieved_at
            )
            or len(self.model_dump_json().encode()) > 65_536
        ):
            raise ValueError("Invalid retained competitive profile identity or bounds.")
        return self

    @property
    def sha256(self) -> str:
        # Adapter identity uses explicit UTC offsets, not JSON's equivalent Z.
        payload = self.model_dump(mode="json")
        payload["retrieved_at"] = self.retrieved_at.isoformat()
        payload["provider_updated_at"] = (
            self.provider_updated_at.isoformat() if self.provider_updated_at else None
        )
        return fingerprint(payload)


class CompetitiveProfileUse(Closed):
    version: Literal[
        "strategic-igdb-profile-use-v1", "strategic-igdb-profile-use-v2"
    ] = "strategic-igdb-profile-use-v1"
    igdb_id: int = Field(gt=0, le=2_147_483_647)
    authorization_reference: str = Field(min_length=1, max_length=160)
    expires_at: datetime
    # An explicit v2 null grants report-bound manual retention, never new IO.
    retention_until: datetime | None
    collection: bool
    storage: bool
    model_text: bool
    display: bool
    export: bool
    synthetic: bool
    _utc = field_validator("expires_at")(utc)

    @field_validator("retention_until")
    @classmethod
    def retention_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def versioned_retention(self) -> Self:
        if (self.retention_until is None) != (
            self.version == "strategic-igdb-profile-use-v2"
        ):
            raise ValueError("Profile retention must match its explicit use version.")
        return self

    def authorize(self, igdb_id: int, now: datetime) -> None:
        utc(now)
        if (
            igdb_id != self.igdb_id
            or not self.collection
            or not self.storage
            or now >= self.expires_at
            or (self.retention_until is not None and now >= self.retention_until)
        ):
            raise ValueError("Current exact profile authority is unavailable.")


class RetainedCompetitiveProfile(Closed):
    version: Literal["strategic-igdb-snapshot-v1"] = "strategic-igdb-snapshot-v1"
    content: CompetitiveProfileContent
    use: CompetitiveProfileUse
    content_sha256: Hash

    @model_validator(mode="after")
    def bound_use(self) -> Self:
        self.use.authorize(
            self.content.profile.source_game_id, self.content.retrieved_at
        )
        if self.content_sha256 != self.content.sha256:
            raise ValueError("Retained competitive profile fingerprint mismatch.")
        return self

    def require_retained(self, now: datetime) -> None:
        utc(now)
        if now < self.content.retrieved_at or (
            self.use.retention_until is not None and now >= self.use.retention_until
        ):
            raise ValueError("Competitive profile retention is unavailable.")

    @classmethod
    def retain(
        cls, profile: CompetitiveIgdbProfile, use: CompetitiveProfileUse
    ) -> RetainedCompetitiveProfile:
        import json

        return cls(
            content=CompetitiveProfileContent.model_validate_json(
                json.dumps(profile.competitive_content(), ensure_ascii=False)
            ),
            use=use,
            content_sha256=profile.competitive_sha256,
        )
