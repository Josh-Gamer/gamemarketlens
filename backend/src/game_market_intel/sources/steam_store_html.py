"""Pure bounded projection of one exact Steam Store product page."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urlsplit

from game_market_intel.sources.steam_purchase import SteamPurchaseCatalog
from game_market_intel.sources.steam_purchase_html import project_steam_purchase_catalog

STEAM_STORE_PROJECTION_SCHEMA: Literal["steam_store_product_page_v1"] = (
    "steam_store_product_page_v1"
)
UINT32_MAX = 4_294_967_295
TITLE_SCALARS = 180
TITLE_BYTES = 720
SHORT_SCALARS = 500
SHORT_BYTES = 2_000
ABOUT_SCALARS = 3_500
ABOUT_BYTES = 14_000
COMBINED_SCALARS = 4_000
COMBINED_BYTES = 16_000
CANONICAL_SCALARS = 6_000
CANONICAL_BYTES = 24_000

SteamStoreHtmlErrorCategory = Literal[
    "source_identity_mismatch",
    "source_structure_changed",
    "source_parser_contract",
]

_ASCII_WHITESPACE = re.compile(r"[\t\n\f\r ]+")
_INLINE_WHITESPACE = re.compile(r"\s+", re.UNICODE)
_APP_PATH = re.compile(r"^/app/([1-9][0-9]{0,9})(?:/([A-Za-z0-9_-]+))?/?$", re.ASCII)
_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_ABOUT_STRUCTURAL_MARKER = "About This Game"
_BLOCK_TAGS = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "figcaption",
        "figure",
        "footer",
        "header",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "tr",
        "ul",
    }
)
_IGNORED_TAGS = frozenset(
    {
        "audio",
        "button",
        "canvas",
        "form",
        "iframe",
        "input",
        "noscript",
        "option",
        "picture",
        "script",
        "select",
        "source",
        "style",
        "svg",
        "textarea",
        "video",
    }
)


@dataclass(frozen=True)
class SteamStoreProjectionLimitationEvent:
    field: Literal["short_description", "about_text"]
    available_scalars: int
    represented_scalars: int
    available_bytes: int
    represented_bytes: int
    maximum_scalars: int
    maximum_bytes: int

    def canonical_dict(self) -> dict[str, int | str]:
        return {
            "available_bytes": self.available_bytes,
            "available_scalars": self.available_scalars,
            "field": self.field,
            "maximum_bytes": self.maximum_bytes,
            "maximum_scalars": self.maximum_scalars,
            "represented_bytes": self.represented_bytes,
            "represented_scalars": self.represented_scalars,
        }


@dataclass(frozen=True)
class SteamStoreProductPageProjectionV1:
    """Process-local typed projection; raw HTML is never retained."""

    schema_version: Literal["steam_store_product_page_v1"]
    steam_app_id: int
    validated_title: str
    canonical_source_url: str
    observed_language: str
    short_description: str
    about_text: str
    projection_limitation_events: tuple[SteamStoreProjectionLimitationEvent, ...]
    retrieved_at: datetime
    purchase_options: SteamPurchaseCatalog | None = None
    # Optional server-read identity metadata, separate from Store text evidence.
    website_url: str | None = None

    def canonical_dict(self) -> dict[str, object]:
        """Return stable content fields, intentionally excluding retrieval time."""

        result: dict[str, object] = {
            "about_text": self.about_text,
            "canonical_source_url": self.canonical_source_url,
            "observed_language": self.observed_language,
            "projection_limitation_events": [
                event.canonical_dict() for event in self.projection_limitation_events
            ],
            "schema_version": self.schema_version,
            "short_description": self.short_description,
            "steam_app_id": self.steam_app_id,
            "validated_title": self.validated_title,
        }
        if self.purchase_options is not None:
            result["purchase_options"] = self.purchase_options.model_dump(
                mode="json", exclude={"observed_at"}
            )
        return result

    def canonical_content_text(self) -> str:
        serialized = json.dumps(
            self.canonical_dict(),
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        encoded = serialized.encode("utf-8", "strict")
        scalar_limit = (
            12_000 if self.purchase_options is not None else CANONICAL_SCALARS
        )
        byte_limit = 48_000 if self.purchase_options is not None else CANONICAL_BYTES
        if len(serialized) > scalar_limit or len(encoded) > byte_limit:
            raise SteamStoreHtmlProjectionError(
                "source_parser_contract",
                "The bounded Steam Store projection exceeded its canonical limit.",
            )
        return serialized


@dataclass(frozen=True)
class SteamStoreHtmlProjectionError(ValueError):
    category: SteamStoreHtmlErrorCategory
    message: str
    field: str | None = None

    def __str__(self) -> str:
        return self.message


@dataclass
class _Capture:
    kind: Literal["title", "short", "about", "heading", "website"]
    depth: int
    parts: list[str]
    heading_index: int | None = None
    href: str | None = None


@dataclass(frozen=True)
class _HeadingRecord:
    index: int
    value: str


class _SteamStoreParser(HTMLParser):
    def __init__(
        self, include_official_site: bool, *, include_http_candidates: bool = False
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.include_http_candidates = include_http_candidates
        self.include_official_site = include_official_site
        self.site_panel: int | None = None
        self.site_details: int | None = None
        self.site_panel_count = 0
        self.site_link_count = 0
        self.site_url: str | None = None
        self.stack: list[str] = []
        self.captures: list[_Capture] = []
        self.html_count = 0
        self.lang_attribute_count = 0
        self.lang_values: list[str] = []
        self.canonical_values: list[str] = []
        self.og_values: list[str] = []
        self.title_count = 0
        self.title_values: list[str] = []
        self.short_count = 0
        self.short_values: list[str] = []
        self.about_count = 0
        self.about_values: list[str] = []
        self.heading_count = 0
        self.heading_records: list[_HeadingRecord] = []
        self.heading_structure_ambiguous = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized_tag = tag.lower()
        normalized_attrs = [(name.lower(), value) for name, value in attrs]
        self._observe_identity(normalized_tag, normalized_attrs)
        if normalized_tag in _BLOCK_TAGS and not self._inside_heading():
            self._append_about_boundary()
        depth = len(self.stack)
        classes = {
            token
            for value in _attribute_values(normalized_attrs, "class")
            for token in _ASCII_WHITESPACE.split(value.strip())
            if token
        }
        ids = _attribute_values(normalized_attrs, "id")
        if (
            self.include_official_site
            and not self._inside_about()
            and not any(tag in _IGNORED_TAGS for tag in self.stack)
        ):
            if (
                normalized_tag == "div"
                and ids == ["appDetailsUnderlinedLinks"]
                and "game_details" in classes
            ):
                self.site_panel_count += 1
                self.site_panel = depth if self.site_panel_count == 1 else None
            elif (
                self.site_panel is not None
                and normalized_tag == "div"
                and "details_block" in classes
            ):
                self.site_details = depth
            elif (
                self.site_details is not None
                and normalized_tag == "a"
                and "linkbar" in classes
            ):
                urls = _attribute_values(normalized_attrs, "href", include_empty=True)
                self.captures.append(
                    _Capture(
                        "website", depth, [], href=urls[0] if len(urls) == 1 else None
                    )
                )
        if "apphub_AppName" in classes:
            self.title_count += 1
            self.captures.append(_Capture("title", depth, []))
        if "game_description_snippet" in classes:
            self.short_count += 1
            self.captures.append(_Capture("short", depth, []))
        if "game_area_description" in ids:
            self.about_count += 1
            self.captures.append(_Capture("about", depth, []))
        if normalized_tag in _HEADING_TAGS and self._inside_about():
            if self._inside_heading():
                self.heading_structure_ambiguous = True
            heading_index = self.heading_count
            self.heading_count += 1
            self.captures.append(
                _Capture("heading", depth, [], heading_index=heading_index)
            )
        self.stack.append(normalized_tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        normalized_tag = tag.lower()
        if normalized_tag not in self.stack:
            return
        reverse_index = self.stack[::-1].index(normalized_tag)
        depth = len(self.stack) - reverse_index - 1
        closing = [capture for capture in self.captures if capture.depth >= depth]
        for capture in sorted(closing, key=lambda item: item.depth, reverse=True):
            if capture.kind != "website" or (
                normalized_tag == "a" and capture.depth == depth
            ):
                self._finalize(capture)
            self.captures.remove(capture)
        if self.site_details is not None and self.site_details >= depth:
            self.site_details = None
        if self.site_panel is not None and self.site_panel >= depth:
            self.site_panel = None
        self.stack = self.stack[:depth]
        if normalized_tag in _BLOCK_TAGS and not self._inside_heading():
            self._append_about_boundary()

    def handle_data(self, data: str) -> None:
        if any(tag in _IGNORED_TAGS for tag in self.stack):
            return
        inside_heading = self._inside_heading()
        for capture in self.captures:
            if inside_heading and capture.kind != "heading":
                continue
            capture.parts.append(data)

    def close(self) -> None:
        super().close()
        for capture in sorted(self.captures, key=lambda item: item.depth, reverse=True):
            if capture.kind != "website":
                self._finalize(capture)
        self.captures.clear()
        self.stack.clear()

    def _inside_about(self) -> bool:
        return any(capture.kind == "about" for capture in self.captures)

    def _inside_heading(self) -> bool:
        return any(capture.kind == "heading" for capture in self.captures)

    def _append_about_boundary(self) -> None:
        for capture in self.captures:
            if capture.kind == "about":
                capture.parts.append("\n")

    def _append_about_heading(self, value: str) -> None:
        for capture in self.captures:
            if capture.kind == "about":
                capture.parts.extend(("\n", value, "\n"))

    def _observe_identity(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "html":
            self.html_count += 1
            values = _attribute_values(attrs, "lang", include_empty=True)
            self.lang_attribute_count += len(values)
            self.lang_values.extend(values)
        elif tag == "link":
            rels = {
                token.lower()
                for value in _attribute_values(attrs, "rel")
                for token in _ASCII_WHITESPACE.split(value.strip())
                if token
            }
            if "canonical" in rels:
                self.canonical_values.extend(_attribute_values(attrs, "href"))
        elif tag == "meta":
            names = {
                value.lower()
                for key in ("name", "property")
                for value in _attribute_values(attrs, key)
            }
            if "og:url" in names:
                self.og_values.extend(_attribute_values(attrs, "content"))

    def _finalize(self, capture: _Capture) -> None:
        raw = "".join(capture.parts)
        value = (
            _normalize_block(raw) if capture.kind == "about" else _normalize_inline(raw)
        )
        if capture.kind == "website":
            if value.casefold() == "visit the website":
                from game_market_intel.sources.official_site_metadata import (
                    steam_website_target,
                )

                self.site_link_count += 1
                self.site_url = (
                    steam_website_target(
                        capture.href,
                        include_http_candidates=self.include_http_candidates,
                    )
                    if capture.href
                    else None
                )
        elif capture.kind == "title":
            self.title_values.append(value)
        elif capture.kind == "short":
            self.short_values.append(value)
        elif capture.kind == "about":
            self.about_values.append(value)
        else:
            heading_index = capture.heading_index
            if heading_index is None:
                self.heading_structure_ambiguous = True
                heading_index = -1
            self.heading_records.append(_HeadingRecord(heading_index, value))
            if value and value != _ABOUT_STRUCTURAL_MARKER:
                self._append_about_heading(value)


def _attribute_values(
    attrs: Sequence[tuple[str, str | None]],
    name: str,
    *,
    include_empty: bool = False,
) -> list[str]:
    values: list[str] = []
    for attribute_name, value in attrs:
        if attribute_name != name:
            continue
        normalized = value or ""
        if include_empty or normalized.strip():
            values.append(normalized)
    return values


def _normalize_inline(value: str) -> str:
    return _INLINE_WHITESPACE.sub(" ", unicodedata.normalize("NFC", value)).strip()


def _normalize_block(value: str) -> str:
    normalized = (
        unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    )
    lines = [_normalize_inline(line) for line in normalized.split("\n")]
    return "\n".join(line for line in lines if line)


def _validate_title(
    value: str,
    expected_title: str,
    *,
    allow_case_variants: bool = False,
    verified_title_aliases: tuple[str, ...] = (),
) -> str:
    titles = tuple(
        _normalize_inline(title) for title in (expected_title, *verified_title_aliases)
    )
    if len(verified_title_aliases) > 12 or any(
        not title
        or len(title) > TITLE_SCALARS
        or len(title.encode("utf-8", "strict")) > TITLE_BYTES
        for title in titles
    ):
        raise SteamStoreHtmlProjectionError(
            "source_parser_contract", "The expected Steam title is outside its bound."
        )
    matches = any(
        value.casefold() == title.casefold() if allow_case_variants else value == title
        for title in titles
    )
    if not matches:
        raise SteamStoreHtmlProjectionError(
            "source_identity_mismatch",
            "The Steam Store display title did not match the confirmed binding.",
            "steam_expected_title",
        )
    return value


def validate_steam_store_canonical_url(candidate: str, app_id: int) -> str:
    try:
        parsed = urlsplit(candidate)
        if (
            parsed.scheme != "https"
            or parsed.netloc != "store.steampowered.com"
            or parsed.hostname != "store.steampowered.com"
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port is not None
            or parsed.query
            or parsed.fragment
            or "%" in parsed.path
            or "//" in parsed.path
        ):
            raise ValueError
        matched = _APP_PATH.fullmatch(parsed.path)
        if matched is None or int(matched.group(1)) != app_id:
            raise ValueError
        if int(matched.group(1)) > UINT32_MAX:
            raise ValueError
    except (TypeError, ValueError):
        raise SteamStoreHtmlProjectionError(
            "source_identity_mismatch",
            "The Steam Store page identity did not match the confirmed AppID.",
            "steam_app_id",
        ) from None
    return candidate


def _bounded_text(
    value: str,
    *,
    field: Literal["short_description", "about_text"],
    maximum_scalars: int,
    maximum_bytes: int,
) -> tuple[str, SteamStoreProjectionLimitationEvent | None]:
    encoded = value.encode("utf-8", "strict")
    if len(value) <= maximum_scalars and len(encoded) <= maximum_bytes:
        return value, None
    prefix = value[: maximum_scalars - 1]
    while prefix and len((prefix + "…").encode("utf-8", "strict")) > maximum_bytes:
        prefix = prefix[:-1]
    if not prefix:
        raise SteamStoreHtmlProjectionError(
            "source_parser_contract",
            "The Steam Store product text could not satisfy its projection bound.",
        )
    represented = prefix + "…"
    return represented, SteamStoreProjectionLimitationEvent(
        field=field,
        available_scalars=len(value),
        represented_scalars=len(represented),
        available_bytes=len(encoded),
        represented_bytes=len(represented.encode("utf-8", "strict")),
        maximum_scalars=maximum_scalars,
        maximum_bytes=maximum_bytes,
    )


def _validate_about_headings(parser: _SteamStoreParser) -> None:
    records = tuple(sorted(parser.heading_records, key=lambda record: record.index))
    if (
        parser.heading_structure_ambiguous
        or len(records) != parser.heading_count
        or tuple(record.index for record in records)
        != tuple(range(parser.heading_count))
    ):
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed",
            "The Steam Store About heading contract changed.",
        )
    nonempty_records = tuple(record for record in records if record.value)
    marker_records = tuple(
        record
        for record in nonempty_records
        if record.value == _ABOUT_STRUCTURAL_MARKER
    )
    if len(marker_records) != 1 or nonempty_records[0:1] != marker_records:
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed",
            "The Steam Store About heading contract changed.",
        )


def project_steam_store_html(
    source_text: str,
    *,
    steam_app_id: int,
    expected_title: str | None,
    retrieved_at: datetime,
    allow_title_case_variants: bool = False,
    verified_title_aliases: tuple[str, ...] = (),
    include_purchase_options: bool = False,
    include_official_site: bool = False,
    include_http_candidates: bool = False,
) -> SteamStoreProductPageProjectionV1:
    """Parse and strictly project one already-bounded UTF-8 HTML document."""

    if type(steam_app_id) is not int or not 1 <= steam_app_id <= UINT32_MAX:
        raise SteamStoreHtmlProjectionError(
            "source_parser_contract", "The Steam AppID is outside its uint32 bound."
        )
    if (
        retrieved_at.tzinfo is None
        or retrieved_at.utcoffset() is None
        or retrieved_at.utcoffset() != UTC.utcoffset(retrieved_at)
    ):
        raise SteamStoreHtmlProjectionError(
            "source_parser_contract", "The retrieval timestamp must be aware UTC."
        )
    try:
        parser = _SteamStoreParser(
            include_official_site, include_http_candidates=include_http_candidates
        )
        parser.feed(source_text)
        parser.close()
    except (UnicodeError, ValueError):
        raise SteamStoreHtmlProjectionError(
            "source_parser_contract",
            "The Steam Store page could not be parsed under the bounded contract.",
        ) from None
    if parser.html_count != 1:
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store HTML root contract changed."
        )
    nonempty_languages = [
        value.strip() for value in parser.lang_values if value.strip()
    ]
    if parser.lang_attribute_count != 1 or len(nonempty_languages) != 1:
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store language contract changed."
        )
    language = nonempty_languages[0]
    if language.split("-", 1)[0].lower() != "en":
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store page was not English."
        )
    if len(parser.canonical_values) != 1 or len(parser.og_values) != 1:
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store identity URL contract changed."
        )
    canonical_url = validate_steam_store_canonical_url(
        parser.canonical_values[0], steam_app_id
    )
    validate_steam_store_canonical_url(parser.og_values[0], steam_app_id)
    if parser.title_count == 0:
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store display title was missing."
        )
    if parser.title_count > 2:
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store display title was duplicated."
        )
    if len(parser.title_values) != parser.title_count or any(
        not value for value in parser.title_values
    ):
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store display title was missing."
        )
    # Exact-ID inspection learns the source's own title. It does not establish
    # a relationship to the selected game; explicit review owns that decision.
    source_title = (
        expected_title if expected_title is not None else parser.title_values[0]
    )
    validated_titles = tuple(
        _validate_title(
            value,
            source_title,
            allow_case_variants=allow_title_case_variants,
            verified_title_aliases=verified_title_aliases,
        )
        for value in parser.title_values
    )
    title_keys = (
        tuple(value.casefold() for value in validated_titles)
        if allow_title_case_variants
        else validated_titles
    )
    if len(set(title_keys)) != 1:
        raise SteamStoreHtmlProjectionError(
            "source_identity_mismatch",
            "The Steam Store display title was ambiguous.",
            "steam_expected_title",
        )
    if (
        parser.short_count != 1
        or len(parser.short_values) != 1
        or not parser.short_values[0]
    ):
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed",
            "The Steam Store short-description contract changed.",
        )
    if (
        parser.about_count != 1
        or len(parser.about_values) != 1
        or not parser.about_values[0]
    ):
        raise SteamStoreHtmlProjectionError(
            "source_structure_changed", "The Steam Store About contract changed."
        )
    _validate_about_headings(parser)
    short, short_event = _bounded_text(
        parser.short_values[0],
        field="short_description",
        maximum_scalars=SHORT_SCALARS,
        maximum_bytes=SHORT_BYTES,
    )
    about, about_event = _bounded_text(
        parser.about_values[0],
        field="about_text",
        maximum_scalars=ABOUT_SCALARS,
        maximum_bytes=ABOUT_BYTES,
    )
    if (
        len(short) + len(about) > COMBINED_SCALARS
        or len((short + about).encode("utf-8", "strict")) > COMBINED_BYTES
    ):
        raise SteamStoreHtmlProjectionError(
            "source_parser_contract",
            "The combined Steam Store product text exceeded its projection bound.",
        )
    events = tuple(event for event in (short_event, about_event) if event is not None)
    projection = SteamStoreProductPageProjectionV1(
        schema_version=STEAM_STORE_PROJECTION_SCHEMA,
        steam_app_id=steam_app_id,
        validated_title=validated_titles[0],
        canonical_source_url=canonical_url,
        observed_language=language,
        short_description=short,
        about_text=about,
        projection_limitation_events=events,
        retrieved_at=retrieved_at,
        purchase_options=project_steam_purchase_catalog(
            source_text, steam_app_id=steam_app_id, observed_at=retrieved_at
        )
        if include_purchase_options
        else None,
        website_url=(
            parser.site_url
            if parser.site_panel_count == 1 and parser.site_link_count == 1
            else None
        ),
    )
    projection.canonical_content_text()
    return projection
