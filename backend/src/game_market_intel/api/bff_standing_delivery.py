"""Two-phase delivery of a private standing task. No source transport here.

Only the challenge leaves the response. The original provider proof is never
accepted from a client. A challenge is single-task correlation, not authority.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from game_market_intel.identity.platform_release import adjudicate
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_profile_models import ProfileReview
from .bff_standing_result import NameResult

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
)


@dataclass(slots=True, repr=False)
class Reply:
    challenge: str | None = None

    current: Callable[[], bool] | None = None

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
def receiving() -> Iterator[Reply]:
    # The authenticated HTTP request owns this object, including any worker
    # threads entered through the original request's copied context.
    reply = Reply()
    token = _CURRENT.set(reply)
    try:
        yield reply
    finally:
        _CURRENT.reset(token)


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
