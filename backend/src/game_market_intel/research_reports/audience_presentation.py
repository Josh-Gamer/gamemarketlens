"""Typed audience language reading from retained C sources, never generated prose.

The authenticated caller owns report/subject custody and final access recapture.
This pure projection needs no model result and grants no collection or renewal.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, Key
from game_market_intel.sources.igdb_game_profile import validate_canonical_igdb_game_url
from game_market_intel.sources.igdb_language_profile import RetainedLanguageProfile
from game_market_intel.sources.igdb_language_support import IgdbLanguageSupports
from game_market_intel.sources.igdb_multiplayer_modes import IgdbMultiplayerModes
from game_market_intel.sources.itad_projection import Closed

type ReaderChannel = Literal["web", "pdf"]


class LanguageReaderSource(Closed):
    igdb_id: int = Field(gt=0, le=2_147_483_647)
    title: str = Field(min_length=1, max_length=300)
    url: str
    retrieved_at: datetime
    content_sha256: Hash

    _url = field_validator("url")(validate_canonical_igdb_game_url)
    _utc = field_validator("retrieved_at")(utc)


class SubjectLanguageReading(Closed):
    subject_id: Key
    state: Literal["available", "partial", "unavailable", "not_saved", "withheld"]
    source: LanguageReaderSource | None
    coverage: IgdbLanguageSupports | None

    @model_validator(mode="after")
    def closed_reading(self) -> Self:
        if self.state in {"not_saved", "withheld"}:
            if self.source is not None or self.coverage is not None:
                raise ValueError(
                    "Unavailable language access cannot release source data."
                )
        elif (
            self.source is None
            or self.coverage is None
            or self.state != self.coverage.state
            or self.source.igdb_id != self.coverage.igdb_id
            or self.source.retrieved_at != self.coverage.retrieved_at
        ):
            raise ValueError("Language reading differs from its retained source.")
        return self


class SubjectPlayReading(SubjectLanguageReading):
    """V2 carries play records under the same independently checked read purpose."""

    multiplayer: IgdbMultiplayerModes

    @model_validator(mode="after")
    def bound_play(self) -> Self:
        if (
            self.source is None
            or self.multiplayer.igdb_id != self.source.igdb_id
            or self.multiplayer.retrieved_at != self.source.retrieved_at
        ):
            raise ValueError("Play reading differs from its retained source.")
        return self


class AudienceLanguageReading(Closed):
    version: Literal["audience-language-reader-v1", "audience-language-reader-v2"] = (
        "audience-language-reader-v1"
    )
    bundle_sha256: Hash
    subjects: tuple[SubjectPlayReading | SubjectLanguageReading, ...] = Field(
        min_length=1, max_length=6
    )

    @model_validator(mode="after")
    def distinct_subjects(self) -> Self:
        ids = [item.subject_id for item in self.subjects]
        games = [item.source.igdb_id for item in self.subjects if item.source]
        if len(ids) != len(set(ids)) or len(games) != len(set(games)):
            raise ValueError("Audience language subjects must be distinct.")
        if (self.version == "audience-language-reader-v2") != any(
            isinstance(row, SubjectPlayReading) for row in self.subjects
        ):
            raise ValueError("Reader version differs from its saved play material.")
        return self


def present_language_profile(
    source: RetainedLanguageProfile,
    subject_id: str,
    *,
    channel: ReaderChannel,
    now: datetime,
    check: Callable[[], None],
) -> SubjectLanguageReading:
    check()
    utc(now)
    if channel not in {"web", "pdf"}:
        raise ValueError("Language reader channel is unavailable.")
    # Never trust model_copy/model_construct or infer permission from another use.
    source = RetainedLanguageProfile.model_validate_json(source.model_dump_json())
    source.require_retained(now)
    allowed = source.use.profile_use
    if not (allowed.display if channel == "web" else allowed.export):
        result = SubjectLanguageReading(
            subject_id=subject_id, state="withheld", source=None, coverage=None
        )
    else:
        profile = source.identity.profile.content.profile
        result = SubjectLanguageReading(
            subject_id=subject_id,
            state=source.coverage.state,
            source=LanguageReaderSource(
                igdb_id=source.request.igdb_id,
                title=profile.canonical_title,
                url=profile.canonical_url,
                retrieved_at=source.coverage.retrieved_at,
                content_sha256=source.content_sha256,
            ),
            # Preserve exact identities, support labels, timestamps, source
            # positions and omissions. A renderer may group by language ID, but
            # may not join equal labels or replace an absent type with "No".
            coverage=source.coverage,
        )
        if source.multiplayer is not None:
            result = SubjectPlayReading(
                **result.model_dump(), multiplayer=source.multiplayer
            )
    check()
    return result


def present_audience_languages(
    bundle: CompetitionBundle,
    *,
    channel: ReaderChannel,
    now: datetime,
    check: Callable[[], None],
) -> AudienceLanguageReading | None:
    check()
    utc(now)
    if channel not in {"web", "pdf"}:
        raise ValueError("Language reader channel is unavailable.")
    bundle = CompetitionBundle.model_validate_json(bundle.model_dump_json())
    bundle.require_retained(now)
    if bundle.language_profiles is None:
        # Do not retrofit an empty/unavailable claim onto historical reports.
        check()
        return None
    identities = {row.sha256: row for row in (bundle.news_identities or ())}
    sources = {f"IGDB:{row.request.igdb_id}": row for row in bundle.language_profiles}
    readings = []
    for subject in bundle.scope.subjects:
        source = sources.get(subject.identity)
        if source is None:
            readings.append(
                SubjectLanguageReading(
                    subject_id=subject.subject_id,
                    state="not_saved",
                    source=None,
                    coverage=None,
                )
            )
        else:
            readings.append(
                present_language_profile(
                    source.bind(identities[source.identity_sha256]),
                    subject.subject_id,
                    channel=channel,
                    now=now,
                    check=check,
                )
            )
    result = AudienceLanguageReading(
        version="audience-language-reader-v2"
        if any(isinstance(row, SubjectPlayReading) for row in readings)
        else "audience-language-reader-v1",
        bundle_sha256=bundle.sha256,
        subjects=tuple(readings),
    )
    check()
    return result
