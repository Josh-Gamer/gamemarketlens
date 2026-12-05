"""Immutable, cited reader wording derived from an owned saved report."""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .joint_contract import JOINT_SECTIONS
from .joint_report import JointReportExport
from .quality_pair.content import Closed
from .report_language import ReportLanguage

type Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
type FactId = Annotated[str, Field(pattern=r"^fact-[a-f0-9]{12}$")]
type Wording = Annotated[str, Field(min_length=1, max_length=12000)]


FINDING_DETAILS = {
    "rationale": ("Rationale", "依据", "依據"),
    "limitations": ("Limitations", "局限", "限制"),
    "condition": ("Conditions", "适用条件", "適用條件"),
    "validation_metric": ("Measure to check", "验证指标", "驗證指標"),
    "stop_condition": ("When to stop", "停止条件", "停止條件"),
    "priority": ("Priority", "优先级", "優先順序"),
}


class ReviewedParagraph(Closed):
    unit_id: str = Field(pattern=r"^(claim-[a-f0-9]{12}|f-[a-z0-9-]{1,70})$")
    section: str
    text: Wording
    rationale: Wording | None = None
    limitations: Wording | None = None
    condition: Wording | None = None
    validation_metric: Wording | None = None
    stop_condition: Wording | None = None
    priority: Wording | None = None
    credit: str = Field(max_length=300)
    supporting: tuple[FactId, ...] = Field(min_length=1, max_length=32)
    opposing: tuple[FactId, ...] = Field(max_length=32)

    @model_validator(mode="after")
    def valid_location(self) -> ReviewedParagraph:
        references = self.supporting + self.opposing
        if self.section not in JOINT_SECTIONS or len(references) != len(
            set(references)
        ):
            raise ValueError("Invalid reviewed paragraph location or evidence.")
        return self


class ReviewedReading(Closed):
    version: Literal["reviewed-reading-v1"]
    language: ReportLanguage
    original_sha256: Digest
    edition_sha256: Digest
    review_sha256: Digest
    paragraphs: tuple[ReviewedParagraph, ...] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def unique_units(self) -> ReviewedReading:
        if len({p.unit_id for p in self.paragraphs}) != len(self.paragraphs):
            raise ValueError("Repeated reviewed paragraph.")
        return self

    def check_original(
        self, canonical: bytes, language: ReportLanguage, *, now: datetime
    ) -> None:
        if (
            self.language != language
            or sha256(canonical).hexdigest() != self.original_sha256
        ):
            raise ValueError("Reviewed reading differs from the requested original.")
        original = JointReportExport.model_validate_json(canonical, strict=True)
        uses = original.descriptor.scope.use_versions
        if any(
            not (u.storage and u.display and u.export)
            or u.retention_until is not None
            and u.retention_until <= now
            for u in uses
        ):
            raise ValueError("The saved source terms no longer allow this reading.")
        facts = {f.fact_id for f in original.report.structured_facts}
        claims = {c.claim_id: c for c in original.report.report_claims}
        for row in self.paragraphs:
            refs = row.supporting + row.opposing
            if not facts.issuperset(refs):
                raise ValueError(
                    "Reviewed paragraph has unavailable original evidence."
                )
            if row.unit_id.startswith("claim-") and (
                row.unit_id not in claims or refs != claims[row.unit_id].fact_ids
            ):
                raise ValueError("Reviewed paragraph cites a different original claim.")
