"""Reconcile restricted source permits across identity, root and strategy.

No credential, token digest or provider content belongs in these records.
A successful receipt is not a permit. Source turns, dispatch, observations,
shared quota occupation and revocation remain independent database actions.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.transport import IdentityStage
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.itad_projection import ItadBinding

from ..competition_bundle import (
    CandidateDecision,
    automatic_candidate_decision,
)
from ..competition_plan import CAPS
from ..joint_contract import STREAM_SECONDS
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_batch import Batch, Provider, source_limits
from .experiment_fresh import Collection, StrategyCustody
from .experiment_release_consistency import check_discovery

if TYPE_CHECKING:
    from .experiment_target import Intake


type Stage = Literal[
    "token",
    "validate",
    "games",
    "revoke",
    "store",
    "english_positive",
    "english_negative",
    "schinese_positive",
    "schinese_negative",
    "lookup",
    "info",
    "prices",
    "history",
]
_PHASES: tuple[IdentityStage, ...] = ("token", "validate", "games", "revoke")
_STEAM: tuple[Stage, ...] = (
    "store",
    "english_positive",
    "english_negative",
    "schinese_positive",
    "schinese_negative",
)
_ITAD: tuple[Stage, ...] = ("lookup", "info", "prices", "history")


class Call(Frozen):
    provider: Provider
    # IGDB groups 0,1,2 are identity, root and discovery. Then up to five
    # exact competitor profiles. Steam and ITAD use one group each.
    group: int = Field(strict=True, ge=0, le=7)
    stage: Stage
    maximum: int = Field(strict=True, gt=0, le=1048576)


def schedule(references: int) -> tuple[Call, ...]:
    if type(references) is not int or not 0 <= references <= 5:
        raise ValueError("Unexpected comparison size.")
    quota = source_limits()

    def igdb(group: int) -> tuple[Call, ...]:
        # joint_request_boundary limits root games more tightly than the
        # initial identity and strategic profile adapters.
        return tuple(
            Call(
                provider="igdb",
                group=group,
                stage=s,
                maximum=262144 if group == 1 and s == "games" else CAPS[s],
            )
            for s in _PHASES
        )

    steam = tuple(
        Call(provider="steam", group=0, stage=s, maximum=n)
        for s, n in zip(_STEAM, quota["steam"], strict=True)
    )
    itad = tuple(
        Call(provider="itad", group=0, stage=s, maximum=n)
        for s, n in zip(_ITAD, quota["itad"], strict=True)
    )
    return (
        *igdb(0),
        *igdb(1),
        *steam,
        *itad[:3],
        *(c for g in range(2, 3 + references) for c in igdb(g)),
        itad[3],
    )


# One turn per token cycle, price read, store or bounded review collection.
# These are the existing joint and competition service intervals, including
# their completion margin. All IGDB cycles include their cleanup.
GROUPS = (
    (1, 4, 24),
    (14, 16, STREAM_SECONDS["itad"] + 4),
    (5, 8, STREAM_SECONDS["igdb"] + 4),
    (9, 9, STREAM_SECONDS["steam_store"] + 4),
    (10, 13, STREAM_SECONDS["steam_reviews"] + 4),
    *((n, n + 3, 24) for n in range(17, 41, 4)),
    (41, 41, 12),
)
CALLS = schedule(5)


def group(call: Call) -> tuple[int, int, int]:
    position = CALLS.index(call) + 1
    return next(g for g in GROUPS if g[0] <= position <= g[1])


class Attempt(Frozen):
    call: Call
    # The database permit and non-secret approved plan digest, never
    # a hash of OAuth requests, supplier payloads, or client credentials.
    permit: UUID
    scope: Hash
    issued: datetime
    observed: datetime | None
    status: int | None = Field(strict=True, ge=100, le=599)
    received: int | None = Field(strict=True, ge=0, le=1048576)
    complete: bool = Field(strict=True)
    cost_nano: int | None = Field(strict=True, ge=0)

    @property
    def confirmed(self) -> bool:
        return (
            type(self.cost_nano) is int
            and type(self.received) is int
            and type(self.status) is int
            and self.permit.int != 0
            and self.observed is not None
            and self.issued <= self.observed
            and self.status == 200
            and self.complete is True
            and 0 <= self.received <= self.call.maximum
            and self.cost_nano == 0
        )


class Trace(Frozen):
    version: Literal["paired-source-receipts-v1"]
    owner: UUID
    study: UUID
    sample: UUID
    approval: Hash
    receipts: tuple[Attempt, ...] = Field(max_length=41)

    @property
    def key(self) -> str:
        try:
            wire = self.model_dump(mode="json", warnings="error")
        except ValueError:
            raise ValueError("Invalid source observation.") from None
        return digest(wire)

    def compare(
        self,
        calls: tuple[Call, ...],
        *,
        expected: str,
        bindings: tuple[str, ...],
        seen: set[UUID],
        start: datetime,
        end: datetime,
    ) -> None:
        """Check a closed set. Preserve partial and failed attempts as evidence."""
        require_utc(start)
        require_utc(end)
        # Individual collectors may finish in different orders.
        by_call = {item.call: item for item in self.receipts}
        permits = {item.permit for item in self.receipts}
        if (
            self.key != expected
            or len(permits) != len(self.receipts)
            or permits & seen
            or len(calls) != len(permits)
            or len(set(calls)) != len(calls)
            or set(by_call) != set(calls)
            or len(bindings) != len(calls)
        ):
            raise ValueError("Different, missing or repeated source operation.")
        finished: dict[Provider, datetime] = {}
        tokens: dict[int, datetime] = {}
        for call, scope in zip(calls, bindings, strict=True):
            item = by_call[call]
            provider = call.provider
            require_utc(item.issued)
            if provider == "igdb":
                if call.stage == "token":
                    tokens[call.group] = item.issued
                elif call.group not in tokens or item.issued >= tokens[
                    call.group
                ] + timedelta(seconds=24):
                    raise ValueError("Missing or expired token group.")
            if item.observed is None:
                raise ValueError("Unobserved source operation remains occupied.")
            require_utc(item.observed)
            if (
                not item.confirmed
                or item.scope != scope
                or not start <= item.issued <= item.observed <= end
                or (
                    provider in ("igdb", "itad")
                    and item.issued < finished.get(provider, start)
                )
            ):
                raise ValueError(
                    "Unconfirmed, unordered or over-limit source operation."
                )
            finished[provider] = item.observed

    def verify_target(self, batch: Batch, data: Collection) -> None:
        if (
            self.owner != batch.owner
            or self.owner != data.owner
            or self.study != batch.rules.study
            or self.study != data.study
            or self.approval != batch.approval
            or not any(s.sample == data.sample for s in batch.selections)
            or self.sample != data.sample
        ):
            raise ValueError("Unrelated source custody.")


def check_root(
    batch: Batch,
    data: Collection,
    trace: Trace,
    *,
    expected_batch: str,
    expected_collection: str,
    intake: Intake,
    expected_intake: str,
    at: datetime,
    synthetic: bool = False,
) -> None:
    """Require the exact independent lookup and all four streams before extraction."""
    batch.verify_collection(
        data,
        expected=expected_batch,
        collection_key=expected_collection,
        at=at,
        synthetic=synthetic,
    )
    intake.check(batch, data, trace, expected=expected_intake, at=at)


def comparison_decisions(
    discovery: RetainedCompetitiveProfile,
    profiles: tuple[RetainedCompetitiveProfile, ...],
    maximum: int,
) -> tuple[CandidateDecision, ...]:
    if type(maximum) is not int or not 1 <= maximum <= 5:
        raise ValueError("Invalid comparison profile limit.")
    candidates = discovery.content.candidates
    if tuple(p.content.profile.source_game_id for p in profiles) != tuple(
        row.igdb_id for row in candidates[:maximum]
    ):
        raise ValueError("Different profile order or incomplete discovery.")
    cutoff = (
        "Outside the first five profiles in provider order."
        if maximum == 5
        else f"Outside the approved first {maximum} profiles in provider order."
    )
    return tuple(automatic_candidate_decision(discovery, p) for p in profiles) + tuple(
        CandidateDecision(igdb_id=item.igdb_id, role=None, reason=cutoff)
        for item in candidates[maximum:]
    )


def check_strategy(
    batch: Batch,
    data: Collection,
    root: Trace,
    custody: StrategyCustody,
    trace: Trace,
    *,
    expected_batch: str,
    expected_collection: str,
    expected_strategy: str,
    intake: Intake,
    expected_intake: str,
    at: datetime,
    synthetic: bool = False,
) -> None:
    """Recheck both sets together before the only strategic draft request."""
    check_root(
        batch,
        data,
        root,
        expected_batch=expected_batch,
        expected_collection=expected_collection,
        intake=intake,
        expected_intake=expected_intake,
        at=at,
        synthetic=synthetic,
    )
    trace.verify_target(batch, data)
    bundle = custody.captured
    scope = bundle.base.scope
    if (
        custody.collection != data.key
        or custody.key != expected_strategy
        or not data.generated <= bundle.collected_at <= custody.at <= at
        or not bundle.discovery
        or bundle.decisions
        != comparison_decisions(
            bundle.discovery, bundle.profiles, batch.rules.maximum_comparisons
        )
        or scope.as_of != data.generated
        or len(bundle.histories) != 1
        or scope.recent_days != 30
        or scope.history_days != 365
    ):
        raise ValueError("Unbound competition sources or time policy.")
    if not intake.historical_release:
        check_discovery(intake, data, bundle.discovery.content)
    request = bundle.histories[0].snapshot.request
    binding = request.binding
    ids = {r.stream: r.provider_id for r in data.descriptor.scope.bindings}
    if (
        not isinstance(binding, ItadBinding)
        or str(binding.igdb_id) != ids.get("igdb")
        or str(binding.steam_app_id) != ids.get("steam_store")
        or binding.itad_id != ids.get("itad")
        or request.window_end != data.generated
        or request.window_end - request.window_start != timedelta(days=365)
        or not 0 <= request.baseline_lookback_days <= 30
    ):
        raise ValueError("Unbound target price history.")
    references = len(bundle.profiles)
    keys = tuple(
        digest(item.use.model_dump(mode="json")) for item in bundle.all_profiles
    )
    if len(set(keys)) != references + 1:
        raise ValueError("Repeated comparison profile.")
    trace.compare(
        schedule(references)[16:],
        expected=custody.proof,
        bindings=(*(k for k in keys for _ in _PHASES), request.sha256),
        seen={r.permit for r in root.receipts},
        start=data.generated,
        end=bundle.collected_at,
    )
