"""Joint v1 scope and evidence contracts; legacy twelve-section types stay closed."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from typing import Annotated, Literal, Self, get_args
from uuid import UUID

from pydantic import (
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
    model_validator,
)

from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.models import (
    ResearchObject,
    SectionStatus,
)
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.steam_edition import SteamEdition
from game_market_intel.research_reports.steam_supplement import SteamSupplement
from game_market_intel.sources.itad_projection import Closed, safe_url

Stream = Literal[
    "igdb",
    "wikidata",
    "steam_store",
    "steam_reviews",
    "opencritic",
    "itad",
]
STREAMS: tuple[Stream, ...] = get_args(Stream)
FACT_CAPS: dict[Stream, int] = dict(zip(STREAMS, (12, 8, 8, 16, 14, 6), strict=True))
REQUEST_CAPS: dict[Stream, int] = dict(zip(STREAMS, (4, 2, 1, 4, 3, 3), strict=True))
STREAM_SECONDS: dict[Stream, int] = dict(
    zip(STREAMS, (20, 16, 10, 40, 18, 18), strict=True)
)
ACQUISITION_SECONDS = 120
EXECUTION_SECONDS = 240

JointSectionId = Literal[
    "executive_summary",
    "game_profile",
    "product_positioning",
    "core_experience_and_differentiation",
    "strengths",
    "weaknesses_and_player_pain_points",
    "player_feedback_themes",
    "professional_critic_evaluation",
    "pricing_and_promotions",
    "competitor_comparison",
    "recent_developments",
    "opportunities_and_risks",
    "agent_summary_and_next_checks",
    "evidence_and_limitations",
]
JOINT_SECTIONS: tuple[JointSectionId, ...] = get_args(JointSectionId)
NO_SECTION_CLAIMS = (
    "No qualifying evidence supports this section. No outside facts or "
    "cross-source substitution were used."
)
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Reference = Annotated[
    str, Field(min_length=1, max_length=160, pattern=r"^[A-Za-z0-9:_./-]+$")
]


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("Joint timestamps must use UTC.")
    return value


type JointGameType = Literal[
    "base_game",
    "unknown",
    "remake",
    "remaster",
    "port",
    "expanded_game",
    "standalone_expansion",
    "dlc",
    "expansion",
    "episode",
    "version",
    "single_game_bundle",
]
NEUTRAL_IGDB_TYPES: frozenset[JointGameType] = frozenset(
    {"base_game", "unknown", "remake", "remaster", "port"}
)


class JointBinding(Closed):
    stream: Stream
    provider_id: str = Field(min_length=1, max_length=64)
    method: Literal[
        "canonical_igdb",
        "canonical_wikidata",
        "canonical_steam",
        "official_cross_id",
        "author_confirmed_candidate",
    ]
    selected_title: str | None = Field(default=None, min_length=1, max_length=200)
    verified_title_aliases: tuple[
        Annotated[str, Field(min_length=1, max_length=180)], ...
    ] = Field(default=(), max_length=12)
    evidence_references: tuple[Reference, ...] = Field(min_length=1, max_length=8)
    game_type: JointGameType
    edition: Literal["base_game", "selected_edition"] = "base_game"
    platform: str = Field(min_length=1, max_length=80)
    region: str = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def exact_identity(self) -> Self:
        import re

        patterns = {
            "igdb": r"[1-9][0-9]{0,19}",
            "wikidata": r"Q[1-9][0-9]{0,19}",
            "steam_store": r"[1-9][0-9]{0,9}",
            "steam_reviews": r"[1-9][0-9]{0,9}",
            "opencritic": r"[1-9][0-9]{0,9}",
            "itad": r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        }
        if re.fullmatch(patterns[self.stream], self.provider_id) is None:
            raise ValueError("Invalid joint binding identity.")
        upper = {
            "igdb": 9_007_199_254_740_991,
            "steam_store": 4_294_967_295,
            "steam_reviews": 4_294_967_295,
            "opencritic": 2_147_483_647,
        }.get(self.stream)
        if upper is not None and int(self.provider_id) > upper:
            raise ValueError("Joint binding identity exceeds its provider bound.")
        if (
            self.game_type not in {"base_game", "unknown"}
            or self.edition == "selected_edition"
        ) and self.stream != "igdb":
            raise ValueError(
                "Only the canonical IGDB binding declares a selected type."
            )
        if self.method == "author_confirmed_candidate" and self.stream not in {
            "opencritic",
            "itad",
            "steam_store",
            "steam_reviews",
        }:
            raise ValueError("Candidate confirmation is not adopted for this stream.")
        canonical_methods = {
            "canonical_igdb": "igdb",
            "canonical_wikidata": "wikidata",
            "canonical_steam": "steam_store",
        }
        if self.method in canonical_methods and (
            self.stream != canonical_methods[self.method]
        ):
            raise ValueError("Invalid canonical binding method.")
        if self.selected_title is not None and not self.selected_title.strip():
            raise ValueError("A source title cannot be blank.")
        if self.verified_title_aliases and (
            self.stream != "steam_store"
            or self.method != "official_cross_id"
            or any(
                not title.strip()
                or len(title.encode("utf-8")) > 720
                or any(ord(char) < 32 for char in title)
                for title in self.verified_title_aliases
            )
            or len({title.casefold() for title in self.verified_title_aliases})
            != len(self.verified_title_aliases)
        ):
            raise ValueError("Steam aliases require a bounded official identity.")
        if len(set(self.evidence_references)) != len(self.evidence_references):
            raise ValueError("Duplicate binding evidence.")
        return self

    @model_serializer(mode="wrap")
    def stable_original(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        value: dict[str, object] = handler(self)
        if self.selected_title is None:
            value.pop("selected_title", None)
        if not self.verified_title_aliases:
            value.pop("verified_title_aliases", None)
        return value


class SourceUseVersion(Closed):
    stream: Stream
    version: Reference
    storage: bool
    model_text: bool
    model_metrics: bool
    display: bool
    export: bool
    # This governs retained report projections, not raw responses or caches.
    # None is explicit manual retention, admitted by the source grant policy.
    retention_until: datetime | None

    @field_validator("retention_until")
    @classmethod
    def retention_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None


class BindingExclusion(Closed):
    stream: Stream
    reason: Literal[
        "identity_conflict",
        "binding_unverified",
        "provider_permission",
        "provider_quota",
        "source_queue_busy",
        "source_wait_expired",
        "timeout",
        "upstream_unavailable",
        "invalid_upstream_response",
        "no_data",
        "transient_rate_limit",
        "not_configured",
    ]


class JointScope(Closed):
    research_object: ResearchObject
    requested_streams: tuple[Stream, ...] = Field(min_length=1, max_length=6)
    bindings: tuple[JointBinding, ...] = Field(min_length=1, max_length=6)
    binding_exclusions: tuple[BindingExclusion, ...] = Field(default=(), max_length=5)
    steam_edition: SteamEdition | None = None
    edition_base: EditionBase | None = None
    purchase_selection: SteamPurchaseSelection | None = None
    use_versions: tuple[SourceUseVersion, ...] = Field(max_length=6)
    locale: Literal["en", "zh-CN", "zh-TW"]
    country: Literal["US"] = "US"
    currency: Literal["USD"] = "USD"
    price_platform: Literal["Windows"] = "Windows"
    shops: tuple[Literal[61], Literal[35]] = (61, 35)
    review_strata: Literal[
        "english_schinese_positive_negative_first20_keep4_v1",
        "english_schinese_positive_negative_first20_keep4_web_api_v1",
    ] = "english_schinese_positive_negative_first20_keep4_v1"
    critic_policy: Literal["score_desc_asc_first10_keep5_unique_outlet_v1"] = (
        "score_desc_asc_first10_keep5_unique_outlet_v1"
    )
    limits_version: Literal["joint_14_evidence_3_twitch_120_240_v1"] = (
        "joint_14_evidence_3_twitch_120_240_v1"
    )

    @model_validator(mode="after")
    def consistent(self) -> Self:
        from game_market_intel.research_reports.ids import create_research_object_id
        from game_market_intel.research_reports.models import ResearchObjectInput

        selected = self.research_object
        original = ResearchObjectInput.model_validate(
            selected.model_dump(exclude={"research_object_id"})
        )
        if selected.canonical_source not in {"IGDB", "Wikidata", "Steam"}:
            raise ValueError("Unsupported canonical research source.")
        if selected.research_object_id != create_research_object_id(original):
            raise ValueError("Invalid canonical research identity.")
        canonical_stream = self.canonical_stream
        if selected.canonical_source != "IGDB":
            expected_url = (
                "https://www.wikidata.org/wiki/" + selected.canonical_source_id
                if canonical_stream == "wikidata"
                else "https://store.steampowered.com/app/"
                + selected.canonical_source_id
                + "/"
            )
            if str(selected.canonical_url) != expected_url:
                raise ValueError("Canonical source URL differs from its exact ID.")
        requested = tuple(s for s in STREAMS if s in self.requested_streams)
        if self.requested_streams != requested:
            raise ValueError("Requested streams must be unique and canonical.")
        for rows in (self.bindings, self.use_versions, self.binding_exclusions):
            ordered = tuple(s for s in STREAMS if any(r.stream == s for r in rows))
            if tuple(r.stream for r in rows) != ordered:
                raise ValueError("Scope entries must be unique and canonical.")
        bindings = {b.stream: b for b in self.bindings}
        if any(
            e.stream in bindings
            or e.stream not in requested
            or e.stream == canonical_stream
            for e in self.binding_exclusions
        ):
            raise ValueError("Excluded auxiliary binding cannot be used.")
        canonical = bindings.get(canonical_stream)
        canonical_method = {
            "igdb": "canonical_igdb",
            "wikidata": "canonical_wikidata",
            "steam_store": "canonical_steam",
        }[canonical_stream]
        if (
            canonical is None
            or canonical.provider_id != selected.canonical_source_id
            or canonical.method != canonical_method
            or canonical.selected_title not in (None, selected.title)
            or any(
                b.stream != canonical_stream and b.method.startswith("canonical_")
                for b in self.bindings
            )
        ):
            raise ValueError("Canonical identity binding is required.")
        if canonical_stream != "igdb" and (
            canonical.game_type != "base_game"
            or canonical.edition != "base_game"
            or canonical_stream not in requested
            or self.steam_edition is not None
        ):
            raise ValueError("Neutral entry requires its verified base-game identity.")
        igdb = bindings.get("igdb")
        if (
            canonical_stream != "igdb"
            and igdb is not None
            and (
                igdb.selected_title is None
                or igdb.game_type not in NEUTRAL_IGDB_TYPES
                or igdb.edition != "base_game"
            )
        ):
            raise ValueError(
                "Auxiliary IGDB requires its own verified standalone-game title."
            )
        if all(s in bindings for s in ("steam_store", "steam_reviews")) and (
            bindings["steam_store"].provider_id != bindings["steam_reviews"].provider_id
        ):
            raise ValueError("Steam binding conflict.")
        if igdb is not None and igdb.game_type == "single_game_bundle":
            from game_market_intel.research_reports.product_bundle import (
                SingleGameBundleProof,
            )

            proof = SingleGameBundleProof.from_references(
                igdb.provider_id, igdb.evidence_references
            )
            steam = bindings.get("steam_store")
            if steam is None or steam.provider_id != str(proof.steam_id):
                raise ValueError("Single-game bundle requires its own Steam binding.")
        if self.steam_edition is not None:
            edition = self.steam_edition
            if str(edition.proof.base_id) != selected.canonical_source_id or any(
                stream not in bindings
                or bindings[stream].provider_id != str(edition.steam_app_id)
                or bindings[stream].evidence_references != edition.evidence_references
                for stream in ("steam_store", "steam_reviews")
            ):
                raise ValueError("Steam edition must contain the selected game.")
        if self.edition_base is not None:
            base = self.edition_base
            if (
                canonical_stream != "igdb"
                or canonical.game_type != "version"
                or canonical.edition != "selected_edition"
                or str(base.selected_igdb_id) != selected.canonical_source_id
                or self.steam_edition is not None
                or any(
                    stream not in bindings
                    or bindings[stream].selected_title != base.title
                    or not set(base.evidence_references).issubset(
                        bindings[stream].evidence_references
                    )
                    for stream in base.inherited_streams
                )
                or any(
                    (stream in base.inherited_streams)
                    != set(base.evidence_references).issubset(
                        binding.evidence_references
                    )
                    for stream, binding in bindings.items()
                    if stream != "igdb"
                )
                or all(s in bindings for s in ("steam_store", "steam_reviews"))
                and (
                    ("steam_store" in base.inherited_streams)
                    != ("steam_reviews" in base.inherited_streams)
                )
            ):
                raise ValueError("Edition/base subjects differ from their bindings.")
        if self.purchase_selection is not None:
            store = bindings.get("steam_store")
            if (
                store is None
                or store.provider_id != str(self.purchase_selection.base_app_id)
                or "steam_store" not in requested
            ):
                raise ValueError("Purchase choice differs from the bound Steam game.")
        return self

    @model_serializer(mode="wrap")
    def stable_original(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        value: dict[str, object] = handler(self)
        if not self.binding_exclusions:
            value.pop("binding_exclusions", None)
        if self.steam_edition is None:
            value.pop("steam_edition", None)
        if self.edition_base is None:
            value.pop("edition_base", None)
        if self.purchase_selection is None:
            value.pop("purchase_selection", None)
        return value

    @property
    def canonical_stream(self) -> Stream:
        mapping: dict[str, Stream] = {
            "IGDB": "igdb",
            "Wikidata": "wikidata",
            "Steam": "steam_store",
        }
        try:
            return mapping[self.research_object.canonical_source]
        except KeyError:
            raise ValueError("Unsupported canonical game identity.") from None

    @property
    def canonical_binding(self) -> JointBinding:
        return next(b for b in self.bindings if b.stream == self.canonical_stream)

    def base_for(self, stream: Stream) -> EditionBase | None:
        base = self.edition_base
        return base if base is not None and stream in base.inherited_streams else None

    def subject_igdb_id(self, stream: Stream) -> str | None:
        base = self.base_for(stream)
        if base is not None:
            return str(base.igdb_id)
        return next((b.provider_id for b in self.bindings if b.stream == "igdb"), None)

    @property
    def sha256(self) -> str:
        return digest(self.model_dump(mode="json"))


class JointIdentityManifest(Closed):
    manifest_id: UUID
    scope: JointScope
    verified_at: datetime
    expires_at: datetime
    revoked: bool = False

    _utc = field_validator("verified_at", "expires_at")(utc)

    @model_validator(mode="after")
    def bounded(self) -> Self:
        if not timedelta(0) < self.expires_at - self.verified_at <= timedelta(hours=24):
            raise ValueError("Identity manifest exceeds 24 hours.")
        return self

    def require_current(self, now: datetime) -> None:
        utc(now)
        if self.revoked or not self.verified_at <= now < self.expires_at:
            raise JointStop("identity_admission")


class JointDescriptor(Closed):
    descriptor_version: Literal[1] = 1
    operation: Literal["research_report_joint_game_evidence_run"] = (
        "research_report_joint_game_evidence_run"
    )
    report_family: Literal["joint_game_evidence"] = "joint_game_evidence"
    outer_schema: Literal["selected_joint_game_evidence_v1"] = (
        "selected_joint_game_evidence_v1"
    )
    scope: JointScope
    report_language: ReportLanguage | None = None
    steam_supplement: SteamSupplement | None = None

    @model_serializer(mode="wrap")
    def stable_original(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        value: dict[str, object] = handler(self)
        if self.steam_supplement is None:
            value.pop("steam_supplement", None)
        if self.report_language is None:
            value.pop("report_language", None)
        return value

    @model_validator(mode="after")
    def supplement_binding(self) -> Self:
        supplement = self.steam_supplement
        if supplement is not None and (
            "steam_store" not in self.scope.requested_streams
            or not any(
                b.stream == "steam_store"
                and b.provider_id == str(supplement.steam_app_id)
                for b in self.scope.bindings
            )
        ):
            raise ValueError("Supplement differs from the admitted Steam identity.")
        return self


OutcomeReason = Literal[
    "substantive_evidence",
    "partial_evidence",
    "not_requested",
    "binding_absent",
    "use_not_admitted",
    "not_configured",
    "source_queue_busy",
    "source_wait_expired",
    "timeout",
    "upstream_unavailable",
    "invalid_upstream_response",
    "no_data",
    "age_gate",
    "transient_rate_limit",
    "identity_only",
    "identity_conflict",
    "binding_unverified",
    "provider_permission",
    "provider_quota",
]
StopReason = Literal[
    "identity_admission",
    "identity_conflict",
    "source_permission",
    "use_policy",
    "quota_exhausted",
    "dispatch_unknown",
    "internal_contract",
    "deadline",
    "publication",
    "capacity",
]


class JointStop(RuntimeError):
    def __init__(self, reason: StopReason) -> None:
        self.reason = reason
        super().__init__("Joint execution stopped: " + reason)


class JointResultInvalid(JointStop):
    """Known result failed validation; this does not imply unknown model cost."""

    def __init__(self) -> None:
        super().__init__("internal_contract")


class JointMissing(Exception):
    def __init__(self, reason: OutcomeReason) -> None:
        self.reason = reason
        super().__init__(reason)


class SourceOutcome(Closed):
    stream: Stream
    requested: bool
    disposition: Literal["acquired", "missing", "excluded"]
    coverage: Literal["complete", "partial"] | None
    reason: OutcomeReason
    attempt_at: datetime | None
    started_at: datetime | None
    ended_at: datetime | None
    supplier_observed_at: datetime | None
    supplier_updated_at: datetime | None
    attempt_count: int = Field(ge=0, le=4)
    authorized_dispatch_count: int = Field(ge=0, le=4)
    observed_response_count: int = Field(ge=0, le=4)
    supplier_internal_count: None = None
    received_count: int | None = Field(ge=0, le=256)
    excluded_count: int | None = Field(ge=0, le=256)
    retained_count: int | None = Field(ge=0, le=64)
    binding_reference: str | None = Field(max_length=160)
    use_grant_reference: str | None = Field(max_length=160)
    limitations: tuple[str, ...] = Field(max_length=12)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        for stamp in (
            self.attempt_at,
            self.started_at,
            self.ended_at,
            self.supplier_observed_at,
            self.supplier_updated_at,
        ):
            if stamp is not None:
                utc(stamp)
        if self.reason in {"source_queue_busy", "source_wait_expired"} and (
            self.disposition != "excluded"
            or self.attempt_at is not None
            or self.started_at is not None
            or self.authorized_dispatch_count
            or self.observed_response_count
            or self.attempt_count
        ):
            raise ValueError("Unstarted source waiting cannot imply a dispatch.")
        rejected_identity = self.reason in {"identity_conflict", "binding_unverified"}
        if rejected_identity and (
            self.disposition != "excluded"
            or self.coverage is not None
            or self.retained_count not in (None, 0)
        ):
            raise ValueError("Rejected auxiliary identity cannot contribute evidence.")
        if self.disposition == "excluded" and not (
            rejected_identity and self.attempt_count
        ):
            if (
                self.attempt_count
                or self.authorized_dispatch_count
                or self.observed_response_count
                or self.coverage is not None
            ):
                raise ValueError("Excluded stream cannot have dispatches or evidence.")
        elif not self.requested or self.attempt_at is None:
            raise ValueError("Attempted stream requires explicit intent and time.")
        if (self.disposition == "acquired") != (self.coverage is not None):
            raise ValueError("Coverage must describe acquired evidence only.")
        if not (
            self.observed_response_count
            <= self.authorized_dispatch_count
            <= self.attempt_count
            <= REQUEST_CAPS[self.stream]
        ):
            raise ValueError("Invalid source request accounting.")
        if any(not 1 <= len(s) <= 500 for s in self.limitations):
            raise ValueError("Invalid source limitation.")
        return self


class JointSourceRecord(Closed):
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    stream: Stream
    provider_source_id: str = Field(min_length=1, max_length=64)
    canonical_url: str
    attribution: str = Field(min_length=1, max_length=200)
    retrieved_at: datetime
    language: str | None
    platform: str | None
    region: str | None
    content_sha256: Digest
    synthetic: bool

    _url = field_validator("canonical_url")(safe_url)
    _utc = field_validator("retrieved_at")(utc)


class JointFact(Closed):
    fact_id: str = Field(pattern=r"^fact-[0-9a-f]{12}$")
    source_id: str = Field(pattern=r"^src-[0-9a-f]{12}$")
    stream: Stream
    kind: Literal[
        "metadata",
        "metadata_text",
        "store_text",
        "player_text",
        "critic_metric",
        "critic_entry",
        "offer",
        "steam_offer",
    ]
    section_id: JointSectionId
    locator: str = Field(min_length=1, max_length=300)
    statement: str = Field(min_length=1, max_length=4000)
    language: str | None
    polarity: Literal["positive", "negative"] | None
    model_eligible: bool

    @model_validator(mode="after")
    def source_role(self) -> Self:
        kinds = {
            "igdb": {"metadata", "metadata_text"},
            "wikidata": {"metadata", "metadata_text"},
            "steam_store": {"store_text", "steam_offer"},
            "steam_reviews": {"player_text"},
            "opencritic": {"critic_metric", "critic_entry"},
            "itad": {"offer"},
        }
        if self.kind not in kinds[self.stream]:
            raise ValueError("Fact kind differs from its source role.")
        return self


class JointClaim(Closed):
    claim_id: str = Field(pattern=r"^claim-[0-9a-f]{12}$")
    section_id: JointSectionId
    statement: str = Field(min_length=1, max_length=4000)
    fact_ids: tuple[str, ...] = Field(min_length=1, max_length=12)
    classification: Literal["observation", "quotation", "analysis_inference"]


class JointSection(Closed):
    section_id: JointSectionId
    title: str = Field(min_length=1, max_length=160)
    status: SectionStatus
    summary: str | None = Field(max_length=4000)
    limitation: str | None = Field(max_length=1000)
    claim_ids: tuple[str, ...] = Field(max_length=64)
    fact_ids: tuple[str, ...] = Field(max_length=64)
    source_ids: tuple[str, ...] = Field(max_length=9)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.status == "available":
            if (
                not self.claim_ids
                or not self.fact_ids
                or not self.source_ids
                or not self.summary
            ):
                raise ValueError("Available joint section requires evidence.")
        elif self.claim_ids or not self.limitation:
            raise ValueError("Unavailable joint section requires its limitation.")
        return self
