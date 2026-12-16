"""Deterministic aggregation over the current IGDB and Wikidata identity services."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal, Protocol, cast

from pydantic import ValidationError

from game_market_intel.identity.discovery_observation import emit_discovery
from game_market_intel.identity.discovery_priority import (
    match_priority,
    source_identity_request,
)
from game_market_intel.identity.game_match_models import (
    GameIdentityMatch,
    GameIdentityMatchCapabilities,
    GameIdentityMatchMetadata,
    GameIdentityMatchRelation,
    GameIdentityMatchResolveData,
    GameIdentityMatchResolveRequest,
    GameLikeness,
    IgdbProviderIdentityRecord,
    IgdbRecordProvenance,
    MatchClassification,
    ProviderExternalIdentifier,
    ProviderIdentityRecord,
    ProviderName,
    ProviderNamedReference,
    ProviderRelationContext,
    ProviderTerminalState,
    ProviderTerminalStatus,
    ReportGenerationReasonCode,
    RuntimeReportReasonCode,
    WikidataProviderIdentityRecord,
    WikidataRecordProvenance,
)
from game_market_intel.identity.models import (
    IdentityCandidate,
    IdentityErrorCategory,
    IdentityNamedReference,
    IdentityResolveData,
    IdentityResolveRequest,
    IgdbIdIdentityRequest,
    NameIdentityRequest,
)
from game_market_intel.identity.name_normalization import discovery_search_name
from game_market_intel.identity.reviewed_title_lookup import reviewed_title_request
from game_market_intel.identity.service import (
    IdentityServiceError,
    IdentityServiceResult,
    project_identity_service_error_message,
)
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
    WikidataMatchEnrichment,
)
from game_market_intel.identity.wikidata_models import (
    WikidataIdentityResolveData,
    WikidataIdentityResolveRequest,
)
from game_market_intel.services.source_budgets import SEARCH_SCOPE_SECONDS
from game_market_intel.sources.wikidata_igdb_links import IgdbPair

QueryBranch = Literal[
    "original_name", "source_name", "source_id", "reviewed_title_id", "not_completed"
]

AGGREGATE_OVERALL_TIMEOUT_SECONDS = 21.0
SOURCE_NAME_WAIT_SECONDS = 4.0
_WIKIDATA_EXTERNAL_IDENTIFIER_SYSTEM = "wikidata"
_IGDB_EXTERNAL_IDENTIFIER_SYSTEM = "igdb"

_LIKELY_GAME_PHRASES = (
    "video game",
    "video-game",
    "computer game",
    "computer-game",
)
_LIKELY_NON_GAME_PHRASES = (
    "film",
    "novel",
    "person",
    "human",
    "album",
    "song",
    "television film",
    "television series",
    "television program",
)
_CHINESE_LIKELY_GAME_PHRASES = (
    "电子游戏",
    "视频游戏",
    "计算机游戏",
    "电脑游戏",
    "電子遊戲",
    "視頻遊戲",
    "計算機遊戲",
    "電腦遊戲",
)
_CHINESE_LIKELY_NON_GAME_PHRASES = (
    "电影",
    "小说",
    "歌曲",
    "音乐专辑",
    "电视剧",
    "电视电影",
    "电视节目",
    "虚构人物",
    "電影",
    "小說",
    "音樂專輯",
    "電視劇",
    "電視電影",
    "電視節目",
    "虛構人物",
)
_GAMEPLAY_PERSON_PHRASES = (
    "first person",
    "first-person",
    "third person",
    "third-person",
)
_COMPOUND_SAFE_NON_GAME_PHRASES = frozenset({"person", "human"})


@dataclass(frozen=True)
class GameIdentityMatchServiceWarning:
    category: Literal[
        "identity_no_matches",
        "identity_partial",
        "identity_provider_failure_count",
        "identity_provider_unavailable_count",
    ]
    message: str


@dataclass(frozen=True)
class GameIdentityMatchServiceResult:
    data: GameIdentityMatchResolveData
    warnings: tuple[GameIdentityMatchServiceWarning, ...] = ()


@dataclass(frozen=True)
class GameIdentityMatchServiceError(Exception):
    category: IdentityErrorCategory
    message: str
    status_code: int
    field: str | None = None


@dataclass(frozen=True)
class _ProviderAttempt:
    provider: ProviderName
    status: ProviderTerminalState
    data: IdentityResolveData | WikidataIdentityResolveData | None
    warning_categories: tuple[str, ...]
    error_category: IdentityErrorCategory | None
    message: str
    match_enrichments: tuple[WikidataMatchEnrichment, ...] = ()
    source_name_lookup: bool = False
    query_branch: QueryBranch = "original_name"


@dataclass(frozen=True)
class _MatchSpec:
    classification: MatchClassification
    members: tuple[ProviderIdentityRecord, ...]
    reason_codes: tuple[str, ...]
    explanations: tuple[str, ...]
    ambiguity_reason_codes: tuple[str, ...] = ()
    ambiguity_notes: tuple[str, ...] = ()
    hard_conflict_reason_codes: tuple[str, ...] = ()


class IdentityResolver(Protocol):
    async def resolve(
        self, request: IdentityResolveRequest
    ) -> IdentityServiceResult: ...


class GameIdentityMatchService:
    """Own one aggregate request without owning either provider transport."""

    def __init__(
        self,
        identity_service: IdentityResolver,
        wikidata_identity_service: WikidataIdentityService,
        *,
        igdb_only: bool = False,
        wikidata_alias_service: WikidataIdentityService | None = None,
        source_deadline: float | None = None,
        name_only: bool = False,
    ) -> None:
        self._name_only = name_only
        self._source_deadline = source_deadline
        self._identity_service = identity_service
        self._wikidata_identity_service = wikidata_identity_service
        self._wikidata_alias_service = wikidata_alias_service
        self._igdb_only = igdb_only
        self._active_guard = threading.Lock()

    async def resolve(
        self, request: GameIdentityMatchResolveRequest
    ) -> GameIdentityMatchServiceResult:
        if not self._active_guard.acquire(blocking=False):
            raise GameIdentityMatchServiceError(
                "identity_busy",
                "Another provider-neutral game match search is active.",
                409,
            )
        try:
            return await self._resolve(request)
        finally:
            self._active_guard.release()

    async def _resolve(
        self, request: GameIdentityMatchResolveRequest
    ) -> GameIdentityMatchServiceResult:
        igdb_request, wikidata_request = request.provider_requests()
        now = asyncio.get_running_loop().time()
        # Only the scheduled BFF supplies a parent deadline. Provider HTTP caps
        # remain unchanged; queue waiting cannot reset this request's clock.
        budget = (
            AGGREGATE_OVERALL_TIMEOUT_SECONDS
            if self._source_deadline is None
            else min(SEARCH_SCOPE_SECONDS, max(0.0, self._source_deadline - now))
        )
        deadline = now + budget
        tasks: dict[ProviderName, asyncio.Task[_ProviderAttempt]] = {}
        if not self._igdb_only:
            tasks["wikidata"] = asyncio.create_task(
                self._resolve_wikidata(wikidata_request),
                name="g11a-wikidata-identity",
            )
        # A name-only draw cannot be converted to a catalog ID or a title
        # suggested by an independent source. Preserve the submitted hints.
        if self._name_only:
            search = self._resolve_igdb(
                igdb_request.model_copy(update={"game_name": request.game_name})
            )
        else:
            reviewed = reviewed_title_request(
                NameIdentityRequest(
                    mode="name",
                    game_name=request.game_name,
                    release_or_edition=request.release_or_edition,
                )
            )
            if reviewed is not None:
                search = self._resolve_igdb(reviewed, branch="reviewed_title_id")
            elif "wikidata" in tasks:
                search = self._resolve_igdb_with_names(igdb_request, tasks["wikidata"])
            else:
                search = self._resolve_igdb(igdb_request)
        tasks["igdb"] = asyncio.create_task(search, name="g11a-igdb-identity")
        pending: set[asyncio.Task[_ProviderAttempt]] = set()
        try:
            _, pending = await asyncio.wait(set(tasks.values()), timeout=budget)
            if pending:
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
            attempts: dict[ProviderName, _ProviderAttempt] = {}
            for provider in ("wikidata", "igdb"):
                if provider not in tasks:
                    attempts[provider] = _ProviderAttempt(
                        provider=provider,
                        status="unavailable",
                        data=None,
                        warning_categories=(),
                        error_category="identity_configuration",
                        message="Wikidata is disabled for this source scope.",
                    )
                    continue
                task = tasks[provider]
                if task in pending:
                    attempts[provider] = replace(
                        _timeout_attempt(provider), query_branch="not_completed"
                    )
                elif task.cancelled():
                    attempts[provider] = replace(
                        _canceled_attempt(provider), query_branch="not_completed"
                    )
                else:
                    attempts[provider] = task.result()
            attempts["wikidata"] = await self._resolve_wikidata_alias(
                wikidata_request, attempts["wikidata"], attempts["igdb"], deadline
            )
        except asyncio.CancelledError:
            for task in tasks.values():
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks.values(), return_exceptions=True)
            raise
        except Exception as exc:
            for task in tasks.values():
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks.values(), return_exceptions=True)
            raise GameIdentityMatchServiceError(
                "identity_response_invalid",
                "The provider-neutral identity result could not be validated.",
                502,
            ) from exc
        try:
            data = aggregate_game_identity_matches(
                request,
                wikidata_attempt=attempts["wikidata"],
                igdb_attempt=attempts["igdb"],
            )
        except (ValidationError, ValueError, TypeError, UnicodeError) as exc:
            raise GameIdentityMatchServiceError(
                "identity_response_invalid",
                "The provider-neutral identity result could not be validated.",
                502,
            ) from exc
        _log_discovery(request, attempts, data)
        return GameIdentityMatchServiceResult(
            data=data,
            warnings=_aggregate_warnings(data.provider_statuses, len(data.matches)),
        )

    async def _resolve_igdb_with_names(
        self,
        request: NameIdentityRequest,
        wikidata_task: asyncio.Task[_ProviderAttempt],
    ) -> _ProviderAttempt:
        try:
            wikidata = await asyncio.wait_for(
                asyncio.shield(wikidata_task), timeout=SOURCE_NAME_WAIT_SECONDS
            )
        except TimeoutError:
            # A slow secondary source must not prevent the original IGDB search.
            return await self._resolve_igdb(request)
        if wikidata.status == "completed" and isinstance(
            wikidata.data, WikidataIdentityResolveData
        ):
            exact = source_identity_request(
                request, wikidata.data, wikidata.match_enrichments
            )
            if exact is not None:
                return await self._resolve_igdb(exact, branch="source_id")
        query = (
            _source_name_request(request, wikidata)
            if _has_han_name(request.game_name)
            else request
        )
        return await self._resolve_igdb(
            query, branch="source_name" if query != request else "original_name"
        )

    async def _resolve_igdb(
        self, request: IdentityResolveRequest, *, branch: QueryBranch = "original_name"
    ) -> _ProviderAttempt:
        try:
            result = await self._identity_service.resolve(request)
        except IdentityServiceError as exc:
            status: ProviderTerminalState = (
                "unavailable" if exc.category == "identity_configuration" else "failed"
            )
            return _ProviderAttempt(
                provider="igdb",
                status=status,
                data=None,
                warning_categories=(),
                error_category=exc.category,
                message=_igdb_service_error_message(exc),
                query_branch=branch,
            )
        if isinstance(request, IgdbIdIdentityRequest):
            # The aggregate operation remains a user name search. The resolver
            # has independently checked the exact native ID and its core fields.
            result = IdentityServiceResult(
                data=IdentityResolveData(
                    request_mode="name", candidates=result.data.candidates
                ),
                warnings=result.warnings,
            )
        return replace(_successful_attempt("igdb", result), query_branch=branch)

    async def _resolve_wikidata_alias(
        self,
        request: WikidataIdentityResolveRequest,
        wikidata: _ProviderAttempt,
        igdb: _ProviderAttempt,
        deadline: float,
    ) -> _ProviderAttempt:
        service = self._wikidata_alias_service
        if (
            service is None
            or self._igdb_only
            or wikidata.status != "empty"
            or not isinstance(wikidata.data, WikidataIdentityResolveData)
            or wikidata.data.candidates
            or any(c != "identity_no_matches" for c in wikidata.warning_categories)
            or wikidata.match_enrichments
            or igdb.status != "completed"
            or igdb.warning_categories
            or not isinstance(igdb.data, IdentityResolveData)
            or len(igdb.data.candidates) != 1
        ):
            return wikidata
        candidate = igdb.data.candidates[0]
        context = candidate.version_or_parent_context
        title = candidate.canonical_title
        if (
            candidate.entity_class not in {"main/base game", "unknown"}
            or context.version_parent is not None
            or context.parent_game is not None
            or context.version_title is not None
            or _has_han_name(title)
            or not any("LATIN" in unicodedata.name(char, "") for char in title)
            or title.casefold().strip() == request.game_name.casefold().strip()
        ):
            return wikidata
        try:
            alias = WikidataIdentityResolveRequest(
                game_name=title, language=request.language
            )
        except ValidationError:
            return wikidata
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            return wikidata
        # One source-derived name under the original deadline and operation.
        # Matching still needs independent exact IDs; the name proves no link.
        try:
            result = await asyncio.wait_for(
                self._resolve_wikidata(alias, service=service), timeout=remaining
            )
            return replace(result, source_name_lookup=True)
        except TimeoutError:
            return replace(_timeout_attempt("wikidata"), source_name_lookup=True)

    async def _resolve_wikidata(
        self,
        request: WikidataIdentityResolveRequest,
        *,
        service: WikidataIdentityService | None = None,
    ) -> _ProviderAttempt:
        try:
            result = await (
                service if service is not None else self._wikidata_identity_service
            ).resolve_for_matching(request)
        except WikidataIdentityServiceError as exc:
            return _ProviderAttempt(
                provider="wikidata",
                status="failed",
                data=None,
                warning_categories=(),
                error_category=cast(IdentityErrorCategory, exc.category),
                message=_provider_error_message(
                    "wikidata", "failed", cast(IdentityErrorCategory, exc.category)
                ),
            )
        return _successful_attempt("wikidata", result)


def _log_discovery(
    request: GameIdentityMatchResolveRequest,
    attempts: dict[ProviderName, _ProviderAttempt],
    data: GameIdentityMatchResolveData,
) -> None:
    """Finite diagnostic projection: no names, IDs, raw responses or credentials."""
    normalized = discovery_search_name(request.game_name)
    query, _ = request.provider_requests()
    emit_discovery(
        {
            "normalized": normalized != request.game_name,
            "reviewed_name_expansion": query.game_name != normalized,
            "igdb_branch": attempts["igdb"].query_branch,
            "wikidata_alias_lookup": attempts["wikidata"].source_name_lookup,
            "providers": [
                {
                    "provider": status.provider,
                    "status": status.status,
                    "error": status.error_category,
                    "warning_count": len(status.warning_categories),
                }
                for status in data.provider_statuses
            ],
            "retained_records": len(data.provider_records),
            "matches": len(data.matches),
            "conflicted_matches": sum(
                bool(match.hard_conflict_reason_codes) for match in data.matches
            ),
            "ambiguous_matches": sum(
                bool(match.ambiguity_reason_codes) for match in data.matches
            ),
        },
    )


def _has_han_name(value: str) -> bool:
    return any("CJK UNIFIED IDEOGRAPH" in unicodedata.name(char, "") for char in value)


def _source_name_request(
    request: NameIdentityRequest, attempt: _ProviderAttempt
) -> NameIdentityRequest:
    if attempt.status != "completed":
        return request
    games = [
        item
        for item in attempt.match_enrichments
        if item.is_video_game and item.entity_class == "video game"
    ]
    # Never choose the first of several games, nor use a novel's title as a game.
    if len(games) != 1 or not isinstance(attempt.data, WikidataIdentityResolveData):
        return request
    # An unenriched game/unknown candidate is still an alternative, not absence.
    if any(
        candidate.wikidata_id != games[0].wikidata_id
        and classify_wikidata_game_likeness(
            candidate.description, requested_language=attempt.data.requested_language
        )[0]
        != "likely_non_game"
        for candidate in attempt.data.candidates
    ):
        return request
    for title in games[0].titles:
        if _has_han_name(title) or not any(
            "LATIN" in unicodedata.name(char, "") for char in title
        ):
            continue
        try:
            return NameIdentityRequest.model_validate(
                {**request.model_dump(), "game_name": title}
            )
        except ValidationError:
            continue
    return request


def _successful_attempt(
    provider: ProviderName,
    result: IdentityServiceResult | WikidataIdentityServiceResult,
) -> _ProviderAttempt:
    status: ProviderTerminalState = "completed" if result.data.candidates else "empty"
    label = _provider_label(provider)
    message = (
        f"{label} returned {len(result.data.candidates)} bounded identity record(s)."
        if result.data.candidates
        else f"{label} returned no bounded identity records."
    )
    return _ProviderAttempt(
        provider=provider,
        status=status,
        data=result.data,
        warning_categories=tuple(warning.category for warning in result.warnings),
        error_category=None,
        message=message,
        match_enrichments=(
            result.match_enrichments
            if isinstance(result, WikidataIdentityServiceResult)
            else ()
        ),
    )


def _provider_error_message(
    provider: ProviderName,
    status: ProviderTerminalState,
    category: IdentityErrorCategory,
) -> str:
    label = _provider_label(provider)
    if status == "unavailable":
        return f"{label} identity lookup is not configured for this backend process."
    messages: dict[IdentityErrorCategory, str] = {
        "identity_input": f"{label} rejected the bounded identity request.",
        "identity_configuration": f"{label} identity lookup is unavailable.",
        "identity_busy": f"{label} already has an active identity request.",
        "identity_source_queue_busy": (
            f"{label} source queue could not accept this lookup. "
            "No request was sent for this step."
        ),
        "identity_source_wait_expired": (
            f"{label} source waiting ended before this lookup could safely start. "
            "No request was sent for this step."
        ),
        "identity_authentication": (
            f"{label} authentication could not be completed safely."
        ),
        "identity_timeout": f"{label} did not finish within its bounded deadline.",
        "identity_rate_limited": f"{label} rate-limited the bounded identity request.",
        "identity_upstream": (
            f"{label} could not complete the bounded identity request."
        ),
        "identity_response_invalid": (
            f"{label} returned an invalid bounded identity response."
        ),
        "identity_cleanup_uncertain": (
            f"{label} token cleanup could not be confirmed safely."
        ),
    }
    return messages[category]


def _provider_label(provider: ProviderName) -> str:
    return "Wikidata" if provider == "wikidata" else "IGDB"


def _igdb_service_error_message(error: IdentityServiceError) -> str:
    """Project only the typed service-owned safe message with a canonical label."""

    safe_message = project_identity_service_error_message(error)
    if safe_message is not None:
        return f"{_provider_label('igdb')}: {safe_message}"
    status: ProviderTerminalState = (
        "unavailable" if error.category == "identity_configuration" else "failed"
    )
    return _provider_error_message("igdb", status, error.category)


def _timeout_attempt(provider: ProviderName) -> _ProviderAttempt:
    return _ProviderAttempt(
        provider=provider,
        status="failed",
        data=None,
        warning_categories=(),
        error_category="identity_timeout",
        message=_provider_error_message(provider, "failed", "identity_timeout"),
    )


def _canceled_attempt(provider: ProviderName) -> _ProviderAttempt:
    return _ProviderAttempt(
        provider=provider,
        status="canceled",
        data=None,
        warning_categories=(),
        error_category="identity_upstream",
        message=(
            f"{_provider_label(provider)} canceled its request without publishing "
            "records."
        ),
    )


def _canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8", "strict")


def _stable_id(prefix: str, value: object) -> str:
    return f"{prefix}-{hashlib.sha256(_canonical_json(value)).hexdigest()[:12]}"


def _request_identity(request: GameIdentityMatchResolveRequest) -> dict[str, object]:
    return {
        "game_name": request.game_name,
        "language": request.language,
        "platform": request.platform,
        "region": request.region,
        "release_or_edition": request.release_or_edition,
    }


def _record_id(
    request: GameIdentityMatchResolveRequest,
    provider: ProviderName,
    candidate_id: str,
    provider_record_id: int | str,
) -> str:
    return _stable_id(
        "pir",
        {
            "schema": "g11a-provider-record-v1",
            "request": _request_identity(request),
            "provider": provider,
            "source_candidate_id": candidate_id,
            "provider_record_id": provider_record_id,
        },
    )


def _first_release_year(candidate: IdentityCandidate) -> int | None:
    timestamp = candidate.release_context.first_release_date
    if timestamp is None:
        return None
    try:
        return datetime.fromtimestamp(timestamp, tz=UTC).year
    except (OverflowError, OSError, ValueError):
        return None


def _named_reference(
    value: IdentityNamedReference | None,
) -> ProviderNamedReference | None:
    if value is None:
        return None
    return ProviderNamedReference(
        provider_record_id=value.source_game_id,
        name=value.name,
    )


def _project_igdb_records(
    request: GameIdentityMatchResolveRequest,
    data: IdentityResolveData,
) -> tuple[IgdbProviderIdentityRecord, ...]:
    result: list[IgdbProviderIdentityRecord] = []
    for ordinal, candidate in enumerate(data.candidates):
        result.append(
            IgdbProviderIdentityRecord(
                record_id=_record_id(
                    request,
                    "igdb",
                    candidate.candidate_id,
                    candidate.source_game_id,
                ),
                provider_record_id=candidate.source_game_id,
                source_candidate_id=candidate.candidate_id,
                display_title=candidate.canonical_title,
                aliases=candidate.alternative_titles,
                localized_titles=candidate.localized_titles,
                entity_url=candidate.identity_provenance.entity_url,
                description=None,
                first_release_year=_first_release_year(candidate),
                developers=candidate.developer_names,
                publishers=candidate.publisher_names,
                platforms=candidate.platforms,
                entity_class=candidate.entity_class,
                entity_status=candidate.entity_status,
                release_assessment=candidate.release_context.assessment,
                external_identifiers=tuple(
                    ProviderExternalIdentifier(
                        source=item.source,
                        uid=item.uid,
                        name=item.name,
                    )
                    for item in candidate.external_ids
                ),
                provider_relation_context=ProviderRelationContext(
                    version_title=candidate.version_or_parent_context.version_title,
                    version_parent=_named_reference(
                        candidate.version_or_parent_context.version_parent
                    ),
                    parent_game=_named_reference(
                        candidate.version_or_parent_context.parent_game
                    ),
                ),
                provider_order=ordinal,
                game_likeness="likely_game",
                game_likeness_reason_code="igdb_games_identity_context",
                provenance=IgdbRecordProvenance(
                    entity_url=candidate.identity_provenance.entity_url
                ),
            )
        )
    return tuple(result)


def _phrase_present(
    normalized: str,
    phrase: str,
    *,
    hyphen_is_word: bool = False,
) -> bool:
    escaped = re.escape(phrase).replace(r"\ ", r"\s+")
    boundary = r"[\w-]" if hyphen_is_word else r"\w"
    return re.search(rf"(?<!{boundary}){escaped}(?!{boundary})", normalized) is not None


def _remove_gameplay_person_phrases(normalized: str) -> str:
    result = normalized
    for phrase in _GAMEPLAY_PERSON_PHRASES:
        escaped = re.escape(phrase).replace(r"\ ", r"\s+")
        result = re.sub(rf"(?<!\w){escaped}(?!\w)", " ", result)
    return " ".join(result.split())


def classify_wikidata_game_likeness(
    description: str | None,
    *,
    requested_language: str = "en",
) -> tuple[GameLikeness, str]:
    if description is None:
        return "uncertain", "wikidata_description_missing"
    normalized = unicodedata.normalize("NFKC", description).casefold()
    normalized = " ".join(normalized.split())
    game = any(_phrase_present(normalized, phrase) for phrase in _LIKELY_GAME_PHRASES)
    non_game_text = _remove_gameplay_person_phrases(normalized)
    non_game = any(
        _phrase_present(
            non_game_text,
            phrase,
            hyphen_is_word=phrase in _COMPOUND_SAFE_NON_GAME_PHRASES,
        )
        for phrase in _LIKELY_NON_GAME_PHRASES
    )
    # Search may return a fallback-language description. Recognize only the
    # explicit game/non-game phrases, independently of the presentation language.
    game = game or any(phrase in normalized for phrase in _CHINESE_LIKELY_GAME_PHRASES)
    non_game = non_game or any(
        phrase in normalized for phrase in _CHINESE_LIKELY_NON_GAME_PHRASES
    )
    if game and not non_game:
        return "likely_game", "wikidata_high_precision_game_phrase"
    if non_game and not game:
        return "likely_non_game", "wikidata_high_precision_non_game_phrase"
    return "uncertain", "wikidata_description_not_classifiable"


def _project_wikidata_records(
    request: GameIdentityMatchResolveRequest,
    data: WikidataIdentityResolveData,
    enrichments: tuple[WikidataMatchEnrichment, ...],
) -> tuple[WikidataProviderIdentityRecord, ...]:
    candidate_qids = {candidate.wikidata_id for candidate in data.candidates}
    enrichment_by_qid = {value.wikidata_id: value for value in enrichments}
    if len(enrichment_by_qid) != len(enrichments) or not set(
        enrichment_by_qid
    ).issubset(candidate_qids):
        raise ValueError(
            "Wikidata match enrichment does not match discovery candidates"
        )
    result: list[WikidataProviderIdentityRecord] = []
    for ordinal, candidate in enumerate(data.candidates):
        enrichment = enrichment_by_qid.get(candidate.wikidata_id)
        if enrichment is not None and enrichment.is_video_game != (
            enrichment.entity_class == "video game"
        ):
            raise ValueError("Wikidata match enrichment game classification disagrees")
        likeness: GameLikeness
        reason: str
        if enrichment is not None and enrichment.is_video_game:
            likeness, reason = "likely_game", "wikidata_instance_of_video_game"
        else:
            likeness, reason = classify_wikidata_game_likeness(
                candidate.description,
                requested_language=request.language,
            )
        aliases = (
            ()
            if enrichment is None
            else tuple(
                title
                for title in enrichment.titles
                if _normalized_match_text(title)
                != _normalized_match_text(candidate.display_title)
            )[:12]
        )
        result.append(
            WikidataProviderIdentityRecord(
                record_id=_record_id(
                    request,
                    "wikidata",
                    candidate.candidate_id,
                    candidate.wikidata_id,
                ),
                provider_record_id=candidate.wikidata_id,
                source_candidate_id=candidate.candidate_id,
                display_title=candidate.display_title,
                aliases=aliases,
                localized_titles=(),
                entity_url=candidate.identity_provenance.entity_url,
                description=candidate.description,
                first_release_year=(
                    None if enrichment is None else enrichment.first_release_year
                ),
                developers=(),
                publishers=(),
                platforms=(),
                entity_class=None if enrichment is None else enrichment.entity_class,
                entity_status=None,
                external_identifiers=(
                    ()
                    if enrichment is None
                    else (
                        *(
                            ProviderExternalIdentifier(source="IGDB", uid=value)
                            for value in enrichment.igdb_game_ids
                        ),
                        *(
                            ProviderExternalIdentifier(source="Steam", uid=value)
                            for value in enrichment.steam_application_ids
                        ),
                    )
                ),
                provider_relation_context=ProviderRelationContext(),
                provider_order=ordinal,
                game_likeness=likeness,
                game_likeness_reason_code=reason,
                provenance=WikidataRecordProvenance(
                    entity_url=candidate.identity_provenance.entity_url,
                    projection_mode=(
                        "discovery_only"
                        if enrichment is None
                        else "bounded_match_enrichment"
                    ),
                ),
            )
        )
    return tuple(result)


def _normalized_match_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().strip().split())


def _record_titles(record: ProviderIdentityRecord) -> frozenset[str]:
    return frozenset(
        _normalized_match_text(value)
        for value in (record.display_title, *record.aliases, *record.localized_titles)
    )


def _title_edge_reason(
    igdb_record: IgdbProviderIdentityRecord,
    wikidata_record: WikidataProviderIdentityRecord,
) -> str | None:
    if not (_record_titles(igdb_record) & _record_titles(wikidata_record)):
        return None
    if (
        igdb_record.first_release_year is not None
        and wikidata_record.first_release_year is not None
    ):
        if igdb_record.first_release_year != wikidata_record.first_release_year:
            return None
        return "unique_exact_title_or_alias_and_release_year"
    return "unique_exact_title_or_alias"


def _wikidata_qids(record: IgdbProviderIdentityRecord) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                item.uid
                for item in record.external_identifiers
                if _normalized_match_text(item.source)
                == _WIKIDATA_EXTERNAL_IDENTIFIER_SYSTEM
                and re.fullmatch(r"Q[1-9][0-9]*", item.uid) is not None
            }
        )
    )


def _igdb_game_ids(record: WikidataProviderIdentityRecord) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                item.uid
                for item in record.external_identifiers
                if _normalized_match_text(item.source)
                == _IGDB_EXTERNAL_IDENTIFIER_SYSTEM
                and re.fullmatch(r"[1-9][0-9]*", item.uid) is not None
            },
            key=int,
        )
    )


def _has_distinct_relation_context(
    record: IgdbProviderIdentityRecord,
    *,
    exact_shared_igdb_identifier: bool = False,
) -> bool:
    context = record.provider_relation_context
    if context.version_title is not None or context.version_parent is not None:
        return True
    return context.parent_game is not None and not exact_shared_igdb_identifier


def _add_reason(
    reasons: dict[str, set[str]],
    records: tuple[ProviderIdentityRecord, ...] | list[ProviderIdentityRecord],
    reason: str,
) -> None:
    for record in records:
        reasons[record.record_id].add(reason)


def _match_specs(
    records: tuple[ProviderIdentityRecord, ...],
    *,
    exact_links_only: bool = False,
    wikidata_pairs: dict[str, IgdbPair] | None = None,
) -> list[_MatchSpec]:
    wikidata = [record for record in records if record.provider == "wikidata"]
    igdb = [record for record in records if record.provider == "igdb"]
    wikidata_by_qid = {record.provider_record_id: record for record in wikidata}
    igdb_by_id = {str(record.provider_record_id): record for record in igdb}
    identifier_pair_reasons: dict[tuple[str, str], set[str]] = defaultdict(set)
    ambiguity_reasons: dict[str, set[str]] = defaultdict(set)
    hard_conflict_reasons: dict[str, set[str]] = defaultdict(set)
    matched: set[str] = set()
    specs: list[_MatchSpec] = []
    resolved: dict[str, str] = {}
    for wiki in wikidata:
        pair = (wikidata_pairs or {}).get(wiki.provider_record_id)
        if pair is None or len(_igdb_game_ids(wiki)) < 2:
            continue
        member = igdb_by_id.get(pair[0])
        if pair[0] in _igdb_game_ids(wiki) and (
            # A Wikidata-only result can be selected for fresh ID preparation.
            # It remains single-source; no absent IGDB record is fabricated.
            member is None
            or (
                member.entity_url is not None
                and member.entity_url.removesuffix("/") == pair[1]
                and member.entity_class in {"main/base game", "unknown"}
                and not _has_distinct_relation_context(member)
            )
        ):
            resolved[wiki.record_id] = pair[0]

    for igdb_record in igdb:
        qids = _wikidata_qids(igdb_record)
        if len(qids) > 1:
            _add_reason(
                ambiguity_reasons,
                [
                    igdb_record,
                    *(wikidata_by_qid[qid] for qid in qids if qid in wikidata_by_qid),
                ],
                "multiple_incompatible_identifier_edges",
            )
        for qid in qids:
            wikidata_member = wikidata_by_qid.get(qid)
            if wikidata_member is not None and (
                wikidata_member.record_id not in resolved
                or resolved[wikidata_member.record_id]
                == str(igdb_record.provider_record_id)
            ):
                identifier_pair_reasons[
                    (igdb_record.record_id, wikidata_member.record_id)
                ].add("exact_shared_wikidata_identifier")

    for wikidata_record in wikidata:
        igdb_ids = _igdb_game_ids(wikidata_record)
        if wikidata_record.record_id in resolved:
            igdb_ids = (resolved[wikidata_record.record_id],)
        if len(igdb_ids) > 1:
            _add_reason(
                ambiguity_reasons,
                [
                    wikidata_record,
                    *(igdb_by_id[value] for value in igdb_ids if value in igdb_by_id),
                ],
                "multiple_igdb_identifiers_on_wikidata",
            )
        for igdb_id in igdb_ids:
            igdb_member = igdb_by_id.get(igdb_id)
            if igdb_member is not None:
                identifier_pair_reasons[
                    (igdb_member.record_id, wikidata_record.record_id)
                ].add("exact_shared_igdb_identifier")

    identifier_igdb_edges: dict[str, set[str]] = defaultdict(set)
    identifier_wikidata_edges: dict[str, set[str]] = defaultdict(set)
    for igdb_record_id, wikidata_record_id in identifier_pair_reasons:
        identifier_igdb_edges[igdb_record_id].add(wikidata_record_id)
        identifier_wikidata_edges[wikidata_record_id].add(igdb_record_id)
    record_by_id = {record.record_id: record for record in records}
    for igdb_record_id, targets in identifier_igdb_edges.items():
        if len(targets) > 1:
            _add_reason(
                ambiguity_reasons,
                [
                    record_by_id[igdb_record_id],
                    *(record_by_id[value] for value in targets),
                ],
                "one_to_many_identifier_ambiguity",
            )
    for wikidata_record_id, targets in identifier_wikidata_edges.items():
        if len(targets) > 1:
            _add_reason(
                ambiguity_reasons,
                [
                    record_by_id[wikidata_record_id],
                    *(record_by_id[value] for value in targets),
                ],
                "one_to_many_identifier_ambiguity",
            )

    explanation_by_reason = {
        "exact_shared_wikidata_identifier": (
            "The IGDB record carries the same exact allowlisted Wikidata QID."
        ),
        "exact_shared_igdb_identifier": (
            "The Wikidata record carries the same exact allowlisted IGDB game ID."
        ),
    }
    reason_order = (
        "exact_shared_wikidata_identifier",
        "exact_shared_igdb_identifier",
    )
    for (igdb_record_id, wikidata_record_id), pair_reasons in sorted(
        identifier_pair_reasons.items()
    ):
        igdb_member = cast(IgdbProviderIdentityRecord, record_by_id[igdb_record_id])
        wikidata_member = cast(
            WikidataProviderIdentityRecord, record_by_id[wikidata_record_id]
        )
        if (
            ambiguity_reasons[igdb_record_id]
            or ambiguity_reasons[wikidata_record_id]
            or igdb_record_id in matched
            or wikidata_record_id in matched
        ):
            continue
        if wikidata_member.game_likeness == "likely_non_game":
            _add_reason(
                hard_conflict_reasons,
                [igdb_member, wikidata_member],
                "hard_entity_kind_conflict",
            )
            continue
        if _has_distinct_relation_context(
            igdb_member,
            exact_shared_igdb_identifier=(
                "exact_shared_igdb_identifier" in pair_reasons
            ),
        ):
            _add_reason(
                hard_conflict_reasons,
                [igdb_member, wikidata_member],
                "provider_relation_distinct_work",
            )
            continue
        matched.update((igdb_member.record_id, wikidata_member.record_id))
        specs.append(
            _MatchSpec(
                classification="strong_match",
                members=(wikidata_member, igdb_member),
                reason_codes=tuple(
                    reason for reason in reason_order if reason in pair_reasons
                ),
                explanations=tuple(
                    explanation_by_reason[reason]
                    for reason in reason_order
                    if reason in pair_reasons
                ),
            )
        )

    candidate_igdb = [
        record
        for record in igdb
        if record.record_id not in matched
        and not ambiguity_reasons[record.record_id]
        and not hard_conflict_reasons[record.record_id]
    ]
    candidate_wikidata = [
        record
        for record in wikidata
        if record.record_id not in matched
        and not ambiguity_reasons[record.record_id]
        and not hard_conflict_reasons[record.record_id]
    ]
    by_id = {record.record_id: record for record in records}
    for igdb_record in candidate_igdb:
        for wikidata_record in candidate_wikidata:
            if _title_edge_reason(igdb_record, wikidata_record) is None:
                continue
            if wikidata_record.game_likeness == "likely_non_game":
                _add_reason(
                    hard_conflict_reasons,
                    [igdb_record, wikidata_record],
                    "hard_entity_kind_conflict",
                )
                continue
            if _has_distinct_relation_context(igdb_record):
                _add_reason(
                    hard_conflict_reasons,
                    [igdb_record, wikidata_record],
                    "provider_relation_distinct_work",
                )
                continue
    igdb_edges: dict[str, set[str]] = defaultdict(set)
    wikidata_edges: dict[str, set[str]] = defaultdict(set)
    title_pair_reasons: dict[tuple[str, str], str] = {}
    for igdb_record in candidate_igdb:
        for wikidata_record in candidate_wikidata:
            edge_reason = (
                None
                if exact_links_only
                else _title_edge_reason(igdb_record, wikidata_record)
            )
            if (
                hard_conflict_reasons[igdb_record.record_id]
                or hard_conflict_reasons[wikidata_record.record_id]
                or edge_reason is None
            ):
                continue
            igdb_edges[igdb_record.record_id].add(wikidata_record.record_id)
            wikidata_edges[wikidata_record.record_id].add(igdb_record.record_id)
            title_pair_reasons[(igdb_record.record_id, wikidata_record.record_id)] = (
                edge_reason
            )

    for igdb_record_id in sorted(igdb_edges):
        targets = igdb_edges[igdb_record_id]
        if len(targets) != 1:
            _add_reason(
                ambiguity_reasons,
                [by_id[igdb_record_id], *(by_id[target] for target in targets)],
                "one_to_many_title_ambiguity",
            )
            continue
        wikidata_record_id = next(iter(targets))
        if len(wikidata_edges[wikidata_record_id]) != 1:
            _add_reason(
                ambiguity_reasons,
                [
                    by_id[wikidata_record_id],
                    *(by_id[target] for target in wikidata_edges[wikidata_record_id]),
                ],
                "one_to_many_title_ambiguity",
            )
            continue
        if any(
            ambiguity_reasons[record_id]
            or hard_conflict_reasons[record_id]
            or record_id in matched
            for record_id in (igdb_record_id, wikidata_record_id)
        ):
            continue
        igdb_member = cast(IgdbProviderIdentityRecord, by_id[igdb_record_id])
        wikidata_member = cast(
            WikidataProviderIdentityRecord, by_id[wikidata_record_id]
        )
        matched.update((igdb_record_id, wikidata_record_id))
        edge_reason = title_pair_reasons[(igdb_record_id, wikidata_record_id)]
        specs.append(
            _MatchSpec(
                classification="possible_match",
                members=(wikidata_member, igdb_member),
                reason_codes=(edge_reason,),
                explanations=(
                    (
                        "A unique one-to-one exact normalized title or alias and "
                        "release-year edge links these records."
                        if edge_reason == "unique_exact_title_or_alias_and_release_year"
                        else "A unique one-to-one exact normalized title or alias "
                        "edge links these records."
                    ),
                ),
            )
        )

    for provider_record in records:
        if provider_record.record_id in matched:
            continue
        ambiguity = tuple(sorted(ambiguity_reasons[provider_record.record_id]))
        conflicts = tuple(sorted(hard_conflict_reasons[provider_record.record_id]))
        if ambiguity or conflicts:
            notes = tuple(
                _reason_explanation(reason) for reason in (*conflicts, *ambiguity)
            )
            specs.append(
                _MatchSpec(
                    classification="unresolved",
                    members=(provider_record,),
                    reason_codes=("original_provider_record_retained",),
                    explanations=(
                        "The original provider record is retained as a separate "
                        "unresolved result.",
                    ),
                    ambiguity_reason_codes=ambiguity,
                    ambiguity_notes=notes,
                    hard_conflict_reason_codes=conflicts,
                )
            )
        else:
            specs.append(
                _MatchSpec(
                    classification="single_source",
                    members=(provider_record,),
                    reason_codes=("single_provider_record",),
                    explanations=(
                        "No unique safe cross-provider edge grouped this original "
                        "record.",
                    ),
                )
            )
    return specs


def _reason_explanation(reason: str) -> str:
    explanations = {
        "multiple_incompatible_identifier_edges": (
            "One IGDB record carries multiple incompatible Wikidata QID edges."
        ),
        "multiple_igdb_identifiers_on_wikidata": (
            "One Wikidata record links multiple IGDB game IDs; "
            "a unique game or edition match has not been verified."
        ),
        "one_to_many_identifier_ambiguity": (
            "The exact shared identifier does not form a unique one-to-one edge."
        ),
        "one_to_many_title_ambiguity": (
            "The exact title or alias edge fans out to more than one provider record."
        ),
        "hard_entity_kind_conflict": (
            "IGDB game context conflicts with a high-precision Wikidata "
            "non-game description."
        ),
        "provider_relation_distinct_work": (
            "Provider-native version or parent context requires this work to "
            "remain distinct."
        ),
    }
    return explanations[reason]


def _match_likeness(members: tuple[ProviderIdentityRecord, ...]) -> GameLikeness:
    if any(member.game_likeness == "likely_game" for member in members):
        return "likely_game"
    if any(member.game_likeness == "likely_non_game" for member in members):
        return "likely_non_game"
    return "uncertain"


def _capabilities(
    classification: MatchClassification,
    members: tuple[ProviderIdentityRecord, ...],
    likeness: GameLikeness,
) -> GameIdentityMatchCapabilities:
    providers = tuple(
        provider
        for provider in ("wikidata", "igdb")
        if any(member.provider == provider for member in members)
    )
    selectable = classification != "unresolved" and likeness == "likely_game"
    if selectable:
        select_code = "deterministic_match_identity_selectable"
        select_text = "This deterministic identity match may be selected explicitly."
    elif classification == "unresolved":
        select_code = "unresolved_match_not_selectable"
        select_text = (
            "This result has unresolved identity or version conflicts and cannot "
            "be selected. Choose another verified game result."
        )
    elif likeness == "likely_non_game":
        select_code = "likely_non_game_not_selectable"
        select_text = (
            "The high-precision identity description indicates a non-game work."
        )
    else:
        select_code = "uncertain_identity_not_selectable"
        select_text = (
            "The available identity material is not sufficient to classify this "
            "as a game."
        )
    runtime_supported = selectable and providers in {
        ("wikidata",),
        ("igdb",),
        ("wikidata", "igdb"),
    }
    if runtime_supported and providers == ("igdb",):
        runtime_code = "current_igdb_profile_report_on_primary_route"
        runtime_text = (
            "The exact-ID IGDB profile report is available after explicit IGDB-only "
            "selection on the primary Research a game route."
        )
    elif runtime_supported and providers == ("wikidata",):
        runtime_code = "current_wikidata_profile_report_on_primary_route"
        runtime_text = (
            "The exact-QID Wikidata profile report is available after explicit "
            "Wikidata-only selection on the primary Research a game route."
        )
    elif runtime_supported and providers == ("wikidata", "igdb"):
        runtime_code = "current_igdb_wikidata_profile_report_on_primary_route"
        runtime_text = (
            "The combined exact-ID IGDB and exact-QID Wikidata profile report is "
            "available after explicit combined selection on the primary Research a "
            "game route."
        )
    elif not selectable:
        runtime_code = "identity_not_selectable"
        runtime_text = (
            "This identity is not selectable, so no report route is available."
        )
    else:
        runtime_code = "runtime_report_not_supported"
        runtime_text = (
            "No shipped report operation supports this selected source combination."
        )
    generation_code = (
        "identity_not_selectable"
        if not selectable
        else "explicit_generate_preflight_required"
        if runtime_supported
        else "runtime_report_not_supported"
    )
    generation_text = (
        "This identity is not selectable, so report generation is unavailable."
        if generation_code == "identity_not_selectable"
        else (
            "An explicit Generate action must complete current provider, source, "
            "identity, guard, and binding preflight before report publication."
        )
        if generation_code == "explicit_generate_preflight_required"
        else "No shipped report operation supports this selected source combination."
    )
    return GameIdentityMatchCapabilities(
        identity_selectable=selectable,
        identity_selectability_reason_code=select_code,
        identity_selectability_explanation=select_text,
        runtime_report_supported=runtime_supported,
        runtime_report_reason_code=cast(RuntimeReportReasonCode, runtime_code),
        runtime_report_explanation=runtime_text,
        source_coverage_available=cast(tuple[ProviderName, ...], providers),
        report_generation_reason_code=cast(ReportGenerationReasonCode, generation_code),
        report_generation_explanation=generation_text,
    )


def _match_id(
    aggregation_revision: str,
    classification: MatchClassification,
    members: tuple[ProviderIdentityRecord, ...],
) -> str:
    return _stable_id(
        "gim",
        {
            "schema": "g11a-match-v1",
            "aggregation_revision": aggregation_revision,
            "classification": classification,
            "member_record_ids": sorted(member.record_id for member in members),
        },
    )


def _build_matches(
    aggregation_revision: str,
    records: tuple[ProviderIdentityRecord, ...],
    requested_name: str,
    *,
    exact_links_only: bool = False,
    wikidata_pairs: dict[str, IgdbPair] | None = None,
) -> tuple[tuple[GameIdentityMatch, ...], tuple[GameIdentityMatchRelation, ...]]:
    matches: list[GameIdentityMatch] = []
    for spec in _match_specs(
        records, exact_links_only=exact_links_only, wikidata_pairs=wikidata_pairs
    ):
        members = tuple(
            sorted(
                spec.members,
                key=lambda record: (
                    0 if record.provider == "wikidata" else 1,
                    record.provider_order,
                    record.record_id,
                ),
            )
        )
        likeness = _match_likeness(members)
        capabilities = _capabilities(spec.classification, members, likeness)
        igdb_member = next(
            (member for member in members if member.provider == "igdb"), None
        )
        display_title = (
            igdb_member.display_title
            if igdb_member is not None
            else members[0].display_title
        )
        matches.append(
            GameIdentityMatch(
                match_id=_match_id(
                    aggregation_revision,
                    spec.classification,
                    members,
                ),
                display_title=display_title,
                match_classification=spec.classification,
                presentation_group=(
                    "primary" if capabilities.identity_selectable else "secondary"
                ),
                member_record_ids=tuple(member.record_id for member in members),
                game_likeness=likeness,
                match_reason_codes=spec.reason_codes,
                match_explanations=spec.explanations,
                ambiguity_reason_codes=spec.ambiguity_reason_codes,
                ambiguity_notes=spec.ambiguity_notes,
                hard_conflict_reason_codes=spec.hard_conflict_reason_codes,
                relation_notes=(),
                capabilities=capabilities,
            )
        )
    matches.sort(key=lambda match: _match_order(match, records, requested_name))
    record_to_match = {
        record_id: match.match_id
        for match in matches
        for record_id in match.member_record_ids
    }
    igdb_record_by_native = {
        record.provider_record_id: record
        for record in records
        if record.provider == "igdb"
    }
    relation_reasons: dict[tuple[str, str], set[str]] = defaultdict(set)
    relation_notes: dict[str, list[str]] = defaultdict(list)
    for record in records:
        if record.provider != "igdb":
            continue
        source_match_id = record_to_match[record.record_id]
        context = record.provider_relation_context
        references = (
            ("igdb_version_parent", context.version_parent),
            ("igdb_parent_game", context.parent_game),
        )
        for reason, reference in references:
            if reference is None:
                continue
            target_record = igdb_record_by_native.get(reference.provider_record_id)
            if target_record is None:
                relation_notes[source_match_id].append(
                    "IGDB references a related provider record that is not present "
                    "in this response."
                )
                continue
            target_match_id = record_to_match[target_record.record_id]
            if source_match_id != target_match_id:
                relation_reasons[(source_match_id, target_match_id)].add(reason)
    relations = tuple(
        GameIdentityMatchRelation(
            source_match_id=source,
            target_match_id=target,
            relation_classification="related_but_distinct",
            reason_codes=tuple(sorted(reasons)),
            explanation=(
                "IGDB provider-native version or parent context marks these "
                "matches as related but distinct."
            ),
        )
        for (source, target), reasons in sorted(relation_reasons.items())
    )
    if relation_notes:
        matches = [
            match.model_copy(
                update={
                    "relation_notes": tuple(
                        dict.fromkeys(relation_notes.get(match.match_id, ()))
                    )
                }
            )
            for match in matches
        ]
    return tuple(matches), relations


def _match_order(
    match: GameIdentityMatch,
    records: tuple[ProviderIdentityRecord, ...],
    requested_name: str,
) -> tuple[object, ...]:
    by_id = {record.record_id: record for record in records}
    members = [by_id[record_id] for record_id in match.member_record_ids]
    provider_rank = min(0 if member.provider == "wikidata" else 1 for member in members)
    provider_ordinal = min(member.provider_order for member in members)
    title = _normalized_match_text(match.display_title)
    if match.presentation_group == "primary":
        classification_rank = {
            "strong_match": 0,
            "possible_match": 1,
            "single_source": 2,
            "unresolved": 3,
        }[match.match_classification]
        return (
            0,
            *match_priority(requested_name, match, members),
            classification_rank,
            provider_ordinal,
            provider_rank,
            title,
            match.match_id,
        )
    classification_rank = 0 if match.match_classification == "unresolved" else 1
    likeness_rank = {"likely_non_game": 0, "uncertain": 1, "likely_game": 2}[
        match.game_likeness
    ]
    return (
        1,
        classification_rank,
        likeness_rank,
        title,
        provider_rank,
        provider_ordinal,
        match.match_id,
    )


def aggregate_game_identity_matches(
    request: GameIdentityMatchResolveRequest,
    *,
    wikidata_attempt: _ProviderAttempt,
    igdb_attempt: _ProviderAttempt,
) -> GameIdentityMatchResolveData:
    wikidata_records: tuple[WikidataProviderIdentityRecord, ...] = ()
    igdb_records: tuple[IgdbProviderIdentityRecord, ...] = ()
    if wikidata_attempt.status in {"completed", "empty"}:
        if not isinstance(wikidata_attempt.data, WikidataIdentityResolveData):
            raise ValueError("Wikidata attempt data does not match its status")
        if wikidata_attempt.data.requested_language != request.language:
            raise ValueError("Wikidata result language does not match the request")
        if wikidata_attempt.status == "completed":
            wikidata_records = _project_wikidata_records(
                request,
                wikidata_attempt.data,
                wikidata_attempt.match_enrichments,
            )
    if igdb_attempt.status in {"completed", "empty"}:
        if not isinstance(igdb_attempt.data, IdentityResolveData):
            raise ValueError("IGDB attempt data does not match its status")
        if igdb_attempt.data.request_mode != "name":
            raise ValueError("IGDB result mode does not match the aggregate request")
        if igdb_attempt.status == "completed":
            igdb_records = _project_igdb_records(request, igdb_attempt.data)
    records: tuple[ProviderIdentityRecord, ...] = (*wikidata_records, *igdb_records)
    statuses = (
        ProviderTerminalStatus(
            provider="wikidata",
            status=wikidata_attempt.status,
            record_count=len(wikidata_records),
            warning_categories=wikidata_attempt.warning_categories,
            error_category=wikidata_attempt.error_category,
            message=wikidata_attempt.message,
        ),
        ProviderTerminalStatus(
            provider="igdb",
            status=igdb_attempt.status,
            record_count=len(igdb_records),
            warning_categories=igdb_attempt.warning_categories,
            error_category=igdb_attempt.error_category,
            message=igdb_attempt.message,
        ),
    )
    wikidata_pairs = {
        row.wikidata_id: row.igdb_primary_pair
        for row in wikidata_attempt.match_enrichments
        if row.igdb_primary_pair is not None
    }
    aggregation_revision = _stable_id(
        "agr",
        {
            "schema": "g11a-aggregation-v1",
            "request": _request_identity(request),
            "provider_statuses": [
                [status.provider, status.status, status.record_count]
                for status in statuses
            ],
            "provider_record_ids": [record.record_id for record in records],
            **({"qualified_igdb_pairs": wikidata_pairs} if wikidata_pairs else {}),
            **(
                {"source_name_lookup": True}
                if wikidata_attempt.source_name_lookup
                else {}
            ),
        },
    )
    matches, relations = _build_matches(
        aggregation_revision,
        records,
        request.game_name,
        exact_links_only=wikidata_attempt.source_name_lookup,
        wikidata_pairs=wikidata_pairs,
    )
    return GameIdentityMatchResolveData(
        aggregation_revision=aggregation_revision,
        requested_name=request.game_name,
        requested_language=request.language,
        provider_statuses=statuses,
        provider_records=records,
        matches=matches,
        relations=relations,
        metadata=GameIdentityMatchMetadata(),
    )


def _aggregate_warnings(
    statuses: tuple[ProviderTerminalStatus, ProviderTerminalStatus],
    match_count: int,
) -> tuple[GameIdentityMatchServiceWarning, ...]:
    warnings: list[GameIdentityMatchServiceWarning] = []
    if match_count == 0 and any(
        status.status in {"completed", "empty"} for status in statuses
    ):
        warnings.append(
            GameIdentityMatchServiceWarning(
                "identity_no_matches",
                "No provider-neutral game identity matches are available.",
            )
        )
    if any(status.record_count > 0 for status in statuses) and any(
        status.status != "completed" for status in statuses
    ):
        warnings.append(
            GameIdentityMatchServiceWarning(
                "identity_partial",
                "The result contains partial provider identity coverage.",
            )
        )
    failed_count = sum(status.status in {"failed", "canceled"} for status in statuses)
    if failed_count:
        warnings.append(
            GameIdentityMatchServiceWarning(
                "identity_provider_failure_count",
                f"{failed_count} provider identity attempt(s) failed or canceled.",
            )
        )
    unavailable_count = sum(status.status == "unavailable" for status in statuses)
    if unavailable_count:
        warnings.append(
            GameIdentityMatchServiceWarning(
                "identity_provider_unavailable_count",
                f"{unavailable_count} provider identity attempt(s) were unavailable.",
            )
        )
    return tuple(warnings)
