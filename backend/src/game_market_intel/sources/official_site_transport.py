"""Read one already-claimed robots file or reviewed page over verified TLS."""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import socket
import ssl
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal
from urllib.robotparser import RobotFileParser

import httpx

from game_market_intel.research_reports.official_site_observation import (
    CheckedPage,
    ReviewedGamePage,
)
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteCheck,
)
from game_market_intel.sources.official_site_metadata import (
    https_candidate,
    official_host,
)

ROBOTS_BYTES = 65_536
PAGE_BYTES = 1_048_576
AGENT = "GameMarketIntelligenceAgent"
OriginLeg = Literal["robots", "page"]


class OriginUnavailable(Exception):
    """A terminal omission for this optional source leg."""


async def _public_address(host: str) -> str:
    records = await asyncio.get_running_loop().getaddrinfo(
        host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
    )
    addresses = [ipaddress.ip_address(row[4][0]) for row in records]
    if not addresses or any(
        not address.is_global or address.is_multicast or address.is_reserved
        for address in addresses
    ):
        raise OriginUnavailable("address")
    return str(addresses[0])


def _certificate(response: httpx.Response, host: str) -> tuple[str, datetime, datetime]:
    stream = response.extensions.get("network_stream")
    peer = stream.get_extra_info("ssl_object") if stream is not None else None
    if peer is None or peer.server_hostname != host:
        raise OriginUnavailable("certificate")
    certificate = peer.getpeercert()
    if not certificate:
        raise OriginUnavailable("certificate")
    der = peer.getpeercert(True)
    if not isinstance(der, bytes) or not der:
        raise OriginUnavailable("certificate")
    try:
        starts = datetime.fromtimestamp(
            ssl.cert_time_to_seconds(certificate["notBefore"]), UTC
        )
        ends = datetime.fromtimestamp(
            ssl.cert_time_to_seconds(certificate["notAfter"]), UTC
        )
    except (KeyError, ValueError, TypeError, OverflowError):
        raise OriginUnavailable("certificate") from None
    return hashlib.sha256(der).hexdigest(), starts, ends


async def read_claimed_leg(
    binding: RequestSiteCheck,
    subject: ReviewedGamePage,
    leg: OriginLeg,
    *,
    require_dispatch: Callable[[], None],
    clock: Callable[[], datetime],
) -> CheckedPage | None:
    """A successful robots read only authorizes proceeding to a separate page claim.

    Caller owns the durable allowance, purpose checks, overall deadline and lease.
    Each call performs at most one HTTP request. The connection uses an already
    resolved public address with the original hostname for SNI and Host.
    """
    declaration = binding.declaration
    target = https_candidate(declaration.declared_url)
    host = official_host(subject.final_url)
    if (
        target is None
        or target != subject.final_url
        or host is None
        or declaration.identity_stream != subject.identity_stream
        or declaration.provider_source_id != subject.provider_source_id
        or declaration.synthetic != subject.synthetic
        or leg not in {"robots", "page"}
    ):
        raise ValueError("Site request differs from its reviewed game.")
    url = httpx.URL(f"https://{host}/robots.txt" if leg == "robots" else target)
    if leg == "page" and str(url) != target:
        raise OriginUnavailable("target")
    limit = ROBOTS_BYTES if leg == "robots" else PAGE_BYTES
    media = "text/plain" if leg == "robots" else "text/html"
    headers = {
        "Host": host,
        "User-Agent": AGENT,
        "Accept": media,
        "Accept-Encoding": "identity",
    }
    require_dispatch()
    try:
        async with asyncio.timeout(8):
            address = await _public_address(host)
            endpoint = url.copy_with(host=address)
            async with httpx.AsyncClient(
                verify=ssl.create_default_context(),
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(6, connect=3),
            ) as client:
                require_dispatch()
                async with client.stream(
                    "GET", endpoint, headers=headers, extensions={"sni_hostname": host}
                ) as response:
                    if response.url != endpoint or response.status_code != 200:
                        raise OriginUnavailable("status")
                    if (
                        response.headers.get("content-type", "")
                        .split(";")[0]
                        .strip()
                        .lower()
                        != media
                    ):
                        raise OriginUnavailable("media_type")
                    if (
                        response.headers.get("content-encoding", "identity")
                        .strip()
                        .lower()
                        != "identity"
                    ):
                        raise OriginUnavailable("encoding")
                    length = response.headers.get("content-length")
                    if length is not None and (
                        not length.isascii()
                        or not length.isdecimal()
                        or len(length) > 10
                        or int(length) > limit
                    ):
                        raise OriginUnavailable("size")
                    certificate, begins, ends = _certificate(response, host)
                    body = bytearray()
                    async for chunk in response.aiter_raw(chunk_size=8192):
                        if len(chunk) > limit - len(body):
                            raise OriginUnavailable("size")
                        body.extend(chunk)
                    if length is not None and len(body) != int(length):
                        raise OriginUnavailable("size")
    except (httpx.TimeoutException, TimeoutError):
        raise OriginUnavailable("timeout") from None
    except (httpx.TransportError, OSError):
        raise OriginUnavailable("transport") from None
    stamp = clock()
    if not begins <= stamp < ends:
        raise OriginUnavailable("certificate")
    if leg == "robots":
        rules = RobotFileParser()
        try:
            rules.parse(body.decode("utf-8-sig", "strict").splitlines())
        except UnicodeDecodeError:
            raise OriginUnavailable("encoding") from None
        if not rules.can_fetch(AGENT, target):
            raise OriginUnavailable("robots")
        return None
    page_digest = hashlib.sha256(body).hexdigest()
    if page_digest != subject.page_sha256:
        raise OriginUnavailable("subject")
    return CheckedPage(
        final_url=target,
        checked_at=stamp,
        page_sha256=page_digest,
        certificate_sha256=certificate,
        certificate_not_before=begins,
        certificate_not_after=ends,
        status=200,
        redirects=0,
        chain_and_hostname_verified=True,
        robots_allowed=True,
        synthetic=subject.synthetic,
    )
