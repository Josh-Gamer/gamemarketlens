"""Correlate ordinary selection companions without issuing another allowance.

A short-lived instance belongs to one standing preparation on its event loop.
The original discovery operations own every source permit and byte charge.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Never
from uuid import UUID, uuid5

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.discovery_recovery import _CAPS, RequestKey
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointStop,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.research_trial import selection_manifest
from game_market_intel.storage.postgresql.standing_observation import UNITS

from .bff_standing_lanes import read_lane

if TYPE_CHECKING:
    from .bff_provider_query import GameRead, Selected
    from .bff_provider_window import Discovery

STEPS: tuple[RequestKey, ...] = (
    "wikidata:match_enrichment",
    "opencritic:search",
    "opencritic:detail",
    "itad:lookup",
    "itad:info",
    "itad:prices",
)
COMPANIONS = frozenset(_CAPS[k][0] for k in STEPS)


def companion_id(parent: UUID, provider: str) -> UUID:
    if provider not in COMPANIONS or type(parent) is not UUID or not parent.int:
        raise JointStop("identity_admission")
    return uuid5(parent, "standing-identity-v1/" + provider)


def verify_limits() -> None:
    (unit,) = (row for row in UNITS if row[0] == "identity")
    steps: tuple[RequestKey, ...] = ("token", "validate", "games", "revoke", *STEPS)
    if unit[4:] != (len(steps), sum(_CAPS[k][1] for k in steps)):
        raise JointStop("identity_admission")


@dataclass(slots=True, repr=False)
class Preparation:
    source: Discovery
    deadline: float
    _binding: tuple[GameRead, UUID] | None = field(default=None, init=False)
    _attempted: set[str] = field(default_factory=set, init=False)
    _refused: set[str] = field(default_factory=set, init=False)
    _sent: set[str] = field(default_factory=set, init=False)
    _stopped: bool = field(default=False, init=False)
    _projection: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        verify_limits()

    def capture(self, query: GameRead, session: UUID, result: Selected) -> None:
        if self._binding is not None or read_lane(query) != "identity":
            self.stop()
        if result.candidate.source_game_id != query.game:
            self.stop()
        operation = digest(
            ["provider-draw-v1", self.source.window.pin, str(query.request)]
        )
        self._projection = query.receipt(operation, result)
        self._binding = query, session
        self.require_current()

    def stop(self) -> Never:
        self._stopped = True
        raise JointStop("identity_admission")

    def require_current(self) -> GameRead:
        if self._binding is None or self._stopped:
            self.stop()
        query, session = self._binding
        proof = current_authorization()
        check = self.source.companion_current
        try:
            if (
                proof is not None
                and proof.owner == query.owner
                and proof.session == session
                and self.source.controller.trial == query.trial
                and query.purpose in self.source.window.uses
                and self.source.window.permits_target(query)
                and check is not None
                and self.source.active() is True
                and check(query, session) is True
                and self.source.window.starts
                <= datetime.now(UTC)
                < min(self.source.window.ends, query.until, proof.admission_deadline)
                and asyncio.get_running_loop().time() < self.deadline
            ):
                return query
        except Exception:
            pass
        self.stop()

    def operation(self, owner: UUID, provider: str) -> UUID:
        query = self.require_current()
        if query.owner != owner or provider not in COMPANIONS:
            self.stop()
        return companion_id(query.parent, provider)

    def check(
        self,
        owner: UUID,
        operation: UUID,
        provider: str,
        key: str,
        maximum: int,
        *,
        sending: bool,
    ) -> None:
        # Synchronous and on the same event loop as the final HTTP handoff.
        if (
            operation != self.operation(owner, provider)
            or not any(k == key and _CAPS[k] == (provider, maximum) for k in STEPS)
            or (key in self._attempted) != sending
            or key in self._refused
            or key in self._sent
        ):
            self.stop()
        (self._sent if sending else self._attempted).add(key)

    def refused(self, key: str) -> None:
        # Only a definite pre-permit refusal. The attempt stays spent locally.
        if key not in self._attempted or key in self._refused or key in self._sent:
            self.stop()
        self._refused.add(key)

    def reconciled(self, requests: int) -> UUID:
        query = self.require_current()
        if self._attempted - self._refused != self._sent or requests != 4 + len(
            self._sent
        ):
            self.stop()
        return query.parent

    def complete(self, requests: int, manifest: JointIdentityManifest) -> None:
        from .bff_standing_selection import Selection

        parent = self.reconciled(requests)
        if (
            self._binding is None
            or self._projection is None
            or manifest.manifest_id != selection_manifest(parent)
        ):
            self.stop()
        query, _ = self._binding
        self._stopped = True
        receive = self.source.selection_result
        if receive is not None:
            receive(
                Selection(
                    parent,
                    query.game,
                    query.key,
                    self._projection,
                    manifest.scope.research_object.revision,
                    manifest.scope.sha256,
                    manifest.verified_at,
                    manifest.expires_at,
                    requests,
                )
            )
