"""Two-phase delivery of a private standing task. No source transport here.

Only the challenge leaves the response. The original provider proof is never
accepted from a client. A challenge is single-task correlation, not authority.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from game_market_intel.identity.platform_release import adjudicate
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_choice_qualification import NativeCheck
from .bff_profile_models import ProfileReview
from .bff_standing_result import NameResult

if TYPE_CHECKING:
    from game_market_intel.publication.preparation_visual import PreparedArtwork
    from game_market_intel.publication.web_images import WebImage
    from game_market_intel.research_reports.joint_contract import JointIdentityManifest
    from game_market_intel.research_reports.joint_selection import JointSelection
    from game_market_intel.research_reports.trial_policy import TrialSelection

    from .bff_joint_identity import JointIdentityData
    from .bff_provider_query import GameRead
    from .bff_provider_window import Window
    from .bff_standing_preview import PreviewReadback
    from .bff_standing_selection import Selection

HEADER = "X-GML-Result-Challenge"
# Reached only for a separately approved standing intake with this catalog.
CLIENT_PROFILES: tuple[str, ...] = (
    "gml-security-v148-client-delivery",
    "gml-security-v149-sealed-pair",
    "gml-security-v150-lookup-retry",
    "gml-security-v151-source-lease",
    "gml-security-v152-observer-retry",
    "gml-security-v153-comparison-resume",
    "gml-security-v154-citation-recovery",
    "gml-security-v155-dispatch-recovery",
    "gml-security-v156-registered-recovery",
    "gml-security-v157-standing-extension",
    "gml-security-v158-operator-recovery",
    "gml-security-v159-seal-recovery",
    "gml-security-v160-third-recovery",
    "gml-security-v161-frozen-segments",
    "gml-security-v162-independent-panel",
    "gml-security-v163-combined-panel",
    "gml-security-v164-ordered-panel",
    "gml-security-v165-citation-panel",
    "gml-security-v166-replacement-panel",
    "gml-security-v167-choice-panel",
    "gml-security-v168-panel-execution",
    "gml-security-v169-panel-recovery",
    "gml-security-v170-panel-inline",
    "gml-security-v171-panel-blocks",
    "gml-security-v172-panel-renewal",
    "gml-security-v173-panel-assessment",
    "gml-security-v174-standing-followon",
    "gml-security-v175-review-preparation",
    "gml-security-v176-observation-validity",
    "gml-security-v177-standing-final",
    "gml-security-v178-standing-continuation",
    "gml-security-v179-standing-successor",
    "gml-security-v180-standing-resume",
    "gml-security-v181-standing-reentry",
    "gml-security-v182-standing-return",
    "gml-security-v183-position-zero",
    "gml-security-v184-standing-tenth",
    "gml-security-v185-standing-eleventh",
    "gml-security-v186-standing-twelfth",
    "gml-security-v187-standing-successions",
    "gml-security-v188-standing-expired",
    "gml-security-v189-standing-replacement",
)

# A deployment must explicitly adopt the matching PostgreSQL functions.
# No SC148–167 catalog accepts companion browser acknowledgements.
COMPANION_PROFILES: tuple[str, ...] = ()


def requires_client(contract: str, lane: str) -> bool:
    if lane in ("identity", "prepared"):
        if contract not in COMPANION_PROFILES:
            return False
        if contract not in CLIENT_PROFILES:
            raise Unconfirmed()
        return True
    return lane in ("name", "profile") and contract in CLIENT_PROFILES


@dataclass(slots=True, repr=False)
class Reply:
    challenge: str | None = None

    current: Callable[[], bool] | None = None
    timely: Callable[[], bool] | None = None
    ordered_profile_selection: bool = False
    qualified_selection: bool | None = None
    native: NativeCheck | None = None
    _gate: Lock = field(default_factory=Lock, init=False, compare=False)
    _discard: Callable[[], None] | None = field(default=None, init=False)
    _ended: bool = field(default=False, init=False)

    def watch(self, discard: Callable[[], None]) -> None:
        # A cancelled HTTP coroutine can leave its copied worker context alive.
        with self._gate:
            if not self._ended and self._discard is None:
                self._discard = discard
                return
        discard()
        raise Unconfirmed()

    def finish(self, *, returned: bool) -> None:
        with self._gate:
            self._ended = True
            self.native = None
            discard, self._discard = self._discard, None
        if not returned and discard is not None:
            discard()

    def in_time(self) -> bool:
        """Local check only, after returning from the final worker admission."""
        if self.challenge is None:
            return False
        if self.timely is not None:
            return self.timely() is True
        return not self.challenge.startswith(("2", "3")) and self._discard is None

    def bind(self, challenge: str, current: Callable[[], bool]) -> None:
        if self.challenge is not None or current() is not True:
            raise Unconfirmed()
        self.challenge = challenge
        self.current = current

    def header(self) -> str:
        if self.challenge is None or self.current is None or self.current() is not True:
            raise Unconfirmed()
        return self.challenge


_CURRENT: ContextVar[Reply | None] = ContextVar("standing_reply", default=None)


@contextmanager
def receiving(*, http: bool = False) -> Iterator[Reply]:
    # The authenticated HTTP request owns this object, including any worker
    # threads entered through the original request's copied context.
    reply = Reply()
    token = _CURRENT.set(reply)
    try:
        yield reply
    finally:
        _CURRENT.reset(token)
        if http:
            reply.finish(returned=False)


def observe_native(query: str, payload: object) -> None:
    reply = _CURRENT.get()
    if reply is not None:
        with reply._gate:
            if not reply._ended and reply.native is not None:
                reply.native.observe(query, payload)


def recipient() -> Reply:
    reply = _CURRENT.get()
    if reply is None or reply.challenge is not None:
        raise Unconfirmed()
    return reply


@dataclass(frozen=True, slots=True, repr=False)
class Display:
    original: ProfileReview
    shown: ProfileReview
    review: str | None

    def verify(self) -> None:
        for item in (self.original, self.shown):
            if (
                type(item) is not ProfileReview
                or item.release_assessment is None
                or ProfileReview.model_validate_json(
                    item.model_dump_json(warnings="error"), strict=True
                )
                != item
            ):
                raise Unconfirmed()
        original = self.original.release_assessment
        shown = self.shown.release_assessment
        if original is None or shown is None:
            raise Unconfirmed()
        if self.review is None:
            if self.shown != self.original:
                raise Unconfirmed()
            return
        # SavedRelease.profile can resolve an insufficient main game, or
        # surface a conflict. It cannot replace any other part of the display.
        if (
            original.kind != "Main Game"
            or original.verdict != "insufficient"
            or shown
            not in (
                adjudicate(original, official=True),
                original.model_copy(update={"verdict": "conflict", "source": "none"}),
            )
            or self.original.model_copy(update={"release_assessment": shown})
            != self.shown
        ):
            raise Unconfirmed()


@dataclass(frozen=True, slots=True, repr=False)
class Expected:
    challenge: str
    receipt: str
    original: str | None
    review: str | None


@dataclass(frozen=True, slots=True, repr=False)
class IdentityDisplay:
    request: TrialSelection
    identity: JointIdentityData
    manifest: JointIdentityManifest


@dataclass(frozen=True, slots=True, repr=False)
class PreviewDisplay:
    selection: JointSelection
    item: PreparedArtwork
    image: WebImage


def challenge_pin(
    scope: str,
    ordinal: int,
    parent: UUID,
    observation: str,
    projection: str,
    original: str | None,
    review: str | None,
) -> str:
    # A versioned routing bit avoids consulting unrelated optional evidence.
    # The database verifies the whole challenge and the applicable review key.
    value = digest(
        [
            "gml-client-challenge-v1",
            scope,
            ordinal,
            str(parent),
            observation,
            projection,
            original,
            review,
        ]
    )
    return ("1" if review is not None else "0") + value[1:]


def profile_receipt(challenge: str, shown: ProfileReview) -> str:
    return digest(["gml-client-profile-v1", challenge, shown.model_dump(mode="json")])


def identity_expected(
    scope: str,
    ordinal: int,
    parent: UUID,
    observation: str,
    projection: str,
    *,
    request: TrialSelection,
    identity: JointIdentityData,
    result: Selection,
    query: GameRead,
    manifest: JointIdentityManifest,
    owner: UUID,
    trial: UUID,
    window: Window,
    now: datetime,
) -> Expected:
    """Build an expectation only. This neither confirms delivery nor grants a draw."""
    from game_market_intel.research_reports.joint_contract import (
        STREAMS,
        JointIdentityManifest,
        utc,
    )
    from game_market_intel.research_reports.joint_selection import (
        selection_matches_scope,
    )
    from game_market_intel.research_reports.trial_policy import TrialSelection
    from game_market_intel.storage.postgresql.research_trial import selection_manifest

    from .bff_joint_identity import JointIdentityData, JointSteamCandidate
    from .bff_provider_query import GameRead
    from .bff_provider_window import Window
    from .bff_standing_audit import _pin
    from .bff_standing_lanes import read_lane
    from .bff_standing_name import name_fence
    from .bff_standing_preparation import STEPS
    from .bff_standing_selection import Selection

    try:
        if (
            type(request) is not TrialSelection
            or type(identity) is not JointIdentityData
            or type(result) is not Selection
            or type(query) is not GameRead
            or type(manifest) is not JointIdentityManifest
            or type(request.exclude_ambiguous_wikidata) is not bool
            or type(window) is not Window
            or type(ordinal) is not int
            or not 1 <= ordinal <= window.turns
            or not all(_pin(v) for v in (scope, observation, projection))
        ):
            raise Unconfirmed()
        # model_copy can bypass validation, including that of nested bindings.
        for item in (request, identity, query, manifest, window):
            packed = item.model_dump_json(warnings="error")
            if type(item).model_validate_json(packed, strict=True) != item:
                raise Unconfirmed()
        name_fence(window)
        manifest.require_current(now)
        source = manifest.scope
        game = source.research_object
        bindings = {b.stream: b for b in source.bindings}
        wiki = bindings.get("wikidata")
        exclusions = {e.stream: e.reason for e in source.binding_exclusions}
        (use,) = (u for u in source.use_versions if u.stream == "igdb")
        # selected_query commits the original TrialSourceUse, before the
        # retention deadline is attached to the manifest's SourceUseVersion.
        original = request.model_dump(mode="json")
        right = use.model_dump(mode="json", exclude={"retention_until"})
        if (
            read_lane(query) != "identity"
            or window.permission != scope
            or "identity" not in window.uses
            or not window.permits_target(query)
            or not window.starts <= result.verified <= now < window.ends
            or query.owner != owner
            or query.trial != trial
            or not use.display
            or use.retention_until is not None
            or query.rights != digest(["selected-identity-v1", original, right])
            or query.key != result.query
            or query.parent != parent
            or result.parent != parent
            or manifest.manifest_id != selection_manifest(parent)
            or result.projection != projection
            or result.scope != source.sha256
            or type(result.game) is not int
            or result.game != query.game
            or result.game != request.igdb_id
            or type(result.revision) is not int
            or result.revision != game.revision
            or game.canonical_source != "IGDB"
            or game.canonical_source_id != str(request.igdb_id)
            or game.title != request.selected_title
            or source.locale != request.language
            or source.requested_streams != STREAMS
            or source.purchase_selection is not None
            or not selection_matches_scope(identity.selection, source)
            or utc(result.verified) != manifest.verified_at
            or utc(result.expires) != manifest.expires_at
            or now >= query.until
            or type(result.calls) is not int
            or not 4 <= result.calls <= 4 + len(STEPS)
            or result.calls != identity.fresh_source_requests
        ):
            raise Unconfirmed()
        if request.exclude_ambiguous_wikidata:
            if (
                request.wikidata_qid is not None
                or wiki is not None
                or exclusions.get("wikidata") != "binding_unverified"
            ):
                raise Unconfirmed()
        elif request.wikidata_qid is not None and (
            (wiki is not None and wiki.provider_id != request.wikidata_qid)
            or (wiki is None and "wikidata" not in exclusions)
        ):
            raise Unconfirmed()

        steam = bindings.get("steam_store")
        edition = source.steam_edition
        candidate = None
        if steam is not None:
            candidate = JointSteamCandidate(
                title=edition.title if edition else steam.selected_title or game.title,
                binding=steam,
                source_url=(
                    f"https://store.steampowered.com/app/{steam.provider_id}/"
                    if edition
                    else str(game.canonical_url)
                ),
            )
        if (
            identity.private_access is not True
            or identity.trial_ends_at is not None
            or identity.verified_at != result.verified
            or identity.expires_at != result.expires
            or identity.requested_streams != source.requested_streams
            or identity.bound_streams != tuple(bindings)
            or identity.binding_exclusions != source.binding_exclusions
            or identity.steam_candidate != candidate
            or identity.steam_edition != edition
            or identity.edition_base != source.edition_base
            or identity.purchase_selection != source.purchase_selection
        ):
            raise Unconfirmed()
        seal = result.seal
        pin = challenge_pin(scope, ordinal, parent, observation, projection, seal, None)
        challenge = "2" + pin[1:]
        receipt = digest(
            [
                "gml-client-identity-v1",
                challenge,
                original,
                identity.model_dump(mode="json"),
            ]
        )
        return Expected(challenge, receipt, seal, None)
    except Exception:
        raise Unconfirmed() from None


def preview_expected(
    scope: str,
    ordinal: int,
    parent: UUID,
    observation: str,
    projection: str,
    *,
    selection: JointSelection,
    image: WebImage,
    result: PreviewReadback,
    query: GameRead,
    item: PreparedArtwork,
    owner: UUID,
    trial: UUID,
    window: Window,
    now: datetime,
) -> Expected:
    """Bind the first prepared Web release, before publishing its cache entry.

    This computes an expectation only. The caller owns the live session, draw,
    one-use claim and order deadline. No image is acquired, released or stored.
    """
    from hashlib import sha256
    from threading import Event

    from game_market_intel.publication.assets import MAX_IMAGE_BYTES, SIZES
    from game_market_intel.publication.preparation_visual import (
        PreparedArtwork,
        prepared_game_id,
        prepared_grant,
    )
    from game_market_intel.publication.web_images import WebImage, WebPresentation
    from game_market_intel.research_reports.joint_contract import (
        STREAMS,
        JointIdentityManifest,
        utc,
    )
    from game_market_intel.research_reports.joint_selection import (
        selection_matches_scope,
    )
    from game_market_intel.services.selected_igdb_research_report import (
        SelectedIgdbResearchReportRequest,
    )

    from .bff_provider_query import GameRead
    from .bff_provider_window import Window
    from .bff_standing_audit import _pin
    from .bff_standing_lanes import read_lane
    from .bff_standing_name import name_fence
    from .bff_standing_preview import Preview, PreviewReadback, _delivery, admission_pin

    try:
        if (
            type(selection) is not SelectedIgdbResearchReportRequest
            or type(item) is not PreparedArtwork
            or type(item.manifest) is not JointIdentityManifest
            or type(item.presentation) is not WebPresentation
            or type(item.published) is not Event
            or item.published.is_set()
            or type(image) is not WebImage
            or image.synthetic is not False
            or type(image.data) is not bytes
            or type(result) is not PreviewReadback
            or type(result.download) is not Preview
            or type(query) is not GameRead
            or type(window) is not Window
            or type(ordinal) is not int
            or not 1 <= ordinal <= window.turns
        ):
            raise Unconfirmed()
        manifest = item.manifest
        for model in (selection, query, manifest, window):
            packed = model.model_dump_json(warnings="error")
            if type(model).model_validate_json(packed, strict=True) != model:
                raise Unconfirmed()
        name_fence(window)
        manifest.require_current(now)
        source = manifest.scope
        (use,) = (u for u in source.use_versions if u.stream == "igdb")
        game, key = query.game, source.sha256
        grant = prepared_grant(
            owner, game, key, manifest.verified_at, manifest.expires_at
        )
        preview = result.download
        fetched = utc(preview.fetched)
        if (
            read_lane(query) != "prepared"
            or window.permission != scope
            or "image" not in window.uses
            or not window.permits_target(query)
            or not window.starts <= fetched <= now < window.ends
            or query.trial != trial
            or query.owner != owner
            or item.owner != owner
            or query.parent != parent
            or item.claim != parent
            or preview.claim != parent
            or preview.permit != manifest.manifest_id
            or query.visual_permit != preview.permit
            or query.visual_proof != key
            or preview.scope != key
            or query.rights != admission_pin(grant)
            or query.key != preview.query
            or projection != preview.projection
            or type(item.game) is not int
            or type(preview.game) is not int
            or item.game != game
            or preview.game != game
            or prepared_game_id(manifest) != game
            or not selection_matches_scope(selection, source)
            or source.requested_streams != STREAMS
            or source.purchase_selection is not None
            or not use.display
            or use.retention_until is not None
            or not now < query.until <= grant.ends_at
            or item.ends_at != grant.ends_at
            or not grant.permits(game, key, fetched, owner)
            or not item.presentation.permits(game, key, now, owner)
        ):
            raise Unconfirmed()
        sizes = (preview.received, preview.safe_bytes, preview.published_bytes)
        pins = (
            scope,
            observation,
            projection,
            preview.wire_digest,
            preview.safe_digest,
            preview.published_digest,
        )
        if (
            not all(type(n) is int and 0 < n <= MAX_IMAGE_BYTES for n in sizes)
            or not all(_pin(p) for p in pins)
            or image.kind not in SIZES
            or image.kind != preview.kind
            or len(image.data) != preview.published_bytes
            or not image.data.startswith(b"\xff\xd8")
            or not image.data.endswith(b"\xff\xd9")
        ):
            raise Unconfirmed()
        size, checksum = len(image.data), sha256(image.data).hexdigest()
        seal = preview.seal
        if checksum != preview.published_digest or result.receipt != _delivery(
            seal, parent, preview.permit, key, game, image.kind, size, checksum
        ):
            raise Unconfirmed()
        pin = challenge_pin(scope, ordinal, parent, observation, projection, seal, None)
        challenge = "3" + pin[1:]
        receipt = digest(
            [
                "gml-client-preview-v1",
                challenge,
                selection.model_dump(mode="json"),
                image.kind,
                size,
                checksum,
            ]
        )
        return Expected(challenge, receipt, seal, None)
    except Exception:
        raise Unconfirmed() from None


def expected(
    scope: str,
    ordinal: int,
    parent: UUID,
    observation: str,
    projection: str,
    lane: Literal["name", "profile"],
    result: NameResult | Display,
) -> Expected:
    original = review = None
    if type(result) is Display and lane == "profile":
        result.verify()
        original = digest(result.original.model_dump(mode="json"))
        review = result.review
    elif type(result) is not NameResult or lane != "name":
        raise Unconfirmed()
    challenge = challenge_pin(
        scope, ordinal, parent, observation, projection, original, review
    )
    receipt = (
        result.client_receipt(challenge)
        if isinstance(result, NameResult)
        else profile_receipt(challenge, result.shown)
    )
    return Expected(challenge, receipt, original, review)
