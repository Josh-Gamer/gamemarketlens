"""Owner-bound derived translation bytes; canonical research is never rewritten."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.models import ReportId
from game_market_intel.research_reports.report_language import (
    PRESENTATION_VERSION,
    TRANSLATION_VERSION,
    JointReportPresentation,
    ReportLanguage,
    TranslationVersion,
    translation_sources,
)
from game_market_intel.sources.itad_projection import Closed

MAX_TRANSLATION_ARTIFACT_BYTES = 1_048_576
MAX_ORIGINAL_REPORT_BYTES = 1_048_576


class TranslationBinding(Closed):
    """Private storage key; this value is not an authorization credential."""

    owner_user_id: UUID = Field(repr=False)
    report_id: ReportId
    canonical_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    language: ReportLanguage
    sources_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @classmethod
    def for_original(
        cls,
        owner: UUID,
        canonical: bytes,
        *,
        version: TranslationVersion = PRESENTATION_VERSION,
        language: ReportLanguage | None = None,
    ) -> TranslationBinding:
        if type(owner) is not UUID:
            raise ValueError("Translation requires its exact owner.")
        original = _original(canonical)
        target = (
            language if language is not None else original.descriptor.report_language
        )
        if (
            target is None
            or original.presentation is not None
            or original.reader_language is not None
        ):
            raise ValueError("Translation requires an untranslated declared original.")
        units = translation_sources(
            original.report.structured_facts,
            original.report.report_claims,
            original.critic_evidence,
            version=version,
        )
        if len(units) > 64:
            raise ValueError("Translation exceeds its reader-unit bound.")
        # Bind permission and citation ownership, without duplicating private prose.
        source_bytes = json.dumps(
            [
                {
                    "unit_id": row.unit_id,
                    "sha256": row.sha256,
                    "fact_ids": row.fact_ids,
                    "model_eligible": row.model_eligible,
                }
                for row in units
            ],
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return cls(
            owner_user_id=owner,
            report_id=original.report.report_id,
            canonical_sha256=hashlib.sha256(canonical).hexdigest(),
            language=target,
            sources_sha256=hashlib.sha256(source_bytes).hexdigest(),
        )

    def require_original(
        self,
        owner: UUID,
        canonical: bytes,
        *,
        version: TranslationVersion = PRESENTATION_VERSION,
    ) -> JointReportExport:
        if self != self.for_original(
            owner, canonical, version=version, language=self.language
        ):
            raise ValueError("Translation binding differs from the saved original.")
        return _original(canonical)


class SavedReportTranslation(Closed):
    """Immutable successful presentation, stored separately from the original."""

    version: Literal["saved-report-translation-v1"] = "saved-report-translation-v1"
    binding: TranslationBinding
    attempt_id: UUID
    completed_at: datetime
    prompt_version: Literal["joint-report-translation-v1"] = TRANSLATION_VERSION
    model: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
    policy_version: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    presentation: JointReportPresentation = Field(repr=False)

    _utc = field_validator("completed_at")(utc)

    @model_validator(mode="after")
    def same_language(self) -> Self:
        if self.presentation.language != self.binding.language:
            raise ValueError("Saved translation language differs from its binding.")
        return self

    def reader_view(self, owner: UUID, canonical: bytes) -> JointReportExport:
        """Build an ephemeral reader projection; callers retain canonical bytes."""
        original = self.binding.require_original(
            owner, canonical, version=self.presentation.version
        )
        self.presentation.validate_sources(
            translation_sources(
                original.report.structured_facts,
                original.report.report_claims,
                original.critic_evidence,
                version=self.presentation.version,
            )
        )
        raw = original.model_dump(mode="json")
        raw["presentation"] = self.presentation.model_dump(mode="json")
        if self.binding.language != original.descriptor.report_language:
            raw["reader_language"] = self.binding.language
        return JointReportExport.model_validate_json(json.dumps(raw))

    def artifact_bytes(self, *, owner: UUID, canonical: bytes) -> bytes:
        self.reader_view(owner, canonical)
        data = self.model_dump_json().encode("utf-8")
        if len(data) > MAX_TRANSLATION_ARTIFACT_BYTES:
            raise ValueError("Saved translation exceeds its artifact byte bound.")
        return data

    @classmethod
    def read_artifact(
        cls, data: bytes, *, owner: UUID, canonical: bytes
    ) -> SavedReportTranslation:
        if (
            type(data) is not bytes
            or not 0 < len(data) <= MAX_TRANSLATION_ARTIFACT_BYTES
        ):
            raise ValueError("Saved translation exceeds its artifact byte bound.")
        value = cls.model_validate_json(data)
        value.reader_view(owner, canonical)
        return value


def _original(canonical: bytes) -> JointReportExport:
    if (
        type(canonical) is not bytes
        or not 0 < len(canonical) <= MAX_ORIGINAL_REPORT_BYTES
    ):
        raise ValueError("Translation requires bounded saved canonical bytes.")
    return JointReportExport.model_validate_json(canonical)
