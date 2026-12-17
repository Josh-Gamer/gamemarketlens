"""Bounded IGDB presentation assets: exact IDs, no evidence/model participation."""

from __future__ import annotations

import hashlib
import io
import json
import re
import threading
import time
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal, Protocol
from uuid import UUID

import httpx
from PIL import Image, ImageOps

from game_market_intel import igdb_maintenance
from game_market_intel.publication.visual_diagnostics import visual_event, visual_step

AssetKind = Literal["artwork", "cover", "screenshot"]
MAX_IMAGE_BYTES = 3 * 1024 * 1024
MAX_TOTAL_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 2_100_000
MAX_DIMENSION = 4096
METADATA_BYTES = 262_144
IMAGE_HOST = "images.igdb.com"
SIZES = {"artwork": "1080p", "cover": "cover_big", "screenshot": "720p"}
_IMAGE_ID = re.compile(r"[A-Za-z0-9_-]{1,100}\Z")


@dataclass(frozen=True, repr=False)
class AssetProvenance:
    game_id: int
    kind: AssetKind
    asset_id: int
    image_id: str
    width: int
    height: int
    size: str
    fetched_at: str
    received_sha256: str
    safe_sha256: str
    source_url: str
    use_basis: str
    received_bytes: int = 0
    safe_bytes: int = 0


@dataclass(frozen=True, repr=False)
class SafeImage:
    data: bytes
    provenance: AssetProvenance


@dataclass(frozen=True, repr=False)
class AssetBundle:
    images: tuple[SafeImage, ...] = ()
    status: str = "No game images: presentation access is not active."
    requests: tuple[tuple[str, int], ...] = ()
    cleanup: str = "not_requested"
    stopped_after: str = "not_started"
    last_http_status: int | None = None


@dataclass(frozen=True, repr=False)
class VisualAdmission:
    """Explicit per-export capability; no research grants or implicit ambient keys."""

    game_id: int
    canonical_sha256: str
    starts_at: datetime
    ends_at: datetime
    use_basis: str
    display: bool
    pdf_embedding: bool
    distribution: bool
    owner_user_id: UUID
    consumer: Literal["web", "pdf", "both"] = "both"

    def permits(
        self,
        game_id: int,
        canonical_sha256: str,
        now: datetime,
        owner_user_id: UUID | None,
    ) -> bool:
        return (
            self.game_id == game_id
            and self.owner_user_id == owner_user_id
            and self.canonical_sha256 == canonical_sha256
            and self.starts_at <= now < self.ends_at
            and (self.ends_at - self.starts_at).total_seconds() <= 3600
            and bool(self.use_basis.strip())
            and len(self.use_basis) <= 500
            and (
                self.display
                if self.consumer == "web"
                else self.pdf_embedding
                if self.consumer == "pdf"
                else self.display and self.pdf_embedding
            )
            and self.distribution
        )


class AssetUnavailable(ValueError):
    def __init__(self) -> None:
        super().__init__("Presentation image could not be accepted.")


def image_url(image_id: str, size: str) -> str:
    if not _IMAGE_ID.fullmatch(image_id) or size not in SIZES.values():
        raise AssetUnavailable()
    return f"https://{IMAGE_HOST}/igdb/image/upload/t_{size}/{image_id}.jpg"


def safe_image(
    data: bytes,
    *,
    game_id: int,
    kind: AssetKind,
    asset_id: int,
    image_id: str,
    size: str,
    fetched_at: datetime,
    use_basis: str,
) -> SafeImage:
    if not 1 <= len(data) <= MAX_IMAGE_BYTES:
        raise AssetUnavailable()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as candidate:
                if (
                    candidate.format not in {"JPEG", "PNG"}
                    or getattr(candidate, "n_frames", 1) != 1
                ):
                    raise AssetUnavailable()
                w, h = candidate.size
                if (
                    not 1 <= w <= MAX_DIMENSION
                    or not 1 <= h <= MAX_DIMENSION
                    or w * h > MAX_PIXELS
                ):
                    raise AssetUnavailable()
                candidate.verify()
            with Image.open(io.BytesIO(data)) as decoded:
                decoded.load()
                oriented = ImageOps.exif_transpose(decoded)
                clean = Image.new("RGB", oriented.size, "white")
                if oriented.mode == "RGBA":
                    clean.paste(oriented, mask=oriented.getchannel("A"))
                else:
                    clean.paste(oriented.convert("RGB"))
                if clean.getbbox() is None:
                    raise AssetUnavailable()
                out = io.BytesIO()
                clean.save(out, format="JPEG", quality=88, optimize=False)
                result = out.getvalue()
                w, h = clean.size
        suitable = (
            w >= 200 and h > w
            if kind == "cover"
            else w >= 800 and h >= 400 and 1.25 <= w / h <= 2.5
        )
        if len(result) > MAX_IMAGE_BYTES or not suitable:
            raise AssetUnavailable()
        return SafeImage(
            result,
            AssetProvenance(
                game_id,
                kind,
                asset_id,
                image_id,
                w,
                h,
                size,
                fetched_at.isoformat(),
                hashlib.sha256(data).hexdigest(),
                hashlib.sha256(result).hexdigest(),
                image_url(image_id, size),
                use_basis,
                len(data),
                len(result),
            ),
        )
    except AssetUnavailable:
        raise
    except Exception:
        raise AssetUnavailable() from None


@dataclass(frozen=True)
class _Candidate:
    kind: AssetKind
    asset_id: int
    image_id: str
    width: int
    height: int
    artwork_priority: int = 2


def _artwork_category(value: object) -> str | None:
    if value is None:
        return None
    if (
        type(value) is not dict
        or set(value) != {"id", "name"}
        or type(value["id"]) is not int
        or value["id"] <= 0
        or type(value["name"]) is not str
        or not 1 <= len(value["name"]) <= 100
    ):
        raise AssetUnavailable()
    return value["name"].strip().casefold()


def _artwork_priority(current: object, legacy: object) -> int | None:
    categories = (_artwork_category(current), _artwork_category(legacy))
    if any(
        name in {"game logo (black)", "game logo (white)", "game logo (color)", "logo"}
        for name in categories
    ):
        return None
    # Transitional records may still carry the specific artwork classification
    # only in artwork_type. Either explicit logo classification vetoes selection.
    priorities = {
        "key art with logo": 0,
        "key art without logo": 0,
        "concept art": 1,
    }
    recognized = [priorities[name] for name in categories if name in priorities]
    if recognized:
        return min(recognized)
    return 2 if categories == (None, None) else None


def metadata_query(game_id: int) -> str:
    """Shared by the ordinary and separately reviewed metadata transports."""
    if type(game_id) is not int or game_id < 1:
        raise AssetUnavailable()
    fields = ",".join(
        f"{name}.{part}"
        for name in ("artworks", "cover", "screenshots")
        for part in ("id", "image_id", "width", "height")
    )
    fields += ",artworks.image_type.name,artworks.artwork_type.name"
    return f"fields {fields}; where id = {game_id}; limit 1;"


def select_candidates(
    payload: object,
    game_id: int,
    *,
    prefer_cover: bool = False,
    single_wide_hero: bool = False,
) -> tuple[_Candidate, ...]:
    if type(payload) is not list or len(payload) != 1 or type(payload[0]) is not dict:
        raise AssetUnavailable()
    game = payload[0]
    if type(game.get("id")) is not int or game["id"] != game_id:
        raise AssetUnavailable()
    if set(game) - {"id", "artworks", "cover", "screenshots"}:
        raise AssetUnavailable()
    candidates: list[_Candidate] = []
    inspected = 0
    for field_name, kind in (
        ("artworks", "artwork"),
        ("cover", "cover"),
        ("screenshots", "screenshot"),
    ):
        rows = game.get(field_name, [])
        if field_name == "cover":
            rows = [] if rows in (None, []) else [rows]
        if type(rows) is not list:
            raise AssetUnavailable()
        for row in rows:
            if inspected >= 32:
                break
            inspected += 1
            if type(row) is not dict or set(row) - {
                "id",
                "image_id",
                "width",
                "height",
                *({"image_type", "artwork_type"} if kind == "artwork" else set()),
            }:
                raise AssetUnavailable()
            identifier, image_id = row.get("id"), row.get("image_id")
            w, h = row.get("width"), row.get("height")
            if (
                type(identifier) is not int
                or identifier <= 0
                or type(image_id) is not str
                or not _IMAGE_ID.fullmatch(image_id)
                or type(w) is not int
                or type(h) is not int
                or not 1 <= w <= 100_000
                or not 1 <= h <= 100_000
            ):
                raise AssetUnavailable()
            artwork_priority = (
                _artwork_priority(row.get("image_type"), row.get("artwork_type"))
                if kind == "artwork"
                else 2
            )
            if artwork_priority is None:
                continue
            if kind == "cover" and w >= 200 and h > w:
                candidates.append(_Candidate("cover", identifier, image_id, w, h))
            if (
                kind in {"artwork", "screenshot"}
                and w >= 800
                and h >= 400
                and 1.25 <= w / h <= 2.5
            ):
                candidates.append(
                    _Candidate(
                        "artwork" if kind == "artwork" else "screenshot",
                        identifier,
                        image_id,
                        w,
                        h,
                        artwork_priority,
                    )
                )
    ranked = {
        kind: sorted(
            (c for c in candidates if c.kind == kind),
            key=lambda c: (
                c.artwork_priority,
                -min(c.width * c.height, 8_000_000),
                c.asset_id,
            ),
        )
        for kind in ("artwork", "cover", "screenshot")
    }
    # Preparation chooses one admitted wide image before a portrait fallback.
    if single_wide_hero:
        return tuple((ranked["artwork"] or ranked["screenshot"] or ranked["cover"])[:1])
    # Library reserves a cover slot within the existing image budget.
    if prefer_cover:
        selected_web: list[_Candidate] = []
        for candidate in (
            *ranked["cover"][:1],
            *ranked["artwork"][:1],
            *ranked["screenshot"],
        ):
            if len(selected_web) == 3:
                break
            if all(candidate.image_id != item.image_id for item in selected_web):
                selected_web.append(candidate)
        return tuple(selected_web)
    # PDF keeps one hero and up to two distinct screenshots.
    selected = (ranked["artwork"] or ranked["cover"])[:1]
    for candidate in (*ranked["screenshot"], *ranked["cover"][:1]):
        if len(selected) == 3:
            break
        if all(candidate.image_id != item.image_id for item in selected):
            selected.append(candidate)
    order = {"artwork": 0, "cover": 1, "screenshot": 2}
    return tuple(sorted(selected, key=lambda item: order[item.kind]))


@dataclass(frozen=True, slots=True, repr=False)
class ReviewedImages:
    # None means reconciled but access ended. An empty tuple is a valid miss.
    selected: tuple[_Candidate, ...] | None
    permit_download: Callable[[_Candidate], bool]
    on_download: Callable[[AssetBundle], None] | None = None


class ReviewedMetadata(Protocol):
    """Server-injected metadata, cleanup and post-claim download check."""

    def acquire(
        self,
        admission: VisualAdmission,
        current: Callable[[], bool],
        consume: Callable[[], bool],
        active: Callable[[], bool],
        limit: int,
        prefer_cover: bool,
        wide: bool,
    ) -> ReviewedImages: ...


type VisualChannel = Literal["prepared", "web", "pdf"]
type ReviewedRoute = Callable[[UUID, UUID, VisualChannel], ReviewedMetadata]


@dataclass(repr=False)
class IgdbPresentationAssets:
    """One admitted preparation, including token/validate/revoke; never retries.

    The injected key loader is evaluated only after the exact active capability.
    Separate credential-free CDN clients cannot inherit Twitch/IGDB headers.
    """

    admission: VisualAdmission | None
    credentials: Callable[[], tuple[str, str]]
    transport: httpx.BaseTransport | None = None
    clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    dispatch_permitted: Callable[[], bool] = lambda: True
    image_limit: int = field(default=3, kw_only=True)
    prefer_cover: bool = field(default=False, kw_only=True)
    single_wide_hero: bool = field(default=False, kw_only=True)
    reviewed: ReviewedMetadata | None = field(default=None, kw_only=True)
    consume: Callable[[], bool] | None = field(default=None, kw_only=True)
    _used: bool = False
    _guard: threading.Lock = field(default_factory=threading.Lock)

    def prepare(
        self,
        game_id: int,
        canonical_sha256: str,
        cancelled: threading.Event,
        *,
        owner_user_id: UUID | None = None,
        preparation_deadline: float | None = None,
    ) -> AssetBundle:
        if (
            type(self.image_limit) is not int
            or not 1 <= self.image_limit <= 3
            or type(self.prefer_cover) is not bool
            or type(self.single_wide_hero) is not bool
            or self.single_wide_hero
            and (self.image_limit != 1 or self.prefer_cover)
        ):
            return AssetBundle(status="No game images: invalid image selection.")
        if self.admission is None or not self.admission.permits(
            game_id,
            canonical_sha256,
            self.clock(),
            owner_user_id,
        ):
            return AssetBundle()
        if (igdb_maintenance.issuance.held() or self.consume) and not (
            self.reviewed and self.consume
        ):
            return AssetBundle(
                status="No game images: IGDB maintenance.",
                stopped_after="dispatch_denied",
            )
        with self._guard:
            if self._used:
                return AssetBundle(
                    status="No game images: the one-use visual preparation "
                    "has already been consumed."
                )
            self._used = True
        counts = {
            "twitch_token": 0,
            "twitch_validate": 0,
            "metadata": 0,
            "cdn": 0,
            "twitch_revoke": 0,
        }
        deadline = min(
            time.monotonic() + 20,
            preparation_deadline if preparation_deadline is not None else float("inf"),
        )
        token: str | None = None
        cleanup = "not_requested"
        images: list[SafeImage] = []
        stopped_after = "credentials"
        last_http_status: int | None = None
        reviewed: ReviewedImages | None = None

        def read(
            client: httpx.Client,
            method: str,
            url: str,
            cap: int,
            stage: str,
            *,
            candidate: _Candidate | None = None,
            **kwargs: object,
        ) -> bytes:
            nonlocal stopped_after, last_http_status
            with visual_step(stage):
                stopped_after, last_http_status = stage, None
                if (
                    (
                        cancelled.is_set()
                        or time.monotonic() >= deadline
                        or not self.admission
                        or not self.admission.permits(
                            game_id,
                            canonical_sha256,
                            self.clock(),
                            owner_user_id,
                        )
                    )
                    or not self.dispatch_permitted()
                    or time.monotonic() >= deadline
                ):
                    visual_event(stage, "dispatch_denied")
                    raise AssetUnavailable()
                if cancelled.is_set():
                    visual_event(stage, "cancelled")
                    raise AssetUnavailable()
                if stage == "cdn" and self.reviewed is not None:
                    if (
                        reviewed is None
                        or candidate is None
                        or not reviewed.permit_download(candidate)
                        or cancelled.is_set()
                        or time.monotonic() >= deadline
                    ):
                        visual_event(stage, "dispatch_denied")
                        raise AssetUnavailable()
                counts[stage] += 1
                client.cookies.clear()
                # URLs come only from this adapter.
                timeout = min(
                    4 if stage != "metadata" else 8, deadline - time.monotonic()
                )
                with client.stream(method, url, timeout=timeout, **kwargs) as response:  # type: ignore[arg-type]
                    last_http_status = response.status_code
                    visual_event(
                        stage, "http_response", http_status=response.status_code
                    )
                    if response.status_code != 200:
                        raise AssetUnavailable()
                    if (
                        response.headers.get("content-encoding", "identity")
                        != "identity"
                    ):
                        visual_event(stage, "encoding_rejected")
                        raise AssetUnavailable()
                    length = response.headers.get("content-length")
                    if length is not None and (
                        not length.isdecimal() or int(length) > cap
                    ):
                        visual_event(stage, "length_rejected")
                        raise AssetUnavailable()
                    body = bytearray()
                    for part in response.iter_bytes():
                        if cancelled.is_set():
                            visual_event(stage, "cancelled")
                            raise AssetUnavailable()
                        if time.monotonic() >= deadline:
                            visual_event(stage, "deadline")
                            raise AssetUnavailable()
                        if len(body) + len(part) > cap:
                            visual_event(stage, "body_limit")
                            raise AssetUnavailable()
                        body.extend(part)
                    visual_event(stage, "body_received", byte_count=len(body))
                    return bytes(body)

        admission = self.admission

        def download(selected: tuple[_Candidate, ...]) -> None:
            total = 0
            with httpx.Client(
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                headers={"Accept-Encoding": "identity"},
            ) as cdn:
                for item in selected:
                    data = read(
                        cdn,
                        "GET",
                        image_url(item.image_id, SIZES[item.kind]),
                        min(MAX_IMAGE_BYTES, MAX_TOTAL_BYTES - total),
                        "cdn",
                        candidate=item,
                    )
                    total += len(data)
                    with visual_step("image_validation"):
                        images.append(
                            safe_image(
                                data,
                                game_id=game_id,
                                kind=item.kind,
                                asset_id=item.asset_id,
                                image_id=item.image_id,
                                size=SIZES[item.kind],
                                fetched_at=self.clock(),
                                use_basis=admission.use_basis,
                            )
                        )

        def complete() -> AssetBundle:
            visual_event(
                "preparation",
                "image_ready" if images else "no_image",
                image_count=len(images),
            )
            return AssetBundle(
                tuple(images),
                "IGDB presentation images; research coverage is unchanged."
                if images
                else "No suitable IGDB image was available.",
                tuple(counts.items()),
                cleanup,
                "complete",
                last_http_status,
            )

        def current() -> bool:
            return (
                not cancelled.is_set()
                and time.monotonic() < deadline
                and admission.permits(
                    game_id, canonical_sha256, self.clock(), owner_user_id
                )
            )

        try:
            if self.reviewed is not None:
                if not current() or self.consume is None:
                    raise AssetUnavailable()
                stopped_after = "reviewed_metadata"
                reviewed = self.reviewed.acquire(
                    admission,
                    current,
                    self.consume,
                    self.dispatch_permitted,
                    self.image_limit,
                    self.prefer_cover,
                    self.single_wide_hero,
                )
                # Only a reconciled turn returns. Counts on an interrupted
                # draw remain with the journal, never inferred from a timeout.
                for stage in (
                    "twitch_token",
                    "twitch_validate",
                    "metadata",
                    "twitch_revoke",
                ):
                    counts[stage] = 1
                cleanup = "confirmed"
                if (
                    reviewed.selected is None
                    or not current()
                    or not self.dispatch_permitted()
                ):
                    raise AssetUnavailable()
                download(reviewed.selected)
                bundle = complete()
                if reviewed.on_download is not None and bundle.images:
                    reviewed.on_download(bundle)
                return bundle
            if (
                cancelled.is_set()
                or time.monotonic() >= deadline
                or not self.dispatch_permitted()
                or time.monotonic() >= deadline
            ):
                visual_event("preparation", "dispatch_denied")
                raise AssetUnavailable()
            with visual_step("credentials"):
                client_id, secret = self.credentials()
                if (
                    not client_id
                    or not secret
                    or len(client_id) > 255
                    or len(secret) > 4096
                ):
                    raise AssetUnavailable()
            with httpx.Client(
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                headers={"Accept-Encoding": "identity"},
            ) as api:
                try:
                    with visual_step("acquisition"):
                        issued = json.loads(
                            read(
                                api,
                                "POST",
                                "https://id.twitch.tv/oauth2/token",
                                8192,
                                "twitch_token",
                                data={
                                    "client_id": client_id,
                                    "client_secret": secret,
                                    "grant_type": "client_credentials",
                                },
                            )
                        )
                        with visual_step("token_validation"):
                            candidate_token = issued.get("access_token")
                            if (
                                type(candidate_token) is not str
                                or not re.fullmatch(
                                    r"[A-Za-z0-9_-]{1,4096}", candidate_token
                                )
                                or issued.get("token_type", "").lower() != "bearer"
                            ):
                                raise AssetUnavailable()
                            token = candidate_token
                        validated = json.loads(
                            read(
                                api,
                                "GET",
                                "https://id.twitch.tv/oauth2/validate",
                                8192,
                                "twitch_validate",
                                headers={"Authorization": "OAuth " + token},
                            )
                        )
                        with visual_step("token_validation"):
                            # Match the IGDB source's null/empty app scopes.
                            # Presentation still permits no nonempty scopes.
                            if (
                                type(validated) is not dict
                                or not {"client_id", "scopes", "expires_in"}
                                <= validated.keys()
                                or not validated.keys()
                                <= {
                                    "client_id",
                                    "scopes",
                                    "expires_in",
                                    "login",
                                    "user_id",
                                }
                                or validated["client_id"] != client_id
                                or validated["scopes"] not in (None, [])
                                or validated.get("login") is not None
                                or validated.get("user_id") is not None
                                or type(validated["expires_in"]) is not int
                                or validated["expires_in"] <= 0
                            ):
                                raise AssetUnavailable()
                        raw = read(
                            api,
                            "POST",
                            "https://api.igdb.com/v4/games",
                            METADATA_BYTES,
                            "metadata",
                            headers={
                                "Client-ID": client_id,
                                "Authorization": "Bearer " + token,
                                "Content-Type": "text/plain",
                            },
                            content=metadata_query(game_id),
                        )
                        with visual_step("metadata_validation"):
                            selected = select_candidates(
                                json.loads(raw),
                                game_id,
                                prefer_cover=self.prefer_cover,
                                single_wide_hero=self.single_wide_hero,
                            )[: self.image_limit]
                        download(selected)
                finally:
                    if token is not None:
                        cleanup = "unknown"
                        # Cleanup has its own four seconds, even after cancellation.
                        counts["twitch_revoke"] += 1
                        cleanup_deadline = time.monotonic() + 4
                        api.cookies.clear()
                        with visual_step("twitch_revoke"):
                            with api.stream(
                                "POST",
                                "https://id.twitch.tv/oauth2/revoke",
                                data={"client_id": client_id, "token": token},
                                timeout=4,
                            ) as response:
                                visual_event(
                                    "twitch_revoke",
                                    "http_response",
                                    http_status=response.status_code,
                                )
                                count = 0
                                for chunk in response.iter_bytes():
                                    count += len(chunk)
                                    if (
                                        count > 1024
                                        or time.monotonic() > cleanup_deadline
                                    ):
                                        raise AssetUnavailable()
                                if response.status_code != 200:
                                    raise AssetUnavailable()
                                cleanup = "confirmed"
            return complete()
        except Exception as error:
            if stopped_after == "reviewed_metadata" and cleanup != "confirmed":
                return AssetBundle(cleanup="unknown", stopped_after=stopped_after)
            visual_event("preparation", "failed", error=error)
            # One failed resource path stops preparation. No alternate provider/retry.
            return AssetBundle(
                status="Game images unavailable; complete text report retained. "
                "No retry was made.",
                requests=tuple(counts.items()),
                cleanup=(
                    # Reviewed metadata returns only after independent cleanup.
                    # A later CDN failure cannot erase that confirmation.
                    "unknown"
                    if counts["twitch_token"] and token is None and reviewed is None
                    else cleanup
                ),
                stopped_after=stopped_after,
                last_http_status=last_http_status,
            )
