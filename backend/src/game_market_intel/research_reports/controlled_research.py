"""R3's fixed author/window and server-minted execution binding; no quota store."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Literal
from uuid import UUID

from game_market_intel.research_reports.cost_policy import (
    LUNA_CONTEXT,
    LUNA_MODEL,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)

R3_POLICY_VERSION = "r3-hades-igdb-luna-2026-09-15-v1"
R3_LIMIT = 5_000_000_000


def r3_cost_policy(*, synthetic: bool = False) -> ResearchCostPolicy:
    return ResearchCostPolicy(
        version=R3_POLICY_VERSION,
        model=LUNA_MODEL,
        currency="USD",
        unit="usd_nano",
        synthetic=synthetic,
        bound_method="responses-full-context-v1",
        settlement="openai-direct-luna-standard-2026-09-14",
        input_ceiling=LUNA_CONTEXT,
        extraction_output=4096,
        synthesis_output=6144,
        request_bytes=262144,
        input_rate=500,
        cached_input_rate=40,
        output_rate=1800,
        service_tier="default",
        source_policy="existing-free-sources-v1",
    )


@dataclass(frozen=True, slots=True, repr=False)
class ControlledResearchConfiguration:
    mode: Literal["closed", "search_only", "igdb_only"] = "closed"
    owner: UUID | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    policy_version: str | None = None
    query: str | None = None
    language: str | None = None
    igdb_id: int | None = None

    def __post_init__(self) -> None:
        if type(self.mode) is not str or self.mode not in {
            "closed",
            "search_only",
            "igdb_only",
        }:
            raise ResearchCostUnavailable()
        if self.mode == "closed":
            return
        if (
            type(self.owner) is not UUID
            or self.owner.int == 0
            or type(self.starts_at) is not datetime
            or type(self.ends_at) is not datetime
            or self.starts_at.tzinfo is not UTC
            or self.ends_at.tzinfo is not UTC
            or not timedelta(0) < self.ends_at - self.starts_at <= timedelta(hours=1)
            or self.policy_version != R3_POLICY_VERSION
            or self.query != "Hades"
            or self.language != "en"
            or (self.mode == "search_only" and self.igdb_id is not None)
            or (
                self.mode == "igdb_only"
                and (type(self.igdb_id) is not int or self.igdb_id <= 0)
            )
        ):
            raise ResearchCostUnavailable()


@dataclass(frozen=True, slots=True, init=False, repr=False)
class ControlledResearchExecution:
    """Not deserialized from HTTP; only the owning admission mints this value."""

    authority: object
    owner: UUID
    igdb_id: int
    revision: int
    starts_at: datetime
    ends_at: datetime
    policy_version: str

    def __init__(self) -> None:
        raise ResearchCostUnavailable()


class ControlledResearchAdmission:
    def __init__(
        self,
        config: ControlledResearchConfiguration,
        clock: Callable[[], datetime],
    ) -> None:
        if type(config) is not ControlledResearchConfiguration or not callable(clock):
            raise ResearchCostUnavailable()
        self.config, self._clock = config, clock
        self._authority = object()
        self._lock = Lock()
        # A confirmed response receipt, not a persistent operation-count quota.
        # A restart loses this receipt and cannot reconstruct a consumed intent.
        self._parent: tuple[UUID, UUID, str, str] | None = None

    def __repr__(self) -> str:
        return "ControlledResearchAdmission()"

    def check_window(self, owner: UUID, *, paid: bool = False) -> None:
        config = self.config
        try:
            now = self._clock()
            if (
                config.mode == "closed"
                or (paid and config.mode != "igdb_only")
                or type(owner) is not UUID
                or owner != config.owner
                or type(now) is not datetime
                or now.tzinfo is not UTC
                or config.starts_at is None
                or config.ends_at is None
                or not config.starts_at <= now < config.ends_at
            ):
                raise ResearchCostUnavailable()
        except Exception:
            raise ResearchCostUnavailable() from None

    def search(
        self,
        owner: UUID,
        query: str,
        language: str,
        filters: tuple[str | None, ...],
    ) -> None:
        self.check_window(owner)
        if query != "Hades" or language != "en" or filters != (None, None, None):
            raise ResearchCostUnavailable()

    def igdb(
        self, owner: UUID, igdb_id: int, title: str, revision: int
    ) -> ControlledResearchExecution:
        self.check_window(owner, paid=True)
        config = self.config
        if (
            type(igdb_id) is not int
            or igdb_id != config.igdb_id
            or title != "Hades"
            or type(revision) is not int
            or revision <= 0
        ):
            raise ResearchCostUnavailable()
        execution = object.__new__(ControlledResearchExecution)
        for key, value in (
            ("authority", self._authority),
            ("owner", owner),
            ("igdb_id", igdb_id),
            ("revision", revision),
            ("starts_at", config.starts_at),
            ("ends_at", config.ends_at),
            ("policy_version", config.policy_version),
        ):
            object.__setattr__(execution, key, value)
        return execution

    def check(
        self,
        execution: ControlledResearchExecution | None,
        owner: UUID,
        policy: ResearchCostPolicy | None = None,
    ) -> None:
        self.check_window(owner, paid=True)
        config = self.config
        if (
            type(execution) is not ControlledResearchExecution
            or execution.authority is not self._authority
            or execution.owner != owner
            or execution.igdb_id != config.igdb_id
            or execution.starts_at != config.starts_at
            or execution.ends_at != config.ends_at
            or execution.policy_version != config.policy_version
            or (policy is not None and policy != r3_cost_policy())
        ):
            raise ResearchCostUnavailable()

    def remember_parent(
        self, owner: UUID, session: UUID, report_id: str, scope: str
    ) -> None:
        # Publication/known settlement remains allowed after the time gate closes.
        if owner != self.config.owner:
            raise ResearchCostUnavailable()
        with self._lock:
            if self._parent is None:
                self._parent = (owner, session, report_id, scope)

    def check_parent(
        self, owner: UUID, session: UUID, report_id: str, scope: str
    ) -> None:
        self.check_window(owner, paid=True)
        with self._lock:
            if self._parent != (owner, session, report_id, scope):
                raise ResearchCostUnavailable()
