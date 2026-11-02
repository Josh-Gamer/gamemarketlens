"""Finite Tavily discovery/extraction contracts; no dispatch or evidence grant.

An owner must derive scope from verified game/source records and independently
authorize collection and each retained use. Host inclusion is only a filter:
it does not prove page authorship, game relevance, or rights to the text.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator

from game_market_intel.public_links import public_link
from game_market_intel.research_reports.strategy_contract import Hash, Key, fingerprint
from game_market_intel.sources.itad_projection import Closed

WEB_SEARCH_BYTES = 262_144
WEB_EXTRACT_BYTES = 1_048_576
WEB_SEARCH_RESULTS = 5
WEB_EXTRACT_PAGES = 3
WEB_RECEIVED_CHARACTERS = 65_536
WEB_EXCERPT_CHARACTERS = 4_000


def web_text(value: object, limit: int) -> str:
    if (
        type(value) is not str
        or not value.strip()
        or len(value) > limit
        or any(
            (ord(c) < 32 and c not in "\n\r\t") or 127 <= ord(c) <= 159 for c in value
        )
    ):
        raise ValueError("Invalid bounded web text.")
    try:
        value.encode("utf-8", "strict")
    except UnicodeError:
        raise ValueError("Invalid bounded web text.") from None
    return value


def web_host(value: str) -> str:
    """Exact DNS name only; no wildcard, port, IP, or implicit subdomain scope."""
    if (
        value != value.lower()
        or len(value) > 253
        or not re.fullmatch(
            r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
            r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?",
            value,
        )
        or value.endswith((".local", ".localhost", ".internal", ".invalid", ".onion"))
    ):
        raise ValueError("Invalid official web host.")
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return value
    raise ValueError("IP addresses are not official web hosts.")


def web_url(value: str, hosts: tuple[str, ...]) -> str:
    public_link(value)
    parts = urlsplit(value)
    if parts.hostname not in hosts or parts.netloc != parts.hostname or parts.fragment:
        raise ValueError("Web URL is outside the exact host scope.")
    return value


class OfficialWebScope(Closed):
    subject_id: Key
    game_title: str = Field(min_length=1, max_length=300)
    identity_sha256: Hash
    official_hosts: tuple[str, ...] = Field(min_length=1, max_length=6)
    # Resolved source/host proof, never a title match or Tavily result score.
    host_binding_sha256: Hash

    @model_validator(mode="after")
    def bounded(self) -> Self:
        web_text(self.game_title, 300)
        if any(c in self.game_title for c in "\n\r\t"):
            raise ValueError("Search title requires a single line.")
        if len(set(self.official_hosts)) != len(self.official_hosts):
            raise ValueError("Duplicate official web hosts.")
        for host in self.official_hosts:
            web_host(host)
        return self


class OfficialWebSearch(Closed):
    version: Literal["official-web-search-v1"] = "official-web-search-v1"
    scope: OfficialWebScope

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))

    @property
    def query(self) -> str:
        title = self.scope.game_title.replace('"', " ")
        return f'"{title}" official updates developer announcements'

    @property
    def parameters(self) -> dict[str, object]:
        return {
            "query": self.query,
            "topic": "general",
            "search_depth": "basic",
            "max_results": WEB_SEARCH_RESULTS,
            "include_domains": list(self.scope.official_hosts),
            "include_domains_mode": "restrict",
            "auto_parameters": False,
            "include_answer": False,
            "include_raw_content": False,
            "include_images": False,
            "include_favicon": False,
            "include_usage": True,
        }


class WebCandidate(Closed):
    ordinal: int = Field(ge=0, lt=WEB_SEARCH_RESULTS)
    title: str = Field(min_length=1, max_length=500)
    url: str = Field(min_length=1, max_length=2048)
    # Search titles are discovery metadata, never substantive evidence.
    evidence_eligible: Literal[False] = False
    _url = field_validator("url")(public_link)

    @field_validator("title")
    @classmethod
    def title_text(cls, value: str) -> str:
        return web_text(value, 500)


class OfficialWebExtract(Closed):
    version: Literal["official-web-extract-v1"] = "official-web-extract-v1"
    search: OfficialWebSearch
    search_response_sha256: Hash
    pages: tuple[WebCandidate, ...] = Field(min_length=1, max_length=WEB_EXTRACT_PAGES)

    @model_validator(mode="after")
    def bounded(self) -> Self:
        if len({page.url for page in self.pages}) != len(self.pages) or len(
            {page.ordinal for page in self.pages}
        ) != len(self.pages):
            raise ValueError("Duplicate web extraction pages.")
        for page in self.pages:
            web_url(page.url, self.search.scope.official_hosts)
        return self

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))

    @property
    def parameters(self) -> dict[str, object]:
        return {
            "urls": [page.url for page in self.pages],
            "extract_depth": "basic",
            "format": "text",
            "include_images": False,
            "include_favicon": False,
            "include_usage": True,
            "timeout": 10.0,
        }

    @property
    def maximum_batch_credits(self) -> int:
        # Conservative whole-credit reserve, not observed billing. A provider
        # usage value of zero may reflect aggregation across successful URLs.
        return 1
