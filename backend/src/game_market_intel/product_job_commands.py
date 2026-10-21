"""Private, bounded queue input after existing owner and identity validation.

These are storage commands, not public request models or authorization proofs.
Decode checks integrity and shape; the worker must recheck all live guards.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.product_jobs import JobRecord
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.joint_access import SteamAccessDecision
from game_market_intel.research_reports.joint_contract import (
    JointDescriptor,
    JointIdentityManifest,
    digest,
)
from game_market_intel.research_reports.models import ReportId
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.steam_purchase_evidence import (
    SteamPurchaseTextLimit,
)
from game_market_intel.research_reports.steam_supplement import SteamSupplement
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.research_reports.translation_revision import TranslationMode
from game_market_intel.services.joint_steam_supplement import PreparedSteamSupplement
from game_market_intel.sources.steam_purchase import SteamPurchaseCatalog
from game_market_intel.sources.steam_store_html import (
    STEAM_STORE_PROJECTION_SCHEMA,
    SteamStoreProductPageProjectionV1,
    SteamStoreProjectionLimitationEvent,
    validate_steam_store_canonical_url,
)

COMMAND_BYTES = 32 * 1024
STEAM_PROJECTION_BYTES = 256 * 1024


class QueuedSteamProjection(JobRecord):
    """Only parser output; no capsule, pairing token, headers or HTML field."""

    provenance: SteamSupplement = Field(repr=False)
    validated_title: str = Field(min_length=1, max_length=180, repr=False)
    canonical_source_url: str = Field(min_length=1, max_length=500, repr=False)
    observed_language: str = Field(min_length=2, max_length=35)
    short_description: str = Field(min_length=1, max_length=500, repr=False)
    about_text: str = Field(min_length=1, max_length=3500, repr=False)
    text_limits: tuple[SteamPurchaseTextLimit, ...] = Field(max_length=2, repr=False)
    purchase_options: SteamPurchaseCatalog | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def exact_projection(self) -> Self:
        require_utc(self.provenance.received_at)
        if self.observed_language.split("-", 1)[0].lower() != "en":
            raise ValueError("Queued Steam projection has an unsupported language.")
        validate_steam_store_canonical_url(
            self.canonical_source_url, self.provenance.steam_app_id
        )
        if self.validated_title != self.validated_title.strip() or any(
            ord(char) < 32 or ord(char) == 127 for char in self.validated_title
        ):
            raise ValueError("Queued Steam title is invalid.")
        seen: set[str] = set()
        for event in self.text_limits:
            content = getattr(self, event.field)
            ceiling = 500 if event.field == "short_description" else 3500
            if (
                event.field in seen
                or event.maximum_scalars != ceiling
                or event.maximum_bytes != ceiling * 4
                or event.represented_scalars != len(content)
                or event.represented_bytes != len(content.encode("utf-8"))
                or event.available_scalars < event.represented_scalars
                or event.available_bytes < event.represented_bytes
                or (
                    event.available_scalars <= event.maximum_scalars
                    and event.available_bytes <= event.maximum_bytes
                )
            ):
                raise ValueError("Queued Steam limitation differs from its text.")
            seen.add(event.field)
        catalog = self.purchase_options
        if catalog is not None and (
            catalog.base_app_id != self.provenance.steam_app_id
            or catalog.observed_at != self.provenance.received_at
        ):
            raise ValueError("Queued Steam purchase observation differs.")
        projection = self.prepared().projection
        projection.canonical_content_text()
        if digest(projection.canonical_dict()) != self.provenance.content_sha256:
            raise ValueError("Queued Steam projection integrity differs.")
        return self

    @classmethod
    def from_prepared(cls, value: PreparedSteamSupplement) -> Self:
        projection = value.projection
        if (
            projection.schema_version != STEAM_STORE_PROJECTION_SCHEMA
            or projection.steam_app_id != value.provenance.steam_app_id
            or projection.retrieved_at != value.provenance.received_at
        ):
            raise ValueError("Prepared Steam projection binding differs.")
        return cls(
            provenance=value.provenance,
            validated_title=projection.validated_title,
            canonical_source_url=projection.canonical_source_url,
            observed_language=projection.observed_language,
            short_description=projection.short_description,
            about_text=projection.about_text,
            text_limits=tuple(
                SteamPurchaseTextLimit.model_validate(row.canonical_dict())
                for row in projection.projection_limitation_events
            ),
            purchase_options=projection.purchase_options,
        )

    def prepared(self) -> PreparedSteamSupplement:
        return PreparedSteamSupplement(
            self.provenance,
            SteamStoreProductPageProjectionV1(
                schema_version=STEAM_STORE_PROJECTION_SCHEMA,
                steam_app_id=self.provenance.steam_app_id,
                validated_title=self.validated_title,
                canonical_source_url=self.canonical_source_url,
                observed_language=self.observed_language,
                short_description=self.short_description,
                about_text=self.about_text,
                projection_limitation_events=tuple(
                    SteamStoreProjectionLimitationEvent(**row.model_dump())
                    for row in self.text_limits
                ),
                retrieved_at=self.provenance.received_at,
                purchase_options=self.purchase_options,
            ),
        )


class QueuedReportParent(JobRecord):
    report_id: ReportId
    original_sha256: Hash = Field(repr=False)


class ReportJobCommand(JobRecord):
    kind: Literal["report"] = "report"
    identity: JointIdentityManifest = Field(repr=False)
    report_language: ReportLanguage | None
    parent: QueuedReportParent | None = None
    steam_access_decision: SteamAccessDecision | None = None
    steam_projection_sha256: Hash | None = Field(default=None, repr=False)


class TranslationJobCommand(JobRecord):
    kind: Literal["translation"] = "translation"
    report_id: ReportId
    original_sha256: Hash = Field(repr=False)
    language: ReportLanguage
    mode: TranslationMode | None = None
    prior_attempt: UUID | None = None


class StrategyJobCommand(JobRecord):
    kind: Literal["strategy"] = "strategy"
    request: StrategyRequest | CompetitionRequest = Field(repr=False)
    prior_attempt: UUID | None = None


type ProductJobCommand = Annotated[
    ReportJobCommand | TranslationJobCommand | StrategyJobCommand,
    Field(discriminator="kind"),
]


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


class StoredProductCommand(JobRecord):
    """Immutable envelope; clearing it is the terminal transaction's duty."""

    version: Literal["product-command-v1"] = "product-command-v1"
    command: ProductJobCommand = Field(repr=False)
    steam_projection: QueuedSteamProjection | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def bounded_input(self) -> Self:
        if len(canonical_json(self.command.model_dump(mode="json"))) > COMMAND_BYTES:
            raise ValueError("Normalized product command is too large.")
        projection = self.steam_projection
        if projection is not None:
            if (
                not isinstance(self.command, ReportJobCommand)
                or self.command.parent is not None
                or self.command.steam_access_decision is not None
                or self.command.steam_projection_sha256
                != digest(projection.model_dump(mode="json"))
                or len(canonical_json(projection.model_dump(mode="json")))
                > STEAM_PROJECTION_BYTES
            ):
                raise ValueError("Queued Steam input differs from its command.")
            JointDescriptor(
                scope=self.command.identity.scope,
                report_language=self.command.report_language,
                steam_supplement=projection.provenance,
            )
        elif isinstance(self.command, ReportJobCommand) and (
            self.command.steam_projection_sha256 is not None
        ):
            raise ValueError("Queued Steam input is missing.")
        return self

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.encoded()).hexdigest()

    def encoded(self) -> bytes:
        return canonical_json(self.model_dump(mode="json"))

    @classmethod
    def decode(cls, content: bytes, expected_sha256: str) -> Self:
        # Bound before JSON parsing; errors never include persisted private text.
        if (
            len(content) > COMMAND_BYTES + STEAM_PROJECTION_BYTES + 1024
            or hashlib.sha256(content).hexdigest() != expected_sha256
        ):
            raise ValueError("Stored product input is unavailable.")
        try:
            value = cls.model_validate_json(content)
            # One canonical representation also rejects duplicate JSON keys.
            if value.encoded() != content:
                raise ValueError
            return value
        except (ValueError, UnicodeError, RecursionError):
            raise ValueError("Stored product input is unavailable.") from None

    def require_identity_current(self, now: datetime) -> None:
        require_utc(now)
        if isinstance(self.command, ReportJobCommand):
            self.command.identity.require_current(now)
