"""Closed IGDB reads. Parent permissions remain with the owning product.

These values never cross the public lookup form or the keeper pipe. Rebuild
the exact existing query and projection instead of accepting raw query text.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID, uuid5

from pydantic import Field, StrictBool, TypeAdapter, model_validator

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity import service
from game_market_intel.identity.igdb import IgdbIdentityAdapter
from game_market_intel.identity.models import IdentityCandidate, IgdbIdIdentityRequest
from game_market_intel.identity.transport import (
    GAMES_RESPONSE_BYTES,
    IdentityHttpResponse,
)
from game_market_intel.publication import assets
from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.source_scheduling import SOURCE_TURN, current_source_turn
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceAdapter,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.igdb_language_profile import IgdbLanguageProfileAdapter
from game_market_intel.sources.igdb_news_identity import IgdbNewsIdentityAdapter
from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter

from .bff_selected_product_identity import SelectedProductIdentityAdapter

type Purpose = Literal[
    "identity", "profile", "image", "discovery", "reference", "ordinary"
]


class Selected(Frozen):
    candidate: IdentityCandidate
    steam_edition: IdentityCandidate | None = None
    version_base: IdentityCandidate | None = None
    edition_base: EditionBase | None = None


type Projection = Selected | ProjectedIgdbGameProfile | tuple[assets._Candidate, ...]
_SERIALIZER = TypeAdapter(object)


class GameRead(Frozen):
    """One already admitted parent step, independent of window or lease ID."""

    purpose: Purpose
    owner: UUID
    trial: UUID
    parent: UUID
    slot: int = Field(strict=True, ge=0, le=2_147_483_647)
    rights: Hash
    until: datetime
    game: int = Field(strict=True, gt=0, le=2_147_483_647)
    target: int = Field(strict=True, gt=0, le=2_147_483_647)
    grant: UUID | None = None
    selected_product: StrictBool = False
    scope: JointScope | None = Field(default=None, repr=False)
    auxiliary: StrictBool = False
    sites: StrictBool = False
    http_sites: StrictBool = False
    version: Literal["similar", "news", "languages", "play"] = "similar"
    prefer_cover: StrictBool = False
    wide: StrictBool = False
    images: int = Field(default=3, strict=True, ge=1, le=3)
    visual_permit: UUID | None = Field(default=None, exclude_if=lambda v: v is None)
    visual_channel: assets.VisualChannel | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    visual_proof: Hash | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def bound(self) -> Self:
        require_utc(self.until)
        if (
            not self.owner.int
            or not self.parent.int
            or not self.trial.int
            or self.rights == "0" * 64
            or (self.purpose == "reference") != (self.target != self.game)
            or (self.purpose == "ordinary") != (self.scope is not None)
            or (self.grant is not None and self.purpose != "ordinary")
            or (self.selected_product and self.purpose != "identity")
            or (
                self.version != "similar"
                and self.purpose not in ("discovery", "reference")
            )
            or (
                self.purpose != "image"
                and (self.prefer_cover or self.wide or self.images != 3)
            )
            or (
                self.scope is None and (self.auxiliary or self.sites or self.http_sites)
            )
            or (self.wide and (self.images != 1 or self.prefer_cover))
            or (self.http_sites and not self.sites)
        ):
            raise ValueError("Unbound provider read.")
        if self.purpose == "image":
            if (
                self.slot != 0
                or not self.visual_permit
                or not self.visual_permit.int
                or self.visual_permit == self.parent
                or not self.visual_proof
                or self.visual_proof == "0" * 64
                or self.visual_channel is None
                or self.wide != (self.visual_channel == "prepared")
                or self.prefer_cover != (self.visual_channel == "web")
                or self.images != (1 if self.wide else 3)
            ):
                raise ValueError("Unbound artwork grant.")
        elif any(
            v is not None
            for v in (self.visual_permit, self.visual_channel, self.visual_proof)
        ):
            raise ValueError("Unexpected artwork grant.")
        if self.scope is not None and (
            "igdb" not in self.scope.requested_streams
            or [b.provider_id for b in self.scope.bindings if b.stream == "igdb"]
            != [str(self.game)]
        ):
            raise ValueError("Joint identity mismatch.")
        if self.scope is not None:
            uses = [u for u in self.scope.use_versions if u.stream == "igdb"]
            if len(uses) != 1 or not (
                uses[0].storage and uses[0].display and uses[0].export
            ):
                raise ValueError("Missing joint projection rights.")
            end = uses[0].retention_until
            if end is not None and self.until > end:
                raise ValueError("Projection outlives its source permission.")
        return self

    def report_turn(self) -> UUID | None:
        """Never open a second scheduler slot for a report-owned draw."""
        if self.purpose not in ("ordinary", "discovery", "reference"):
            return None
        dispatch = SOURCE_TURN.get()
        joint = self.purpose == "ordinary"
        expected = uuid5(
            self.parent, "igdb" if joint else f"competition:igdb-{self.game}"
        )
        if (
            (joint and self.grant is None)
            or dispatch is None
            or dispatch.work.owner != self.owner
            or current_source_turn(self.owner) != expected
            or dispatch.work.operation != self.parent
            or dispatch.work.purpose != "report"
            or dispatch.work.provider != "igdb"
            or dispatch.work.step
            != ("igdb" if joint else f"competition-igdb-{self.game}")
        ):
            raise Unconfirmed()
        return expected

    @property
    def request(self) -> UUID:
        # Changing title, permit, game or time does not reset the parent step.
        return uuid5(self.parent, f"igdb-ordinary-v1/{self.purpose}/{self.slot}")

    @property
    def key(self) -> str:
        return digest(
            ["igdb-read-v1", self.model_dump(mode="json"), self.query, self.cap]
        )

    def receipt(self, operation: str, value: Projection) -> str:
        body = _SERIALIZER.dump_python(value, mode="json")
        if (
            isinstance(value, ProjectedIgdbGameProfile)
            and value.release_assessment is None
        ):
            # Preserve the pre-assessment digest for legacy projections.
            body.pop("release_assessment", None)
        return digest(["igdb-result-v1", operation, self.key, body])

    def _profile(self) -> IgdbGameProfileSourceAdapter:
        if self.purpose == "profile":
            return IgdbGameProfileSourceAdapter()
        if self.purpose == "ordinary" and self.scope is not None:
            return JointIgdbIdentityAdapter(
                self.scope,
                auxiliary_conflicts=self.auxiliary,
                include_official_sites=self.sites,
                include_http_candidates=self.http_sites,
            )
        if self.purpose in ("discovery", "reference"):
            if self.version == "news":
                return IgdbNewsIdentityAdapter()
            if self.version in ("languages", "play"):
                return IgdbLanguageProfileAdapter(
                    "igdb-language-profile-request-v2"
                    if self.version == "play"
                    else "igdb-language-profile-request-v1"
                )
            return IgdbCompetitiveProfileAdapter()
        raise ValueError("Not a profile.")

    def _identity(self) -> IgdbIdentityAdapter:
        return (
            SelectedProductIdentityAdapter()
            if self.selected_product
            else IgdbIdentityAdapter()
        )

    @property
    def query(self) -> str:
        if self.purpose == "identity":
            return self._identity().build_query(
                IgdbIdIdentityRequest(mode="igdb_id", igdb_id=self.game)
            )
        if self.purpose == "image":
            return assets.metadata_query(self.game)
        return self._profile().build_query(self.game)

    @property
    def cap(self) -> int:
        if self.purpose == "identity":
            return GAMES_RESPONSE_BYTES
        if self.purpose == "image":
            return assets.METADATA_BYTES
        cap = min(GAMES_RESPONSE_BYTES, self._profile().maximum_response_bytes)
        return min(cap, 262144) if self.purpose == "ordinary" else cap

    def project(self, reply: IdentityHttpResponse, at: datetime) -> Projection:
        require_utc(at)
        service._validate_response_bytes(reply, self.cap)
        if reply.status_code != 200 or at >= self.until:
            raise ValueError("Unavailable source.")
        payload = service._json_payload(reply)
        if self.purpose == "identity":
            adapter = self._identity()
            rows = adapter.project_candidates(
                payload,
                IgdbIdIdentityRequest(mode="igdb_id", igdb_id=self.game),
                evaluation_instant=at.timestamp(),
            )
            if len(rows) != 1 or rows[0].source_game_id != self.game:
                raise ValueError("Selected identity differs.")
            if isinstance(adapter, SelectedProductIdentityAdapter):
                return Selected(
                    candidate=rows[0],
                    steam_edition=adapter.steam_edition,
                    version_base=adapter.version_base,
                    edition_base=adapter.edition_base,
                )
            return Selected(candidate=rows[0])
        if self.purpose == "image":
            return assets.select_candidates(
                payload,
                self.game,
                prefer_cover=self.prefer_cover,
                single_wide_hero=self.wide,
            )[: self.images]
        profile = self._profile().project(payload, self.game, retrieved_at=at)
        if profile.source_game_id != self.game:
            raise ValueError("Returned profile differs.")
        if self.purpose == "profile":
            # Projection may omit rows under the text budget. Check all raw
            # labels before discarding them, independently of retained order.
            for source in payload[0].get("release_dates") or []:
                for key, expected in (
                    ("platform", "PC (Microsoft Windows)"),
                    ("status", "Full Release"),
                ):
                    label = source.get(key)
                    if label is None:
                        continue
                    name = label["name"]
                    if name != expected and name.strip() == expected:
                        raise ValueError("Ambiguous release evidence.")
        return profile
