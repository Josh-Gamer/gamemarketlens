"""Restricted second-round selection. Never grant general title eligibility."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Never
from uuid import UUID

from game_market_intel.identity.game_match_models import (
    GameIdentityMatchResolveData,
    IgdbProviderIdentityRecord,
)
from game_market_intel.identity.platform_release import WINDOWS
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed

# Ordered commitments to [IGDB, exact title, Steam app as text] from the
# independently reviewed base entries in activated-feature-access (611–615)
# and edition-base-research (394, 484). No provider or user content retained.
_TEMPLATES = {
    1: "c2342b0eee959c25408cb0d7717565e3d5c3d13daef4ca85acbd7b931c83726e",
    3: "23e68636c7905ae383f77782a532398cea6105a03501a024703305c09a1f0289",
}
# Order is part of the transient, same-response client contract.
_RELATIONS = ("version_title", "version_parent", "parent_game")


def title_pin(game: int, title: str) -> str:
    return digest(["z-title-v1", game, title])


def _approval(
    name: UUID,
    challenge: str,
    game: int,
    candidate: str,
    pin: str,
    profile: UUID,
    witnessed: datetime,
) -> str:
    # Only affirmative Windows and base, with three explicitly empty
    # relations, have a wire representation. Task and clock are in the event.
    return digest(
        [
            "z-qualification-v1",
            str(name),
            str(profile),
            witnessed.isoformat(),
            challenge,
            game,
            candidate,
            pin,
            True,
            True,
            False,
            False,
            False,
        ]
    )


@dataclass(frozen=True, slots=True, repr=False)
class CheckedRow:
    name: UUID
    challenge: str
    game: int
    candidate: str
    title: str
    client: str

    def __reduce__(self) -> Never:
        raise TypeError("Transient check.")

    def attest(
        self,
        challenge: str,
        game: int,
        candidate: str,
        submitted: tuple[str, str] | None,
        profile: UUID,
        witnessed: datetime,
    ) -> str:
        if (
            not isinstance(profile, UUID)
            or not profile.int
            or profile == self.name
            or challenge != self.challenge
            or game != self.game
            or candidate != self.candidate
            or submitted != (self.client, self.title)
        ):
            raise Unconfirmed()
        return _approval(
            self.name, challenge, game, candidate, self.title, profile, witnessed
        )


def verify_template(
    *,
    ordinal: int,
    name: UUID,
    challenge: str,
    game: int,
    candidate: str,
    title: str,
    store: str,
    stamp: str | None,
    profile: UUID,
    witnessed: datetime,
) -> None:
    """For the receiver. Use its original template, never a returned title."""
    if (
        type(name) is not UUID
        or not name.int
        or type(ordinal) is not int
        or digest([game, title, store]) != _TEMPLATES.get(ordinal)
        or type(profile) is not UUID
        or not profile.int
        or profile == name
        or stamp
        != _approval(
            name, challenge, game, candidate, title_pin(game, title), profile, witnessed
        )
    ):
        raise Unconfirmed()


@dataclass(slots=True, repr=False)
class NativeCheck:
    """One authenticated draw, before clipping or filling nullable defaults."""

    name: UUID
    ordinal: int
    observed: bool = False
    approved: str | None = None
    _states: str | None = field(default=None, init=False)
    _bound: tuple[str, str] | None = field(default=None, init=False)

    def __reduce__(self) -> Never:
        raise TypeError("Transient check.")

    def observe(self, query: str, payload: object) -> None:
        if self.observed or type(payload) is not list:
            raise Unconfirmed()
        self.observed = True
        # project_igdb_candidates has validated every item, including rows
        # outside the display limit. Count all native Steam edges, even if
        # normalization would collapse them.
        edges: list[tuple[int, str]] = []
        for item in payload:
            for ref in item.get("external_games") or ():
                source = ref["external_game_source"]["name"]
                if source.strip().casefold() == "steam":
                    edges.append((item["id"], ref["uid"].strip()))
        for item in payload:
            game = item["id"]
            apps = [app for key, app in edges if key == game]
            if (
                item["name"] == query
                and len(apps) == 1
                and sum(uid == apps[0] for _, uid in edges) == 1
                and digest([game, query, apps[0]]) == _TEMPLATES.get(self.ordinal)
                and sum(row["id"] == game for row in payload) == 1
            ):
                self._states = "".join(
                    "m" if k not in item else "n" if item[k] is None else "v"
                    for k in _RELATIONS
                )
                if (
                    (item.get("game_type") or {}).get("type") == "Main Game"
                    and any(p["name"] == WINDOWS for p in item.get("platforms") or ())
                    and all(k in item and item[k] is None for k in _RELATIONS)
                ):
                    self.approved = digest([game, query, apps[0]])

    def bind_states(self, challenge: str, unique: bool) -> None:
        if self._bound is not None:
            raise Unconfirmed()
        states = self._states if unique and self.observed else None
        self._bound = challenge, states or "uuu"

    def relation_header(self, challenge: str) -> str:
        if (
            self._bound is None
            or self._bound[0] != challenge
            or not re.fullmatch("0[0-9a-f]{63}", challenge)
            or challenge == "0" * 64
            or not re.fullmatch("[mnv]{3}|uuu", self._bound[1])
        ):
            raise Unconfirmed()
        return f"{challenge}.{self._bound[1]}"


def inspect_list(
    data: GameIdentityMatchResolveData,
    *,
    native: NativeCheck | None,
    ordinal: int,
    name: UUID,
    query: str,
    challenge: str,
    pairs: tuple[tuple[int, str], ...],
) -> CheckedRow | None:
    """Use only the original, in-memory projection before JSON rendering."""
    records = tuple(
        r for r in data.provider_records if type(r) is IgdbProviderIdentityRecord
    )
    if (
        type(ordinal) is not int
        or ordinal not in _TEMPLATES
        or data.requested_name != query
        or type(name) is not UUID
        or not name.int
        or tuple((r.provider_record_id, r.source_candidate_id) for r in records)
        != pairs
    ):
        raise Unconfirmed()
    if type(native) is NativeCheck and (
        native.name != name or native.ordinal != ordinal
    ):
        raise Unconfirmed()
    unique_rows = 0
    matches: list[CheckedRow] = []
    for row in records:
        if row.display_title != query or not query.isascii():
            continue
        game = row.provider_record_id
        candidate = row.source_candidate_id
        assessment = row.release_assessment
        relations = row.provider_relation_context
        apps = [
            ref.uid
            for ref in row.external_identifiers
            if ref.source.isascii() and ref.source.lower() == "steam"
        ]
        if (
            len(apps) != 1
            or not re.fullmatch("[1-9][0-9]*", apps[0])
            or digest([game, query, apps[0]]) != _TEMPLATES[ordinal]
        ):
            continue
        unique_rows += 1
        if (
            assessment is None
            or assessment.kind != "Main Game"
            or assessment.verdict == "different-edition"
            or row.entity_class not in ("unknown", "main/base game")
            or WINDOWS not in row.platforms
            or type(native) is not NativeCheck
            or native.observed is not True
            or native.name != name
            or native.ordinal != ordinal
            or native.approved != _TEMPLATES[ordinal]
            or relations.version_title is not None
            or relations.version_parent is not None
            or relations.parent_game is not None
        ):
            continue
        client = digest(
            [
                "z-choice-client-v1",
                challenge,
                game,
                candidate,
                query,
                apps[0],
                True,
                True,
                False,
                False,
                False,
            ]
        )
        if any(
            other is not row
            and any(
                x.source.casefold() == "steam" and x.uid == apps[0]
                for x in other.external_identifiers
            )
            for other in records
        ):
            continue
        matches.append(
            CheckedRow(name, challenge, game, candidate, title_pin(game, query), client)
        )
    if type(native) is NativeCheck:
        native.bind_states(challenge, unique_rows == 1)
    return matches[0] if len(matches) == 1 else None
