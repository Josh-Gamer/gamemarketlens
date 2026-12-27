"""Reconstruct a private two-round review from sealed inputs and settled votes.

Only Packet.body goes to an approved reviewer. The nonce, codebook, provider
receipt, assessment text and other reviews stay in restricted custody. This
reducer cannot grant access, attest provider independence or authorize spend.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from secrets import token_hex
from typing import Literal
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.publication.copy import chapter_title
from game_market_intel.publication.study_reading import (
    Paragraph,
    Section,
    StudyReading,
    _evidence,
    _paragraph,
)

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from .claim_editions import Final
from .claim_graph import Frozen
from .content import Row
from .editions import LOCALE
from .experiment_admission import Registration
from .experiment_batch import Batch, Order, Pending, Selection, _Envelope
from .experiment_blind import Outcome, Packet, Response, Sealed, _Draft, _mask
from .experiment_freeze import Custody, Freeze, Triple
from .experiment_panel_compact import (
    CHOICE,
    COMBINED,
    INHERITING,
    ORDERED,
    PANEL_PROTOCOLS,
)
from .experiment_panel_relations import (
    Counts,
    LinkedResponse,
    conflict,
    measure,
    pending,
    validate,
)
from .experiment_replay import FixedMaterial
from .experiment_scoring import Assignment, Pair, Presentation, Ruling
from .experiment_stream import Inputs

type Round = Literal["first_visible", "raw"]


def _draft(original: JointReportExport, packet: Row, final: Final) -> _Draft:
    """Include returned wording even when it could not be published."""
    lang = final.language
    units = {u["unit_id"]: u for u in packet["units"]}
    chapters: dict[str, list[Paragraph]] = {
        s.section_id: [] for s in original.report.sections
    }
    refs: list[str] = []
    for item in final.readings:
        unit = units[item.unit_id]
        p = _paragraph(item.unit_id, unit, item.draft, item.credit, lang)
        chapters[unit["section"]].append(p)
        refs.extend((*p.supporting, *p.opposing))
    return _Draft(
        lang,
        tuple(
            Section(
                key=s.section_id,
                title=chapter_title(lang, s.section_id, s.title),
                paragraphs=tuple(chapters[s.section_id]),
            )
            for s in original.report.sections
        ),
        _evidence(original, refs, packet["evidence"], lang),
    )


@dataclass(frozen=True, repr=False)
class Case:
    plan: Freeze
    inputs: Inputs
    custody: Custody
    criteria: tuple[str, ...]
    material: bytes
    checksum: Hash

    @property
    def key(self) -> Hash:
        return digest([self.plan.key, self.checksum])

    def restore(self, at: datetime) -> FixedMaterial:
        self.plan.verify(self.inputs, self.custody, expected=self.plan.key, at=at)
        saved = FixedMaterial.restore(self.material, self.checksum, self.inputs.spec)
        audit = saved.result.audit
        if (
            saved.canonical != self.inputs.canonical
            or saved.baseline != self.inputs.baseline
            or audit is None
            or audit.first.packet != self.inputs.packet
            or (audit.revised or audit.first).packet["evidence"]
            != self.inputs.packet["evidence"]
            or tuple(map(digest, self.criteria))
            != tuple(u.criterion for u in self.plan.inventory)
        ):
            raise ValueError("Missing original, changed evidence or rubric.")
        return saved


@dataclass(frozen=True, repr=False)
class _Texts:
    base: tuple[StudyReading | _Draft, ...]
    other: tuple[StudyReading | _Draft, ...]
    base_pin: Hash
    other_pin: Hash
    statuses: tuple[Outcome, Outcome]


def _texts(saved: FixedMaterial, stage: Round, lang: ReportLanguage) -> _Texts | None:
    result = saved.result
    delivery = result.delivery
    idx = tuple(LOCALE).index(lang)
    if stage == "first_visible":
        visible = delivery.first_visible
        if visible is None:
            return _Texts(
                saved.baseline,
                (),
                result.spec.baseline[idx],
                digest([delivery.raw.proof_sha256, lang, "failed"]),
                ("delivered", "failed"),
            )
        return _Texts(
            saved.baseline,
            visible.readings,
            result.spec.baseline[idx],
            digest(visible.readings[idx].model_dump(mode="json")),
            ("delivered", "partial" if visible.state == "partial" else "delivered"),
        )
    audit = result.audit
    if audit is None:
        raise ValueError("No independent originals.")
    if not audit.finals:
        return None
    original = JointReportExport.model_validate_json(saved.canonical)
    packet = (audit.revised or audit.first).packet
    raw = tuple(_draft(original, packet, f) for f in audit.finals)
    initial = audit.finals[idx].review.material_sha256
    replacements = {f.language: f for f in audit.corrections}
    if lang not in replacements:
        return _Texts(
            raw,
            (),
            initial,
            digest([initial, lang, "not_applicable"]),
            ("delivered", "not_applicable"),
        )
    # Context is aligned to the actual revision. Unchanged sibling languages
    # are references only and do not acquire an automatic score.
    updated = tuple(
        _draft(original, packet, replacements.get(f.language, f)) for f in audit.finals
    )
    return _Texts(
        raw,
        updated,
        initial,
        replacements[lang].review.material_sha256,
        ("delivered", "delivered"),
    )


class Receipt(Frozen):
    """Verify the settlement binding separately with the approved ledger."""

    nonce: Hash
    request: Hash
    context: Hash
    accounting: Hash
    response: LinkedResponse | Response
    sealed: Hash


@dataclass(frozen=True, repr=False)
class Request:
    sample: UUID
    ordinal: int
    nonce: Hash
    packet: Packet
    previous: Hash
    review_protocol: Hash
    inline: bool = False
    blocks: bool = False

    def __post_init__(self) -> None:
        if (
            type(self.inline) is not bool
            or type(self.blocks) is not bool
            or (self.inline and self.blocks)
            or ((self.inline or self.blocks) and self.review_protocol != CHOICE)
        ):
            raise ValueError("Invalid ballot representation.")

    @property
    def linked(self) -> bool:
        return self.review_protocol in PANEL_PROTOCOLS

    @property
    def key(self) -> Hash:
        head = digest(
            [self.previous, str(self.sample), self.ordinal, self.nonce, self.packet.key]
        )
        return digest([self.review_protocol, head]) if self.linked else head

    def record(
        self,
        plan: Freeze,
        reply: Response,
        *,
        context: Hash,
        accounting: Hash,
        expected: Hash,
    ) -> Receipt:
        if expected != self.key:
            raise ValueError("Different requested ballot.")
        validate(self.packet, reply, linked=self.linked)
        vote = self.packet.seal(plan, reply, expected=self.packet.key, context=context)
        return Receipt(
            nonce=self.nonce,
            request=self.key,
            context=context,
            accounting=accounting,
            response=reply,
            sealed=vote.key,
        )


@dataclass(frozen=True, repr=False)
class Result:
    sample: UUID
    language: ReportLanguage
    stage: Round
    # For round two the ordered scores are the original and the correction.
    # No language final means no paid review and no invented ballot.
    pair: Pair | None
    relations: tuple[Counts, Counts] | None = None
    # An inherited score verifies against its original presentation and freeze.
    inherited_plan: Freeze | None = None
    # Initial agreement counts exclude uncertainty, even for identical decisions.
    relationship_dispute: bool = False


@dataclass(frozen=True, repr=False)
class FirstCell:
    """A whole verified prior unit. Never pass these receipts to a reviewer."""

    binding: Hash
    references: tuple[Hash, Hash, Hash]
    result: Result
    identities: frozenset[Hash]

    @property
    def root(self) -> Hash:
        return digest(["sealed-cell-v5", self.binding, self.references])

    def check(self, key: Hash, case: Case) -> None:
        plan, pair = self.result.inherited_plan, self.result.pair
        if (
            key != self.binding
            or case.plan.rules.review_protocol not in INHERITING
            or len(set(self.references)) != 3
            or len(self.identities) != 9
            or self.result.sample != case.inputs.spec.sample
            or self.result.language != "en"
            or self.result.stage != "first_visible"
            or plan is None
            or plan.rules.review_protocol != ORDERED
            or plan.inventory != case.plan.inventory
            or plan.declaration.subject_sha256 != case.plan.declaration.subject_sha256
            or self.result.relations is None
            or pair is None
        ):
            raise ValueError("Unverified inherited English cell.")
        pair.scores_if_resolved(plan)


@dataclass(frozen=True, repr=False)
class Progress:
    next_vote: Request | None
    results: tuple[Result, ...]
    skipped: tuple[tuple[UUID, int], ...]
    root: Hash


class SteamSubject(Pending):
    """An independently bound native original has no IGDB identifier."""

    scope: Hash


class SteamReview(_Envelope[SteamSubject]):
    """Isolated ballot roster only. Never a source or model dispatch ticket."""

    version: Literal["steam-review-v1"]


@dataclass(frozen=True, repr=False)
class _Rounds[T: Batch | SteamReview | Order]:
    batch: T
    cases: tuple[Case, ...]
    reviewers: Triple
    opened: datetime

    @property
    def key(self) -> Hash:
        return digest(
            [
                "sealed-panel-v1",
                self.batch.key,
                [case.key for case in self.cases],
                self.reviewers,
                self.opened.isoformat(),
            ]
        )

    def roster(self, stage: Round, sample: UUID, lang: ReportLanguage) -> Triple:
        return self.reviewers

    def _check(self, expected: Hash, at: datetime) -> tuple[FixedMaterial, ...]:
        require_utc(self.opened)
        require_utc(at)
        b = self.batch.validate_caps()
        if (
            self.key != expected
            or not b.opens <= self.opened <= at < b.closes
            or (at - self.opened).total_seconds() >= b.rules.max_seconds
            or len(self.reviewers) != 3
            or len(set(self.reviewers)) != 3
            or len(self.cases) != len(b.selections)
            or len({case.plan.declaration.subject_sha256 for case in self.cases})
            != len(self.cases)
        ):
            raise ValueError("Invalid panel, roster or review window.")
        restored = []
        roster: tuple[Selection | Pending, ...] = b.selections
        for case, selection in zip(self.cases, roster, strict=True):
            if (
                case.inputs.spec.sample != selection.sample
                or case.custody.owner != b.owner
                or case.plan.rules != b.rules
                or (
                    isinstance(selection, (Selection, SteamSubject))
                    and case.custody.original_scope != selection.scope
                )
                or not b.opens <= case.plan.at <= self.opened
                or case.plan.deadline > b.closes
            ):
                raise ValueError("Foreign sample or expired scope.")
            restored.append(case.restore(at))
        return tuple(restored)

    def advance(
        self,
        history: tuple[Receipt, ...],
        *,
        expected: Hash,
        at: datetime,
        nonce: Hash | None = None,
    ) -> Progress:
        """Only proceed past a round after every decision in that round is sealed."""
        return self.inspect(history, expected=expected, at=at, nonce=nonce)[0]

    def inspect(
        self,
        history: tuple[Receipt, ...],
        *,
        expected: Hash,
        at: datetime,
        nonce: Hash | None = None,
    ) -> tuple[Progress, tuple[Request, ...]]:
        """Also return the verified private requests for a single-pass audit."""
        verified: list[Request] = []
        materials = self._check(expected, at)
        root = expected
        results: list[Result] = []
        skipped: list[tuple[UUID, int]] = []
        seen: set[str] = set()
        cell = self.inherited if isinstance(self, CitedPanel) else None
        if cell is not None:
            cell.check(expected, self.cases[0])
            seen.update(cell.identities)
            root = cell.root
        cursor = 0
        stages: tuple[Round, ...] = ("first_visible", "raw")
        for n, stage in enumerate(stages):
            for case, saved in zip(self.cases, materials, strict=True):
                sample = case.inputs.spec.sample
                for idx, lang in enumerate(LOCALE):
                    start = 1 + (n * len(LOCALE) + idx) * 3
                    if cell is not None and case is self.cases[0] and start == 1:
                        if lang != "en":
                            raise ValueError("Changed inherited position.")
                        results.append(cell.result)
                        continue
                    texts = _texts(saved, stage, lang)
                    if texts is None:
                        skipped.extend((sample, start + i) for i in range(3))
                        results.append(Result(sample, lang, stage, None))
                        continue
                    votes: list[Sealed] = []
                    disputed = False
                    roster = self.roster(stage, sample, lang)
                    for offset, who in enumerate(roster):
                        if offset == 2:
                            initial = Pair(votes[0].audit, votes[1].audit)
                            disputed = conflict(votes[0], votes[1])
                            if not initial.needs_ruling(case.plan) and not disputed:
                                skipped.append((sample, start + offset))
                                break
                        current = history[cursor] if cursor < len(history) else None
                        seed = (
                            current.nonce
                            if current
                            else (nonce if nonce is not None else token_hex(32))
                        )
                        if (
                            seed in seen
                            or len(seed) != 64
                            or any(c not in "0123456789abcdef" for c in seed)
                        ):
                            raise ValueError("Invalid or reused review nonce.")
                        seen.add(seed)
                        ask = _request(
                            case,
                            texts,
                            stage,
                            lang,
                            who,
                            start + offset,
                            seed,
                            root,
                            inline=isinstance(self, CitedPanel) and self.inline,
                            blocks=isinstance(self, CitedPanel) and self.blocks,
                        )
                        if not current:
                            return Progress(
                                ask, tuple(results), tuple(skipped), root
                            ), tuple(verified)
                        if (
                            current.request != ask.key
                            or len({current.context, current.accounting} - seen) != 2
                        ):
                            raise ValueError(
                                "Foreign, repeated or out-of-order review."
                            )
                        seen.update((current.context, current.accounting))
                        validate(ask.packet, current.response, linked=ask.linked)
                        vote = ask.packet.seal(
                            case.plan,
                            current.response,
                            expected=ask.packet.key,
                            context=current.context,
                        )
                        if vote.key != current.sealed:
                            raise ValueError("Changed sealed vote.")
                        verified.append(ask)
                        root = digest([root, current.model_dump(mode="json")])
                        cursor += 1
                        votes.append(vote)
                    first, second = votes[0].audit, votes[1].audit
                    ruling = (
                        Ruling(
                            (first.ballot.key, second.ballot.key),
                            votes[2].audit,
                            digest(votes[2].response.reason),
                        )
                        if len(votes) == 3
                        and Pair(first, second).needs_ruling(case.plan)
                        else None
                    )
                    counts = measure(case.plan, votes)
                    pair = Pair(
                        first,
                        second,
                        ruling,
                        pending(votes, counts),
                        relationship_reverse=(
                            len(votes) == 3
                            and ruling is None
                            and votes[2].audit.read(case.plan)[2]
                        ),
                    )
                    pair.scores_if_resolved(case.plan)
                    results.append(
                        Result(
                            sample,
                            lang,
                            stage,
                            pair,
                            counts,
                            relationship_dispute=disputed,
                        )
                    )
        if cursor != len(history):
            raise ValueError("Unexpected extra review.")
        return Progress(None, tuple(results), tuple(skipped), root), tuple(verified)


@dataclass(frozen=True, repr=False)
class Panel(_Rounds[Batch]):
    """Require the original four-stream roster for the live dispatcher."""

    def __post_init__(self) -> None:
        if not isinstance(self.batch, Batch):
            raise ValueError("A production panel requires the original batch.")


@dataclass(frozen=True, repr=False)
class CitedPanel(_Rounds[Order]):
    """Ballots for a cited first delivery followed by native Steam deliveries.

    The supervisor supplies independently checked closed research heads and
    reconstructs the cases from those lanes. This reducer grants no access.
    """

    registration: Registration
    heads: tuple[Hash, ...]
    synthetic: bool
    inherited: FirstCell | None = None
    execution: Hash | None = None
    inline: bool = False
    blocks: bool = False

    def __post_init__(self) -> None:
        if (
            type(self.inline) is not bool
            or type(self.blocks) is not bool
            or (self.inline and self.blocks)
            or (
                (self.inline or self.blocks)
                and (
                    self.execution is None or self.batch.rules.review_protocol != CHOICE
                )
            )
        ):
            raise ValueError("Invalid ballot execution representation.")

    def roster(self, stage: Round, sample: UUID, lang: ReportLanguage) -> Triple:
        """Historical slots authenticate the sources, not the new reviewers."""
        if self.execution is None:
            return self.reviewers
        samples = tuple(s.sample for s in self.batch.selections)
        if (
            sample not in samples
            or stage not in ("first_visible", "raw")
            or lang not in LOCALE
        ):
            raise ValueError("Unregistered review unit.")
        unit = stage, samples.index(sample), lang
        if unit == ("first_visible", 0, "en"):
            return self.reviewers

        def instance(role: Hash) -> Hash:
            tag = "panel-instance-inline-v1" if self.inline else "panel-instance-v1"
            if self.blocks:
                tag = "panel-instance-blocks-v1"
            return digest([tag, self.execution, unit, role])

        first, second, ruling = self.reviewers
        return instance(first), instance(second), instance(ruling)

    def allocation(self) -> Hash:
        """Commit both rounds before any vote, including conditional rulings."""
        stages: tuple[Round, ...] = ("first_visible", "raw")
        if (
            self.execution is None
            or self.execution in {*self.reviewers, "0" * 64}
            or self.batch.rules.review_protocol != CHOICE
            or len(self.batch.selections) != 2
        ):
            raise ValueError("Invalid panel execution.")
        units = [
            (stage, str(s.sample), lang, self.roster(stage, s.sample, lang))
            for stage in stages
            for s in self.batch.selections
            for lang in LOCALE
        ]
        distinct = {member for *_, roster in units for member in roster}
        if len(units) != 12 or len(distinct) != 36 or self.execution in distinct:
            raise ValueError("Reused reviewer instance.")
        return digest(["panel-allocation-v1", units])

    @property
    def key(self) -> Hash:
        original = digest(
            [
                "cited-panel-v1",
                self.registration.seal,
                self.heads,
                self.synthetic,
                super().key,
            ]
        )
        if self.execution is None:
            return original
        tag = "panel-execution-inline-v1" if self.inline else "panel-execution-v1"
        if self.blocks:
            tag = "panel-execution-blocks-v1"
        return digest([tag, original, self.allocation()])

    def _check(self, expected: Hash, at: datetime) -> tuple[FixedMaterial, ...]:
        reg = self.registration
        reg.pack()
        n = len(reg.targets)
        if (
            reg.continuation is None
            or not isinstance(self.batch, Order)
            or reg.order != self.batch
            or type(self.synthetic) is not bool
            or len(self.heads) != n
            or len(set(self.heads)) != n
            or any(
                len(h) != 64 or set(h) - set("0123456789abcdef") or h == "0" * 64
                for h in self.heads
            )
            or len({case.custody.original_scope for case in self.cases}) != n
            or len({case.custody.original for case in self.cases}) != n
        ):
            raise ValueError("Missing or repeated closed continuation.")
        materials = super()._check(expected, at)
        for i, (case, saved, target) in enumerate(
            zip(self.cases, materials, reg.targets, strict=True)
        ):
            original = JointReportExport.model_validate_json(saved.canonical)
            scope = original.descriptor.scope
            game = scope.research_object
            native = ("steam_store", "steam_reviews", "itad")
            streams = native if i else ("igdb", *native)
            bindings = {row.stream: row.provider_id for row in scope.bindings}
            records = original.report.source_records
            app = str(target.steam)
            if (
                scope.sha256 != case.custody.original_scope
                or case.inputs.spec.study != reg.order.rules.study
                or (
                    game.title != target.title
                    if i
                    else game.title.casefold() != target.title.casefold()
                )
                or scope.requested_streams != streams
                or {r.stream for r in records} != set(streams)
                or len(records) != len(streams)
                or any(r.synthetic is not self.synthetic for r in records)
                or bindings.get("steam_store") != app
                or bindings.get("steam_reviews") != app
                or game.canonical_source != ("Steam" if i else "IGDB")
                or game.canonical_source_id != (app if i else bindings.get("igdb"))
                or (original.igdb_projection is None) != bool(i)
            ):
                raise ValueError("Different subject, provenance or review environment.")
        return materials


type DispatchPanel = Panel | CitedPanel


def require_dispatch(panel: DispatchPanel, *, synthetic: bool) -> None:
    if isinstance(panel, Panel):
        if panel.batch.rules.review_protocol in (COMBINED, ORDERED, *INHERITING):
            raise ValueError("The combined ballot requires a cited panel.")
        return
    if (
        not isinstance(panel, CitedPanel)
        or panel.synthetic is not synthetic
        or (panel.batch.rules.review_protocol in INHERITING)
        != (panel.inherited is not None)
        or (
            panel.batch.rules.review_protocol in (COMBINED, ORDERED, *INHERITING)
            and not synthetic
            and (
                panel.registration.frozen is None
                or panel.registration.continuation is None
                or panel.registration.order != panel.batch
                or len(panel.cases) != 2
            )
        )
    ):
        raise ValueError("Wrong dispatch roster or execution environment.")


class SteamPanel(_Rounds[SteamReview]):
    """Keep synthetic native originals outside the production dispatch path."""

    def _check(self, expected: Hash, at: datetime) -> tuple[FixedMaterial, ...]:
        if not isinstance(self.batch, SteamReview):
            raise ValueError("A native review requires its own roster.")
        materials = super()._check(expected, at)
        for saved, subject in zip(materials, self.batch.selections, strict=True):
            original = JointReportExport.model_validate_json(saved.canonical)
            scope = original.descriptor.scope
            if (
                scope.research_object.canonical_source != "Steam"
                or scope.research_object.canonical_source_id != str(subject.steam)
                or scope.sha256 != subject.scope
                or original.igdb_projection is not None
                or not all(r.synthetic for r in original.report.source_records)
            ):
                raise ValueError("Different or live original on the synthetic roster.")
        return materials


def _request(
    case: Case,
    texts: _Texts,
    stage: Round,
    lang: ReportLanguage,
    who: Hash,
    ordinal: int,
    nonce: Hash,
    root: Hash,
    *,
    inline: bool = False,
    blocks: bool = False,
) -> Request:
    swap = int(digest(["side-v1", nonce])[:2], 16) % 2 == 1
    assignment = Assignment(
        Presentation(
            freeze=case.plan.key,
            language=lang,
            stage=stage,
            reviewer=who,
            left=texts.other_pin if swap else texts.base_pin,
            right=texts.base_pin if swap else texts.other_pin,
        ),
        "left" if swap else "right",
    )
    packet = _mask(
        case.plan,
        case.inputs,
        case.custody,
        assignment,
        case.criteria,
        texts.base,
        texts.other,
        texts.statuses,
        nonce,
    )
    return Request(
        case.inputs.spec.sample,
        ordinal,
        nonce,
        packet,
        root,
        case.plan.rules.review_protocol,
        inline=inline,
        blocks=blocks,
    )
