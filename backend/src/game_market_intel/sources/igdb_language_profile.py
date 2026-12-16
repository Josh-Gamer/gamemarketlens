"""Opt-in C language projection; historical profile and C identity bytes stay fixed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from game_market_intel.identity.transport import GAMES_RESPONSE_BYTES
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.igdb_language_support import (
    IgdbLanguageSupports,
    project_igdb_languages,
)
from game_market_intel.sources.igdb_multiplayer_modes import (
    IgdbMultiplayerModes,
    project_igdb_multiplayer,
)
from game_market_intel.sources.igdb_news_identity import (
    NEWS_IDENTITY_FIELDS,
    IgdbNewsIdentityAdapter,
    NewsIgdbProfile,
    RetainedNewsIdentity,
)
from game_market_intel.sources.itad_projection import Closed

LANGUAGE_FIELDS = (
    NEWS_IDENTITY_FIELDS
    + ",language_supports.id,language_supports.game,language_supports.updated_at"
    + ",language_supports.language.id,language_supports.language.name"
    + ",language_supports.language.native_name,language_supports.language.locale"
    + ",language_supports.language_support_type.id"
    + ",language_supports.language_support_type.name"
)


# V2 explicitly widens this same /games request; it never adds an endpoint.
# V1 query and saved bytes remain exact for existing grants and receipts.
PLAY_STRUCTURE_FIELDS = (
    LANGUAGE_FIELDS
    + ",multiplayer_modes.id,multiplayer_modes.game"
    + ",multiplayer_modes.platform.id,multiplayer_modes.platform.name"
    + ",multiplayer_modes.campaigncoop,multiplayer_modes.dropin"
    + ",multiplayer_modes.lancoop,multiplayer_modes.offlinecoop"
    + ",multiplayer_modes.onlinecoop,multiplayer_modes.splitscreen"
    + ",multiplayer_modes.splitscreenonline,multiplayer_modes.offlinecoopmax"
    + ",multiplayer_modes.offlinemax,multiplayer_modes.onlinecoopmax"
    + ",multiplayer_modes.onlinemax"
)
type LanguageProfileVersion = Literal[
    "igdb-language-profile-request-v1", "igdb-language-profile-request-v2"
]


class LanguageProfileRequest(Closed):
    version: LanguageProfileVersion = "igdb-language-profile-request-v1"
    igdb_id: int = Field(gt=0, le=2_147_483_647)

    @property
    def includes_play_structure(self) -> bool:
        return self.version == "igdb-language-profile-request-v2"

    @property
    def query(self) -> str:
        fields = (
            PLAY_STRUCTURE_FIELDS if self.includes_play_structure else LANGUAGE_FIELDS
        )
        return f"where id = {self.igdb_id};\nfields {fields};\nlimit 1;"

    @property
    def sha256(self) -> str:
        return fingerprint({"version": self.version, "query": self.query})


class LanguageProfileUse(Closed):
    """Explicit query grant wrapper; an old profile grant cannot opt in itself."""

    version: Literal["igdb-language-profile-use-v1"] = "igdb-language-profile-use-v1"
    request_sha256: Hash
    profile_use: CompetitiveProfileUse


@dataclass(frozen=True)
class LanguageIgdbProfile(NewsIgdbProfile):
    language_request: LanguageProfileRequest
    language_coverage: IgdbLanguageSupports
    multiplayer: IgdbMultiplayerModes | None = None


def _content_hash(
    request: LanguageProfileRequest,
    identity: RetainedNewsIdentity,
    coverage: IgdbLanguageSupports,
    multiplayer: IgdbMultiplayerModes | None = None,
) -> str:
    value = {
        "request_sha256": request.sha256,
        "identity_sha256": identity.sha256,
        "coverage": coverage.model_dump(mode="json"),
    }
    if multiplayer is not None:
        value["multiplayer"] = multiplayer.model_dump(mode="json")
    return fingerprint(value)


class RetainedLanguageProfile(Closed):
    version: Literal[
        "retained-igdb-language-profile-v1", "retained-igdb-language-profile-v2"
    ] = "retained-igdb-language-profile-v1"
    request: LanguageProfileRequest
    identity: RetainedNewsIdentity
    coverage: IgdbLanguageSupports
    use: LanguageProfileUse
    content_sha256: Hash
    multiplayer: IgdbMultiplayerModes | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def exact_binding(self) -> Self:
        profile = self.identity.profile
        if (
            (self.version == "retained-igdb-language-profile-v2")
            != self.request.includes_play_structure
            or self.request.includes_play_structure != (self.multiplayer is not None)
            or self.request.igdb_id != profile.content.profile.source_game_id
            or self.coverage.igdb_id != self.request.igdb_id
            or self.coverage.retrieved_at != profile.content.retrieved_at
            or (
                self.multiplayer is not None
                and (
                    self.multiplayer.igdb_id != self.request.igdb_id
                    or self.multiplayer.retrieved_at != profile.content.retrieved_at
                )
            )
            or self.use.request_sha256 != self.request.sha256
            or self.use.profile_use != profile.use
            or self.content_sha256
            != _content_hash(
                self.request, self.identity, self.coverage, self.multiplayer
            )
        ):
            raise ValueError(
                "Profile query, purpose, identity, observation or content differs."
            )
        return self

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))

    @classmethod
    def retain(
        cls,
        projected: LanguageIgdbProfile,
        use: LanguageProfileUse,
    ) -> RetainedLanguageProfile:
        if not isinstance(projected, LanguageIgdbProfile) or not isinstance(
            use, LanguageProfileUse
        ):
            raise ValueError("Explicit language projection and authority required.")
        identity = RetainedNewsIdentity.retain(projected, use.profile_use)
        return cls(
            version="retained-igdb-language-profile-v2"
            if projected.language_request.includes_play_structure
            else "retained-igdb-language-profile-v1",
            request=projected.language_request,
            identity=identity,
            coverage=projected.language_coverage,
            use=use,
            content_sha256=_content_hash(
                projected.language_request,
                identity,
                projected.language_coverage,
                projected.multiplayer,
            ),
            multiplayer=projected.multiplayer,
        )

    def require_retained(self, now: datetime) -> None:
        """Stored custody check only; live access/purpose still needs its owner."""
        self.identity.profile.require_retained(now)


class IgdbLanguageProfileAdapter(IgdbNewsIdentityAdapter):
    """Pure opt-in adapter; live acquisition still requires its exact plan grant."""

    def __init__(
        self,
        request_version: LanguageProfileVersion = "igdb-language-profile-request-v1",
    ) -> None:
        # Validate even direct Python callers; malformed versions cannot fall back.
        self._request_version = LanguageProfileRequest(
            version=request_version, igdb_id=1
        ).version

    @property
    def maximum_response_bytes(self) -> int:
        # Expanded play/language input stays inside the already bound transport
        # and collection-call budget. V1 queries retain their previous limit.
        return (
            GAMES_RESPONSE_BYTES
            if self._request_version == "igdb-language-profile-request-v2"
            else super().maximum_response_bytes
        )

    def build_query(self, igdb_id: int) -> str:
        super().build_query(igdb_id)
        return LanguageProfileRequest(
            version=self._request_version, igdb_id=igdb_id
        ).query

    def project(
        self,
        payload: Any,
        requested_id: int,
        *,
        retrieved_at: datetime,
    ) -> LanguageIgdbProfile:
        self.build_query(requested_id)
        if (
            type(payload) is not list
            or len(payload) != 1
            or type(payload[0]) is not dict
        ):
            raise IgdbGameProfileProjectionError
        item = dict(payload[0])
        request = LanguageProfileRequest(
            version=self._request_version, igdb_id=requested_id
        )
        languages = project_igdb_languages(item, requested_id, retrieved_at)
        multiplayer = None
        if request.includes_play_structure:
            multiplayer = project_igdb_multiplayer(item, requested_id, retrieved_at)
            item.pop("multiplayer_modes", None)
        item.pop("language_supports", None)
        # Keep every old profile/identity validation, including hard identity stops.
        base = IgdbNewsIdentityAdapter().project(
            [item], requested_id, retrieved_at=retrieved_at
        )
        return LanguageIgdbProfile(
            source_game_id=base.source_game_id,
            title=base.title,
            canonical_url=base.canonical_url,
            retrieved_at=base.retrieved_at,
            content_text=base.content_text,
            structured_projection=base.structured_projection,
            release_assessment=base.release_assessment,
            limitation_events=base.limitation_events,
            candidates=base.candidates,
            similar_field_state=base.similar_field_state,
            similar_received_count=base.similar_received_count,
            similar_omitted_count=base.similar_omitted_count,
            provider_updated_at=base.provider_updated_at,
            competitive_sha256=base.competitive_sha256,
            identity_content=base.identity_content,
            language_request=request,
            language_coverage=languages,
            multiplayer=multiplayer,
        )
