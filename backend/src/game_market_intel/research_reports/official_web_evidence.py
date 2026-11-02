"""Retained official-page excerpts, independent of discovery and runtime authority."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_evidence import Identity
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    StrategyEvidence,
    fingerprint,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_projection import (
    WebExtractedPage,
    WebExtractSnapshot,
)
from game_market_intel.sources.official_web_request import (
    WEB_EXTRACT_BYTES,
    OfficialWebExtract,
)


class OfficialWebExcerptUse(Closed):
    version: Literal["official-web-excerpt-use-v1"] = "official-web-excerpt-use-v1"
    owner_user_id: Identity
    product_request_id: Identity
    request_sha256: Hash
    binding_sha256: Hash
    collection_sha256: Hash
    page_sha256: Hash
    authorization_reference: str = Field(min_length=1, max_length=160)
    storage: Literal[True]
    model_text: bool
    display: bool
    export: bool
    synthetic: bool
    custody: Literal["report_manual_deletion", "external_deadline"]
    retention_until: datetime | None

    @field_validator("retention_until")
    @classmethod
    def retention_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def exact_custody(self) -> Self:
        if (self.retention_until is None) != (self.custody == "report_manual_deletion"):
            raise ValueError("Web custody needs its explicit retention basis.")
        return self


class RetainedOfficialWebExcerpt(Closed):
    version: Literal["retained-official-web-excerpt-v1"] = (
        "retained-official-web-excerpt-v1"
    )
    request: OfficialWebExtract
    page: WebExtractedPage
    use: OfficialWebExcerptUse
    retrieved_at: datetime
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=WEB_EXTRACT_BYTES)
    capture_extent: Literal["provider_extracted_excerpt"] = "provider_extracted_excerpt"
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def exact_page(self) -> Self:
        if (
            self.page.status != "extracted"
            or self.page.candidate not in self.request.pages
            or self.use.request_sha256 != self.request.sha256
            or self.use.page_sha256 != fingerprint(self.page.model_dump(mode="json"))
            or (
                self.use.retention_until is not None
                and self.use.retention_until <= self.retrieved_at
            )
        ):
            raise ValueError("Web excerpt differs from retained page custody.")
        return self

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))

    @property
    def publication_id(self) -> str:
        return (
            "web-"
            + fingerprint(
                [self.request.search.scope.subject_id, self.page.candidate.url]
            )[:24]
        )

    @property
    def evidence_id(self) -> str:
        return "e-web-" + self.sha256[:24]

    def require_retained(self, owner_user_id: str, now: datetime) -> None:
        utc(now)
        if (
            self.use.owner_user_id != owner_user_id
            or now < self.retrieved_at
            or (
                self.use.retention_until is not None and now >= self.use.retention_until
            )
        ):
            raise ValueError("Owned web excerpt retention is unavailable.")

    def evidence(self, owner_user_id: str, now: datetime) -> StrategyEvidence:
        self.require_retained(owner_user_id, now)
        assert self.page.excerpt is not None and self.page.excerpt_sha256 is not None
        host = urlsplit(self.page.candidate.url).hostname
        assert host is not None
        subject = self.request.search.scope.subject_id
        return StrategyEvidence(
            evidence_id=self.evidence_id,
            subject_id=subject,
            source_id="s-web-" + fingerprint([subject, host])[:24],
            source_url=self.page.candidate.url,
            attribution=host,
            original_fact_id="web-page-" + str(self.page.candidate.ordinal),
            locator=f"/pages/{self.page.candidate.ordinal}/excerpt",
            section="recent_developments",
            statement=self.page.excerpt,
            observed_at=self.retrieved_at,
            time_basis="retrieved_snapshot",
            retrieved_at=self.retrieved_at,
            original_sha256=self.sha256,
            content_sha256=self.page.excerpt_sha256,
            nature="testimony",
            reading_extent="bounded_excerpt",
            model_allowed=self.use.model_text,
            web_allowed=self.use.display,
            pdf_allowed=self.use.export,
        )


def retained_official_web_excerpts(
    value: OfficialWebCollectionRecord, *, now: datetime
) -> tuple[RetainedOfficialWebExcerpt, ...]:
    """Derive exact acquired pages; not model admission, settlement or event review.

    The caller must independently capture and recapture the journal through owned
    storage. Unknown supplier costs remain unknown. Execution expiry does not
    expire retained content; current account access and revocation are separate.
    """
    utc(now)
    journal = OfficialWebCollectionRecord.model_validate_json(value.model_dump_json())
    snapshot = journal.snapshot
    binding = journal.binding
    if (
        journal.state != "finished"
        or journal.updated_at > now
        or not isinstance(binding.request, OfficialWebExtract)
        or not isinstance(snapshot, WebExtractSnapshot)
        or snapshot.request != binding.request
    ):
        raise ValueError("Saved web extraction is not available.")
    grants = {row.url: row.permission for row in binding.page_permissions}
    retained = []
    for page in snapshot.pages:
        if page.status != "extracted":
            continue
        permission = grants[page.candidate.url]
        use = OfficialWebExcerptUse(
            owner_user_id=str(binding.owner_user_id),
            product_request_id=str(binding.attempt_id),
            request_sha256=binding.request.sha256,
            binding_sha256=binding.sha256,
            collection_sha256=fingerprint(
                [binding.sha256, snapshot.model_dump(mode="json")]
            ),
            page_sha256=fingerprint(page.model_dump(mode="json")),
            authorization_reference=permission.authorization_reference,
            storage=True,
            model_text=permission.model_text,
            display=permission.display,
            export=permission.export,
            synthetic=permission.synthetic,
            custody="report_manual_deletion"
            if permission.retention_until is None
            else "external_deadline",
            retention_until=permission.retention_until,
        )
        if not permission.storage:
            raise ValueError("Retained page lacks storage permission.")
        record = RetainedOfficialWebExcerpt(
            request=binding.request,
            page=page,
            use=use,
            retrieved_at=snapshot.retrieved_at,
            response_sha256=snapshot.response_sha256,
            response_bytes=snapshot.response_bytes,
        )
        record.require_retained(str(binding.owner_user_id), now)
        retained.append(record)
    return tuple(retained)
