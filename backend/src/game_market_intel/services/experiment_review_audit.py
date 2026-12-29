"""Opt-in synthetic review over the native journal. No production transport.

A registration is independently pinned before dispatch. Source-side records,
anonymous answers and the final verdict remain separate. A source objection
cannot change a grade, fabricate a third vote or confer execution rights.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    LinkedResponse,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
)
from game_market_intel.research_reports.quality_pair.experiment_review_budget import (
    ReviewBudget,
    ReviewHistory,
)
from game_market_intel.research_reports.quality_pair.experiment_review_decision import (
    VERSION,
    ReviewDecision,
    checked_review,
)
from game_market_intel.research_reports.quality_pair.experiment_review_evidence import (
    EvidenceSet,
)
from game_market_intel.research_reports.quality_pair.experiment_review_roster import (
    historical_pin,
    verify_roster,
)
from game_market_intel.research_reports.quality_pair.experiment_review_sources import (
    Coverage,
    verify_choices,
    verify_locations,
)
from game_market_intel.research_reports.quality_pair.experiment_review_wire import (
    ReviewWire,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    FirstCell,
    Receipt,
    Request,
    _texts,
    require_dispatch,
)
from game_market_intel.research_reports.quality_pair.experiment_scoring import (
    Checks,
    Comparison,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_panel import Reviewed, _recover, advance


def witness_scope(ticket: Ticket) -> Hash:
    """The closing timestamp is unknown when the original ticket is pinned."""
    return digest(
        ["ordered-light-v2", ticket.model_dump(mode="json", exclude={"stopped"})]
    )


class Registration(Frozen):
    panel: Hash
    allocation: Hash
    ticket: UUID
    contexts: tuple[Hash, ...]
    inherited: Hash
    history: Hash
    evidence: Hash
    # Unversioned registrations are readable only with their existing seal.
    witness: Hash | None = None
    coverage: Coverage | None = None

    @property
    def commitment(self) -> Hash:
        return digest([VERSION, self.model_dump(mode="json", exclude_none=True)])


def _pin(
    wire: ReviewWire, position: int, envelope: Hash | None, reply: LinkedResponse
) -> Hash:
    if not envelope:
        raise ValueError("Missing native request.")
    return digest(
        [VERSION, position, wire.commitment, envelope, reply.model_dump(mode="json")]
    )


def receive(
    ask: Request,
    proposal: Proposal,
    actual: bytes,
    answer: str,
    *,
    synthetic: bool = False,
) -> tuple[LinkedResponse, Hash]:
    """Bind the decoded light response to the *same* native settlement proposal."""
    wire = ReviewWire.build(ask, proposal.operation, synthetic=synthetic)
    if (
        proposal.proof != ask.key
        or proposal.sample != ask.sample
        or proposal.slot != 23 + ask.ordinal
        or proposal.request is None
        or proposal.request.nonce != ask.nonce
    ):
        raise ValueError("Foreign light review.")
    wire.verify_envelope(ask, proposal.request.envelope)
    reply = wire.decode(ask, proposal.operation, actual, answer)
    return reply, _pin(wire, proposal.position, proposal.checksum, reply)


def cut(
    registration: Registration, evidence: EvidenceSet, unit: int, second: Entry
) -> Hash:
    """Bind the independent finding to both receipts before ruling or skip."""
    return _checked_cut(
        registration,
        evidence,
        unit,
        second,
        registration.commitment,
        evidence.discovery,
    )


def _checked_cut(
    registration: Registration,
    evidence: EvidenceSet,
    unit: int,
    second: Entry,
    commitment: Hash,
    discovery: Hash,
) -> Hash:
    second.check()
    if (
        type(unit) is not int
        or not 1 <= unit <= 11
        or second.ticket != registration.ticket
        or second.position != unit * 3 + 2
        or second.kind != "response"
        or registration.evidence != discovery
    ):
        raise ValueError("Wrong review checkpoint.")
    # Neither the direction of a future ruling nor the final resolution is
    # available at this checkpoint. Bind the underlying objections instead.
    targets = {v.key for v in evidence.claims if v.unit == unit}
    issues = [
        v.model_dump(mode="json") for v in evidence.objections if v.target in targets
    ]
    return digest(
        [
            VERSION,
            commitment,
            unit,
            second.head,
            second.recorded.isoformat(),
            issues,
        ]
    )


@dataclass(frozen=True, repr=False)
class ReviewRun:
    """Rebuild exclusively from the registered inputs and sealed event stream.

    The historical cell is the independent verify_cell projection. Never
    register an inherited vote against a new plan or bill it a second time.
    """

    registration: Registration
    panel: CitedPanel
    inherited: FirstCell
    history: ReviewHistory
    evidence: EvidenceSet
    ticket: Ticket
    entries: tuple[Entry, ...]
    records: tuple[Record, ...]
    head: Hash
    pins: tuple[Hash, ...]
    cuts: tuple[Hash, ...]

    def _load(self, policy: ResearchCostPolicy, expected: Hash) -> Journal:
        reg = self.registration
        panel = self.panel
        require_dispatch(panel, synthetic=True)
        if (
            type(reg) is not Registration
            or type(expected) is not str
            or reg.commitment != expected
            or reg.panel != panel.key
            or reg.inherited != historical_pin(self.inherited, self.history.paid)
            or reg.ticket != self.ticket.ticket
            or reg.history != self.history.commitment
            or reg.evidence != self.evidence.discovery
            or not panel.blocks
            or policy.synthetic is not True
            or reg.witness not in (None, witness_scope(self.ticket))
            or reg.allocation != panel.allocation()
            or panel.inherited != self.inherited
        ):
            raise ValueError("Unregistered review.")
        if reg.coverage is not None:
            if reg.coverage.basis is None and self.ticket.stopped is None:
                raise ValueError("Read-only historical coverage.")
            reg.coverage.verify(panel, self.evidence)
        elif self.ticket.stopped is None:
            raise ValueError("Missing independent coverage.")
        self.evidence.verify_register()
        return Journal.read(
            self.panel.batch,
            self.ticket,
            self.entries,
            self.records,
            expected=panel.batch.key,
            head=self.head,
            policy=policy,
            registration=panel.registration,
        )

    def _checkpoints(self) -> tuple[Hash, ...]:
        """Commit the ordered light calls and settled ledger up to each pair."""
        reg = self.registration
        pins = iter(self.pins)
        # Immutable inputs within this reconstruction only. Never reuse between
        # witness, pre-ruling confirmation, seal and independent readback.
        commitment = reg.commitment
        head = commitment
        discovery = None
        result = []
        for entry in self.entries:
            if entry.kind != "response":
                continue
            n = entry.position
            if reg.witness is not None:
                pin = next(pins, None)
                if not pin:
                    raise ValueError("Missing light request binding.")
                row = self.records[n - 1]
                head = digest(
                    [
                        reg.witness,
                        head,
                        n,
                        pin,
                        row.model_dump(mode="json"),
                        entry.head,
                        entry.recorded.isoformat(),
                    ]
                )
            if n % 3 == 2:
                if discovery is None:
                    discovery = self.evidence.discovery
                original = _checked_cut(
                    reg, self.evidence, n // 3, entry, commitment, discovery
                )
                result.append(
                    original if reg.witness is None else digest([original, head])
                )
        if reg.witness is not None and next(pins, None) is not None:
            raise ValueError("Extra light request binding.")
        return tuple(result)

    def _journal(self, policy: ResearchCostPolicy, expected: Hash) -> Reviewed:
        if self.ticket.stopped is None:
            raise ValueError("Unregistered review.")
        journal = self._load(policy, expected)
        outcome = advance(self.panel, journal, policy)
        if not isinstance(outcome, Reviewed):
            raise ValueError("Incomplete review.")
        return outcome

    def _bound_votes(
        self, requests: tuple[Request, ...], history: tuple[Receipt, ...]
    ) -> dict[int, list[tuple[Request, LinkedResponse]]]:
        paid = ((i, r) for i, r in enumerate(self.records, 1) if r.postings)
        votes: dict[int, list[tuple[Request, LinkedResponse]]] = {}
        contexts = self.registration.contexts
        if len(contexts) != 33 or len(set(contexts)) != 33:
            raise ValueError("Invalid or repeated review context.")
        for (position, row), ask, receipt, pin in zip(
            paid, requests, history, self.pins, strict=True
        ):
            wire = ReviewWire.build(ask, row.operation, synthetic=True)
            if (
                position < 4
                or receipt.context != contexts[position - 4]
                or ask.sample != row.sample
                or ask.key != row.pin
                or receipt.request != ask.key
                or receipt.accounting != row.binding()
                or not isinstance(receipt.response, LinkedResponse)
                or pin != _pin(wire, position, row.request, receipt.response)
            ):
                raise ValueError("Changed light request or settlement.")
            votes.setdefault((position - 1) // 3, []).append((ask, receipt.response))
        return votes

    def _prefix(
        self, policy: ResearchCostPolicy, expected: Hash, at: datetime
    ) -> Journal:
        require_utc(at)
        n = len(self.records)
        if (
            self.registration.witness is None
            or not 5 <= n <= 35
            or n % 3 != 2
            or not self.entries
            or self.entries[-1].kind != "response"
            or self.entries[-1].position != n
            or self.ticket.stopped is not None
            or not self.entries[-1].recorded <= at < self.ticket.deadline
        ):
            raise ValueError("Not an open pre-ruling checkpoint.")
        journal = self._load(policy, expected)
        if not all(r.state == "answered" for r in self.records[-2:]):
            raise ValueError("Missing initial review.")
        claims = {item.key: item.claim for item in self.evidence.claims}
        readings = {item.location: item.claim for item in self.evidence.readings}
        seen: set[Hash] = set()
        for issue in self.evidence.objections:
            owner = claims.get(issue.target)
            if not owner or issue.target in seen:
                raise ValueError("Different or repeated objection target.")
            seen.add(issue.target)
            places = issue.locations + issue.rebuttal
            if len(set(places)) != len(places) or any(
                readings.get(loc) != owner for loc in places
            ):
                raise ValueError("Different challenged observation.")
        return journal

    def _check_initials(self, journal: Journal, at: datetime) -> None:
        history, _ = _recover(journal, self.panel)
        _, requests = self.panel.inspect(history, expected=self.panel.key, at=at)
        votes = self._bound_votes(requests, history)
        unit = len(self.records) // 3
        case = self.panel.cases[(unit // 3) % 2]
        for ask, answer in votes[unit]:
            verify_locations(case, self.evidence, unit, ask, answer)

    def witness(
        self, policy: ResearchCostPolicy, *, expected: Hash, at: datetime
    ) -> Hash:
        """Independently verify a prefix ending at the second initial answer."""
        journal = self._prefix(policy, expected, at)
        cuts = self._checkpoints()
        if len(cuts) != len(self.records) // 3 or cuts[:-1] != self.cuts:
            raise ValueError("Changed pre-ruling evidence.")
        self._check_initials(journal, at)
        return cuts[-1]

    def proceed(
        self, policy: ResearchCostPolicy, *, expected: Hash, at: datetime
    ) -> Action:
        """Only propose a ruling or skip after reading the independent receipt."""
        journal = self._prefix(policy, expected, at)
        if len(self.cuts) != len(self.records) // 3 or self.cuts != self._checkpoints():
            raise ValueError("Changed pre-ruling evidence.")
        self._check_initials(journal, at)
        action = advance(self.panel, journal, policy)
        if (
            not isinstance(action, Action)
            or action.kind not in ("prepare", "skip")
            or action.proposal.position != len(self.records) + 1
        ):
            raise ValueError("Unexpected ruling position.")
        return action

    def _verify_calls(self, reviewed: Reviewed) -> None:
        panel = self.panel
        at = self.ticket.stopped
        if at is None:
            raise ValueError("Missing execution end.")
        progress, requests = panel.inspect(reviewed.history, expected=panel.key, at=at)
        if progress != reviewed.assessment:
            raise ValueError("Inconsistent journal replay.")
        votes = self._bound_votes(requests, reviewed.history)
        if len(self.cuts) != 11 or self.cuts != self._checkpoints():
            raise ValueError("Changed pre-ruling evidence.")
        for unit, items in votes.items():
            case = panel.cases[(unit // 3) % 2]
            verify_choices(case, self.evidence, unit, tuple(items))

    def _compare(
        self, game: int, reviewed: Reviewed, budget: ReviewBudget, journal: Hash
    ) -> Comparison:
        case = self.panel.cases[game]
        plan = case.plan
        end = self.ticket.stopped
        if end is None or end <= self.ticket.opens or end >= plan.deadline:
            raise ValueError("Invalid execution interval.")
        elapsed = (end - self.ticket.opens) // timedelta(microseconds=1)
        saved = case.restore(end)
        x, y, z = (_texts(saved, "first_visible", lang) for lang in LOCALE)
        if not x or not y or not z:
            raise ValueError("Missing first deliveries.")
        results = reviewed.assessment.results
        base = 3 * game
        a, b, c = (u.pair for u in results[base : base + 3])
        if not a or not b or not c:
            raise ValueError("Incomplete pair.")
        units = tuple(u for u in results if u.sample == case.inputs.spec.sample)
        postings = [
            p
            for row in self.records
            if row.sample == case.inputs.spec.sample
            for p in row.postings
        ]
        counts = [v for unit in units for v in unit.relations or ()]
        if len(units) != 6 or len(counts) != 12:
            raise ValueError("Missing relationship evidence.")
        expected = sum(v.applicable for v in counts)
        missing = sum(v.undelivered for v in counts)
        clear = not any(v.unresolved for v in counts) and all(
            u.pair is not None and not u.pair.review_pending for u in units
        )
        checks = Checks(
            freeze=plan.key,
            control_first=(x.base_pin, y.base_pin, z.base_pin),
            candidate_first=(x.other_pin, y.other_pin, z.other_pin),
            ledger_audit=budget.commitment,
            custody_audit=digest([case.custody.key, self.inherited.root]),
            recovery_audit=journal,
            security_audit=self.registration.commitment,
            reading_audit=digest([reviewed.assessment.root, self.cuts]),
            all_clear=clear,
            expected_citations=expected,
            verified_citations=expected - missing,
            elapsed_ms=(elapsed + 999) // 1000,
            actual_nano=sum(p.spent_change for p in postings),
            outstanding_nano=sum(p.held_change for p in postings),
        )
        return Comparison(plan, (a, b, c), checks)

    def _rebuild(self, policy: ResearchCostPolicy, expected: Hash) -> ReviewDecision:
        reviewed = self._journal(policy, expected)
        self._verify_calls(reviewed)
        reg = self.registration
        roster = verify_roster(
            self.panel,
            reviewed.history,
            expected=reg.panel,
            at=self.panel.opened,
            allocation=reg.allocation,
            contexts=reg.contexts,
            verified=reviewed.assessment,
            inherited=self.inherited,
        )
        slots = tuple(
            divmod(i, 3) for i, row in enumerate(self.records) if row.postings
        )
        budget = ReviewBudget.capture(
            self.panel,
            self.ticket,
            self.records,
            slots,
            history=self.history,
            expected_history=reg.history,
            policy=policy,
        )
        scope = self.evidence.derive()
        self.evidence.verify(scope, expected=self.evidence.commitment)
        journal = digest(
            [
                VERSION,
                self.ticket.model_dump(mode="json"),
                [(row.head, row.recorded.isoformat()) for row in self.entries],
                self.pins,
                self.cuts,
                self.head,
            ]
        )
        results = tuple(self._compare(i, reviewed, budget, journal) for i in (0, 1))
        return ReviewDecision(
            roster,
            budget,
            scope,
            results,
            journal,
            expected,
            self.evidence,
            coverage_basis=reg.coverage.basis if reg.coverage is not None else None,
            coverage=(
                digest(reg.coverage.model_dump(mode="json"))
                if reg.coverage is not None
                else None
            ),
        )

    def seal(
        self,
        policy: ResearchCostPolicy,
        *,
        expected: Hash,
        witnesses: tuple[Hash, ...],
    ) -> Hash:
        """Require the separate receipts retained before each ruling or skip."""
        if (
            self.registration.witness is None
            or self.registration.coverage is None
            or self.registration.coverage.basis != "applicable-v2"
            or type(witnesses) is not tuple
            or len(witnesses) != 11
            or witnesses != self.cuts
        ):
            raise ValueError("Changed pre-ruling evidence.")
        return self._rebuild(policy, expected).commitment

    def read(
        self, policy: ResearchCostPolicy, *, expected: Hash, sealed: Hash
    ) -> ReviewDecision:
        return checked_review(self._rebuild(policy, expected), sealed)
