"""One exact-ID IGDB game-profile source with request-scoped token cleanup."""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
import unicodedata
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Literal, NoReturn, cast
from urllib.parse import urlsplit

from pydantic import ValidationError

from game_market_intel import igdb_maintenance
from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.identity.platform_release import (
    RELEASE_LIMIT,
    ReleaseAssessment,
    assess_igdb,
    retention_order,
)
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import (
    GAMES_RESPONSE_BYTES,
    REVOKE_RESPONSE_BYTES,
    TOKEN_RESPONSE_BYTES,
    VALIDATE_RESPONSE_BYTES,
    IdentityHttpResponse,
    IdentityTransport,
    IdentityTransportResponseInvalidError,
    IdentityTransportTimeoutError,
    IdentityTransportUpstreamError,
)

IGDB_GAME_PROFILE_FIELDS = (
    "id,name,url,summary,storyline,genres.name,game_modes.name,themes.name,"
    "player_perspectives.name,game_type.type,game_status.status,"
    "version_parent.id,version_parent.name,version_title,parent_game.id,"
    "parent_game.name,involved_companies.developer,involved_companies.publisher,"
    "involved_companies.company.name,platforms.name,first_release_date,"
    "release_dates.date,release_dates.human,release_dates.platform.name,"
    "release_dates.release_region.region,release_dates.status.name"
)

UPSTREAM_BODY_BYTES = 262_144
NESTED_RECEIVE_CAP = 32
PROJECTED_LIST_CAP = 12
PROJECTED_CONTENT_CHARACTERS = 8_000
CANONICAL_URL_CHARACTERS = 500
SUMMARY_RECEIVE_SCALARS = 6_000
SUMMARY_RECEIVE_BYTES = 24_000
SUMMARY_PROJECTED_SCALARS = 2_000

TOKEN_TIMEOUT_SECONDS = 4.0
VALIDATE_TIMEOUT_SECONDS = 3.0
GAMES_TIMEOUT_SECONDS = 8.0
REVOKE_TIMEOUT_SECONDS = 4.0
OVERALL_TIMEOUT_SECONDS = 20.0

IgdbGameProfileErrorCategory = Literal[
    "identity_configuration",
    "identity_busy",
    "identity_authentication",
    "source_timeout",
    "source_rate_limited",
    "source_upstream",
    "source_response_invalid",
    "identity_cleanup_uncertain",
]

_GAME_KEYS = frozenset(
    {
        "id",
        "name",
        "url",
        "summary",
        "storyline",
        "genres",
        "game_modes",
        "themes",
        "player_perspectives",
        "game_type",
        "game_status",
        "version_parent",
        "version_title",
        "parent_game",
        "involved_companies",
        "platforms",
        "first_release_date",
        "release_dates",
    }
)
_GAME_PATH = re.compile(r"^/games/[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?/?$")


@dataclass(frozen=True)
class IgdbProjectionScopeEvent:
    """Typed one-source disclosure retained only for the current process."""

    kind: Literal["one_source_scope"] = "one_source_scope"


@dataclass(frozen=True)
class IgdbProjectionListTruncationEvent:
    """Typed evidence that a validated list exceeded its projection bound."""

    field: str
    received_count: int
    projected_count: int
    kind: Literal["list_truncated"] = "list_truncated"


@dataclass(frozen=True)
class IgdbProjectionLongTextTruncationEvent:
    """Typed evidence that validated long text exceeded its projection bound."""

    field: str
    received_scalars: int
    projected_scalars: int
    kind: Literal["long_text_truncated"] = "long_text_truncated"


type IgdbProjectionLimitationEvent = (
    IgdbProjectionScopeEvent
    | IgdbProjectionListTruncationEvent
    | IgdbProjectionLongTextTruncationEvent
)


@dataclass(frozen=True)
class IgdbGameProfileProjectionV1:
    """Typed form of the exact canonical ``igdb_game_profile_source_v1`` body."""

    canonical_title: str
    canonical_url: str
    developers: tuple[str, ...]
    first_release_date: int | None
    game_modes: tuple[str, ...]
    game_status: str | None
    game_type: str | None
    genres: tuple[str, ...]
    parent_game: tuple[int, str] | None
    platforms: tuple[str, ...]
    player_perspectives: tuple[str, ...]
    projection_limitations: tuple[str, ...]
    publishers: tuple[str, ...]
    release_dates: tuple[
        tuple[int | None, str | None, str | None, str | None, str | None], ...
    ]
    schema_version: Literal["igdb_game_profile_source_v1"]
    source_game_id: int
    storyline: str | None
    summary: str | None
    themes: tuple[str, ...]
    version_parent: tuple[int, str] | None
    version_title: str | None

    def canonical_dict(self) -> dict[str, Any]:
        """Return the pre-G8A canonical JSON object without reparsing text."""

        def named_reference(value: tuple[int, str] | None) -> dict[str, Any] | None:
            return None if value is None else {"id": value[0], "name": value[1]}

        return {
            "canonical_title": self.canonical_title,
            "canonical_url": self.canonical_url,
            "developers": list(self.developers),
            "first_release_date": self.first_release_date,
            "game_modes": list(self.game_modes),
            "game_status": self.game_status,
            "game_type": self.game_type,
            "genres": list(self.genres),
            "parent_game": named_reference(self.parent_game),
            "platforms": list(self.platforms),
            "player_perspectives": list(self.player_perspectives),
            "projection_limitations": list(self.projection_limitations),
            "publishers": list(self.publishers),
            "release_dates": [
                {
                    "date": row[0],
                    "human": row[1],
                    "platform": row[2],
                    "region": row[3],
                    "status": row[4],
                }
                for row in self.release_dates
            ],
            "schema_version": self.schema_version,
            "source_game_id": self.source_game_id,
            "storyline": self.storyline,
            "summary": self.summary,
            "themes": list(self.themes),
            "version_parent": named_reference(self.version_parent),
            "version_title": self.version_title,
        }

    def canonical_text(self) -> str:
        """Use the same compact representation at ingestion and readback."""
        return json.dumps(
            self.canonical_dict(),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        )


@dataclass(frozen=True)
class ProjectedIgdbGameProfile:
    """Strict process-local projection; it never retains the raw response."""

    source_game_id: int
    title: str
    canonical_url: str
    retrieved_at: datetime
    content_text: str
    structured_projection: IgdbGameProfileProjectionV1
    limitation_events: tuple[IgdbProjectionLimitationEvent, ...]
    release_assessment: ReleaseAssessment | None = field(default=None, kw_only=True)


@dataclass(frozen=True)
class _IgdbGameProfileSourceErrorFields(Exception):
    category: IgdbGameProfileErrorCategory
    message: str
    status_code: int


class IgdbGameProfileSourceError(_IgdbGameProfileSourceErrorFields):
    """Keep error fields frozen while allowing traceback updates on context exit."""


class IgdbGameProfileProjectionError(ValueError):
    """The exact-ID provider payload could not be trusted atomically."""


class IgdbGameProfileSourceAdapter:
    """Build the sole fixed query and project its one allowed game item."""

    @property
    def maximum_response_bytes(self) -> int:
        """Preserve the legacy parser bound unless an explicit query opts in."""
        return UPSTREAM_BODY_BYTES

    def build_query(self, igdb_id: int) -> str:
        if type(igdb_id) is not int or igdb_id < 1:
            raise IgdbGameProfileProjectionError
        return f"where id = {igdb_id};\nfields {IGDB_GAME_PROFILE_FIELDS};\nlimit 1;"

    def project(
        self,
        payload: Any,
        requested_id: int,
        *,
        retrieved_at: datetime,
    ) -> ProjectedIgdbGameProfile:
        return project_igdb_game_profile(
            payload,
            requested_id,
            retrieved_at=retrieved_at,
        )


@dataclass(frozen=True)
class ItadBoundIgdbGameProfile(ProjectedIgdbGameProfile):
    """Process-only binding metadata, excluded from the old canonical source."""

    steam_app_id: int


class IgdbItadGameProfileAdapter(IgdbGameProfileSourceAdapter):
    """Opt-in same-request Steam binding for the protected ITAD family only."""

    def build_query(self, igdb_id: int) -> str:
        query = super().build_query(igdb_id)
        fields = (
            IGDB_GAME_PROFILE_FIELDS
            + ",external_games.uid,external_games.external_game_source.name"
        )
        return query.replace(IGDB_GAME_PROFILE_FIELDS, fields)

    def project(
        self,
        payload: Any,
        requested_id: int,
        *,
        retrieved_at: datetime,
    ) -> ItadBoundIgdbGameProfile:
        if type(payload) is not list or len(payload) != 1:
            raise IgdbGameProfileProjectionError
        item = _exact_mapping(
            payload[0],
            allowed=_GAME_KEYS | {"external_games"},
            required=frozenset({"id", "name", "url", "external_games"}),
        )
        app_ids: list[int] = []
        for raw in _array(item["external_games"]):
            external = _exact_mapping(
                raw,
                allowed=frozenset({"id", "uid", "external_game_source"}),
                required=frozenset({"uid", "external_game_source"}),
            )
            provider = _exact_mapping(
                external["external_game_source"],
                allowed=frozenset({"id", "name"}),
                required=frozenset({"name"}),
            )
            name = _text(provider["name"], maximum_scalars=180, maximum_bytes=720)
            uid = _text(external["uid"], maximum_scalars=128, maximum_bytes=512)
            if name.casefold() == "steam":
                if re.fullmatch(r"[1-9][0-9]{0,9}", uid) is None:
                    raise IgdbGameProfileProjectionError
                app_ids.append(int(uid))
        if len(app_ids) != 1 or app_ids[0] > 4_294_967_295:
            raise IgdbGameProfileProjectionError
        profile = project_igdb_game_profile(
            [{key: value for key, value in item.items() if key != "external_games"}],
            requested_id,
            retrieved_at=retrieved_at,
        )
        projection = profile.structured_projection
        if (
            projection.game_type is None
            or projection.game_type.casefold() != "main game"
            or "PC (Microsoft Windows)" not in projection.platforms
            or projection.parent_game is not None
            or projection.version_parent is not None
            or projection.version_title is not None
        ):
            raise IgdbGameProfileProjectionError
        return ItadBoundIgdbGameProfile(
            source_game_id=profile.source_game_id,
            title=profile.title,
            canonical_url=profile.canonical_url,
            retrieved_at=profile.retrieved_at,
            content_text=profile.content_text,
            structured_projection=profile.structured_projection,
            limitation_events=profile.limitation_events,
            release_assessment=profile.release_assessment,
            steam_app_id=app_ids[0],
        )


def _exact_mapping(
    value: Any,
    *,
    allowed: frozenset[str],
    required: frozenset[str] = frozenset(),
) -> Mapping[str, Any]:
    if type(value) is not dict:
        raise IgdbGameProfileProjectionError
    keys = frozenset(value)
    if not required.issubset(keys) or not keys.issubset(allowed):
        raise IgdbGameProfileProjectionError
    return cast(Mapping[str, Any], value)


def _array(value: Any, *, cap: int = NESTED_RECEIVE_CAP) -> Sequence[Any]:
    if type(value) is not list or len(value) > cap:
        raise IgdbGameProfileProjectionError
    return cast(Sequence[Any], value)


def _positive_int(value: Any) -> int:
    if type(value) is not int or value < 1:
        raise IgdbGameProfileProjectionError
    return value


def _non_negative_int(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise IgdbGameProfileProjectionError
    return value


def _optional_positive_int(value: Any) -> int | None:
    return None if value is None else _positive_int(value)


def _text(
    value: Any,
    *,
    maximum_scalars: int = 200,
    maximum_bytes: int = 800,
) -> str:
    try:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=maximum_scalars,
            maximum_bytes=maximum_bytes,
        )
    except ValueError as exc:
        raise IgdbGameProfileProjectionError from exc


def _optional_text(
    value: Any,
    *,
    maximum_scalars: int = 200,
    maximum_bytes: int = 800,
) -> str | None:
    if value is None:
        return None
    return _text(
        value,
        maximum_scalars=maximum_scalars,
        maximum_bytes=maximum_bytes,
    )


def _normalize_long_text(value: Any) -> str:
    """Normalize IGDB narrative text while preserving canonical paragraphs."""

    if type(value) is not str:
        raise IgdbGameProfileProjectionError
    if any(
        (ord(character) <= 0x1F and character not in {"\r", "\n"})
        or ord(character) == 0x7F
        or 0xD800 <= ord(character) <= 0xDFFF
        for character in value
    ):
        raise IgdbGameProfileProjectionError
    normalized = unicodedata.normalize(
        "NFC", value.replace("\r\n", "\n").replace("\r", "\n")
    ).strip()
    if any(
        (ord(character) <= 0x1F and character != "\n")
        or ord(character) == 0x7F
        or 0xD800 <= ord(character) <= 0xDFFF
        for character in normalized
    ):
        raise IgdbGameProfileProjectionError
    if not 1 <= len(normalized) <= SUMMARY_RECEIVE_SCALARS:
        raise IgdbGameProfileProjectionError
    try:
        encoded = normalized.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise IgdbGameProfileProjectionError from exc
    if len(encoded) > SUMMARY_RECEIVE_BYTES:
        raise IgdbGameProfileProjectionError
    return normalized


def _project_long_text(
    value: Any,
    field: str,
    limitations: list[str],
    events: list[IgdbProjectionLimitationEvent],
) -> str | None:
    if value is None:
        return None
    received = _normalize_long_text(value)
    if len(received) <= SUMMARY_PROJECTED_SCALARS:
        return received
    limitations.append(
        f"{field} was projected to its first {SUMMARY_PROJECTED_SCALARS} "
        "validated Unicode characters."
    )
    events.append(
        IgdbProjectionLongTextTruncationEvent(
            field=field,
            received_scalars=len(received),
            projected_scalars=SUMMARY_PROJECTED_SCALARS,
        )
    )
    return received[:SUMMARY_PROJECTED_SCALARS]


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
    return _text(item[field])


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
    return _text(item[field])


def _named_reference(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    item = _exact_mapping(
        value,
        allowed=frozenset({"id", "name"}),
        required=frozenset({"id", "name"}),
    )
    return {"id": _positive_int(item["id"]), "name": _text(item["name"])}


def _stable_unique(values: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        key = value.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
    return result


def _project_name_list(
    value: Any,
    field: str,
    limitations: list[str],
    events: list[IgdbProjectionLimitationEvent],
) -> list[str]:
    if value is None:
        return []
    values: list[str] = []
    received = _array(value)
    for raw in received:
        item = _exact_mapping(
            raw,
            allowed=frozenset({"id", "name"}),
            required=frozenset({"name"}),
        )
        if "id" in item:
            _positive_int(item["id"])
        values.append(_text(item["name"]))
    unique = _stable_unique(values)
    if len(unique) > PROJECTED_LIST_CAP:
        limitations.append(
            f"{field} received {len(unique)} unique values; the first "
            f"{PROJECTED_LIST_CAP} were projected."
        )
        events.append(
            IgdbProjectionListTruncationEvent(
                field=field,
                received_count=len(unique),
                projected_count=PROJECTED_LIST_CAP,
            )
        )
    return unique[:PROJECTED_LIST_CAP]


def _project_companies(
    value: Any,
    limitations: list[str],
    events: list[IgdbProjectionLimitationEvent],
) -> tuple[list[str], list[str]]:
    if value is None:
        return [], []
    developers: list[str] = []
    publishers: list[str] = []
    received = _array(value)
    for raw in received:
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
            raise IgdbGameProfileProjectionError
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
    projected: list[list[str]] = []
    for role, values in (("developers", developers), ("publishers", publishers)):
        unique = _stable_unique(values)
        if len(unique) > PROJECTED_LIST_CAP:
            limitations.append(
                f"{role} received {len(unique)} unique values; the first "
                f"{PROJECTED_LIST_CAP} were projected."
            )
            events.append(
                IgdbProjectionListTruncationEvent(
                    field=role,
                    received_count=len(unique),
                    projected_count=PROJECTED_LIST_CAP,
                )
            )
        projected.append(unique[:PROJECTED_LIST_CAP])
    return projected[0], projected[1]


type _ReleaseRow = tuple[int | None, str | None, str | None, str | None, str | None]


def _project_releases(value: Any) -> tuple[_ReleaseRow, ...]:
    if value is None:
        return ()
    rows: list[_ReleaseRow] = []
    for raw in _array(value, cap=RELEASE_LIMIT):
        item = _exact_mapping(
            raw,
            allowed=frozenset(
                {"id", "date", "human", "platform", "release_region", "status"}
            ),
        )
        if "id" in item:
            _positive_int(item["id"])
        date = _optional_positive_int(item.get("date"))
        human = _optional_text(item.get("human"))
        platform = _nested_name(item.get("platform"), "name")
        region = _nested_name(item.get("release_region"), "region")
        status = _nested_name(item.get("status"), "name")
        if all(part is None for part in (date, human, platform, region, status)):
            raise IgdbGameProfileProjectionError
        rows.append((date, human, platform, region, status))
    return tuple(rows)


def _fits(text: str) -> bool:
    return len(text) <= PROJECTED_CONTENT_CHARACTERS and len(text.encode()) <= 32_000


def _fit_release_rows(
    profile: IgdbGameProfileProjectionV1,
    item: Mapping[str, Any],
    at: float,
    assessment: ReleaseAssessment,
    events: list[IgdbProjectionLimitationEvent],
) -> tuple[IgdbGameProfileProjectionV1, str]:
    text = profile.canonical_text()
    if _fits(text):
        return profile, text
    rows = profile.release_dates
    if len(rows) <= PROJECTED_LIST_CAP:
        # Do not relax the existing limit on an already oversized profile.
        raise IgdbGameProfileProjectionError

    # Prefer decisive rows but keep provider order in the saved projection.
    # Include the disclosure itself in every size check.
    kept: list[int] = []
    result: tuple[IgdbGameProfileProjectionV1, str] | None = None
    for index in retention_order(item, at):
        indices = sorted([*kept, index])
        note = (
            f"release_dates retained {len(indices)}/{len(rows)} (size limit). "
            f"Windows full rows {assessment.windows_full}, "
            f"conflicts {assessment.conflicts} in all checked rows."
        )
        candidate = replace(
            profile,
            release_dates=tuple(rows[i] for i in indices),
            projection_limitations=(*profile.projection_limitations, note),
        )
        text = candidate.canonical_text()
        if _fits(text):
            kept = indices
            result = candidate, text
    if result is None:
        raise IgdbGameProfileProjectionError
    events.append(
        IgdbProjectionListTruncationEvent(
            field="release_dates", received_count=len(rows), projected_count=len(kept)
        )
    )
    return result


def validate_canonical_igdb_game_url(value: Any) -> str:
    """Accept only one bounded upstream IGDB game-item URL."""

    candidate = _text(
        value,
        maximum_scalars=CANONICAL_URL_CHARACTERS,
        maximum_bytes=CANONICAL_URL_CHARACTERS,
    )
    if not candidate.isascii():
        raise IgdbGameProfileProjectionError
    try:
        parsed = urlsplit(candidate)
        port = parsed.port
    except ValueError as exc:
        raise IgdbGameProfileProjectionError from exc
    if (
        parsed.scheme != "https"
        or parsed.hostname != "www.igdb.com"
        or parsed.username is not None
        or parsed.password is not None
        or port is not None
        or parsed.query
        or parsed.fragment
        or parsed.netloc != "www.igdb.com"
        or not _GAME_PATH.fullmatch(parsed.path)
        or "%" in parsed.path
        or "//" in parsed.path
    ):
        raise IgdbGameProfileProjectionError
    return candidate


def project_igdb_game_profile(
    payload: Any,
    requested_id: int,
    *,
    retrieved_at: datetime,
) -> ProjectedIgdbGameProfile:
    if type(requested_id) is not int or requested_id < 1:
        raise IgdbGameProfileProjectionError
    if (
        retrieved_at.tzinfo is None
        or retrieved_at.utcoffset() is None
        or retrieved_at.utcoffset() != UTC.utcoffset(retrieved_at)
    ):
        raise IgdbGameProfileProjectionError
    if type(payload) is not list or len(payload) != 1:
        raise IgdbGameProfileProjectionError
    item = _exact_mapping(
        payload[0],
        allowed=_GAME_KEYS,
        required=frozenset({"id", "name", "url"}),
    )
    source_game_id = _positive_int(item["id"])
    if source_game_id != requested_id:
        raise IgdbGameProfileProjectionError

    limitations = [
        "One exact-ID IGDB game-profile source was collected; no second source "
        "or provider fallback was used."
    ]
    events: list[IgdbProjectionLimitationEvent] = [IgdbProjectionScopeEvent()]
    title = _text(item["name"], maximum_scalars=180, maximum_bytes=720)
    canonical_url = validate_canonical_igdb_game_url(item["url"])
    developers, publishers = _project_companies(
        item.get("involved_companies"), limitations, events
    )
    first_release_date = _optional_positive_int(item.get("first_release_date"))
    game_modes = _project_name_list(
        item.get("game_modes"), "game_modes", limitations, events
    )
    game_status = _taxonomy_name(item.get("game_status"), "status")
    game_type = _taxonomy_name(item.get("game_type"), "type")
    genres = _project_name_list(item.get("genres"), "genres", limitations, events)
    parent_game = _named_reference(item.get("parent_game"))
    platforms = _project_name_list(
        item.get("platforms"), "platforms", limitations, events
    )
    player_perspectives = _project_name_list(
        item.get("player_perspectives"),
        "player_perspectives",
        limitations,
        events,
    )
    release_dates = _project_releases(item.get("release_dates"))
    storyline = _project_long_text(
        item.get("storyline"), "storyline", limitations, events
    )
    summary = _project_long_text(item.get("summary"), "summary", limitations, events)
    themes = _project_name_list(item.get("themes"), "themes", limitations, events)
    version_parent = _named_reference(item.get("version_parent"))
    version_title = _optional_text(item.get("version_title"))

    def typed_reference(value: dict[str, Any] | None) -> tuple[int, str] | None:
        if value is None:
            return None
        return cast(int, value["id"]), cast(str, value["name"])

    structured_projection = IgdbGameProfileProjectionV1(
        canonical_title=title,
        canonical_url=canonical_url,
        developers=tuple(developers),
        first_release_date=first_release_date,
        game_modes=tuple(game_modes),
        game_status=game_status,
        game_type=game_type,
        genres=tuple(genres),
        parent_game=typed_reference(parent_game),
        platforms=tuple(platforms),
        player_perspectives=tuple(player_perspectives),
        projection_limitations=tuple(limitations),
        publishers=tuple(publishers),
        release_dates=release_dates,
        schema_version="igdb_game_profile_source_v1",
        source_game_id=source_game_id,
        storyline=storyline,
        summary=summary,
        themes=tuple(themes),
        version_parent=typed_reference(version_parent),
        version_title=version_title,
    )
    try:
        at = retrieved_at.timestamp()
        assessment = assess_igdb(item, at, retained=len(release_dates))
        structured_projection, content_text = _fit_release_rows(
            structured_projection, item, at, assessment, events
        )
        if len(structured_projection.release_dates) != len(release_dates):
            assessment = assessment.with_retention(
                len(structured_projection.release_dates)
            )
    except (TypeError, ValueError, UnicodeError) as exc:
        raise IgdbGameProfileProjectionError from exc
    return ProjectedIgdbGameProfile(
        source_game_id=source_game_id,
        title=title,
        canonical_url=canonical_url,
        retrieved_at=retrieved_at,
        content_text=content_text,
        structured_projection=structured_projection,
        limitation_events=tuple(events),
        release_assessment=assessment,
    )


class IgdbGameProfileSourceService:
    """Own the independent G4 guard, token lifecycle, and uncertainty latch."""

    def __init__(
        self,
        transport: IdentityTransport,
        credentials: IdentityCredentials | None,
        *,
        adapter: IgdbGameProfileSourceAdapter | None = None,
        deadline_clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._transport = transport
        self._credentials = credentials
        self._adapter = adapter or IgdbGameProfileSourceAdapter()
        self._deadline_clock = deadline_clock
        self._utc_clock = utc_clock
        self._active_guard = threading.Lock()
        self._authentication_uncertain = False

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        if not self._active_guard.acquire(blocking=False):
            raise IgdbGameProfileSourceError(
                "identity_busy",
                "Another selected-game report source run is active. Wait for it to "
                "finish or cancel it.",
                409,
            )
        try:
            if self._authentication_uncertain:
                raise IgdbGameProfileSourceError(
                    "identity_cleanup_uncertain",
                    "Selected-game report source access is disabled because token "
                    "cleanup could not be confirmed. Restart the backend process "
                    "before another run.",
                    503,
                )
            if igdb_maintenance.issuance.held():
                raise IgdbGameProfileSourceError(
                    "identity_configuration",
                    "IGDB access is paused for maintenance.",
                    503,
                )
            if self._credentials is None:
                # Local maintenance does not establish a credential failure.
                raise IgdbGameProfileSourceError(
                    "identity_configuration",
                    "Selected-game IGDB source access is not configured. Set both "
                    "backend-only IGDB credential settings and restart the local "
                    "backend.",
                    503,
                )
            return await self._acquire_with_credentials(igdb_id, self._credentials)
        finally:
            self._active_guard.release()

    @property
    def authentication_uncertain(self) -> bool:
        """Read-only custody state for a process-lived owning source service."""
        return self._authentication_uncertain

    def _latch(self) -> None:
        self._authentication_uncertain = True

    def _remaining_timeout(self, deadline: float, stage_cap: float) -> float:
        remaining = deadline - self._deadline_clock()
        if remaining <= 0:
            raise IgdbGameProfileSourceError(
                "source_timeout",
                "The bounded selected-game IGDB source run exceeded its overall "
                "deadline.",
                503,
            )
        return min(stage_cap, remaining)

    async def _call_stage(
        self,
        factory: Callable[[float], Awaitable[IdentityHttpResponse]],
        *,
        deadline: float,
        stage_cap: float,
    ) -> IdentityHttpResponse:
        timeout_seconds = self._remaining_timeout(deadline, stage_cap)
        try:
            return await asyncio.wait_for(
                factory(timeout_seconds),
                timeout=timeout_seconds,
            )
        except TimeoutError as exc:
            raise IdentityTransportTimeoutError from exc

    async def _acquire_token(
        self,
        credentials: IdentityCredentials,
        deadline: float,
    ) -> str:
        try:
            response = await self._call_stage(
                lambda timeout: self._transport.acquire_app_token(
                    credentials.client_id,
                    credentials.client_secret,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=TOKEN_TIMEOUT_SECONDS,
            )
        except asyncio.CancelledError:
            self._latch()
            raise
        except IdentityTransportTimeoutError as exc:
            self._latch()
            raise IgdbGameProfileSourceError(
                "source_timeout",
                "Token acquisition did not complete with a trusted result. "
                "Selected-game report source access is disabled until backend restart.",
                503,
            ) from exc
        except (
            IdentityTransportUpstreamError,
            IdentityTransportResponseInvalidError,
        ) as exc:
            self._latch()
            raise IgdbGameProfileSourceError(
                "identity_authentication",
                "Token acquisition ended without a trusted issuance result. "
                "Selected-game report source access is disabled until backend restart.",
                502,
            ) from exc
        except Exception as exc:
            self._latch()
            raise IgdbGameProfileSourceError(
                "identity_authentication",
                "Token acquisition ended without a trusted issuance result. "
                "Selected-game report source access is disabled until backend restart.",
                502,
            ) from exc
        if response.status_code != 200:
            _validate_response_bytes(response, TOKEN_RESPONSE_BYTES)
            _raise_http_failure("token", response.status_code)
        try:
            _validate_response_bytes(response, TOKEN_RESPONSE_BYTES)
            token = _validate_token_payload(_json_payload(response))
        except IgdbGameProfileSourceError:
            self._latch()
            raise
        return token

    async def _validate_token(
        self,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> None:
        try:
            response = await self._call_stage(
                lambda timeout: self._transport.validate_app_token(
                    token,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=VALIDATE_TIMEOUT_SECONDS,
            )
        except IdentityTransportTimeoutError as exc:
            raise IgdbGameProfileSourceError(
                "source_timeout",
                "Token validation exceeded its bounded timeout. No retry was "
                "attempted.",
                503,
            ) from exc
        except IdentityTransportUpstreamError as exc:
            raise IgdbGameProfileSourceError(
                "source_upstream",
                "Token validation failed at the provider. No retry was attempted.",
                503,
            ) from exc
        except IdentityTransportResponseInvalidError as exc:
            raise IgdbGameProfileSourceError(
                "source_response_invalid",
                "Token validation returned an invalid bounded response.",
                502,
            ) from exc
        _validate_response_bytes(response, VALIDATE_RESPONSE_BYTES)
        if response.status_code != 200:
            _raise_http_failure("validate", response.status_code)
        _validate_validation_payload(_json_payload(response), credentials.client_id)

    async def _query_game(
        self,
        igdb_id: int,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> ProjectedIgdbGameProfile:
        query = self._adapter.build_query(igdb_id)
        try:
            response = await self._call_stage(
                lambda timeout: self._transport.query_games(
                    credentials.client_id,
                    token,
                    query,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=GAMES_TIMEOUT_SECONDS,
            )
        except IdentityTransportTimeoutError as exc:
            raise IgdbGameProfileSourceError(
                "source_timeout",
                "The exact-ID IGDB game-profile request exceeded its bounded timeout. "
                "No retry was attempted.",
                503,
            ) from exc
        except IdentityTransportUpstreamError as exc:
            raise IgdbGameProfileSourceError(
                "source_upstream",
                "IGDB could not complete the bounded game-profile request. No retry "
                "was attempted.",
                503,
            ) from exc
        except IdentityTransportResponseInvalidError as exc:
            raise IgdbGameProfileSourceError(
                "source_response_invalid",
                "IGDB returned an invalid bounded game-profile response.",
                502,
            ) from exc
        _validate_response_bytes(
            response, min(GAMES_RESPONSE_BYTES, self._adapter.maximum_response_bytes)
        )
        if response.status_code != 200:
            _raise_http_failure("games", response.status_code)
        try:
            return self._adapter.project(
                _json_payload(response),
                igdb_id,
                retrieved_at=self._utc_clock(),
            )
        except (IgdbGameProfileProjectionError, ValidationError, UnicodeError) as exc:
            raise IgdbGameProfileSourceError(
                "source_response_invalid",
                "IGDB returned an invalid exact-ID game-profile response; no source "
                "or report was published.",
                502,
            ) from exc

    async def _revoke_token(
        self,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> None:
        try:
            response = await self._call_stage(
                lambda timeout: self._transport.revoke_app_token(
                    credentials.client_id,
                    token,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=REVOKE_TIMEOUT_SECONDS,
            )
            _validate_response_bytes(response, REVOKE_RESPONSE_BYTES)
            if response.status_code != 200:
                raise IdentityTransportResponseInvalidError
        except asyncio.CancelledError:
            self._latch()
            raise
        except (
            IdentityTransportTimeoutError,
            IdentityTransportUpstreamError,
            IdentityTransportResponseInvalidError,
            IgdbGameProfileSourceError,
        ) as exc:
            self._latch()
            raise IgdbGameProfileSourceError(
                "identity_cleanup_uncertain",
                "Token cleanup could not be confirmed. No source or report was "
                "published, and selected-game report source access is disabled until "
                "backend restart.",
                503,
            ) from exc
        except Exception as exc:
            self._latch()
            raise IgdbGameProfileSourceError(
                "identity_cleanup_uncertain",
                "Token cleanup could not be confirmed. No source or report was "
                "published, and selected-game report source access is disabled until "
                "backend restart.",
                503,
            ) from exc

    async def _revoke_with_cancellation_cleanup(
        self,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> None:
        cleanup = asyncio.create_task(self._revoke_token(credentials, token, deadline))
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                cleanup.cancel()
                try:
                    await cleanup
                except asyncio.CancelledError:
                    pass
                self._latch()
                raise
            except IgdbGameProfileSourceError:
                pass
            raise

    async def _acquire_with_credentials(
        self,
        igdb_id: int,
        credentials: IdentityCredentials,
    ) -> ProjectedIgdbGameProfile:
        deadline = self._deadline_clock() + OVERALL_TIMEOUT_SECONDS
        token = await self._acquire_token(credentials, deadline)
        pending_error: BaseException | None = None
        profile: ProjectedIgdbGameProfile | None = None
        try:
            await self._validate_token(credentials, token, deadline)
            profile = await self._query_game(igdb_id, credentials, token, deadline)
        except BaseException as exc:
            pending_error = exc
        try:
            await self._revoke_with_cancellation_cleanup(credentials, token, deadline)
        except asyncio.CancelledError:
            raise
        except IgdbGameProfileSourceError:
            raise
        if pending_error is not None:
            raise pending_error
        if profile is None:
            raise IgdbGameProfileSourceError(
                "source_response_invalid",
                "IGDB returned no trusted exact-ID game profile; no source or report "
                "was published.",
                502,
            )
        return profile


def _validate_response_bytes(response: IdentityHttpResponse, cap: int) -> None:
    if response.content_length is not None:
        try:
            declared = int(response.content_length, 10)
        except ValueError as exc:
            raise IgdbGameProfileSourceError(
                "source_response_invalid",
                "An upstream selected-game source response declared an invalid length.",
                502,
            ) from exc
        if declared < 0 or declared > cap:
            raise IgdbGameProfileSourceError(
                "source_response_invalid",
                "An upstream selected-game source response exceeded its byte limit.",
                502,
            )
    if len(response.body) > cap:
        raise IgdbGameProfileSourceError(
            "source_response_invalid",
            "An upstream selected-game source response exceeded its byte limit.",
            502,
        )


def _json_payload(response: IdentityHttpResponse) -> Any:
    media_type = (response.content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if media_type != "application/json":
        raise IgdbGameProfileSourceError(
            "source_response_invalid",
            "An upstream selected-game source response used an unexpected media type.",
            502,
        )
    try:
        return json.loads(response.body.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IgdbGameProfileSourceError(
            "source_response_invalid",
            "An upstream selected-game source response was not valid bounded JSON.",
            502,
        ) from exc


def _validate_token_string(value: Any) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "Twitch returned an invalid app-token response.",
            502,
        )
    try:
        encoded = value.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "Twitch returned an invalid app-token response.",
            502,
        ) from exc
    if (
        len(value) > 2_048
        or len(encoded) > 8_192
        or any(ord(character) <= 0x20 or ord(character) == 0x7F for character in value)
    ):
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "Twitch returned an invalid app-token response.",
            502,
        )
    return value


def _validate_token_payload(payload: Any) -> str:
    if type(payload) is not dict or frozenset(payload) != frozenset(
        {"access_token", "expires_in", "token_type"}
    ):
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "Twitch returned an invalid app-token response.",
            502,
        )
    token = _validate_token_string(payload["access_token"])
    if type(payload["expires_in"]) is not int or payload["expires_in"] < 1:
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "Twitch returned an invalid app-token response.",
            502,
        )
    if (
        type(payload["token_type"]) is not str
        or payload["token_type"].casefold() != "bearer"
    ):
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "Twitch returned an invalid app-token response.",
            502,
        )
    return token


def _validate_validation_payload(payload: Any, expected_client_id: str) -> None:
    if type(payload) is not dict:
        raise IgdbGameProfileSourceError(
            "source_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    keys = frozenset(payload)
    allowed = frozenset({"client_id", "scopes", "expires_in", "login", "user_id"})
    required = frozenset({"client_id", "scopes", "expires_in"})
    if not required.issubset(keys) or not keys.issubset(allowed):
        raise IgdbGameProfileSourceError(
            "source_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    if (
        type(payload["client_id"]) is not str
        or payload["client_id"] != expected_client_id
    ):
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "The validated app token does not match the configured Twitch client.",
            502,
        )
    if type(payload["expires_in"]) is not int or payload["expires_in"] < 1:
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "The validated app token has an invalid expiry.",
            502,
        )
    if payload.get("login") is not None or payload.get("user_id") is not None:
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "The validated token is not a server-to-server app token.",
            502,
        )
    raw_scopes = payload["scopes"]
    if raw_scopes is None:
        scopes: list[Any] = []
    elif type(raw_scopes) is list:
        scopes = raw_scopes
    else:
        raise IgdbGameProfileSourceError(
            "source_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    if len(scopes) > 32:
        raise IgdbGameProfileSourceError(
            "source_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    for scope in scopes:
        try:
            normalize_bounded_text(
                scope,
                minimum_scalars=1,
                maximum_scalars=128,
                maximum_bytes=512,
            )
        except ValueError as exc:
            raise IgdbGameProfileSourceError(
                "source_response_invalid",
                "Twitch returned an invalid token-validation response.",
                502,
            ) from exc


def _raise_http_failure(
    stage: Literal["token", "validate", "games"], status: int
) -> NoReturn:
    if status == 429:
        raise IgdbGameProfileSourceError(
            "source_rate_limited",
            "The selected-game source provider rate-limited this bounded run. No "
            "retry was attempted.",
            503,
        )
    if stage in {"token", "validate"} and status in {400, 401, 403}:
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "The selected-game source provider rejected backend authentication.",
            502,
        )
    if stage == "games" and status in {401, 403}:
        raise IgdbGameProfileSourceError(
            "identity_authentication",
            "IGDB rejected the validated app token. No retry was attempted.",
            502,
        )
    raise IgdbGameProfileSourceError(
        "source_upstream",
        "The selected-game source provider could not complete the bounded "
        "request. No retry was attempted.",
        503 if status >= 500 else 502,
    )
