"""Make independent control packets from restricted, newly collected originals.

This is a deterministic replay boundary. It has no network or grant authority.
The service supplies independently pinned source, collection and use records.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING, Literal, Self, cast
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc

from ..competition_bundle import CompetitionBundle
from ..joint_contract import STREAMS, JointDescriptor, JointFact, SourceOutcome
from ..joint_projection import JointCollected
from ..joint_report import JointReportExport
from ..joint_synthesis import synthesize_joint
from ..model_recovery import canonical_sha256 as digest
from ..root_publication_sources import PublicationSource
from ..strategy_contract import Hash, fingerprint
from ..strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    StrategySourceGrant,
    build_bundle,
)
from ..strategy_semantic_units import DraftSynthesis, prepare_synthesis
from . import core
from .claim_graph import Frozen, Link
from .content import Row, input_packet
from .experiment_control import assemble
from .experiment_freeze import (
    Custody,
    EvidenceUse,
    Freeze,
    Unit,
    check_inventory,
    evidence_key,
)
from .experiment_input import Prepared, strategy_request
from .experiment_stream import Inputs
from .graph import OUTPUT
from .workflow import Awaiting, control_steps, required, submit

if TYPE_CHECKING:
    from .experiment_admission import Destination


class Collection(Frozen):
    """Keep only the authorized normalized inputs in the original order."""

    version: Literal["paired-collection-v1"]
    owner: UUID
    study: UUID
    sample: UUID
    run: UUID
    generated: datetime
    descriptor: JointDescriptor = Field(repr=False)
    outcomes: tuple[SourceOutcome, ...] = Field(repr=False)
    sources: tuple[PublicationSource, ...] = Field(repr=False)
    eligible: tuple[JointFact, ...] = Field(repr=False)
    # Pin the independent collection receipts, including excluded streams.
    evidence: Hash
    # Bind the separately verified origin only in a replay of a paid draft.
    # The current collection, sample, plan and grant identities remain current.
    paid_target_run: UUID | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @property
    def report_run(self) -> UUID:
        return self.paid_target_run if self.paid_target_run is not None else self.run

    @property
    def key(self) -> str:
        return sha256(self.model_dump_json().encode()).hexdigest()

    def resolve(
        self, *, expected: str, deadline: datetime, synthetic: bool = False
    ) -> tuple[JointCollected, ...]:
        require_utc(self.generated)
        require_utc(deadline)
        ids = {self.owner, self.study, self.sample, self.run}
        scope = self.descriptor.scope
        obtained = tuple(o for o in self.outcomes if o.disposition == "acquired")
        facts = {f.fact_id: f for f in self.eligible}
        if (
            self.key != expected
            or type(synthetic) is not bool
            or len(self.model_dump_json().encode()) > 2097152
            or len(ids) != 4
            or not all(u.int for u in ids)
            or self.generated >= deadline
            or not self.sources
            or not facts
            or tuple(o.stream for o in self.outcomes) != STREAMS
            or tuple(o.stream for o in obtained)
            != tuple(s.source.stream for s in self.sources)
            or len(facts) != len(self.eligible)
            or any(not f.model_eligible for f in self.eligible)
            or any(s.source.retrieved_at > self.generated for s in self.sources)
        ):
            raise ValueError("Inconsistent collection or execution scope.")
        rows = tuple(
            s.resolve(scope, o, facts, deadline, synthetic)
            for s, o in zip(self.sources, obtained, strict=True)
        )
        if (
            tuple(f for row in rows for f in row.facts if f.model_eligible)
            != self.eligible
        ):
            raise ValueError("Eligible evidence differs from the source inventory.")
        return rows

    @classmethod
    def restore(cls, data: bytes, *, expected: str, deadline: datetime) -> Self:
        if not 0 < len(data) <= 2097152 or sha256(data).hexdigest() != expected:
            raise ValueError("Unbound collection.")
        saved = cls.model_validate_json(data)
        saved.resolve(expected=expected, deadline=deadline)
        return saved

    def root(
        self, *, expected: str, deadline: datetime, synthetic: bool = False
    ) -> Generator[Awaiting, core.Answer, JointReportExport]:
        """Yield each shared root request exactly at its first missing reply."""
        collected = self.resolve(
            expected=expected, deadline=deadline, synthetic=synthetic
        )
        answers: list[core.Answer] = []

        def generate() -> JointReportExport:
            return synthesize_joint(
                self.descriptor,
                collected,
                self.outcomes,
                run_id=self.report_run,
                generated_at=self.generated,
                client=core.BoundReplies(
                    answers, [OUTPUT["extraction"], OUTPUT["synthesis"]]
                ),
                provider="mock" if synthetic else "openai",
                model=core.MODEL,
                before_stage=lambda: None,
            )

        for ordinal in (1, 2):
            answer, _ = yield from submit(ordinal, required(generate))
            if not answer.response_id or any(
                a.response_id == answer.response_id for a in answers
            ):
                raise ValueError("Repeated upstream observation.")
            answers.append(answer)
        return generate()


class StrategyCustody(Frozen):
    """Authenticated discovery, strategy permissions and collection receipt."""

    version: Literal["paired-strategy-v1"]
    collection: Hash
    proof: Hash
    at: datetime
    captured: CompetitionBundle = Field(repr=False)
    grants: tuple[StrategySourceGrant, ...] = Field(
        min_length=1, max_length=6, repr=False
    )

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    def request(self) -> core.Packet:
        return strategy_request(self.captured, self.at)

    def validate_original(
        self,
        original: JointReportExport,
        *,
        expected: str,
        deadline: datetime,
        synthetic: bool = False,
    ) -> None:
        require_utc(self.at)
        require_utc(deadline)
        bundle = self.captured
        scope = bundle.base.scope
        used = {r.stream for r in original.report.source_records}
        live = {
            u.stream: u.version
            for u in original.descriptor.scope.use_versions
            if u.stream in used
        }
        if (
            self.key != expected
            or self.at >= deadline
            or type(synthetic) is not bool
            or bundle.base.synthetic is not synthetic
            or bundle.collected_at > self.at
            or len(scope.subjects) != 1
            or scope.platform != "Windows"
            or scope.region != "US"
            or len(self.grants) != len(used)
            or set(live) != used
            or {p.stream: p.original_use_version for p in self.grants} != live
            or any(
                p.synthetic is not synthetic
                or not p.storage
                or not p.display
                or not p.export
                or p.expires_at <= deadline
                for p in self.grants
            )
        ):
            raise ValueError("Different or expired source authority.")
        for item in bundle.all_profiles:
            item.use.authorize(item.content.profile.source_game_id, self.at)
            if (
                item.use.synthetic is not synthetic
                or not item.use.display
                or not item.use.export
                or item.use.expires_at <= deadline
            ):
                raise ValueError("Profile authority ends before the comparison.")
        for history in bundle.histories:
            snapshot = history.snapshot
            snapshot.use.authorize(snapshot.request, self.at)
            if (
                snapshot.use.synthetic is not synthetic
                or not snapshot.use.display
                or not snapshot.use.export
                or snapshot.use.expires_at <= deadline
            ):
                raise ValueError("History authority ends before the comparison.")
        bundle.require_retained(deadline)
        raw = original.model_dump_json().encode()
        identifier = original.report.report_id
        selection = StrategySelection(
            report_id=identifier,
            original_sha256=sha256(raw).hexdigest(),
            role="target",
            selection_reason=scope.subjects[0].selection_reason,
        )
        request = StrategyRequest(
            purpose=scope.purpose,
            platform="Windows",
            region="US",
            as_of=scope.as_of,
            recent_days=scope.recent_days,
            history_days=scope.history_days,
            selections=(selection,),
        )
        if (
            build_bundle(request, {identifier: raw}, self.grants, now=self.at)
            != bundle.base
        ):
            raise ValueError(
                "Strategic evidence differs from the newly generated original."
            )


def _resume[T](
    flow: Generator[Awaiting, core.Answer, T],
    first: int,
    stored: tuple[core.Answer, ...],
) -> T:
    """Consume only exact, already purchased predecessors. Never yield a dispatch."""
    try:
        pending = next(flow)
        for i, answer in enumerate(stored):
            if (
                pending.ordinal != first + i
                or pending.packet.fingerprint != answer.request_hash
            ):
                raise ValueError("Different predecessor.")
            try:
                pending = flow.send(answer)
            except StopIteration as done:
                if i + 1 != len(stored):
                    raise ValueError("Excess observations.") from None
                return cast(T, done.value)
        raise ValueError("Incomplete predecessors.")
    finally:
        flow.close()


def shared(
    collection: Collection,
    custody: StrategyCustody,
    root: tuple[core.Answer, core.Answer],
    *,
    expected_collection: str,
    expected_strategy: str,
    deadline: datetime,
    synthetic: bool = False,
) -> Generator[
    Awaiting, core.Answer, tuple[Prepared, tuple[core.Answer, core.Answer, core.Answer]]
]:
    """Rebuild the common root before requesting an independent draft."""
    if custody.collection != expected_collection or custody.key != expected_strategy:
        raise ValueError("Unbound strategic collection.")
    one, two = root
    original = _resume(
        collection.root(
            expected=expected_collection, deadline=deadline, synthetic=synthetic
        ),
        1,
        root,
    )
    custody.validate_original(
        original, expected=expected_strategy, deadline=deadline, synthetic=synthetic
    )
    bundle, now = custody.captured, custody.at
    strategy, raw = yield from submit(3, custody.request())
    common = (one, two, strategy)
    if len({a.response_id for a in common if a.response_id}) != 3 or not isinstance(
        raw, DraftSynthesis
    ):
        raise ValueError("Invalid upstream observation.")
    draft = prepare_synthesis(raw, bundle, now=now)
    if not draft.findings:
        raise ValueError("No validated strategic proposal.")
    lineage = [
        [i, a.request_hash, a.response_id, fingerprint(a.value)]
        for i, a in enumerate(common, 1)
    ]
    packet, excluded = input_packet(original, bundle, draft, now, lineage)
    pin1, pin2, pin3 = (digest(row) for row in lineage)
    return Prepared(
        original, bundle, now, packet, tuple(excluded), (pin1, pin2, pin3)
    ), common


class BeforeArms(Frozen):
    """Independent inventory sealed after the common draft, before either arm."""

    version: Literal["before-arms-v1"]
    batch: Hash
    collection: Hash
    strategy: Hash
    common: Hash
    at: datetime
    deadline: datetime
    evidence: tuple[EvidenceUse, ...] = Field(min_length=1, max_length=192)
    inventory: tuple[Unit, ...] = Field(min_length=1, max_length=1024)

    @property
    def key(self) -> str:
        return evidence_key(self)

    def check(
        self,
        prepared: Prepared,
        links: tuple[Link, ...],
        *,
        expected: str,
        batch: str,
        collection: str,
        strategy: str,
        at: datetime,
        deadline: datetime,
    ) -> None:
        for stamp in (self.at, self.deadline, at, deadline):
            require_utc(stamp)
        if (
            self.key != expected
            or self.batch != batch
            or self.collection != collection
            or self.strategy != strategy
            or not prepared.now <= self.at <= at < self.deadline
            or self.deadline != deadline
            or self.common != common_key(prepared, links)
        ):
            raise ValueError("Different common input, approval or freeze.")
        check_inventory(
            prepared.compile(links), self.evidence, self.inventory, deadline
        )

    def match(self, plan: Freeze, receipt: Custody, *, expected: str) -> None:
        """Supplement Freeze.verify with the original pre-control inventory."""
        if (
            self.key != expected
            or plan.inventory != self.inventory
            or receipt.evidence != self.evidence
            or receipt.key != plan.custody
            or not self.at <= plan.at < plan.deadline <= self.deadline
        ):
            raise ValueError("Changed pre-control inventory.")


def control(
    collection: Collection,
    custody: StrategyCustody,
    links: tuple[Link, ...],
    upstream: tuple[core.Answer, core.Answer, core.Answer],
    *,
    expected_collection: str,
    expected_strategy: str,
    deadline: datetime,
    prior: BeforeArms,
    expected_prior: str,
    expected_batch: str,
    at: datetime,
    synthetic: bool = False,
    destination: Destination | None = None,
) -> Generator[Awaiting, core.Answer, Inputs]:
    """Check the frozen evidence and lineage before step four."""
    study, sample = (
        (collection.study, collection.sample)
        if destination is None
        else destination.identity(collection, expected_batch, deadline)
    )
    prepared, common = _resume(
        shared(
            collection,
            custody,
            (upstream[0], upstream[1]),
            expected_collection=expected_collection,
            expected_strategy=expected_strategy,
            deadline=deadline,
            synthetic=synthetic,
        ),
        3,
        (upstream[2],),
    )
    prior.check(
        prepared,
        links,
        expected=expected_prior,
        batch=expected_batch,
        collection=expected_collection,
        strategy=expected_strategy,
        at=at,
        deadline=deadline,
    )
    draft = prepare_synthesis(
        DraftSynthesis.model_validate_json(core.encoded(common[2].value)),
        prepared.bundle,
        now=prepared.now,
    )
    editions: Row = {}
    lineage = [
        [i, a.request_hash, a.response_id, fingerprint(a.value)]
        for i, a in enumerate(common, 1)
    ]
    steps = control_steps(
        prepared.original, prepared.bundle, prepared.now, draft, lineage, editions
    )
    answers: list[core.Answer] = []
    ids = {a.response_id for a in common}
    try:
        pending = next(steps)
        while True:
            if pending.ordinal != len(answers) + 4 or len(answers) >= 4:
                raise ValueError("Unexpected control step.")
            reply = yield pending
            if not reply.response_id or reply.response_id in ids:
                raise ValueError("Control needs separate observations.")
            ids.add(reply.response_id)
            answers.append(reply)
            try:
                pending = steps.send(reply)
            except StopIteration as done:
                if done.value[0] != prepared.packet:
                    raise ValueError("Different evidence supplied to control.")
                break
    finally:
        steps.close()
    review, en, cn, tw = answers
    return assemble(
        prepared,
        common,
        (review, en, cn, tw),
        editions,
        links,
        study,
        sample,
    )


def common_key(prepared: Prepared, links: tuple[Link, ...]) -> str:
    return digest(
        [
            "paired-common-v1",
            prepared.compile(links).sha256,
            prepared.packet,
            prepared.pins,
            prepared.excluded,
        ]
    )
