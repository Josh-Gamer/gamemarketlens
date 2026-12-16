"""Strict public contracts for deterministic provider-neutral identity matching."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from game_market_intel.identity.models import (
    EntityClass,
    EntityStatus,
    IdentityErrorCategory,
    NameIdentityRequest,
    normalize_bounded_text,
)
from game_market_intel.identity.name_normalization import discovery_search_name
from game_market_intel.identity.platform_release import ReleaseAssessment
from game_market_intel.identity.publisher_title_queries import publisher_title_query
from game_market_intel.identity.wikidata_models import (
    WikidataIdentityResolveRequest,
)

ProviderEntityClass = EntityClass | Literal["video game"]

MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES = 512 * 1024
MAX_PROVIDER_RECORDS = 10
MAX_MATCHES = 10
MAX_RELATIONS = 20
MAX_LIST_ITEMS = 12
MAX_REASON_ITEMS = 12

ProviderName = Literal["wikidata", "igdb"]
RuntimeReportReasonCode = Literal[
    "current_igdb_profile_report_on_primary_route",
    "current_wikidata_profile_report_on_primary_route",
    "current_igdb_wikidata_profile_report_on_primary_route",
    "identity_not_selectable",
    "runtime_report_not_supported",
]
ReportGenerationReasonCode = Literal[
    "identity_not_selectable",
    "runtime_report_not_supported",
    "explicit_generate_preflight_required",
]
ProviderTerminalState = Literal[
    "completed", "empty", "unavailable", "failed", "canceled"
]
GameLikeness = Literal["likely_game", "uncertain", "likely_non_game"]
MatchClassification = Literal[
    "strong_match", "possible_match", "single_source", "unresolved"
]
MatchPresentationGroup = Literal["primary", "secondary"]
RelationClassification = Literal["related_but_distinct", "unresolved_relation"]


class StrictGameMatchModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_default=True)


class GameIdentityMatchResolveRequest(StrictGameMatchModel):
    game_name: str
    language: str = "en"
    platform: str | None = None
    region: str | None = None
    release_or_edition: str | None = None

    @model_validator(mode="after")
    def validate_through_current_provider_contracts(
        self,
    ) -> GameIdentityMatchResolveRequest:
        igdb_request = NameIdentityRequest(
            mode="name",
            game_name=self.game_name,
            language=self.language,
            platform=self.platform,
            region=self.region,
            release_or_edition=self.release_or_edition,
        )
        wikidata_request = WikidataIdentityResolveRequest(
            game_name=self.game_name,
            language=self.language,
        )
        self.game_name = igdb_request.game_name
        self.language = wikidata_request.language
        self.platform = igdb_request.platform
        self.region = igdb_request.region
        self.release_or_edition = igdb_request.release_or_edition
        return self

    def provider_requests(
        self,
    ) -> tuple[NameIdentityRequest, WikidataIdentityResolveRequest]:
        search_name = publisher_title_query(discovery_search_name(self.game_name))
        return (
            NameIdentityRequest(
                mode="name",
                game_name=search_name,
                language=self.language,
                platform=self.platform,
                region=self.region,
                release_or_edition=self.release_or_edition,
            ),
            WikidataIdentityResolveRequest(
                game_name=search_name,
                language=self.language,
            ),
        )


def _bounded_public_text(value: Any, maximum_scalars: int = 500) -> str:
    return normalize_bounded_text(
        value,
        minimum_scalars=1,
        maximum_scalars=maximum_scalars,
        maximum_bytes=maximum_scalars * 4,
    )


class ProviderTerminalStatus(StrictGameMatchModel):
    provider: ProviderName
    status: ProviderTerminalState
    record_count: Annotated[int, Field(strict=True, ge=0, le=5)]
    warning_categories: tuple[str, ...] = Field(max_length=MAX_REASON_ITEMS)
    error_category: IdentityErrorCategory | None = None
    message: str | None = None

    @field_validator("warning_categories")
    @classmethod
    def validate_warning_categories(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("warning categories must be unique")
        return tuple(_bounded_public_text(item, 80) for item in value)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str | None) -> str | None:
        return None if value is None else _bounded_public_text(value, 300)

    @model_validator(mode="after")
    def validate_terminal_state(self) -> ProviderTerminalStatus:
        if self.status == "completed" and self.record_count == 0:
            raise ValueError("completed provider status requires records")
        if self.status != "completed" and self.record_count != 0:
            raise ValueError("only completed provider status may publish records")
        if self.status in {"completed", "empty"} and self.error_category is not None:
            raise ValueError("successful provider status cannot carry an error")
        if self.status in {"unavailable", "failed", "canceled"} and (
            self.error_category is None
        ):
            raise ValueError("non-success provider status requires an error category")
        return self


class ProviderExternalIdentifier(StrictGameMatchModel):
    source: str
    uid: str
    name: str | None = None

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        return _bounded_public_text(value, 120)

    @field_validator("uid")
    @classmethod
    def validate_uid(cls, value: str) -> str:
        return _bounded_public_text(value, 300)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        return None if value is None else _bounded_public_text(value, 300)


class ProviderNamedReference(StrictGameMatchModel):
    provider_record_id: Annotated[int, Field(strict=True, ge=1)]
    name: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _bounded_public_text(value, 300)


class ProviderRelationContext(StrictGameMatchModel):
    version_title: str | None = None
    version_parent: ProviderNamedReference | None = None
    parent_game: ProviderNamedReference | None = None

    @field_validator("version_title")
    @classmethod
    def validate_version_title(cls, value: str | None) -> str | None:
        return None if value is None else _bounded_public_text(value, 300)


class IgdbRecordProvenance(StrictGameMatchModel):
    provider: Literal["igdb"] = "igdb"
    attribution_source: Literal["IGDB"] = "IGDB"
    information_url: Literal["https://www.igdb.com/"] = "https://www.igdb.com/"
    entity_url: (
        Annotated[
            str,
            Field(
                pattern=r"^https://www\.igdb\.com/games/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?$"
            ),
        ]
        | None
    ) = None


class WikidataRecordProvenance(StrictGameMatchModel):
    provider: Literal["wikidata"] = "wikidata"
    attribution_source: Literal["Wikidata"] = "Wikidata"
    information_url: Literal["https://www.wikidata.org/"] = "https://www.wikidata.org/"
    entity_url: Annotated[
        str, Field(pattern=r"^https://www\.wikidata\.org/wiki/Q[1-9][0-9]*$")
    ]
    license: Literal["CC0"] = "CC0"
    projection_mode: Literal["discovery_only", "bounded_match_enrichment"] = (
        "discovery_only"
    )


class ProviderIdentityRecordBase(StrictGameMatchModel):
    record_id: Annotated[str, Field(pattern=r"^pir-[0-9a-f]{12}$")]
    source_candidate_id: str
    display_title: str
    aliases: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    localized_titles: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    entity_url: str | None
    description: str | None
    first_release_year: Annotated[int, Field(strict=True, ge=1970, le=9999)] | None
    developers: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    publishers: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    platforms: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    entity_class: ProviderEntityClass | None
    entity_status: EntityStatus | None
    external_identifiers: tuple[ProviderExternalIdentifier, ...] = Field(
        max_length=MAX_LIST_ITEMS
    )
    provider_relation_context: ProviderRelationContext
    provider_order: Annotated[int, Field(strict=True, ge=0, le=4)]
    game_likeness: GameLikeness
    game_likeness_reason_code: str

    @field_validator("display_title")
    @classmethod
    def validate_display_title(cls, value: str) -> str:
        return _bounded_public_text(value, 300)

    @field_validator(
        "aliases", "localized_titles", "developers", "publishers", "platforms"
    )
    @classmethod
    def validate_text_tuple(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("provider record text arrays must be unique")
        return tuple(_bounded_public_text(item, 300) for item in value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        return None if value is None else _bounded_public_text(value, 500)

    @field_validator("game_likeness_reason_code")
    @classmethod
    def validate_likeness_reason(cls, value: str) -> str:
        return _bounded_public_text(value, 80)


class IgdbProviderIdentityRecord(ProviderIdentityRecordBase):
    provider: Literal["igdb"] = "igdb"
    provider_record_id: Annotated[int, Field(strict=True, ge=1)]
    source_candidate_id: Annotated[str, Field(pattern=r"^idc-[0-9a-f]{12}$")]
    provenance: IgdbRecordProvenance
    release_assessment: ReleaseAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def validate_igdb_projection(self) -> IgdbProviderIdentityRecord:
        if (
            self.description is not None
            or self.game_likeness != "likely_game"
            or self.entity_class == "video game"
        ):
            raise ValueError("IGDB projection has fixed description and game context")
        if self.entity_url != self.provenance.entity_url:
            raise ValueError("IGDB record and provenance entity URLs must agree")
        return self


class WikidataProviderIdentityRecord(ProviderIdentityRecordBase):
    provider: Literal["wikidata"] = "wikidata"
    provider_record_id: Annotated[str, Field(pattern=r"^Q[1-9][0-9]*$")]
    source_candidate_id: Annotated[str, Field(pattern=r"^wdc-[0-9a-f]{12}$")]
    provenance: WikidataRecordProvenance
    external_identifiers: tuple[ProviderExternalIdentifier, ...] = Field(
        max_length=2 * MAX_LIST_ITEMS
    )

    @model_validator(mode="after")
    def validate_wikidata_projection(self) -> WikidataProviderIdentityRecord:
        expected_url = f"https://www.wikidata.org/wiki/{self.provider_record_id}"
        if (
            self.entity_url != expected_url
            or self.provenance.entity_url != expected_url
        ):
            raise ValueError("Wikidata record URLs must derive from the exact QID")
        always_missing = any(
            (self.localized_titles, self.developers, self.publishers, self.platforms)
        ) or any(
            value is not None
            for value in (
                self.entity_status,
                self.provider_relation_context.version_title,
                self.provider_relation_context.version_parent,
                self.provider_relation_context.parent_game,
            )
        )
        discovery_only_fields_present = self.provenance.projection_mode == (
            "discovery_only"
        ) and (
            any((self.aliases, self.external_identifiers))
            or self.first_release_year is not None
            or self.entity_class is not None
        )
        invalid_enriched_identifiers = (
            self.provenance.projection_mode == "bounded_match_enrichment"
            and any(
                identifier.source.casefold() not in {"igdb", "steam"}
                for identifier in self.external_identifiers
            )
            or any(
                sum(
                    item.source.casefold() == source
                    for item in self.external_identifiers
                )
                > MAX_LIST_ITEMS
                for source in ("igdb", "steam")
            )
        )
        invalid_enriched_class = self.provenance.projection_mode == (
            "bounded_match_enrichment"
        ) and self.entity_class not in {None, "video game"}
        if (
            always_missing
            or discovery_only_fields_present
            or invalid_enriched_identifiers
            or invalid_enriched_class
        ):
            raise ValueError(
                "Wikidata lightweight records cannot invent missing fields"
            )
        return self


ProviderIdentityRecord = Annotated[
    IgdbProviderIdentityRecord | WikidataProviderIdentityRecord,
    Field(discriminator="provider"),
]


class GameIdentityMatchCapabilities(StrictGameMatchModel):
    identity_selectable: bool
    identity_selectability_reason_code: str
    identity_selectability_explanation: str
    runtime_report_supported: bool
    runtime_report_reason_code: RuntimeReportReasonCode
    runtime_report_explanation: str
    source_coverage_available: tuple[ProviderName, ...] = Field(
        min_length=1, max_length=2
    )
    report_generation_ready: Literal[False] = False
    report_generation_reason_code: ReportGenerationReasonCode
    report_generation_explanation: str

    @field_validator(
        "identity_selectability_reason_code",
    )
    @classmethod
    def validate_reason_code(cls, value: str) -> str:
        return _bounded_public_text(value, 80)

    @field_validator(
        "identity_selectability_explanation",
        "runtime_report_explanation",
        "report_generation_explanation",
    )
    @classmethod
    def validate_explanation(cls, value: str) -> str:
        return _bounded_public_text(value, 400)

    @model_validator(mode="after")
    def validate_provider_order(self) -> GameIdentityMatchCapabilities:
        expected = tuple(
            provider
            for provider in ("wikidata", "igdb")
            if provider in self.source_coverage_available
        )
        if self.source_coverage_available != expected:
            raise ValueError("source coverage must use fixed provider order")
        expected_runtime_support = self.identity_selectable and (
            self.source_coverage_available
            in {("wikidata",), ("igdb",), ("wikidata", "igdb")}
        )
        if self.runtime_report_supported != expected_runtime_support:
            raise ValueError(
                "current report support must equal selectable shipped coverage"
            )
        runtime_pairs: dict[RuntimeReportReasonCode, str] = {
            "current_igdb_profile_report_on_primary_route": (
                "The exact-ID IGDB profile report is available after explicit "
                "IGDB-only selection on the primary Research a game route."
            ),
            "current_wikidata_profile_report_on_primary_route": (
                "The exact-QID Wikidata profile report is available after explicit "
                "Wikidata-only selection on the primary Research a game route."
            ),
            "current_igdb_wikidata_profile_report_on_primary_route": (
                "The combined exact-ID IGDB and exact-QID Wikidata profile report "
                "is available after explicit combined selection on the primary "
                "Research a game route."
            ),
            "identity_not_selectable": (
                "This identity is not selectable, so no report route is available."
            ),
            "runtime_report_not_supported": (
                "No shipped report operation supports this selected source combination."
            ),
        }
        expected_runtime_code: RuntimeReportReasonCode
        if not self.identity_selectable:
            expected_runtime_code = "identity_not_selectable"
        elif not self.runtime_report_supported:
            expected_runtime_code = "runtime_report_not_supported"
        elif self.source_coverage_available == ("igdb",):
            expected_runtime_code = "current_igdb_profile_report_on_primary_route"
        elif self.source_coverage_available == ("wikidata",):
            expected_runtime_code = "current_wikidata_profile_report_on_primary_route"
        else:
            expected_runtime_code = (
                "current_igdb_wikidata_profile_report_on_primary_route"
            )
        if (
            self.runtime_report_reason_code != expected_runtime_code
            or self.runtime_report_explanation != runtime_pairs[expected_runtime_code]
        ):
            raise ValueError("runtime report reason pair is invalid")
        generation_pairs: dict[ReportGenerationReasonCode, str] = {
            "identity_not_selectable": (
                "This identity is not selectable, so report generation is unavailable."
            ),
            "runtime_report_not_supported": (
                "No shipped report operation supports this selected source combination."
            ),
            "explicit_generate_preflight_required": (
                "An explicit Generate action must complete current provider, "
                "source, identity, guard, and binding preflight before report "
                "publication."
            ),
        }
        expected_generation_code: ReportGenerationReasonCode = (
            "identity_not_selectable"
            if not self.identity_selectable
            else "explicit_generate_preflight_required"
            if self.runtime_report_supported
            else "runtime_report_not_supported"
        )
        if (
            self.report_generation_reason_code != expected_generation_code
            or self.report_generation_explanation
            != generation_pairs[expected_generation_code]
        ):
            raise ValueError("report generation reason pair is invalid")
        return self


class GameIdentityMatch(StrictGameMatchModel):
    match_id: Annotated[str, Field(pattern=r"^gim-[0-9a-f]{12}$")]
    display_title: str
    match_classification: MatchClassification
    presentation_group: MatchPresentationGroup
    member_record_ids: tuple[
        Annotated[str, Field(pattern=r"^pir-[0-9a-f]{12}$")], ...
    ] = Field(min_length=1, max_length=2)
    game_likeness: GameLikeness
    match_reason_codes: tuple[str, ...] = Field(max_length=MAX_REASON_ITEMS)
    match_explanations: tuple[str, ...] = Field(max_length=MAX_REASON_ITEMS)
    ambiguity_reason_codes: tuple[str, ...] = Field(max_length=MAX_REASON_ITEMS)
    ambiguity_notes: tuple[str, ...] = Field(max_length=MAX_REASON_ITEMS)
    hard_conflict_reason_codes: tuple[str, ...] = Field(max_length=MAX_REASON_ITEMS)
    relation_notes: tuple[str, ...] = Field(max_length=MAX_REASON_ITEMS)
    capabilities: GameIdentityMatchCapabilities

    @field_validator("display_title")
    @classmethod
    def validate_display_title(cls, value: str) -> str:
        return _bounded_public_text(value, 300)

    @field_validator(
        "match_reason_codes",
        "ambiguity_reason_codes",
        "hard_conflict_reason_codes",
    )
    @classmethod
    def validate_codes(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("match reason codes must be unique")
        return tuple(_bounded_public_text(item, 80) for item in value)

    @field_validator("match_explanations", "ambiguity_notes", "relation_notes")
    @classmethod
    def validate_notes(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(_bounded_public_text(item, 400) for item in value)

    @model_validator(mode="after")
    def validate_classification(self) -> GameIdentityMatch:
        member_count = len(self.member_record_ids)
        if self.match_classification in {"strong_match", "possible_match"}:
            if member_count != 2:
                raise ValueError("cross-provider match must have two members")
        elif member_count != 1:
            raise ValueError("single-source and unresolved matches have one member")
        expected_selectable = (
            self.match_classification != "unresolved"
            and self.game_likeness == "likely_game"
        )
        if self.capabilities.identity_selectable != expected_selectable:
            raise ValueError(
                "identity selectability must match classification and game context"
            )
        if self.presentation_group == "primary" and not expected_selectable:
            raise ValueError("primary matches must be selectable")
        if self.presentation_group == "secondary" and expected_selectable:
            raise ValueError("secondary matches must not be selectable")
        if (
            self.match_classification == "unresolved"
            and self.capabilities.identity_selectable
        ):
            raise ValueError("unresolved matches cannot be selected")
        return self


class GameIdentityMatchRelation(StrictGameMatchModel):
    source_match_id: Annotated[str, Field(pattern=r"^gim-[0-9a-f]{12}$")]
    target_match_id: Annotated[str, Field(pattern=r"^gim-[0-9a-f]{12}$")]
    relation_classification: RelationClassification
    reason_codes: tuple[str, ...] = Field(min_length=1, max_length=MAX_REASON_ITEMS)
    explanation: str

    @field_validator("reason_codes")
    @classmethod
    def validate_reason_codes(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("relation reasons must be unique")
        return tuple(_bounded_public_text(item, 80) for item in value)

    @field_validator("explanation")
    @classmethod
    def validate_explanation(cls, value: str) -> str:
        return _bounded_public_text(value, 400)

    @model_validator(mode="after")
    def validate_not_self(self) -> GameIdentityMatchRelation:
        if self.source_match_id == self.target_match_id:
            raise ValueError("self relations are not allowed")
        return self


class GameIdentityMatchMetadata(StrictGameMatchModel):
    aggregation_mode: Literal["deterministic_only"] = "deterministic_only"
    agent_call_count: Literal[0] = 0
    report_request_count: Literal[0] = 0
    report_generated: Literal[False] = False
    evidence_created: Literal[False] = False
    raw_provider_payload_retained: Literal[False] = False
    persistence: Literal["none"] = "none"
    provider_order: tuple[Literal["wikidata"], Literal["igdb"]] = (
        "wikidata",
        "igdb",
    )


class GameIdentityMatchResolveData(StrictGameMatchModel):
    operation: Literal["game_identity_match_resolve"] = "game_identity_match_resolve"
    request_mode: Literal["name"] = "name"
    aggregation_revision: Annotated[str, Field(pattern=r"^agr-[0-9a-f]{12}$")]
    requested_name: str
    requested_language: str
    provider_statuses: tuple[ProviderTerminalStatus, ProviderTerminalStatus]
    provider_records: tuple[ProviderIdentityRecord, ...] = Field(
        max_length=MAX_PROVIDER_RECORDS
    )
    matches: tuple[GameIdentityMatch, ...] = Field(max_length=MAX_MATCHES)
    relations: tuple[GameIdentityMatchRelation, ...] = Field(max_length=MAX_RELATIONS)
    metadata: GameIdentityMatchMetadata = Field(
        default_factory=GameIdentityMatchMetadata
    )

    @field_validator("requested_name")
    @classmethod
    def validate_requested_name(cls, value: str) -> str:
        return _bounded_public_text(value, 120)

    @field_validator("requested_language")
    @classmethod
    def validate_requested_language(cls, value: str) -> str:
        request = WikidataIdentityResolveRequest(game_name="x", language=value)
        return request.language

    @model_validator(mode="after")
    def validate_record_preservation(self) -> GameIdentityMatchResolveData:
        if tuple(status.provider for status in self.provider_statuses) != (
            "wikidata",
            "igdb",
        ):
            raise ValueError("provider statuses must use fixed order")
        record_ids = [record.record_id for record in self.provider_records]
        if len(record_ids) != len(set(record_ids)):
            raise ValueError("record IDs must be unique")
        native_ids = [
            (record.provider, record.provider_record_id)
            for record in self.provider_records
        ]
        if len(native_ids) != len(set(native_ids)):
            raise ValueError("provider-native IDs must be unique within providers")
        expected_record_order = sorted(
            self.provider_records,
            key=lambda record: (
                0 if record.provider == "wikidata" else 1,
                record.provider_order,
                record.record_id,
            ),
        )
        if list(self.provider_records) != expected_record_order:
            raise ValueError("provider records must use deterministic provider order")
        for status in self.provider_statuses:
            actual = sum(
                record.provider == status.provider for record in self.provider_records
            )
            if actual != status.record_count:
                raise ValueError("provider status record count must match records")
        match_ids = [match.match_id for match in self.matches]
        if len(match_ids) != len(set(match_ids)):
            raise ValueError("match IDs must be unique")
        references = [
            record_id for match in self.matches for record_id in match.member_record_ids
        ]
        if sorted(references) != sorted(record_ids):
            raise ValueError("every provider record must appear in exactly one match")
        record_by_id = {record.record_id: record for record in self.provider_records}
        for match in self.matches:
            members = [record_by_id[record_id] for record_id in match.member_record_ids]
            if len(members) == 2 and members[0].provider == members[1].provider:
                raise ValueError("two-member matches require distinct providers")
            providers = tuple(
                provider
                for provider in ("wikidata", "igdb")
                if any(member.provider == provider for member in members)
            )
            if match.capabilities.source_coverage_available != providers:
                raise ValueError("capability coverage must match exact members")
            if (
                match.game_likeness == "likely_non_game"
                and match.capabilities.identity_selectable
            ):
                raise ValueError("likely non-game matches cannot be selected")
            if (
                match.match_classification == "single_source"
                and members[0].provider == "wikidata"
                and members[0].game_likeness == "uncertain"
                and match.capabilities.identity_selectable
            ):
                raise ValueError("uncertain Wikidata-only matches cannot be selected")
        relation_keys: set[tuple[str, str, str]] = set()
        match_id_set = set(match_ids)
        for relation in self.relations:
            if (
                relation.source_match_id not in match_id_set
                or relation.target_match_id not in match_id_set
            ):
                raise ValueError("relations must resolve to published matches")
            key = (
                relation.source_match_id,
                relation.target_match_id,
                relation.relation_classification,
            )
            if key in relation_keys:
                raise ValueError("duplicate relations are not allowed")
            relation_keys.add(key)
        return self
