"""One explicit IGDB identity adapter with deterministic local projection."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from typing import Any, cast

from game_market_intel.identity.models import (
    MAX_CONTEXT_RELEASES,
    MAX_EXTERNAL_IDS,
    MAX_FINAL_CANDIDATES,
    MAX_LIST_ITEMS,
    MAX_WORKING_CANDIDATES,
    EntityClass,
    EntityStatus,
    IdentityCandidate,
    IdentityExternalId,
    IdentityNamedReference,
    IdentityProvenance,
    IdentityRelease,
    IdentityReleaseContext,
    IdentityResolveRequest,
    IdentityVersionContext,
    IgdbIdIdentityRequest,
    NameIdentityRequest,
    normalize_bounded_text,
)
from game_market_intel.identity.platform_release import assess_igdb
from game_market_intel.identity.release_budget import fit_releases

IGDB_INFORMATION_URL = "https://www.igdb.com/"
IGDB_FIELDS = (
    "id,name,slug,alternative_names.name,game_localizations.name,"
    "game_localizations.region.name,game_type.type,game_status.status,"
    "version_parent.id,version_parent.name,version_title,parent_game.id,"
    "parent_game.name,involved_companies.developer,"
    "involved_companies.publisher,involved_companies.company.name,platforms.name,"
    "first_release_date,release_dates.date,release_dates.human,"
    "release_dates.platform.name,release_dates.release_region.region,"
    "release_dates.status.name,external_games.uid,external_games.name,"
    "external_games.external_game_source.name"
)
_LINKABLE_IGDB_SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?", re.ASCII)

_RECEIVE_ARRAY_CAP = 32
_EXTERNAL_GAMES_RECEIVE_CAP = 64
_RELEASE_DATES_RECEIVE_CAP = 32
_TEXT_CAPS: dict[str, tuple[int, int]] = {
    "title": (300, 1200),
    "slug": (200, 800),
    "label": (200, 800),
    "short": (128, 512),
    "external": (256, 1024),
}
_GAME_KEYS = frozenset(
    {
        "id",
        "name",
        "slug",
        "alternative_names",
        "game_localizations",
        "game_type",
        "game_status",
        "version_parent",
        "version_title",
        "parent_game",
        "involved_companies",
        "platforms",
        "first_release_date",
        "release_dates",
        "external_games",
    }
)

_GAME_TYPE_MAP: dict[str, EntityClass] = {
    "dlc addon": "DLC",
    "dlc": "DLC",
    "expansion": "expansion",
    "standalone expansion": "standalone expansion",
    "bundle": "bundle",
    "mod": "mod",
    "episode": "episode",
    "season": "season",
    "remake": "remake",
    "remaster": "remaster",
    "expanded game": "expanded game",
    "port": "port",
    "fork": "fork",
    "pack": "pack",
    "update": "update",
    "version": "version/edition",
    "edition": "version/edition",
}
_GAME_STATUS_MAP: dict[str, EntityStatus] = {
    "Released": "released",
    "Alpha": "alpha",
    "Beta": "beta",
    "Early Access": "Early Access",
    "Offline": "offline",
    "Cancelled": "cancelled",
    "Rumored": "rumored",
    "Delisted": "delisted",
}
_UNSUPPORTED_GAME_TYPES = frozenset(
    {
        "demo",
        "prologue",
        "playtest",
        "test server",
        "dedicated server",
        "tool",
        "soundtrack",
        "bonus content",
    }
)
_PROVIDER_TYPE_MISSING_NOTE = (
    "IGDB did not supply a game type; the product-facing class remains unknown."
)
_PROVIDER_TYPE_UNRECOGNIZED_NOTE = (
    "IGDB returned a game type not recognized by the current product taxonomy; "
    "no class was inferred."
)
_PROVIDER_TYPE_UNSUPPORTED_NOTE = (
    "The provider game type is intentionally unsupported by the current product "
    "taxonomy; the class remains unknown."
)
_PROVIDER_MAIN_UNVERIFIED_NOTE = (
    "IGDB labels this record as Main Game, but product-semantic base-game status "
    "is not independently established."
)
_PROVIDER_GAME_UNVERIFIED_NOTE = (
    "IGDB labels this record as Game, but product-semantic base-game status is not "
    "independently established."
)
_PROVIDER_METADATA_CONFLICT_NOTE = (
    "IGDB labels this record as Main Game, but provider-supplied version or parent "
    "metadata conflicts with publishing it as a base game."
)
_INSUFFICIENT_METADATA_NOTE = (
    "The available provider metadata is insufficient for a safe product-facing class."
)
_RELEASED_STATUS_FALLBACK_NOTE = (
    "IGDB did not supply a recognized game-level status; a dated Full Release record "
    "at or before the resolve operation's frozen UTC evaluation instant supports "
    "released status."
)


class _GameStatusState(Enum):
    ABSENT = "absent"
    NULL = "null"
    EXPLICIT = "explicit"


@dataclass(frozen=True)
class _EntityProjection:
    entity_class: EntityClass
    taxonomy_note: str | None
    provider_rank: int


@dataclass(frozen=True)
class _StatusProjection:
    state: _GameStatusState
    entity_status: EntityStatus


@dataclass(frozen=True)
class _ReleaseProjection:
    public_releases: tuple[IdentityRelease, ...]
    has_qualifying_full_release: bool


@dataclass(frozen=True)
class _ProjectedCandidate:
    candidate: IdentityCandidate
    provider_rank: int


class IgdbProjectionError(Exception):
    """The upstream identity payload could not be projected atomically."""

    def __init__(self, code: str = "projection") -> None:
        super().__init__(code)
        self.code = code


@contextmanager
def _projection_stage(code: str) -> Iterator[None]:
    try:
        yield
    except IgdbProjectionError as exc:
        if exc.code != "projection":
            raise
        raise IgdbProjectionError(code) from exc


class IgdbIdentityAdapter:
    """One explicit adapter for the fixed IGDB identity-only contract."""

    def build_query(self, request: IdentityResolveRequest) -> str:
        return build_igdb_query(request)

    def project_candidates(
        self,
        payload: Any,
        request: IdentityResolveRequest,
        *,
        evaluation_instant: float,
    ) -> tuple[IdentityCandidate, ...]:
        return project_igdb_candidates(
            payload,
            request,
            evaluation_instant=evaluation_instant,
        )


def escape_apicalypse_string(value: str) -> str:
    """Escape one already-validated APICalypse string literal."""

    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_igdb_query(request: IdentityResolveRequest) -> str:
    if isinstance(request, NameIdentityRequest):
        selector = f'search "{escape_apicalypse_string(request.game_name)}";'
        limit = 20
    else:
        selector = f"where id = {request.igdb_id};"
        limit = 1
    return f"{selector}\nfields {IGDB_FIELDS};\nlimit {limit};"


def _exact_mapping(
    value: Any,
    *,
    allowed: frozenset[str],
    required: frozenset[str] = frozenset(),
) -> Mapping[str, Any]:
    if type(value) is not dict:
        raise IgdbProjectionError
    keys = frozenset(value)
    if not required.issubset(keys) or not keys.issubset(allowed):
        raise IgdbProjectionError
    return cast(Mapping[str, Any], value)


def _array(
    value: Any, *, cap: int = _RECEIVE_ARRAY_CAP, code: str = "projection"
) -> Sequence[Any]:
    if type(value) is not list or len(value) > cap:
        raise IgdbProjectionError(code)
    return cast(Sequence[Any], value)


def _positive_int(value: Any) -> int:
    if type(value) is not int or value < 1:
        raise IgdbProjectionError
    return value


def _non_negative_int(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise IgdbProjectionError
    return value


def _optional_positive_int(value: Any) -> int | None:
    return None if value is None else _positive_int(value)


def _text(value: Any, cap: str = "label") -> str:
    scalar_cap, byte_cap = _TEXT_CAPS[cap]
    try:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=scalar_cap,
            maximum_bytes=byte_cap,
        )
    except ValueError as exc:
        raise IgdbProjectionError from exc


def _optional_text(value: Any, cap: str = "label") -> str | None:
    return None if value is None else _text(value, cap)


def _candidate_entity_url(slug: str | None) -> str | None:
    if slug is None or _LINKABLE_IGDB_SLUG.fullmatch(slug) is None:
        return None
    return f"https://www.igdb.com/games/{slug}"


def _stable_unique(
    values: Iterable[str], *, cap: int = MAX_LIST_ITEMS
) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        key = unicodedata.normalize("NFC", value).casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
        if len(result) > cap:
            raise IgdbProjectionError
    return tuple(result)


def _named_reference(value: Any) -> IdentityNamedReference | None:
    if value is None:
        return None
    item = _exact_mapping(
        value,
        allowed=frozenset({"id", "name"}),
        required=frozenset({"id", "name"}),
    )
    return IdentityNamedReference(
        source_game_id=_positive_int(item["id"]),
        name=_text(item["name"], "title"),
    )


def _nested_name(value: Any, field: str) -> str | None:
    if value is None:
        return None
    item = _exact_mapping(
        value,
        allowed=frozenset({"id", field}),
        required=frozenset({field}),
    )
    if "id" in item:
        _positive_int(item["id"])
    return _text(item[field], "short")


def _nested_name_with_raw(
    value: Any,
    field: str,
) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    item = _exact_mapping(
        value,
        allowed=frozenset({"id", field}),
        required=frozenset({field}),
    )
    if "id" in item:
        _positive_int(item["id"])
    normalized = _text(item[field], "short")
    return normalized, cast(str, item[field])


def _taxonomy_name(value: Any, field: str) -> str | None:
    if value is None:
        return None
    item = _exact_mapping(
        value,
        allowed=frozenset({"id", field}),
        required=frozenset({field}),
    )
    if "id" in item:
        _non_negative_int(item["id"])
    return _text(item[field], "short")


def _exact_taxonomy_name(value: Any, field: str) -> str:
    item = _exact_mapping(
        value,
        allowed=frozenset({"id", field}),
        required=frozenset({field}),
    )
    if "id" in item:
        _non_negative_int(item["id"])
    _text(item[field], "short")
    return cast(str, item[field])


def _project_aliases(value: Any) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if value is None:
        return (), ()
    names: list[str] = []
    omitted = False
    for raw in _array(value, code="alternative_names"):
        with _projection_stage("alternative_name_shape"):
            item = _exact_mapping(
                raw,
                allowed=frozenset({"id", "name"}),
                required=frozenset({"name"}),
            )
        if "id" in item:
            with _projection_stage("alternative_name_id"):
                _positive_int(item["id"])
        try:
            name = _text(item["name"], "title")
        except IgdbProjectionError:
            # Optional text cannot invalidate an otherwise verified identity.
            # Never repair, retain or rank using the rejected provider value.
            omitted = True
        else:
            names.append(name)
    result: list[str] = []
    seen: set[str] = set()
    for name in names:
        key = unicodedata.normalize("NFC", name).casefold()
        if key in seen:
            continue
        seen.add(key)
        if len(result) < MAX_LIST_ITEMS:
            result.append(name)
    notes = (
        ("Some IGDB alternative names were omitted because their text was invalid.",)
        if omitted
        else ()
    )
    return tuple(result), notes


def _project_localizations(value: Any) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if value is None:
        return (), ()
    names: list[str] = []
    regions: list[str] = []
    for raw in _array(value, code="game_localizations"):
        item = _exact_mapping(
            raw,
            allowed=frozenset({"id", "name", "region"}),
        )
        has_safe_member = False
        if "id" in item:
            _positive_int(item["id"])
            has_safe_member = True
        if "name" in item:
            names.append(_text(item["name"], "title"))
            has_safe_member = True
        if "region" in item:
            region = _nested_name(item["region"], "name")
            if region is not None:
                regions.append(region)
                has_safe_member = True
        if not has_safe_member:
            raise IgdbProjectionError
    return _stable_unique(names), _stable_unique(regions)


def _project_companies(value: Any) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if value is None:
        return (), ()
    developers: list[str] = []
    publishers: list[str] = []
    for raw in _array(value, code="involved_companies"):
        item = _exact_mapping(
            raw,
            allowed=frozenset({"id", "developer", "publisher", "company"}),
            required=frozenset({"company"}),
        )
        if "id" in item:
            _positive_int(item["id"])
        developer = item.get("developer", False)
        publisher = item.get("publisher", False)
        if type(developer) is not bool or type(publisher) is not bool:
            raise IgdbProjectionError
        company = _exact_mapping(
            item["company"],
            allowed=frozenset({"id", "name"}),
            required=frozenset({"name"}),
        )
        if "id" in company:
            _positive_int(company["id"])
        name = _text(company["name"])
        if developer:
            developers.append(name)
        if publisher:
            publishers.append(name)
    return _stable_unique(developers), _stable_unique(publishers)


def _project_platforms(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    names: list[str] = []
    for raw in _array(value, code="platforms"):
        item = _exact_mapping(
            raw,
            allowed=frozenset({"id", "name"}),
            required=frozenset({"name"}),
        )
        if "id" in item:
            _positive_int(item["id"])
        names.append(_text(item["name"]))
    return _stable_unique(names)


def _project_releases(
    value: Any,
    *,
    evaluation_instant: float,
) -> _ReleaseProjection:
    if value is None:
        return _ReleaseProjection((), False)
    result: list[IdentityRelease] = []
    has_qualifying_full_release = False
    for raw in _array(value, cap=_RELEASE_DATES_RECEIVE_CAP, code="release_dates"):
        item = _exact_mapping(
            raw,
            allowed=frozenset(
                {"id", "date", "human", "platform", "release_region", "status"}
            ),
        )
        if "id" in item:
            _positive_int(item["id"])
        date = _optional_positive_int(item.get("date"))
        human = _optional_text(item.get("human"), "short")
        platform = _nested_name(item.get("platform"), "name")
        region = _nested_name(item.get("release_region"), "region")
        status, raw_status = _nested_name_with_raw(item.get("status"), "name")
        if all(part is None for part in (date, human, platform, region, status)):
            raise IgdbProjectionError
        release = IdentityRelease(
            date=date,
            human=human,
            platform=platform,
            region=region,
            status=status,
        )
        if raw_status == "Full Release" and date is not None:
            has_qualifying_full_release |= date <= evaluation_instant
        if len(result) < MAX_CONTEXT_RELEASES:
            result.append(release)
    return _ReleaseProjection(tuple(result), has_qualifying_full_release)


def _project_external_ids(value: Any) -> tuple[IdentityExternalId, ...]:
    if value is None:
        return ()
    result: list[IdentityExternalId] = []
    seen: set[tuple[str, str]] = set()
    for raw in _array(value, cap=_EXTERNAL_GAMES_RECEIVE_CAP, code="external_games"):
        item = _exact_mapping(
            raw,
            allowed=frozenset({"id", "uid", "name", "external_game_source"}),
            required=frozenset({"uid", "external_game_source"}),
        )
        if "id" in item:
            _positive_int(item["id"])
        source = _nested_name(item["external_game_source"], "name")
        if source is None:
            raise IgdbProjectionError
        uid = _text(item["uid"], "external")
        name = _optional_text(item.get("name"), "title")
        key = (source.casefold(), uid.casefold())
        if key in seen:
            continue
        seen.add(key)
        result.append(IdentityExternalId(source=source, uid=uid, name=name))
    # Preserve every relevant identity edge before trimming display-only IDs.
    # A late contradictory Steam/Wikidata ID must not disappear at the cap.
    critical = [
        item for item in result if item.source.casefold() in {"steam", "wikidata"}
    ]
    if len(critical) > MAX_EXTERNAL_IDS:
        raise IgdbProjectionError
    other = [
        item for item in result if item.source.casefold() not in {"steam", "wikidata"}
    ]
    return tuple((*critical, *other)[:MAX_EXTERNAL_IDS])


def _project_entity_class(
    value: Any,
    version_context: IdentityVersionContext,
) -> _EntityProjection:
    provider_value = _taxonomy_name(value, "type")
    if provider_value is None:
        return _EntityProjection("unknown", _PROVIDER_TYPE_MISSING_NOTE, 2)
    normalized = provider_value.casefold()
    if normalized == "main game":
        has_conflict = any(
            (
                version_context.version_title is not None,
                version_context.version_parent is not None,
                version_context.parent_game is not None,
            )
        )
        note = (
            _PROVIDER_METADATA_CONFLICT_NOTE
            if has_conflict
            else _PROVIDER_MAIN_UNVERIFIED_NOTE
        )
        return _EntityProjection("unknown", note, 0)
    if normalized == "game":
        return _EntityProjection("unknown", _PROVIDER_GAME_UNVERIFIED_NOTE, 0)
    if normalized in _UNSUPPORTED_GAME_TYPES:
        return _EntityProjection("unknown", _PROVIDER_TYPE_UNSUPPORTED_NOTE, 2)
    entity_class = _GAME_TYPE_MAP.get(normalized)
    if entity_class is None:
        return _EntityProjection("unknown", _PROVIDER_TYPE_UNRECOGNIZED_NOTE, 2)
    return _EntityProjection(entity_class, None, 1)


def _project_entity_status(item: Mapping[str, Any]) -> _StatusProjection:
    if "game_status" not in item:
        return _StatusProjection(_GameStatusState.ABSENT, "unknown")
    if item["game_status"] is None:
        return _StatusProjection(_GameStatusState.NULL, "unknown")
    provider_value = _exact_taxonomy_name(item["game_status"], "status")
    return _StatusProjection(
        _GameStatusState.EXPLICIT,
        _GAME_STATUS_MAP.get(provider_value, "unknown"),
    )


def _match_text(value: str) -> str:
    return unicodedata.normalize("NFC", value).lower()


def _title_rank(request_name: str, candidate: IdentityCandidate) -> tuple[int, str]:
    query = _match_text(request_name)
    canonical = _match_text(candidate.canonical_title)
    aliases = [
        _match_text(value)
        for value in (*candidate.alternative_titles, *candidate.localized_titles)
    ]
    if canonical == query:
        return 0, "Exact canonical-title match."
    if query in aliases:
        return 1, "Exact alternative or localized-title match."
    if canonical.startswith(query):
        return 2, "Canonical title begins with the requested name."
    if any(alias.startswith(query) for alias in aliases):
        return 3, "An alternative or localized title begins with the requested name."
    if query in canonical:
        return 4, "Requested name appears in the canonical title."
    if any(query in alias for alias in aliases):
        return 5, "Requested name appears in an alternative or localized title."
    return 6, "Returned by the provider name search."


def _contains_hint(hint: str | None, values: Iterable[str]) -> bool:
    if hint is None:
        return False
    needle = _match_text(hint)
    normalized_values = (_match_text(value) for value in values)
    return any(
        value and (needle in value or value in needle) for value in normalized_values
    )


def _selection_payload(
    request: IdentityResolveRequest,
    source_game_id: int,
    selection_revision: int,
) -> str:
    if isinstance(request, NameIdentityRequest):
        values: list[str | int | None] = [
            "v1",
            "name",
            request.game_name,
            request.platform,
            request.region,
            request.language,
            request.release_or_edition,
            selection_revision,
            source_game_id,
        ]
    else:
        values = ["v1", "igdb_id", request.igdb_id, selection_revision, source_game_id]
    return json.dumps(values, ensure_ascii=False, separators=(",", ":"))


def candidate_selection_id(
    request: IdentityResolveRequest,
    source_game_id: int,
    *,
    selection_revision: int = 0,
) -> str:
    value = 0xCBF29CE484222325
    for byte in _selection_payload(request, source_game_id, selection_revision).encode(
        "utf-8"
    ):
        value ^= byte
        value = (value * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"idc-{value:016x}"[:16]


def _rank_key_and_notes(
    request: IdentityResolveRequest,
    candidate: IdentityCandidate,
    provider_rank: int,
) -> tuple[tuple[int, int, int, int, int, int], tuple[str, ...], tuple[str, ...]]:
    reasons: list[str] = []
    ambiguity: list[str] = [
        *candidate.ambiguity_notes,
        "Explicit confirmation is required before using this identity.",
    ]
    if isinstance(request, NameIdentityRequest):
        title_rank, title_reason = _title_rank(request.game_name, candidate)
        reasons.append(title_reason)
        platform_match = _contains_hint(request.platform, candidate.platforms)
        region_values = [
            release.region
            for release in candidate.release_context.releases
            if release.region
        ]
        region_match = _contains_hint(
            request.region, cast(Iterable[str], region_values)
        )
        # Localized titles carry no language tags; matching "en" inside a title
        # such as "Garden" is not evidence of a language preference.
        release_values = [
            candidate.version_or_parent_context.version_title or "",
            candidate.version_or_parent_context.version_parent.name
            if candidate.version_or_parent_context.version_parent
            else "",
            candidate.version_or_parent_context.parent_game.name
            if candidate.version_or_parent_context.parent_game
            else "",
            *(release.human or "" for release in candidate.release_context.releases),
        ]
        release_match = _contains_hint(request.release_or_edition, release_values)
        if platform_match:
            reasons.append("Platform hint matches provider identity metadata.")
        if region_match:
            reasons.append("Region hint matches provider release metadata.")
        if release_match:
            reasons.append(
                "Release or edition hint matches provider identity metadata."
            )
    else:
        title_rank = 0
        platform_match = region_match = release_match = False
        reasons.append("Exact IGDB ID requested; confirmation is still required.")
    if candidate.entity_class not in {"main/base game", "unknown"}:
        ambiguity.append(
            f"Provider classifies this identity as {candidate.entity_class}."
        )
    if candidate.entity_status == "unknown":
        ambiguity.append("Provider release status is missing or unrecognized.")
    if candidate.version_or_parent_context.version_parent is not None:
        ambiguity.append(
            "This identity is a version or edition with a provider-supplied parent."
        )
    if candidate.version_or_parent_context.parent_game is not None:
        ambiguity.append(
            "This identity has a provider-supplied parent-game relationship."
        )
    entity_rank = provider_rank
    key = (
        title_rank,
        0 if platform_match else 1,
        0 if region_match else 1,
        0 if release_match else 1,
        entity_rank,
        candidate.source_game_id,
    )
    return key, tuple(reasons), tuple(ambiguity)


def rank_identity_candidates(
    request: IdentityResolveRequest,
    candidates: Sequence[_ProjectedCandidate],
    *,
    selection_revision: int = 0,
) -> tuple[IdentityCandidate, ...]:
    ranked: list[tuple[tuple[int, int, int, int, int, int], IdentityCandidate]] = []
    canonical_counts: dict[str, int] = {}
    for projected in candidates:
        normalized = _match_text(projected.candidate.canonical_title)
        canonical_counts[normalized] = canonical_counts.get(normalized, 0) + 1
    seen_selection_ids: set[str] = set()
    for projected in candidates:
        candidate = projected.candidate
        key, reasons, ambiguity = _rank_key_and_notes(
            request, candidate, projected.provider_rank
        )
        if canonical_counts[_match_text(candidate.canonical_title)] > 1:
            ambiguity = (
                *ambiguity,
                "Multiple returned identities share this canonical title.",
            )
        selection_id = candidate_selection_id(
            request,
            candidate.source_game_id,
            selection_revision=selection_revision,
        )
        if selection_id in seen_selection_ids:
            raise IgdbProjectionError
        seen_selection_ids.add(selection_id)
        ranked.append(
            (
                key,
                candidate.model_copy(
                    update={
                        "candidate_id": selection_id,
                        "match_reasons": reasons,
                        "ambiguity_notes": ambiguity,
                    }
                ),
            )
        )
    ranked.sort(key=lambda item: item[0])
    return tuple(candidate for _, candidate in ranked[:MAX_FINAL_CANDIDATES])


def _project_one(
    raw: Any,
    request: IdentityResolveRequest,
    *,
    evaluation_instant: float,
) -> _ProjectedCandidate:
    with _projection_stage("candidate_shape"):
        item = _exact_mapping(
            raw, allowed=_GAME_KEYS, required=frozenset({"id", "name"})
        )
    with _projection_stage("candidate_id"):
        source_game_id = _positive_int(item["id"])
    with _projection_stage("slug"):
        slug = _text(item["slug"], "slug") if "slug" in item else None
    with _projection_stage("game_localizations"):
        localized_titles, _localization_regions = _project_localizations(
            item.get("game_localizations")
        )
    with _projection_stage("involved_companies"):
        developers, publishers = _project_companies(item.get("involved_companies"))
    with _projection_stage("version_context"):
        version_context = IdentityVersionContext(
            version_title=_optional_text(item.get("version_title"), "title"),
            version_parent=_named_reference(item.get("version_parent")),
            parent_game=_named_reference(item.get("parent_game")),
        )
    with _projection_stage("entity_class"):
        entity_projection = _project_entity_class(
            item.get("game_type"), version_context
        )
    with _projection_stage("entity_status"):
        status_projection = _project_entity_status(item)
    with _projection_stage("release_dates"):
        release_projection = _project_releases(
            item.get("release_dates"),
            evaluation_instant=evaluation_instant,
        )
    fallback_applied = (
        status_projection.state in {_GameStatusState.ABSENT, _GameStatusState.NULL}
        and release_projection.has_qualifying_full_release
    )
    entity_status: EntityStatus = (
        "released" if fallback_applied else status_projection.entity_status
    )
    taxonomy_notes = (
        (entity_projection.taxonomy_note,)
        if entity_projection.taxonomy_note is not None
        else ()
    )
    status_notes = (_RELEASED_STATUS_FALLBACK_NOTE,) if fallback_applied else ()
    with _projection_stage("canonical_title"):
        canonical_title = _text(item["name"], "title")
    with _projection_stage("alternative_names"):
        alternative_titles, alias_notes = _project_aliases(
            item.get("alternative_names")
        )
    with _projection_stage("platforms"):
        platforms = _project_platforms(item.get("platforms"))
    with _projection_stage("first_release_date"):
        first_release_date = _optional_positive_int(item.get("first_release_date"))
    with _projection_stage("external_games"):
        external_ids = _project_external_ids(item.get("external_games"))
    with _projection_stage("candidate_model"):
        candidate = IdentityCandidate(
            candidate_id=candidate_selection_id(request, source_game_id),
            source_game_id=source_game_id,
            canonical_title=canonical_title,
            alternative_titles=alternative_titles,
            localized_titles=localized_titles,
            entity_class=entity_projection.entity_class,
            entity_status=entity_status,
            version_or_parent_context=version_context,
            developer_names=developers,
            publisher_names=publishers,
            platforms=platforms,
            release_context=IdentityReleaseContext(
                first_release_date=first_release_date,
                releases=release_projection.public_releases,
                assessment=assess_igdb(
                    item,
                    evaluation_instant,
                    retained=len(release_projection.public_releases),
                ),
            ),
            external_ids=external_ids,
            identity_provenance=IdentityProvenance(
                source_game_id=source_game_id,
                entity_url=_candidate_entity_url(slug),
            ),
            match_reasons=(),
            ambiguity_notes=(*taxonomy_notes, *status_notes, *alias_notes),
        )
    return _ProjectedCandidate(candidate, entity_projection.provider_rank)


def project_igdb_candidates(
    payload: Any,
    request: IdentityResolveRequest,
    *,
    evaluation_instant: float,
    unique_store: str | None = None,
) -> tuple[IdentityCandidate, ...]:
    if type(evaluation_instant) not in {int, float} or evaluation_instant < 0:
        raise IgdbProjectionError
    if type(evaluation_instant) is float and not math.isfinite(evaluation_instant):
        raise IgdbProjectionError
    if type(payload) is not list or len(payload) > MAX_WORKING_CANDIDATES:
        raise IgdbProjectionError
    if isinstance(request, IgdbIdIdentityRequest) and len(payload) > 1:
        raise IgdbProjectionError
    projected: list[_ProjectedCandidate] = []
    ids: set[int] = set()
    for raw in payload:
        candidate = _project_one(
            raw,
            request,
            evaluation_instant=evaluation_instant,
        )
        if candidate.candidate.source_game_id in ids:
            raise IgdbProjectionError
        ids.add(candidate.candidate.source_game_id)
        projected.append(candidate)
    if isinstance(request, IgdbIdIdentityRequest) and projected:
        if projected[0].candidate.source_game_id != request.igdb_id:
            raise IgdbProjectionError
    ranked = rank_identity_candidates(request, projected)
    if unique_store and len(projected) > len(ranked):
        # The custodian sees the ranked subset only. A hidden second match
        # must not convert an ambiguous Steam relationship to a unique one.
        matches = {
            row.candidate.source_game_id
            for row in projected
            for link in row.candidate.external_ids
            if link.source.casefold() == "steam" and link.uid == unique_store
        }
        if len(matches) > 1:
            raise IgdbProjectionError("external_games")
    return fit_releases(request, ranked, payload, evaluation_instant, _contains_hint)
