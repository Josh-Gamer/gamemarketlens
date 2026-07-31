"""Bounded Wikidata identity orchestration and safe candidate projection."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import ValidationError

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.identity.wikidata_models import (
    MAX_DESCRIPTION_BYTES,
    MAX_DESCRIPTION_SCALARS,
    MAX_PROJECTED_RESPONSE_BYTES,
    MAX_TITLE_BYTES,
    MAX_TITLE_SCALARS,
    WikidataIdentityCandidate,
    WikidataIdentityErrorCategory,
    WikidataIdentityProvenance,
    WikidataIdentityResolveData,
    WikidataIdentityResolveRequest,
)
from game_market_intel.identity.wikidata_transport import (
    SEARCH_RESPONSE_BYTES,
    WikidataHttpResponse,
    WikidataIdentityClient,
    WikidataTransportResponseInvalidError,
    WikidataTransportTimeoutError,
    WikidataTransportUpstreamError,
)

SEARCH_TIMEOUT_SECONDS = 5.0
OVERALL_TIMEOUT_SECONDS = 6.0
MAX_SEARCH_ROWS = 5

_QID_PATTERN = re.compile(r"^Q[1-9][0-9]*$")


@dataclass(frozen=True)
class WikidataIdentityServiceWarning:
    category: Literal["identity_no_matches", "identity_partial"]
    message: str


@dataclass(frozen=True)
class WikidataIdentityServiceResult:
    data: WikidataIdentityResolveData
    warnings: tuple[WikidataIdentityServiceWarning, ...] = ()


@dataclass(frozen=True)
class WikidataIdentityServiceError(Exception):
    category: WikidataIdentityErrorCategory
    message: str
    status_code: int
    field: str | None = None


class WikidataProjectionError(Exception):
    """One lightweight search row cannot be projected safely."""


@dataclass(frozen=True)
class _SearchProjection:
    wikidata_id: str
    source_ordinal: int
    display_title: str
    description: str | None


def _safe_text(value: Any, kind: Literal["title", "description"]) -> str:
    maximum_scalars, maximum_bytes = {
        "title": (MAX_TITLE_SCALARS, MAX_TITLE_BYTES),
        "description": (MAX_DESCRIPTION_SCALARS, MAX_DESCRIPTION_BYTES),
    }[kind]
    try:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=maximum_scalars,
            maximum_bytes=maximum_bytes,
        )
    except ValueError as exc:
        raise WikidataProjectionError from exc


def _optional_description(value: Any) -> tuple[str | None, bool]:
    if value is None:
        return None, False
    if type(value) is not str:
        return None, True
    if value.strip() == "" and all(ord(character) > 0x1F for character in value):
        return None, False
    try:
        return _safe_text(value, "description"), False
    except WikidataProjectionError:
        return None, True


def _candidate_id(
    request: WikidataIdentityResolveRequest,
    source_ordinal: int,
    wikidata_id: str,
) -> str:
    payload = "\n".join(
        (
            "wikidata",
            request.game_name,
            request.language,
            str(source_ordinal),
            wikidata_id,
        )
    )
    return f"wdc-{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:12]}"


def _validate_response_bytes(response: WikidataHttpResponse, cap: int) -> None:
    if response.content_length is not None:
        try:
            declared = int(response.content_length, 10)
        except ValueError as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            ) from exc
        if declared < 0 or declared > cap:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            )
    if len(response.body) > cap:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )


def _json_payload(response: WikidataHttpResponse, cap: int) -> dict[str, Any]:
    _validate_response_bytes(response, cap)
    if response.status_code == 429 or (
        response.status_code != 200 and response.retry_after_present
    ):
        raise WikidataIdentityServiceError(
            "identity_rate_limited",
            (
                "Wikidata asked this bounded lookup to slow down. No retry was "
                "attempted; try the explicit lookup again later."
            ),
            429,
        )
    if response.status_code != 200:
        raise WikidataIdentityServiceError(
            "identity_upstream",
            (
                "Wikidata could not complete the bounded identity lookup. "
                "No retry was attempted."
            ),
            503,
        )
    media_type = (response.content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if media_type != "application/json":
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )
    try:
        payload = json.loads(response.body.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        ) from exc
    if type(payload) is not dict:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )
    if "error" in payload:
        error = payload["error"]
        code = error.get("code") if type(error) is dict else None
        if code in {"ratelimited", "maxlag"}:
            raise WikidataIdentityServiceError(
                "identity_rate_limited",
                (
                    "Wikidata asked this bounded lookup to slow down. No retry was "
                    "attempted; try the explicit lookup again later."
                ),
                429,
            )
        raise WikidataIdentityServiceError(
            "identity_upstream",
            (
                "Wikidata could not complete the bounded identity lookup. "
                "No retry was attempted."
            ),
            503,
        )
    return payload


def _search_projections(
    payload: dict[str, Any],
) -> tuple[tuple[_SearchProjection, ...], int]:
    rows = payload.get("search")
    if type(rows) is not list or len(rows) > MAX_SEARCH_ROWS:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded search response.",
            502,
        )
    result: list[_SearchProjection] = []
    seen: set[str] = set()
    omitted = 0
    for ordinal, raw in enumerate(rows):
        if type(raw) is not dict:
            omitted += 1
            continue
        qid = raw.get("id")
        if type(qid) is not str or _QID_PATTERN.fullmatch(qid) is None:
            omitted += 1
            continue
        if qid in seen:
            continue
        seen.add(qid)
        try:
            display_title = _safe_text(raw.get("label"), "title")
        except WikidataProjectionError:
            omitted += 1
            continue
        description, description_omitted = _optional_description(raw.get("description"))
        if description_omitted:
            omitted += 1
        result.append(
            _SearchProjection(
                wikidata_id=qid,
                source_ordinal=ordinal,
                display_title=display_title,
                description=description,
            )
        )
    return tuple(result), omitted


class WikidataIdentityService:
    """Own one explicit, serial, request-scoped Wikidata identity lookup."""

    def __init__(
        self,
        client: WikidataIdentityClient,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._clock = clock
        self._active_guard = threading.Lock()

    def _remaining_timeout(self, deadline: float, stage_cap: float) -> float:
        remaining = deadline - self._clock()
        if remaining <= 0:
            raise WikidataIdentityServiceError(
                "identity_timeout",
                "The bounded Wikidata identity lookup exceeded its overall deadline.",
                503,
            )
        return min(stage_cap, remaining)

    async def _call_stage(
        self,
        factory: Callable[[float], Awaitable[WikidataHttpResponse]],
        *,
        deadline: float,
        stage_cap: float,
    ) -> WikidataHttpResponse:
        timeout_seconds = self._remaining_timeout(deadline, stage_cap)
        try:
            return await asyncio.wait_for(
                factory(timeout_seconds), timeout=timeout_seconds
            )
        except TimeoutError as exc:
            raise WikidataTransportTimeoutError from exc

    async def _bounded_call(
        self,
        factory: Callable[[float], Awaitable[WikidataHttpResponse]],
        *,
        deadline: float,
        stage_cap: float,
    ) -> WikidataHttpResponse:
        try:
            return await self._call_stage(
                factory,
                deadline=deadline,
                stage_cap=stage_cap,
            )
        except WikidataTransportTimeoutError as exc:
            raise WikidataIdentityServiceError(
                "identity_timeout",
                (
                    "The bounded Wikidata identity lookup timed out. "
                    "No retry was attempted."
                ),
                503,
            ) from exc
        except WikidataTransportResponseInvalidError as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            ) from exc
        except WikidataTransportUpstreamError as exc:
            raise WikidataIdentityServiceError(
                "identity_upstream",
                (
                    "Wikidata could not complete the bounded identity lookup. "
                    "No retry was attempted."
                ),
                503,
            ) from exc
        except WikidataIdentityServiceError:
            raise
        except Exception as exc:
            raise WikidataIdentityServiceError(
                "identity_upstream",
                (
                    "Wikidata could not complete the bounded identity lookup. "
                    "No retry was attempted."
                ),
                503,
            ) from exc

    async def resolve(
        self, request: WikidataIdentityResolveRequest
    ) -> WikidataIdentityServiceResult:
        if not self._active_guard.acquire(blocking=False):
            raise WikidataIdentityServiceError(
                "identity_busy",
                (
                    "Another Wikidata identity lookup is active. Wait for it to "
                    "finish or cancel it."
                ),
                409,
            )
        try:
            return await self._resolve(request)
        finally:
            self._active_guard.release()

    async def _resolve(
        self, request: WikidataIdentityResolveRequest
    ) -> WikidataIdentityServiceResult:
        deadline = self._clock() + OVERALL_TIMEOUT_SECONDS
        upstream_language = request.language.lower()
        search_response = await self._bounded_call(
            lambda timeout: self._client.search_entities(
                request.game_name,
                upstream_language,
                timeout_seconds=timeout,
            ),
            deadline=deadline,
            stage_cap=SEARCH_TIMEOUT_SECONDS,
        )
        search_payload = _json_payload(search_response, SEARCH_RESPONSE_BYTES)
        projections, partial_count = _search_projections(search_payload)
        candidates: list[WikidataIdentityCandidate] = []
        for projection in projections:
            try:
                candidates.append(
                    WikidataIdentityCandidate(
                        candidate_id=_candidate_id(
                            request,
                            projection.source_ordinal,
                            projection.wikidata_id,
                        ),
                        wikidata_id=projection.wikidata_id,
                        display_title=projection.display_title,
                        description=projection.description,
                        identity_provenance=WikidataIdentityProvenance(
                            wikidata_id=projection.wikidata_id,
                            entity_url=(
                                "https://www.wikidata.org/wiki/"
                                f"{projection.wikidata_id}"
                            ),
                        ),
                    )
                )
            except (ValidationError, UnicodeError, ValueError):
                partial_count += 1

        try:
            data = WikidataIdentityResolveData(
                requested_language=request.language,
                candidates=tuple(candidates),
            )
            if (
                len(data.model_dump_json().encode("utf-8", "strict"))
                > MAX_PROJECTED_RESPONSE_BYTES
            ):
                raise ValueError
        except (ValidationError, UnicodeError, ValueError) as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                (
                    "The projected Wikidata identity response exceeded its "
                    "bounded contract."
                ),
                502,
            ) from exc

        warnings: list[WikidataIdentityServiceWarning] = []
        if not data.candidates:
            warnings.append(
                WikidataIdentityServiceWarning(
                    "identity_no_matches",
                    "Wikidata returned no matching identity candidates.",
                )
            )
        if partial_count:
            warnings.append(
                WikidataIdentityServiceWarning(
                    "identity_partial",
                    (
                        f"{partial_count} Wikidata search result rows or fields "
                        "were omitted safely."
                    ),
                )
            )
        return WikidataIdentityServiceResult(data=data, warnings=tuple(warnings))
