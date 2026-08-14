"""Strict inert capsule and final-page validators for browser handoff."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urlsplit

from game_market_intel.services.steam_browser_handoff import (
    MAX_PAGE_HTML_BYTES,
    MAX_PAGE_HTML_SCALARS,
)
from game_market_intel.sources.steam_store_html import UINT32_MAX
from game_market_intel.sources.steam_store_transport import STEAM_STORE_HOST

_FINAL_PAGE_PATH = re.compile(
    r"^/app/([1-9][0-9]{0,9})/(?:([A-Za-z0-9_-]+)/)?$",
    re.ASCII,
)
_ABOUT_TAGS = frozenset(
    {
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "p",
        "div",
        "span",
        "br",
        "ul",
        "ol",
        "li",
        "dl",
        "dt",
        "dd",
        "blockquote",
        "pre",
        "strong",
        "em",
        "b",
        "i",
    }
)
_VOID_TAGS = frozenset({"link", "meta", "br"})


@dataclass(frozen=True)
class SteamBrowserPageError(ValueError):
    category: Literal[
        "source_browser_handoff_wrong_page",
        "source_identity_mismatch",
        "source_response_too_large",
        "source_structure_changed",
    ]
    message: str
    status_code: int
    field: str | None = None

    def __str__(self) -> str:
        return self.message


def validate_steam_browser_product_page_url(candidate: str, app_id: int) -> str:
    """Validate the exact final product-page identity independently of the extension."""

    try:
        if (
            type(candidate) is not str
            or not candidate
            or not candidate.isascii()
            or type(app_id) is not int
            or not 1 <= app_id <= UINT32_MAX
        ):
            raise ValueError
        parsed = urlsplit(candidate)
        if (
            parsed.scheme != "https"
            or parsed.netloc != STEAM_STORE_HOST
            or parsed.hostname != STEAM_STORE_HOST
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port is not None
            or parsed.query
            or parsed.fragment
            or "%" in parsed.path
            or "\\" in parsed.path
            or "//" in parsed.path
        ):
            raise ValueError
        matched = _FINAL_PAGE_PATH.fullmatch(parsed.path)
        if matched is None:
            raise ValueError
        parsed_app_id = int(matched.group(1), 10)
        if parsed_app_id > UINT32_MAX:
            raise ValueError
    except (TypeError, ValueError):
        raise SteamBrowserPageError(
            "source_browser_handoff_wrong_page",
            "The captured tab was not the exact paired Steam product page.",
            409,
        ) from None
    if parsed_app_id != app_id:
        raise SteamBrowserPageError(
            "source_identity_mismatch",
            "The captured Steam product did not match the confirmed AppID.",
            409,
            "steam_app_id",
        )
    return candidate


class _CapsuleValidator(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.doctype_count = 0
        self.html_count = 0
        self.head_count = 0
        self.body_count = 0
        self.seen_body = False
        self.marker_stack: list[Literal["title", "short", "about"]] = []

    def handle_decl(self, decl: str) -> None:
        if decl != "DOCTYPE html" or self.stack or self.doctype_count:
            self._reject()
        self.doctype_count += 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs, self_closing=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs, self_closing=True)

    def _start(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
        *,
        self_closing: bool,
    ) -> None:
        if any(value is None for _name, value in attrs):
            self._reject()
        names = [name for name, _value in attrs]
        if len(names) != len(set(names)):
            self._reject()
        values = {name: value or "" for name, value in attrs}
        if tag == "html":
            if (
                self.stack
                or self.html_count
                or set(values) != {"lang"}
                or not values["lang"]
            ):
                self._reject()
            self.html_count += 1
        elif tag == "head":
            if self.stack != ["html"] or self.head_count or self.seen_body or values:
                self._reject()
            self.head_count += 1
        elif tag == "body":
            if (
                self.stack != ["html"]
                or self.body_count
                or not self.head_count
                or values
            ):
                self._reject()
            self.body_count += 1
            self.seen_body = True
        elif tag == "link":
            if (
                self.stack != ["html", "head"]
                or set(values) != {"rel", "href"}
                or values["rel"] != "canonical"
                or not values["href"]
            ):
                self._reject()
        elif tag == "meta":
            identity_names = set(values) & {"name", "property"}
            if (
                self.stack != ["html", "head"]
                or len(identity_names) != 1
                or set(values) != identity_names | {"content"}
                or values[next(iter(identity_names))] != "og:url"
                or not values["content"]
            ):
                self._reject()
        elif self.stack == ["html", "body"] and tag == "div":
            marker: Literal["title", "short", "about"]
            if values == {"class": "apphub_AppName"}:
                marker = "title"
            elif values == {"class": "game_description_snippet"}:
                marker = "short"
            elif values == {"id": "game_area_description"}:
                marker = "about"
            else:
                self._reject()
            self.marker_stack.append(marker)
        elif (
            self.marker_stack
            and self.marker_stack[-1] == "about"
            and tag in _ABOUT_TAGS
        ):
            if values:
                self._reject()
        else:
            self._reject()
        if tag in _VOID_TAGS:
            if self_closing and tag not in _VOID_TAGS:
                self._reject()
            return
        if self_closing:
            self._reject()
        self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID_TAGS or not self.stack or self.stack[-1] != tag:
            self._reject()
        if tag == "div" and self.marker_stack and self.stack == ["html", "body", "div"]:
            self.marker_stack.pop()
        self.stack.pop()

    def handle_data(self, data: str) -> None:
        if not data:
            return
        if not self.marker_stack and data.strip():
            self._reject()

    def handle_comment(self, _data: str) -> None:
        self._reject()

    def handle_pi(self, _data: str) -> None:
        self._reject()

    def unknown_decl(self, _data: str) -> None:
        self._reject()

    def validate_complete(self) -> None:
        if (
            self.stack
            or self.marker_stack
            or self.doctype_count != 1
            or self.html_count != 1
            or self.head_count != 1
            or self.body_count != 1
        ):
            self._reject()

    @staticmethod
    def _reject() -> None:
        raise SteamBrowserPageError(
            "source_structure_changed",
            "The browser-supplied Steam page capsule violated its inert structure.",
            502,
        )


def validate_steam_store_browser_capsule(source_text: str) -> str:
    """Reject any non-inert or out-of-contract capsule before semantic parsing."""

    try:
        encoded = source_text.encode("utf-8", "strict")
    except UnicodeError:
        raise SteamBrowserPageError(
            "source_structure_changed",
            "The browser-supplied Steam page capsule was not valid UTF-8 text.",
            502,
        ) from None
    if len(source_text) > MAX_PAGE_HTML_SCALARS or len(encoded) > MAX_PAGE_HTML_BYTES:
        raise SteamBrowserPageError(
            "source_response_too_large",
            "The browser-supplied Steam page capsule exceeded its exact bound.",
            413,
        )
    try:
        parser = _CapsuleValidator()
        parser.feed(source_text)
        parser.close()
        parser.validate_complete()
    except SteamBrowserPageError:
        raise
    except (UnicodeError, ValueError):
        raise SteamBrowserPageError(
            "source_structure_changed",
            "The browser-supplied Steam page capsule could not be parsed safely.",
            502,
        ) from None
    return source_text
