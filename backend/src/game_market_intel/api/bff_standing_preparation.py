"""Correlate ordinary selection companions without issuing another allowance.

A short-lived instance belongs to one standing preparation on its event loop.
The original discovery operations own every source permit and byte charge.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from threading import Event
from typing import TYPE_CHECKING, Never, final
from uuid import UUID, uuid5

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.discovery_recovery import (
    _CAPS,
    RequestKey,
)
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointStop,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.research_trial import selection_manifest
from game_market_intel.storage.postgresql.standing_observation import UNITS

from .bff_http_common import await_worker
from .bff_standing_lanes import CompanionLease, read_lane

if TYPE_CHECKING:
    from game_market_intel.research_reports.trial_policy import TrialSelection

    from .bff_joint_identity import JointIdentityData
    from .bff_provider_query import GameRead, Selected
    from .bff_provider_window import Discovery
    from .bff_standing_wait import Handoff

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


@final
@dataclass(slots=True, repr=False)
class Preparation:
    source: Discovery
    deadline: float
    # Handoff from the owned worker to the selection's event loop.
    _lease: CompanionLease | None = field(default=None, init=False)
    _binding: tuple[GameRead, UUID] | None = field(default=None, init=False)
    _attempted: set[str] = field(default_factory=set, init=False)
    _refused: set[str] = field(default_factory=set, init=False)
    _sent: set[str] = field(default_factory=set, init=False)
    _stopped: bool = field(default=False, init=False)
    _projection: str | None = field(default=None, init=False)
    _staged: bool = field(default=False, init=False)
    handoff: Handoff | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        verify_limits()

    async def stage(self, query: GameRead) -> None:
        """Reserve the exact selection before starting its discovery operation."""
        from .bff_standing_wait import stage_companion

        source = self.source
        proof = current_authorization()
        receive, check = source.selection_result, source.companion_current
        if (
            self._staged
            or self._stopped
            or self._lease is not None
            or source.companion_intake is not True
            or not callable(receive)
            or not callable(check)
            or proof is None
            or read_lane(query) != "identity"
        ):
            self.stop()
        self._staged = True
        loop = asyncio.get_running_loop()
        cancelled = Event()

        def remaining() -> float:
            return self.deadline - loop.time()

        def active() -> bool:
            return (
                not cancelled.is_set()
                and current_authorization() is proof
                and source.companion_intake is True
                and source.companion_current is check
                and source.selection_result is receive
            )

        try:
            self.handoff = await await_worker(
                partial(
                    stage_companion, source, query, proof.session, remaining, active
                ),
                on_cancel=cancelled.set,
            )
        except Exception:
            if cancelled.is_set():
                raise asyncio.CancelledError() from None
            raise JointStop("identity_admission") from None

    def retain(self, lease: CompanionLease) -> None:
        if self._stopped or self._lease is not None:
            self.stop()
        self._lease = lease

    def capture(self, query: GameRead, session: UUID, result: Selected) -> None:
        if read_lane(query) != "identity" or self._binding is not None:
            self.stop()
        if self._lease is None or self._lease.session != session:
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
        note = self.handoff
        if (
            self._lease is None
            or self._staged != (note is not None)
            or self.source.companion_intake is not self._staged
            or (
                note is not None
                and (
                    note.observation is None
                    or note.task.job.source is not self.source
                    or note.task.job.request != query
                    or note.task.job.session != session
                    or note.task.job.current() is not True
                )
            )
            or not self._lease.current(self.source, query)
            or asyncio.get_running_loop().time() >= self.deadline
        ):
            self.stop()
        return query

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

    async def complete(
        self,
        request: TrialSelection,
        identity: JointIdentityData,
        manifest: JointIdentityManifest,
    ) -> None:
        from .bff_standing_delivery import IdentityDisplay
        from .bff_standing_selection import Selection

        requests = identity.fresh_source_requests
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
        note = self.handoff
        if receive is None:
            if note is not None:
                self.stop()
            return
        result = Selection(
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
        if note is None:
            receive(result)
            return

        def authorized() -> bool:
            return (
                self.source.selection_result is receive
                and result.verified <= datetime.now(UTC) < result.expires
            )

        # Keep both synchronous sinks off the event loop. A lost acknowledgement
        # consumes the handoff and must be reconciled against the original task.
        lease = self._lease

        def commit() -> None:
            if (
                lease is None
                or not lease.current(self.source, query)
                or note.task.job.current() is not True
                or not authorized()
            ):
                self.stop()
            receive(result)
            note.deliver(
                result, authorized, IdentityDisplay(request, identity, manifest)
            )

        try:
            await await_worker(commit)
        except Exception:
            raise JointStop("identity_admission") from None
