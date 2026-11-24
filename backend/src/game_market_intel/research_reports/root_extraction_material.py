"""Temporary extraction inputs alongside an immutable queue command."""

from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from json import dumps
from typing import Annotated, Self
from uuid import UUID

from pydantic import AwareDatetime, Field

from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.research_reports.joint_contract import (
    FACT_CAPS,
    STREAMS,
    Digest,
    JointDescriptor,
    JointFact,
    JointStop,
    SourceOutcome,
    digest,
)
from game_market_intel.research_reports.joint_projection import JointCollected
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.root_immutable_sources import immutable_sources
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.research_reports.root_wait_budget import (
    RootExecutionWindow,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail

FactId = Annotated[str, Field(pattern=r"^fact-[0-9a-f]{12}$")]


def _descriptor(command: StoredProductCommand) -> JointDescriptor:
    if not isinstance(command.command, ReportJobCommand):
        raise JointStop("identity_admission")
    return JointDescriptor(
        scope=command.command.identity.scope,
        steam_supplement=(
            command.steam_projection.provenance if command.steam_projection else None
        ),
    )


def _reference_digest(
    command: StoredProductCommand, sources: tuple[JointCollected, ...]
) -> str:
    report = command.command
    if not isinstance(report, ReportJobCommand):
        raise JointStop("identity_conflict")
    artifact = (
        report.parent.original_sha256
        if report.parent
        else report.steam_projection_sha256
    )
    if not artifact or not sources:
        raise JointStop("identity_conflict")
    return digest([artifact, [s.source.model_dump(mode="json") for s in sources]])


class RootExtractionMaterial(Closed):
    command_sha256: Digest
    publication_reference: Digest | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    publication_sources: tuple[PublicationSource, ...] = Field(
        default=(), max_length=len(STREAMS), repr=False, exclude_if=lambda v: not v
    )
    facts: tuple[FactId | JointFact, ...] = Field(
        max_length=sum(FACT_CAPS.values()), repr=False
    )
    critic_high: tuple[FactId, ...] = Field(max_length=FACT_CAPS["opencritic"])
    critic_low: tuple[FactId, ...] = Field(max_length=FACT_CAPS["opencritic"])
    outcomes: tuple[SourceOutcome, ...] = Field(min_length=6, max_length=6, repr=False)

    @classmethod
    def capture(
        cls,
        command: StoredProductCommand,
        eligible: tuple[JointFact, ...],
        candidates: dict[str, tuple[str, ...]],
        outcomes: tuple[SourceOutcome, ...],
        *,
        deadline: datetime,
        parent: OwnedAutomaticReportDetail | None = None,
        owner: UUID | None = None,
        collected: tuple[JointCollected, ...] = (),
    ) -> Self:
        descriptor = _descriptor(command)
        sources = immutable_sources(
            command,
            descriptor,
            outcomes,
            parent=parent,
            owner=owner,
            synthetic=collected[0].source.synthetic if collected else None,
        )
        refs = {
            f.fact_id: f for source in sources for f in source.facts if f.model_eligible
        }
        if set(candidates) != {"high", "low"}:
            raise JointStop("internal_contract")
        value = cls(
            command_sha256=command.sha256,
            publication_reference=(
                _reference_digest(command, sources)
                if collected and collected == sources
                else None
            ),
            facts=tuple(f.fact_id if refs.get(f.fact_id) == f else f for f in eligible),
            critic_high=candidates["high"],
            critic_low=candidates["low"],
            outcomes=outcomes,
        )
        resolved = value._resolve_facts(command, descriptor, refs, deadline)
        if eligible != resolved:
            raise JointStop("identity_conflict")
        report = command.command
        if (
            value.publication_reference
            or not collected
            or not isinstance(report, ReportJobCommand)
            or report.parent is not None
        ):
            return value
        # A verified supplement stays in its original queue command. Copy only
        # newly acquired projections for which that command has no reference.
        existing = {s.source.stream: s for s in sources}
        if any(
            s.source.stream in existing and existing[s.source.stream] != s
            for s in collected
        ):
            return value
        missing = tuple(
            PublicationSource.capture(s)
            for s in collected
            if s.source.stream not in existing
        )
        if not missing or owner is None:
            return value
        reference = value._publication_digest(owner, missing)
        candidate = value.model_copy(
            update={"publication_reference": reference, "publication_sources": missing}
        )
        # Retention is optional. If it cannot reproduce this collection within
        # its grant or size bound, the original live report can still proceed.
        try:
            restored = candidate.resolve_publication(
                command,
                owner=owner,
                parent=None,
                synthetic=collected[0].source.synthetic,
                deadline=deadline,
            )[1]
        except JointStop:
            return value
        # PostgreSQL measures jsonb::text, including its separator spaces.
        stored_json = dumps(
            candidate.model_dump(mode="json"), ensure_ascii=False, allow_nan=False
        )
        if restored != collected or len(stored_json.encode("utf-8")) > 2_097_152:
            return value
        return candidate

    def resolve(
        self,
        command: StoredProductCommand,
        *,
        deadline: datetime,
        owner: UUID | None = None,
        parent: OwnedAutomaticReportDetail | None = None,
    ) -> tuple[JointDescriptor, tuple[JointFact, ...]]:
        if command.sha256 != self.command_sha256:
            raise JointStop("identity_conflict")
        descriptor = _descriptor(command)
        sources = (
            immutable_sources(
                command,
                descriptor,
                self.outcomes,
                parent=parent,
                owner=owner,
                synthetic=None,
            )
            if any(isinstance(f, str) for f in self.facts)
            else ()
        )
        refs = {
            f.fact_id: f for source in sources for f in source.facts if f.model_eligible
        }
        return descriptor, self._resolve_facts(command, descriptor, refs, deadline)

    def _publication_digest(
        self, owner: UUID, projections: tuple[PublicationSource, ...]
    ) -> str:
        extraction = self.model_dump(
            mode="json", exclude={"publication_sources", "publication_reference"}
        )
        return digest(
            [str(owner), extraction, [p.model_dump(mode="json") for p in projections]]
        )

    def resolve_publication(
        self,
        command: StoredProductCommand,
        *,
        owner: UUID,
        parent: OwnedAutomaticReportDetail | None,
        synthetic: bool,
        deadline: datetime,
    ) -> tuple[JointDescriptor, tuple[JointCollected, ...]]:
        if command.sha256 != self.command_sha256 or self.publication_reference is None:
            raise JointStop("identity_conflict")
        descriptor = _descriptor(command)
        sources = immutable_sources(
            command,
            descriptor,
            self.outcomes,
            parent=parent,
            owner=owner,
            synthetic=synthetic,
        )
        if self.publication_sources:
            if (
                not isinstance(command.command, ReportJobCommand)
                or command.command.parent is not None
                or self.publication_reference
                != self._publication_digest(owner, self.publication_sources)
            ):
                raise JointStop("identity_conflict")
            original = {s.source.stream: s for s in sources}
            eligible = self.resolve(
                command, deadline=deadline, owner=owner, parent=parent
            )[1]
            fact_map = {f.fact_id: f for f in eligible}
            acquired = {
                o.stream: o for o in self.outcomes if o.disposition == "acquired"
            }
            for projection in self.publication_sources:
                stream = projection.source.stream
                if stream in original or stream not in acquired:
                    raise JointStop("identity_conflict")
                original[stream] = projection.resolve(
                    descriptor.scope, acquired[stream], fact_map, deadline, synthetic
                )
            if set(original) != set(acquired):
                raise JointStop("identity_conflict")
            sources = tuple(original[k] for k in acquired)
        elif self.publication_reference != _reference_digest(command, sources):
            raise JointStop("identity_conflict")
        facts = tuple(f for source in sources for f in source.facts if f.model_eligible)
        if tuple(s.source.stream for s in sources) != tuple(
            o.stream for o in self.outcomes if o.disposition == "acquired"
        ) or facts != self._resolve_facts(
            command, descriptor, {f.fact_id: f for f in facts}, deadline
        ):
            raise JointStop("identity_conflict")
        return descriptor, sources

    def _resolve_facts(
        self,
        command: StoredProductCommand,
        descriptor: JointDescriptor,
        refs: dict[str, JointFact],
        deadline: datetime,
    ) -> tuple[JointFact, ...]:
        facts: list[JointFact] = []
        if tuple(row.stream for row in self.outcomes) != STREAMS:
            raise JointStop("internal_contract")
        acquired = {
            row.stream: row for row in self.outcomes if row.disposition == "acquired"
        }
        uses = {use.stream: use for use in descriptor.scope.use_versions}
        for item in self.facts:
            if isinstance(item, str):
                fact = refs.get(item)
                if fact is None:
                    raise JointStop("identity_conflict")
            else:
                fact = item
                if (
                    fact.stream == "steam_store"
                    and command.steam_projection is not None
                ):
                    raise JointStop("identity_conflict")
            use = uses.get(fact.stream)
            if (
                not fact.model_eligible
                or fact.stream not in acquired
                or use is None
                or not use.storage
                or (use.retention_until is not None and use.retention_until < deadline)
                or not (
                    use.model_text
                    if fact.kind
                    in {"store_text", "player_text", "metadata_text", "critic_entry"}
                    else use.model_metrics
                )
            ):
                raise JointStop("use_policy")
            if (
                fact.fact_id
                != "fact-" + digest([fact.source_id, fact.locator, fact.statement])[:12]
            ):
                raise JointStop("identity_conflict")
            facts.append(fact)
        counts = Counter(f.stream for f in facts)
        all_ids = {f.fact_id for f in facts}
        critic_ids = {f.fact_id for f in facts if f.kind == "critic_entry"}
        choices = (*self.critic_high, *self.critic_low)
        if (
            len(facts) != len(all_ids)
            or len(choices) != len(set(choices))
            or not set(choices).issubset(critic_ids)
            or any(n > FACT_CAPS[s] for s, n in counts.items())
            or any(
                row.retained_count is not None and counts[s] > row.retained_count
                for s, row in acquired.items()
            )
        ):
            raise JointStop("internal_contract")
        return tuple(facts)


class StoredRootExtraction(Closed):
    funded_handoff: bool = False
    worker_expires_at: AwareDatetime | None = None
    window: RootExecutionWindow
    observation: ModelExecutionObservation = Field(repr=False)
    synthesis_observation: ModelExecutionObservation | None = Field(
        default=None, repr=False
    )
    material: RootExtractionMaterial = Field(repr=False)


type QueuedRoot = tuple[
    StoredProductCommand,
    ProductExecutionContext,
    datetime,
    OwnedAutomaticReportDetail | None,
]
type CaptureExtraction = Callable[[RootExecutionWindow], RootExtractionMaterial]

_COMMAND: ContextVar[QueuedRoot | None] = ContextVar(
    "queued_root_command", default=None
)
_CAPTURE: ContextVar[CaptureExtraction | None] = ContextVar(
    "pending_root_extraction", default=None
)


@contextmanager
def queued_root_command(
    command: StoredProductCommand,
    product: ProductExecutionContext,
    deadline: datetime,
    *,
    parent: OwnedAutomaticReportDetail | None = None,
) -> Iterator[None]:
    token = _COMMAND.set((command, product, deadline, parent))
    try:
        yield
    finally:
        _COMMAND.reset(token)


@contextmanager
def extraction_registration(
    descriptor: JointDescriptor,
    eligible: tuple[JointFact, ...],
    candidates: dict[str, tuple[str, ...]],
    outcomes: tuple[SourceOutcome, ...],
    collected: tuple[JointCollected, ...] = (),
) -> Iterator[None]:
    queued = _COMMAND.get()
    if queued is None:
        yield
        return
    command, product, job_deadline, parent = queued
    acquired = {o.stream for o in outcomes if o.disposition == "acquired"}
    retainable = {
        use.stream
        for use in descriptor.scope.use_versions
        if use.storage
        and (use.retention_until is None or use.retention_until >= job_deadline)
    }

    def capture(window: RootExecutionWindow) -> RootExtractionMaterial:
        if (
            window.owner_user_id != product.owner_user_id
            or window.request_id != product.attempt_id
            or window.request_sha256 != product.request_sha256
            or window.deadline_at > job_deadline
            or _descriptor(command) != descriptor
        ):
            raise JointStop("identity_conflict")
        return RootExtractionMaterial.capture(
            command,
            eligible,
            candidates,
            outcomes,
            deadline=job_deadline,
            owner=product.owner_user_id,
            parent=parent,
            collected=collected,
        )

    # A shorter source retention grant can still serve the current report.
    # Recovery is unavailable for that set, so stage no temporary copy.
    token = _CAPTURE.set(capture if acquired <= retainable else None)
    try:
        yield
    finally:
        _CAPTURE.reset(token)


def pending_extraction() -> CaptureExtraction | None:
    return _CAPTURE.get()
