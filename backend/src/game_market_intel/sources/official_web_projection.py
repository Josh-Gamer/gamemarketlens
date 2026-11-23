"""Lossless identities and bounded excerpts; provider text is untrusted data.

Search answers/snippets, scores and inferred dates are deliberately not evidence.
Extraction returns provider-extracted text, not a retained original page. Reading
eligibility still requires exact subject attribution and independent use rights.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal, Self, cast

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_prices import bounded_json
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_request import (
    WEB_EXCERPT_CHARACTERS,
    WEB_EXTRACT_BYTES,
    WEB_RECEIVED_CHARACTERS,
    WEB_SEARCH_BYTES,
    WEB_SEARCH_RESULTS,
    OfficialWebExtract,
    OfficialWebSearch,
    WebCandidate,
    web_text,
    web_url,
)


class OfficialWebInvalid(ValueError):
    def __init__(self) -> None:
        super().__init__("Invalid bounded official web response.")


class WebUsage(Closed):
    status: Literal["reported", "not_reported", "invalid"]
    reported_credits: Decimal | None = Field(ge=0, le=1000)
    # Retain a known excessive numeric claim even when it exceeds field precision.
    exceeds_credit_bound: Literal[True] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    # Aggregated credit accounting and monetary settlement are separate.
    cost_settled: Literal[False] = False

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (self.status == "reported") != (self.reported_credits is not None) or (
            self.exceeds_credit_bound and self.status != "invalid"
        ):
            raise OfficialWebInvalid()
        return self


class WebDiscoveryOmission(Closed):
    ordinal: int = Field(ge=0, lt=WEB_SEARCH_RESULTS)
    reason: Literal["invalid_candidate", "outside_hosts", "duplicate_url"]


class WebSearchSnapshot(Closed):
    request: OfficialWebSearch
    retrieved_at: datetime
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=WEB_SEARCH_BYTES)
    usage: WebUsage
    candidates: tuple[WebCandidate, ...] = Field(max_length=WEB_SEARCH_RESULTS)
    omissions: tuple[WebDiscoveryOmission, ...] = Field(max_length=WEB_SEARCH_RESULTS)
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def bounded(self) -> Self:
        ordinals = [p.ordinal for p in self.candidates]
        ordinals.extend(p.ordinal for p in self.omissions)
        if sorted(ordinals) != list(range(len(ordinals))) or len(
            {p.url for p in self.candidates}
        ) != len(self.candidates):
            raise OfficialWebInvalid()
        for candidate in self.candidates:
            web_url(candidate.url, self.request.scope.official_hosts)
        return self

    def extraction(self, ordinals: tuple[int, ...]) -> OfficialWebExtract:
        """Selection is explicit and bound to actual candidates, not new URLs."""
        by_ordinal = {page.ordinal: page for page in self.candidates}
        if not ordinals or any(
            type(i) is not int or i not in by_ordinal for i in ordinals
        ):
            raise OfficialWebInvalid()
        return OfficialWebExtract(
            search=self.request,
            search_response_sha256=self.response_sha256,
            pages=tuple(by_ordinal[i] for i in ordinals),
        )


class WebExtractedPage(Closed):
    candidate: WebCandidate
    status: Literal[
        "extracted",
        "not_returned",
        "provider_failed",
        "invalid_content",
        "conflicting_response",
    ]
    excerpt: str | None = Field(
        default=None, min_length=1, max_length=WEB_EXCERPT_CHARACTERS
    )
    excerpt_sha256: Hash | None = None
    received_content_sha256: Hash | None = None
    received_characters: int | None = Field(
        default=None, gt=0, le=WEB_RECEIVED_CHARACTERS
    )
    locally_truncated: bool = False
    capture_extent: Literal["provider_extracted_excerpt"] = "provider_extracted_excerpt"
    # A URL, discovery title or nonempty excerpt alone cannot establish these.
    subject_relevance: Literal["unreviewed"] = "unreviewed"
    publisher_authorship: Literal["unverified"] = "unverified"
    published_at: None = None

    @model_validator(mode="after")
    def exact_extent(self) -> Self:
        if self.status != "extracted":
            if (
                any(
                    v is not None
                    for v in (
                        self.excerpt,
                        self.excerpt_sha256,
                        self.received_content_sha256,
                        self.received_characters,
                    )
                )
                or self.locally_truncated
            ):
                raise OfficialWebInvalid()
            return self
        if (
            self.excerpt is None
            or self.received_characters is None
            or self.received_content_sha256 is None
        ):
            raise OfficialWebInvalid()
        web_text(self.excerpt, WEB_EXCERPT_CHARACTERS)
        expected = hashlib.sha256(self.excerpt.encode("utf-8")).hexdigest()
        if (
            self.excerpt_sha256 != expected
            or len(self.excerpt)
            != min(self.received_characters, WEB_EXCERPT_CHARACTERS)
            or self.locally_truncated != (self.received_characters > len(self.excerpt))
            or (not self.locally_truncated and self.received_content_sha256 != expected)
        ):
            raise OfficialWebInvalid()
        return self


class WebExtractSnapshot(Closed):
    request: OfficialWebExtract
    retrieved_at: datetime
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=WEB_EXTRACT_BYTES)
    usage: WebUsage
    pages: tuple[WebExtractedPage, ...] = Field(min_length=1, max_length=3)
    unbound_rows: int = Field(ge=0, le=6)
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def exact_pages(self) -> Self:
        if tuple(row.candidate for row in self.pages) != self.request.pages:
            raise OfficialWebInvalid()
        return self


def _web_decimal(token: str) -> Decimal:
    # Supplier relevance scores and timing fields can have full double precision.
    # They are discarded during projection. Credits have their own field bounds.
    if len(token) > 32:
        raise OfficialWebInvalid()
    try:
        number = Decimal(token)
    except InvalidOperation:
        raise OfficialWebInvalid() from None
    if not number.is_finite() or number.copy_abs() > Decimal("1e20"):
        raise OfficialWebInvalid()
    if not -324 <= int(number.as_tuple().exponent) <= 20:
        raise OfficialWebInvalid()
    return number


def _payload(body: bytes, maximum: int) -> dict[str, object]:
    """Decode bounded supplier JSON independently of price precision."""
    try:
        if type(body) is not bytes or not 0 < len(body) <= maximum:
            raise OfficialWebInvalid()
        value: object = bounded_json(
            body,
            decimal_parser=_web_decimal,
            maximum_items=32,
            maximum_nodes=2048,
            maximum_string_characters=262_144,
            # Only oversized extracted bodies are page-local. Metadata and other
            # fields still use the strict envelope decoder.
            discard_oversized_row_text=("results", "raw_content")
            if maximum == WEB_EXTRACT_BYTES
            else None,
        )
        if type(value) is not dict:
            raise OfficialWebInvalid()
        return cast(dict[str, object], value)
    except (ValueError, UnicodeError):
        raise OfficialWebInvalid() from None


def _rows(payload: dict[str, object], name: str, maximum: int) -> list[object]:
    value = payload.get(name)
    if type(value) is not list or len(value) > maximum:
        raise OfficialWebInvalid()
    return cast(list[object], value)


def _usage(payload: dict[str, object]) -> WebUsage:
    if "usage" not in payload:
        return WebUsage(status="not_reported", reported_credits=None)
    usage = payload["usage"]
    value = usage.get("credits") if type(usage) is dict else None
    if type(value) in (int, Decimal):
        credit = Decimal(cast(int | Decimal, value))
        if (
            credit.is_finite()
            and 0 <= credit <= 1000
            and int(credit.as_tuple().exponent) >= -12
        ):
            return WebUsage(status="reported", reported_credits=credit)
        if credit.is_finite() and credit > 1:
            return WebUsage(
                status="invalid", reported_credits=None, exceeds_credit_bound=True
            )
    return WebUsage(status="invalid", reported_credits=None)


def project_web_search(
    body: bytes, request: OfficialWebSearch, retrieved_at: datetime
) -> WebSearchSnapshot:
    payload = _payload(body, WEB_SEARCH_BYTES)
    # Tavily can omit the ASCII phrase delimiters in its echoed query. Accept
    # only that exact representation of our bound request, never a rewritten
    # title, keyword set or general punctuation/whitespace normalization.
    if payload.get("query") not in (request.query, request.query.replace('"', "")):
        raise OfficialWebInvalid()
    candidates: list[WebCandidate] = []
    omissions: list[WebDiscoveryOmission] = []
    seen: set[str] = set()
    for ordinal, row in enumerate(_rows(payload, "results", WEB_SEARCH_RESULTS)):
        try:
            if type(row) is not dict:
                raise OfficialWebInvalid()
            candidate = WebCandidate(
                ordinal=ordinal,
                title=web_text(row.get("title"), 500),
                url=web_text(row.get("url"), 2048),
            )
        except ValueError:
            omissions.append(
                WebDiscoveryOmission(ordinal=ordinal, reason="invalid_candidate")
            )
            continue
        try:
            web_url(candidate.url, request.scope.official_hosts)
        except ValueError:
            omissions.append(
                WebDiscoveryOmission(ordinal=ordinal, reason="outside_hosts")
            )
            continue
        if candidate.url in seen:
            omissions.append(
                WebDiscoveryOmission(ordinal=ordinal, reason="duplicate_url")
            )
        else:
            candidates.append(candidate)
            seen.add(candidate.url)
    return WebSearchSnapshot(
        request=request,
        retrieved_at=retrieved_at,
        response_sha256=hashlib.sha256(body).hexdigest(),
        response_bytes=len(body),
        usage=_usage(payload),
        candidates=tuple(candidates),
        omissions=tuple(omissions),
    )


def project_web_extract(
    body: bytes, request: OfficialWebExtract, retrieved_at: datetime
) -> WebExtractSnapshot:
    payload = _payload(body, WEB_EXTRACT_BYTES)
    by_url: dict[str, list[tuple[bool, dict[str, object]]]] = {
        page.url: [] for page in request.pages
    }
    unbound = 0
    for name, success in (("results", True), ("failed_results", False)):
        for row in _rows(payload, name, len(request.pages)):
            url = row.get("url") if type(row) is dict else None
            if type(url) is not str or url not in by_url:
                unbound += 1
                continue
            by_url[url].append((success, cast(dict[str, object], row)))
    pages: list[WebExtractedPage] = []
    for candidate in request.pages:
        matches = by_url[candidate.url]
        if not matches:
            pages.append(WebExtractedPage(candidate=candidate, status="not_returned"))
        elif len(matches) != 1:
            pages.append(
                WebExtractedPage(candidate=candidate, status="conflicting_response")
            )
        elif not matches[0][0]:
            pages.append(
                WebExtractedPage(candidate=candidate, status="provider_failed")
            )
        else:
            try:
                text = web_text(
                    matches[0][1].get("raw_content"), WEB_RECEIVED_CHARACTERS
                )
                excerpt = text[:WEB_EXCERPT_CHARACTERS]
                page = WebExtractedPage(
                    candidate=candidate,
                    status="extracted",
                    excerpt=excerpt,
                    excerpt_sha256=hashlib.sha256(excerpt.encode("utf-8")).hexdigest(),
                    received_content_sha256=hashlib.sha256(
                        text.encode("utf-8")
                    ).hexdigest(),
                    received_characters=len(text),
                    locally_truncated=len(text) > len(excerpt),
                )
            except ValueError:
                page = WebExtractedPage(candidate=candidate, status="invalid_content")
            pages.append(page)
    return WebExtractSnapshot(
        request=request,
        retrieved_at=retrieved_at,
        response_sha256=hashlib.sha256(body).hexdigest(),
        response_bytes=len(body),
        usage=_usage(payload),
        pages=tuple(pages),
        unbound_rows=unbound,
    )
