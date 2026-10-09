"""Bounded Wikidata identity orchestration and safe candidate projection."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
import time
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, nullcontext
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from datetime import UTC, datetime
from typing import Any, Literal, cast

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
    MATCH_ENRICHMENT_RESPONSE_BYTES,
    SEARCH_RESPONSE_BYTES,
    WikidataHttpResponse,
    WikidataIdentityClient,
    WikidataMatchEnrichmentClient,
    WikidataTransportResponseInvalidError,
    WikidataTransportTimeoutError,
    WikidataTransportUpstreamError,
)
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_GAME_PROFILE_PROJECTION_STAGES,
    ProjectedWikidataGameProfile,
    WikidataGameProfileProjectionError,
    WikidataGameProfileProjectionStage,
    project_wikidata_game_profile,
)
from game_market_intel.sources.wikidata_igdb_links import IgdbPair, primary_igdb_pair

SEARCH_TIMEOUT_SECONDS = 5.0
OVERALL_TIMEOUT_SECONDS = 6.0
MATCH_ENRICHMENT_TIMEOUT_SECONDS = 8.0
MATCH_ENRICHMENT_OVERALL_TIMEOUT_SECONDS = 14.0
MAX_SEARCH_ROWS = 5

_QID_PATTERN = re.compile(r"^Q[1-9][0-9]*$")
_WIKIDATA_TIME_YEAR = re.compile(r"^\+(?P<year>[0-9]{1,4})-")


@dataclass(frozen=True)
class WikidataIdentityServiceWarning:
    category: Literal["identity_no_matches", "identity_partial"]
    message: str


type WikidataSearchServiceFailureStage = Literal[
    "search_deadline",
    "search_transport",
    "search_response",
    "search_projection",
    "search_finalize",
    "search_unclassified",
]
type WikidataMatchEnrichmentServiceFailureStage = Literal[
    "match_enrichment_capability",
    "match_enrichment_deadline",
    "match_enrichment_transport",
    "match_enrichment_response",
    "match_enrichment_envelope",
    "match_enrichment_unclassified",
]
type WikidataMatchEnrichmentEnvelopeFailureReason = Literal[
    "unexpected_top_level_member",
    "entities_missing",
    "entities_wrong_type",
    "unrequested_entity_member",
]
type WikidataIdentityServiceFailureStage = (
    WikidataSearchServiceFailureStage | WikidataMatchEnrichmentServiceFailureStage
)

WIKIDATA_SEARCH_SERVICE_FAILURE_STAGES: tuple[
    WikidataSearchServiceFailureStage, ...
] = (
    "search_deadline",
    "search_transport",
    "search_response",
    "search_projection",
    "search_finalize",
    "search_unclassified",
)
WIKIDATA_MATCH_ENRICHMENT_SERVICE_FAILURE_STAGES: tuple[
    WikidataMatchEnrichmentServiceFailureStage, ...
] = (
    "match_enrichment_capability",
    "match_enrichment_deadline",
    "match_enrichment_transport",
    "match_enrichment_response",
    "match_enrichment_envelope",
    "match_enrichment_unclassified",
)
WIKIDATA_MATCH_ENRICHMENT_ENVELOPE_FAILURE_REASONS: tuple[
    WikidataMatchEnrichmentEnvelopeFailureReason, ...
] = (
    "unexpected_top_level_member",
    "entities_missing",
    "entities_wrong_type",
    "unrequested_entity_member",
)
WIKIDATA_IDENTITY_SERVICE_FAILURE_STAGES = (
    *WIKIDATA_SEARCH_SERVICE_FAILURE_STAGES,
    *WIKIDATA_MATCH_ENRICHMENT_SERVICE_FAILURE_STAGES,
)


@dataclass(frozen=True)
class WikidataMatchEnrichmentProjectionFailureCount:
    stage: WikidataGameProfileProjectionStage
    omitted_entity_count: int

    def __post_init__(self) -> None:
        if (
            self.stage not in WIKIDATA_GAME_PROFILE_PROJECTION_STAGES
            or type(self.omitted_entity_count) is not int
            or not 1 <= self.omitted_entity_count <= MAX_SEARCH_ROWS
        ):
            raise ValueError


@dataclass(frozen=True)
class WikidataMatchEnrichmentServiceFailure:
    stage: WikidataMatchEnrichmentServiceFailureStage
    error_category: WikidataIdentityErrorCategory | None
    envelope_reason: WikidataMatchEnrichmentEnvelopeFailureReason | None = None

    def __post_init__(self) -> None:
        if (
            self.stage not in WIKIDATA_MATCH_ENRICHMENT_SERVICE_FAILURE_STAGES
            or (
                self.envelope_reason is not None
                and self.envelope_reason
                not in WIKIDATA_MATCH_ENRICHMENT_ENVELOPE_FAILURE_REASONS
            )
            or (self.stage == "match_enrichment_envelope")
            != (self.envelope_reason is not None)
        ):
            raise ValueError


@dataclass(frozen=True)
class WikidataIdentityServiceResult:
    data: WikidataIdentityResolveData
    warnings: tuple[WikidataIdentityServiceWarning, ...] = ()
    match_enrichments: tuple[WikidataMatchEnrichment, ...] = ()
    match_enrichment_projection_failure_counts: tuple[
        WikidataMatchEnrichmentProjectionFailureCount, ...
    ] = ()
    match_enrichment_service_failure: WikidataMatchEnrichmentServiceFailure | None = (
        None
    )


@dataclass(frozen=True)
class WikidataMatchEnrichment:
    wikidata_id: str
    titles: tuple[str, ...]
    first_release_year: int | None
    entity_class: Literal["video game"] | None
    is_video_game: bool
    igdb_game_ids: tuple[str, ...]
    steam_application_ids: tuple[str, ...] = ()
    instance_of_ids: tuple[str, ...] = ()
    igdb_primary_pair: IgdbPair | None = None


@dataclass(frozen=True)
class WikidataIdentityServiceError(Exception):
    category: WikidataIdentityErrorCategory
    message: str
    status_code: int
    field: str | None = None
    failure_stage: WikidataIdentityServiceFailureStage | None = dataclass_field(
        default=None,
        repr=False,
    )
    envelope_reason: WikidataMatchEnrichmentEnvelopeFailureReason | None = (
        dataclass_field(default=None, repr=False)
    )

    def __post_init__(self) -> None:
        if (
            (
                self.failure_stage is not None
                and self.failure_stage not in WIKIDATA_IDENTITY_SERVICE_FAILURE_STAGES
            )
            or (
                self.envelope_reason is not None
                and self.envelope_reason
                not in WIKIDATA_MATCH_ENRICHMENT_ENVELOPE_FAILURE_REASONS
            )
            or (self.failure_stage == "match_enrichment_envelope")
            != (self.envelope_reason is not None)
        ):
            raise ValueError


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


def _validate_response_bytes(
    response: WikidataHttpResponse,
    cap: int,
    *,
    failure_stage: Literal["search_response", "match_enrichment_response"],
) -> None:
    if response.content_length is not None:
        try:
            declared = int(response.content_length, 10)
        except ValueError as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
                failure_stage=failure_stage,
            ) from exc
        if declared < 0 or declared > cap:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
                failure_stage=failure_stage,
            )
    if len(response.body) > cap:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
            failure_stage=failure_stage,
        )


def _json_payload(
    response: WikidataHttpResponse,
    cap: int,
    *,
    failure_stage: Literal["search_response", "match_enrichment_response"],
) -> dict[str, Any]:
    _validate_response_bytes(response, cap, failure_stage=failure_stage)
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
            failure_stage=failure_stage,
        )
    if response.status_code != 200:
        raise WikidataIdentityServiceError(
            "identity_upstream",
            (
                "Wikidata could not complete the bounded identity lookup. "
                "No retry was attempted."
            ),
            503,
            failure_stage=failure_stage,
        )
    media_type = (response.content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if media_type != "application/json":
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
            failure_stage=failure_stage,
        )
    try:
        payload = json.loads(response.body.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
            failure_stage=failure_stage,
        ) from exc
    if type(payload) is not dict:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
            failure_stage=failure_stage,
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
                failure_stage=failure_stage,
            )
        raise WikidataIdentityServiceError(
            "identity_upstream",
            (
                "Wikidata could not complete the bounded identity lookup. "
                "No retry was attempted."
            ),
            503,
            failure_stage=failure_stage,
        )
    return payload


def _search_projections(
    payload: dict[str, Any],
    *,
    allow_title_search: bool = False,
) -> tuple[tuple[_SearchProjection, ...], int]:
    rows = payload.get("search")
    if allow_title_search and "query" in payload and "search" not in payload:
        query = payload["query"]
        rows = query.get("search") if type(query) is dict else None
        if type(rows) is list and len(rows) <= MAX_SEARCH_ROWS:
            # Only discovery IDs survive. Labels come from the existing exact-QID
            # enrichment, never snippets, page titles or a guessed translation.
            rows = [
                {"id": row.get("title"), "label": row.get("title")}
                if type(row) is dict and type(row.get("ns")) is int and row["ns"] == 0
                else None
                for row in rows
            ]
    if type(rows) is not list or len(rows) > MAX_SEARCH_ROWS:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded search response.",
            502,
            failure_stage="search_projection",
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


def _stable_titles(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = value.casefold()
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append(value)
        if len(result) == 12:
            break
    return tuple(result)


def _first_precise_publication_year(values: tuple[Any, ...]) -> int | None:
    years: list[int] = []
    for value in values:
        if (
            value.precision < 9
            or value.before != 0
            or value.after != 0
            or value.timezone != 0
        ):
            continue
        match = _WIKIDATA_TIME_YEAR.match(value.source_time)
        if match is None:
            continue
        year = int(match.group("year"), 10)
        if 1970 <= year <= 9999:
            years.append(year)
    return min(years) if years else None


def _match_enrichment_from_profile(
    profile: ProjectedWikidataGameProfile,
    raw_entity: Any,
    qid: str,
    requested_language: str,
) -> WikidataMatchEnrichment:
    projection = profile.structured_projection
    raw_mapping = cast(dict[str, Any], raw_entity)
    raw_labels = cast(dict[str, Any], raw_mapping.get("labels", {}))
    ordered_label_languages = sorted(
        raw_labels,
        key=lambda value: (
            0 if value == requested_language else 1 if value == "en" else 2,
            value,
        ),
    )
    label_values = tuple(
        _safe_text(raw_labels[language].get("value"), "title")
        for language in ordered_label_languages
        if type(raw_labels[language]) is dict
    )
    titles = _stable_titles(
        (
            projection.canonical_title,
            *label_values,
            *projection.aliases,
            *(value.text for value in projection.titles),
        )
    )
    instance_of = {value.qid for value in projection.instance_of}
    is_video_game = "Q7889" in instance_of
    igdb_game_ids = tuple(
        value
        for value in projection.igdb_game_ids
        if re.fullmatch(r"[1-9][0-9]*", value) is not None
    )
    return WikidataMatchEnrichment(
        wikidata_id=qid,
        titles=titles,
        first_release_year=_first_precise_publication_year(
            projection.publication_dates
        ),
        entity_class="video game" if is_video_game else None,
        is_video_game=is_video_game,
        igdb_game_ids=igdb_game_ids,
        steam_application_ids=projection.steam_application_ids,
        instance_of_ids=tuple(sorted(instance_of)),
        igdb_primary_pair=primary_igdb_pair(
            projection, raw_labels.get("en", {}).get("value")
        ),
    )


def _ordered_projection_failure_counts(
    counts: dict[WikidataGameProfileProjectionStage, int],
) -> tuple[WikidataMatchEnrichmentProjectionFailureCount, ...]:
    return tuple(
        WikidataMatchEnrichmentProjectionFailureCount(
            stage=stage,
            omitted_entity_count=counts[stage],
        )
        for stage in WIKIDATA_GAME_PROFILE_PROJECTION_STAGES
        if stage in counts
    )


def _match_enrichment_envelope_error(
    reason: WikidataMatchEnrichmentEnvelopeFailureReason,
) -> WikidataIdentityServiceError:
    return WikidataIdentityServiceError(
        "identity_response_invalid",
        "Wikidata returned an invalid bounded match-enrichment response.",
        502,
        failure_stage="match_enrichment_envelope",
        envelope_reason=reason,
    )


def _match_enrichment_projections(
    payload: dict[str, Any],
    requested_qids: tuple[str, ...],
    requested_language: str,
) -> tuple[
    tuple[WikidataMatchEnrichment, ...],
    int,
    tuple[WikidataMatchEnrichmentProjectionFailureCount, ...],
]:
    if not set(payload).issubset({"entities", "success", "warnings"}):
        raise _match_enrichment_envelope_error("unexpected_top_level_member")
    if "entities" not in payload:
        raise _match_enrichment_envelope_error("entities_missing")
    entities = payload["entities"]
    if type(entities) is not dict:
        raise _match_enrichment_envelope_error("entities_wrong_type")
    if not set(entities).issubset(requested_qids):
        raise _match_enrichment_envelope_error("unrequested_entity_member")
    projected: list[WikidataMatchEnrichment] = []
    failure_counts: dict[WikidataGameProfileProjectionStage, int] = {}
    retrieved_at = datetime.now(UTC)
    for qid in requested_qids:
        raw_entity = entities.get(qid)
        if raw_entity is None:
            failure_counts["entity_missing"] = (
                failure_counts.get("entity_missing", 0) + 1
            )
            continue
        try:
            profile = project_wikidata_game_profile(
                {"entities": {qid: raw_entity}},
                qid,
                requested_language,
                retrieved_at=retrieved_at,
                include_statement_contexts=True,
            )
        except WikidataGameProfileProjectionError as exc:
            stage = exc.stage or "exact_qid_projection_unclassified"
            failure_counts[stage] = failure_counts.get(stage, 0) + 1
            continue
        except Exception:
            stage = "exact_qid_projection_unclassified"
            failure_counts[stage] = failure_counts.get(stage, 0) + 1
            continue
        try:
            projected.append(
                _match_enrichment_from_profile(
                    profile,
                    raw_entity,
                    qid,
                    requested_language,
                )
            )
        except Exception:
            stage = "match_enrichment_post_projection"
            failure_counts[stage] = failure_counts.get(stage, 0) + 1
    ordered_counts = _ordered_projection_failure_counts(failure_counts)
    omitted = sum(count.omitted_entity_count for count in ordered_counts)
    return tuple(projected), omitted, ordered_counts


class WikidataIdentityService:
    """Own one explicit, serial, request-scoped Wikidata identity lookup."""

    def __init__(
        self,
        client: WikidataIdentityClient,
        *,
        clock: Callable[[], float] = time.monotonic,
        source_scope: Callable[[], AbstractAsyncContextManager[None]] | None = None,
    ) -> None:
        self._source_scope = source_scope or nullcontext
        self._client = client
        self._clock = clock
        self._active_guard = threading.Lock()

    def _remaining_timeout(
        self,
        deadline: float,
        stage_cap: float,
        *,
        failure_stage: Literal["search_deadline", "match_enrichment_deadline"],
    ) -> float:
        remaining = deadline - self._clock()
        if remaining <= 0:
            raise WikidataIdentityServiceError(
                "identity_timeout",
                "The bounded Wikidata identity lookup exceeded its overall deadline.",
                503,
                failure_stage=failure_stage,
            )
        return min(stage_cap, remaining)

    async def _call_stage(
        self,
        factory: Callable[[float], Awaitable[WikidataHttpResponse]],
        *,
        deadline: float,
        stage_cap: float,
        deadline_failure_stage: Literal["search_deadline", "match_enrichment_deadline"],
    ) -> WikidataHttpResponse:
        timeout_seconds = self._remaining_timeout(
            deadline,
            stage_cap,
            failure_stage=deadline_failure_stage,
        )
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
        deadline_failure_stage: Literal["search_deadline", "match_enrichment_deadline"],
        transport_failure_stage: Literal[
            "search_transport", "match_enrichment_transport"
        ],
    ) -> WikidataHttpResponse:
        try:
            return await self._call_stage(
                factory,
                deadline=deadline,
                stage_cap=stage_cap,
                deadline_failure_stage=deadline_failure_stage,
            )
        except WikidataTransportTimeoutError as exc:
            raise WikidataIdentityServiceError(
                "identity_timeout",
                (
                    "The bounded Wikidata identity lookup timed out. "
                    "No retry was attempted."
                ),
                503,
                failure_stage=transport_failure_stage,
            ) from exc
        except WikidataTransportResponseInvalidError as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
                failure_stage=transport_failure_stage,
            ) from exc
        except WikidataTransportUpstreamError as exc:
            raise WikidataIdentityServiceError(
                "identity_upstream",
                (
                    "Wikidata could not complete the bounded identity lookup. "
                    "No retry was attempted."
                ),
                503,
                failure_stage=transport_failure_stage,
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
                failure_stage=transport_failure_stage,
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
            async with self._source_scope():
                return await self._resolve(request, include_match_enrichment=False)
        finally:
            self._active_guard.release()

    async def resolve_for_matching(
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
            async with self._source_scope():
                return await self._resolve(request, include_match_enrichment=True)
        finally:
            self._active_guard.release()

    async def _resolve(
        self,
        request: WikidataIdentityResolveRequest,
        *,
        include_match_enrichment: bool,
    ) -> WikidataIdentityServiceResult:
        deadline = self._clock() + (
            MATCH_ENRICHMENT_OVERALL_TIMEOUT_SECONDS
            if include_match_enrichment
            else OVERALL_TIMEOUT_SECONDS
        )
        upstream_language = request.language.lower()
        search_response = await self._bounded_call(
            lambda timeout: self._client.search_entities(
                request.game_name,
                upstream_language,
                timeout_seconds=timeout,
            ),
            deadline=deadline,
            stage_cap=SEARCH_TIMEOUT_SECONDS,
            deadline_failure_stage="search_deadline",
            transport_failure_stage="search_transport",
        )
        search_payload = _json_payload(
            search_response,
            SEARCH_RESPONSE_BYTES,
            failure_stage="search_response",
        )
        try:
            projections, partial_count = _search_projections(
                search_payload, allow_title_search=include_match_enrichment
            )
        except WikidataIdentityServiceError:
            raise
        except Exception as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded search response.",
                502,
                failure_stage="search_unclassified",
            ) from exc
        candidates: list[WikidataIdentityCandidate] = []
        try:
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
        except Exception as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded search response.",
                502,
                failure_stage="search_unclassified",
            ) from exc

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
        except Exception as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                (
                    "The projected Wikidata identity response exceeded its "
                    "bounded contract."
                ),
                502,
                failure_stage="search_finalize",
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
        match_enrichments: tuple[WikidataMatchEnrichment, ...] = ()
        match_enrichment_projection_failure_counts: tuple[
            WikidataMatchEnrichmentProjectionFailureCount, ...
        ] = ()
        match_enrichment_service_failure: (
            WikidataMatchEnrichmentServiceFailure | None
        ) = None
        if include_match_enrichment and data.candidates:
            enrichment_partial = 0
            enrichment_failed = not isinstance(
                self._client, WikidataMatchEnrichmentClient
            )
            if enrichment_failed:
                match_enrichment_service_failure = (
                    WikidataMatchEnrichmentServiceFailure(
                        stage="match_enrichment_capability",
                        error_category=None,
                    )
                )
            requested_qids = tuple(
                candidate.wikidata_id for candidate in data.candidates
            )
            if not enrichment_failed:
                enrichment_client = cast(WikidataMatchEnrichmentClient, self._client)
                try:
                    enrichment_response = await self._bounded_call(
                        lambda timeout: enrichment_client.get_match_entities(
                            requested_qids,
                            request.language,
                            timeout_seconds=timeout,
                        ),
                        deadline=deadline,
                        stage_cap=MATCH_ENRICHMENT_TIMEOUT_SECONDS,
                        deadline_failure_stage="match_enrichment_deadline",
                        transport_failure_stage="match_enrichment_transport",
                    )
                    enrichment_payload = _json_payload(
                        enrichment_response,
                        MATCH_ENRICHMENT_RESPONSE_BYTES,
                        failure_stage="match_enrichment_response",
                    )
                    (
                        match_enrichments,
                        enrichment_partial,
                        match_enrichment_projection_failure_counts,
                    ) = _match_enrichment_projections(
                        enrichment_payload,
                        requested_qids,
                        request.language,
                    )
                except WikidataIdentityServiceError as exc:
                    enrichment_failed = True
                    failure_stage = exc.failure_stage
                    if (
                        failure_stage
                        not in WIKIDATA_MATCH_ENRICHMENT_SERVICE_FAILURE_STAGES
                    ):
                        failure_stage = "match_enrichment_unclassified"
                    match_enrichment_service_failure = (
                        WikidataMatchEnrichmentServiceFailure(
                            stage=cast(
                                WikidataMatchEnrichmentServiceFailureStage,
                                failure_stage,
                            ),
                            error_category=exc.category,
                            envelope_reason=(
                                exc.envelope_reason
                                if failure_stage == "match_enrichment_envelope"
                                else None
                            ),
                        )
                    )
                except Exception:
                    enrichment_failed = True
                    match_enrichment_service_failure = (
                        WikidataMatchEnrichmentServiceFailure(
                            stage="match_enrichment_unclassified",
                            error_category="identity_response_invalid",
                        )
                    )
            if enrichment_failed or enrichment_partial:
                warnings.append(
                    WikidataIdentityServiceWarning(
                        "identity_partial",
                        (
                            "Wikidata match enrichment was unavailable or partially "
                            "omitted; bounded discovery candidates were retained."
                        ),
                    )
                )
        if "query" in search_payload:
            labels = {
                row.wikidata_id: row.titles[0]
                for row in match_enrichments
                if row.titles
            }
            named = tuple(
                WikidataIdentityCandidate.model_validate(
                    {**row.model_dump(), "display_title": labels[row.wikidata_id]}
                )
                for row in data.candidates
                if row.wikidata_id in labels
            )
            if len(named) != len(data.candidates) and not any(
                warning.category == "identity_partial" for warning in warnings
            ):
                warnings.append(
                    WikidataIdentityServiceWarning(
                        "identity_partial",
                        "Wikidata title matches without verified labels were omitted.",
                    )
                )
            data = WikidataIdentityResolveData(
                requested_language=request.language, candidates=named
            )
            if (
                len(data.model_dump_json().encode("utf-8"))
                > MAX_PROJECTED_RESPONSE_BYTES
            ):
                raise WikidataIdentityServiceError(
                    "identity_response_invalid",
                    "The projected Wikidata title matches exceeded their byte bound.",
                    502,
                    failure_stage="search_finalize",
                )
        return WikidataIdentityServiceResult(
            data=data,
            warnings=tuple(warnings),
            match_enrichments=match_enrichments,
            match_enrichment_projection_failure_counts=(
                match_enrichment_projection_failure_counts
            ),
            match_enrichment_service_failure=match_enrichment_service_failure,
        )
