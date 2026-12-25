"""Seal the shared evidence and denominator before either arm can answer.

This module receives the restricted upstream and a separate rights decision.
It has no access to a control reading, candidate answer or review ballot.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import Field

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash, Key
from .claim_graph import Fact, Frozen, Graph, Link
from .experiment_admission import Destination
from .experiment_freeze import Dimension, EvidenceUse, Unit
from .experiment_fresh import BeforeArms, Collection, StrategyCustody, common_key
from .experiment_frozen_prefix import FrozenTransfer
from .experiment_input import Prepared
from .experiment_journal import Entry, Ticket
from .experiment_preparation import Need, Root, Rubric, Strategic
from .experiment_progress import Checkpoint

# Fixed questions apply independently to each language. The reader projection
# cannot establish that a browser rendered a link or downloaded a PDF.
QUESTIONS: tuple[tuple[Dimension, str], ...] = (
    (
        "judgment",
        "Distinguish observed product features from positioning hypotheses. "
        "Explain a differentiator and the limits of its supporting evidence.",
    ),
    (
        "judgment",
        "Preserve contrary signals, timing and uncertainty. Explain a plausible "
        "alternative interpretation and what the evidence cannot distinguish.",
    ),
    (
        "judgment",
        "Separate experience similarity from evidence of competition, "
        "substitution, audience overlap or rank. Unsupported market claims fail.",
    ),
    (
        "judgment",
        "Explain what dated prices and promotions can establish. "
        "Do not infer continuous availability, sales or willingness to pay.",
    ),
    (
        "recommendation",
        "Identify a bounded opportunity and its risk. Offer a choice "
        "or explain why the evidence warrants deferring it.",
    ),
    (
        "recommendation",
        "State applicability, a measurable validation criterion and a "
        "stop condition. Accept a justified deferral with a test for reconsideration.",
    ),
    (
        "language",
        "Preserve material facts, quantities, conditions, objections and "
        "decisions across languages. Do not reward shared mistakes.",
    ),
    (
        "language",
        "Use natural, professional local phrasing and terminology without "
        "changing meaning, attribution or confidence.",
    ),
    (
        "delivery",
        "Check whether citations in the reading lead to the right evidence "
        "and source, including qualifications and counterevidence.",
    ),
    (
        "delivery",
        "Check coherence across sections. Reward useful distinctions and "
        "concise coverage, without credit for repetition or unsupported merges.",
    ),
)
FACT = (
    "Convey the distinct fact, source, applicable scope and "
    "time basis. Accept faithful paraphrase."
)
PLAYER = (
    "Preserve this distinct player observation and its "
    "qualifications as individual testimony, without generalizing to all players."
)
PRICE = (
    "Preserve the dated offer with amount, currency, shop, "
    "region and platform. Do not combine different offers or observation windows."
)
FEEDBACK = (
    "Explain supported player needs and limitations of "
    "the selected excerpts. Preserve disagreement without inferring prevalence."
)
TENSION = (
    "Address the tension between the cited support and contrary "
    "evidence. Retain uncertainty where it cannot be resolved."
)
POLICY = digest(["evidence-inventory-v1", QUESTIONS, FACT, PLAYER, PRICE, FEEDBACK])


class Approval(Frozen):
    """The custodian supplies the frozen scope, links and itemized permissions."""

    version: Literal["evidence-inventory-v1"]
    policy: Hash
    batch: Hash
    rights: Hash
    collection: Hash
    strategy: Hash
    common: Hash
    head: Hash
    denominator: Hash
    links: tuple[Link, ...] = Field(min_length=1, max_length=144)
    evidence: tuple[EvidenceUse, ...] = Field(min_length=1, max_length=192)

    @property
    def key(self) -> Hash:
        raw = self.model_dump(mode="json")
        for row in raw["evidence"]:
            for arm in ("control", "candidate"):
                row[arm].sort()
        return digest(raw)


def groups(graph: Graph, prepared: Prepared) -> tuple[tuple[Fact, ...], ...]:
    """Group only an exact re-projection of the same original observation."""
    rows: dict[tuple[str, ...], list[Fact]] = {}
    records = prepared.packet["evidence"]
    for f in graph.facts:
        # A supplemental projection can repeat a root evidence key under a
        # different identifier. Never merge distinct players or observations
        # merely because the words, title or price match.
        row = records[f.evidence]
        source = records.get(f.fact_id)
        common = f.evidence == f.fact_id or (
            source is not None
            and row.get("original_sha256") == graph.original_sha256
            and row.get("source_url") == source.get("url")
            and "url" in source
            and row["statement"] == source["statement"]
            and row["locator"] == source["locator"]
            and row["retrieved_at"] == source["retrieved_at"]
        )
        identity = (f.subject, f.fact_id if common else f.evidence, f.locator)
        rows.setdefault(identity, []).append(f)
    return tuple(tuple(v) for v in rows.values())


def questions(
    graph: Graph, prepared: Prepared
) -> tuple[tuple[Unit, ...], tuple[str, ...]]:
    inventory: list[Unit] = []
    criteria: list[str] = []

    def add(
        dimension: Dimension,
        text: str,
        supporting: tuple[str, ...],
        contrary: tuple[str, ...] = (),
        *,
        important: bool = True,
    ) -> None:
        inventory.append(
            Unit(
                key=f"question-{len(inventory) + 1}",
                dimension=dimension,
                criterion=digest(text),
                supporting=supporting,
                contrary=contrary,
                important=important,
            )
        )
        criteria.append(text)

    players: list[Key] = []
    for group in groups(graph, prepared):
        supports = tuple(x.evidence for x in group)
        if any(x.kind in {"testimony", "player_text"} for x in group):
            players.extend(supports)
            add("feedback", PLAYER, supports)
        elif any(x.kind == "offer" for x in group):
            add("fact", PRICE, supports)
        else:
            add("fact", FACT, supports, important=False)
    if players:
        add("feedback", FEEDBACK, tuple(players))
    # Only explicit opposing citations are evidence against a proposition.
    # A negative sentiment label alone is not a logical contradiction.
    all_refs = tuple(f.evidence for f in graph.facts)
    for dimension, text in QUESTIONS:
        add(dimension, text, all_refs, important=dimension != "delivery")
    seen: set[str] = set()
    for claim in graph.claims:
        if claim.contradicts and claim.equivalent not in seen:
            seen.add(claim.equivalent)
            add(
                "judgment",
                TENSION,
                claim.supports,
                claim.contradicts,
            )
    return tuple(inventory), tuple(criteria)


def inventory(
    need: Need,
    root: Root,
    strategy: Strategic,
    approval: Approval,
    *,
    expected: Hash,
    batch: Hash,
    at: datetime,
    deadline: datetime,
) -> Checkpoint:
    """Use independently pinned permissions before freezing any scoring unit."""
    if (
        root.intake.lookup.order != batch
        or root.selected.evidence_rights != approval.rights
        or root.intake.lookup.evidence_rights != approval.rights
        or root.intake.lookup.closes <= at
    ):
        raise ValueError("Different input, policy or purpose approval.")
    return _freeze(
        need,
        root.collection,
        strategy.data,
        approval,
        expected=expected,
        batch=batch,
        at=at,
        deadline=deadline,
    )


def _freeze(
    need: Need,
    collection: Collection,
    strategy: StrategyCustody,
    approval: Approval,
    *,
    expected: Hash,
    batch: Hash,
    at: datetime,
    deadline: datetime,
    linked: bool = False,
    inherited: bool = False,
    frozen: FrozenTransfer | None = None,
) -> Checkpoint:
    source = need.source
    # Preserve original subject pins only for an inherited, independently
    # approved comparison. The live strategy still belongs to this collection.
    if frozen is not None and (
        linked is not True
        or inherited is not True
        or frozen.withdrawn > at
        or {collection.study, collection.sample} & frozen.identities
    ):
        raise ValueError("Invalid frozen comparison scope.")
    if (
        need.kind != "inventory"
        or not isinstance(source, Prepared)
        or approval.key != expected
        or approval.head != need.head
        or approval.policy != POLICY
        or approval.batch != batch
        or approval.collection != (frozen.collection if frozen else collection.key)
        or approval.strategy != (frozen.strategy if frozen else strategy.key)
        or strategy.collection != collection.key
        or strategy.at != source.now
        or strategy.captured != source.bundle
        or source.original.descriptor != collection.descriptor
        or source.original.report.generated_at != collection.generated
        or approval.common != common_key(source, approval.links)
    ):
        raise ValueError("Different input, policy or purpose approval.")

    rubric = reviewed_rubric(
        source, approval, at, deadline, linked=linked, inherited=inherited
    )
    return Checkpoint("inventory", need.head, rubric.key, rubric.pack())


def reviewed_rubric(
    source: Prepared,
    approval: Approval,
    at: datetime,
    deadline: datetime,
    *,
    linked: bool,
    inherited: bool = False,
) -> Rubric:
    """Recompute the frozen bytes. No authorization or checkpoint write."""
    units, criteria = questions(source.compile(approval.links), source)
    if denominator(units) != approval.denominator:
        raise ValueError("Unexpected inventory seal.")
    prior = BeforeArms(
        version="before-arms-v1",
        batch=approval.batch,
        collection=approval.collection,
        strategy=approval.strategy,
        common=approval.common,
        at=at,
        deadline=deadline,
        evidence=approval.evidence,
        inventory=units,
    )
    rubric = Rubric(
        prior=prior,
        links=approval.links,
        criteria=criteria,
        excluded_inventory=digest(source.excluded) if linked else None,
        inherited=digest(source.pins) if inherited else None,
    )
    rubric.check(
        source,
        batch=approval.batch,
        collection=approval.collection,
        strategy=approval.strategy,
        at=at,
        deadline=deadline,
    )
    return rubric


def denominator(units: tuple[Unit, ...]) -> Hash:
    return digest([u.model_dump(mode="json") for u in units])


def verify_saved(
    root: Root, strategy: Strategic, entry: Entry, *, expected: Hash
) -> None:
    """Compare the replayed inventory with the independent pre-arm receipt."""
    verify_seal(
        entry,
        expected=expected,
        batch=root.intake.lookup.order,
        rights=root.selected.evidence_rights,
        collection=root.collection.key,
        strategy=strategy.data.key,
    )


def verify_seal(
    entry: Entry,
    *,
    expected: Hash,
    batch: Hash,
    rights: Hash,
    collection: Hash,
    strategy: Hash,
) -> None:
    sealed_approval(
        entry,
        expected=expected,
        batch=batch,
        rights=rights,
        collection=collection,
        strategy=strategy,
    )


def sealed_approval(
    entry: Entry,
    *,
    expected: Hash,
    batch: Hash,
    rights: Hash,
    collection: Hash,
    strategy: Hash,
) -> Approval:
    rubric = Rubric.model_validate_json(entry.content)
    prior = rubric.prior
    seal = Approval(
        version="evidence-inventory-v1",
        policy=POLICY,
        batch=batch,
        rights=rights,
        collection=collection,
        strategy=strategy,
        common=prior.common,
        head=entry.prior,
        links=rubric.links,
        evidence=prior.evidence,
        denominator=denominator(prior.inventory),
    )
    if (
        entry.kind != "inventory"
        or entry.position != 3
        or entry.evidence != rubric.key
        or entry.content != rubric.pack()
        or seal.key != expected
        or prior.batch != seal.batch
        or prior.collection != seal.collection
        or prior.strategy != seal.strategy
        or prior.at > entry.recorded
        or tuple(map(digest, rubric.criteria))
        != tuple(u.criterion for u in prior.inventory)
    ):
        raise ValueError("Unconfirmed inventory or authority.")
    return seal


@dataclass(frozen=True, repr=False)
class LinkedInventory:
    """Bind the successor's evidence decision to the unchanged archived root.

    A current citation and verified strategy are separate prerequisites.
    No field is taken from a submitted inventory or from the old lookup.
    """

    destination: Destination
    collection: Collection
    strategy: StrategyCustody
    ticket: Ticket

    def _subject(self) -> tuple[Hash, Hash]:
        reg = self.destination.successor
        self.destination.identity(self.collection, reg.scope, reg.order.closes)
        self.ticket.schedule(reg.order)
        saved = reg.continuation.draft if reg.continuation else None
        if (
            not self.ticket.references(reg)
            or self.strategy.collection != self.collection.key
            or saved is None
            and not self.ticket.opens <= self.strategy.at < self.ticket.deadline
            or saved is not None
            and (
                not saved.binds(self.strategy.key)
                or not self.collection.generated <= self.strategy.at <= saved.completed
                or saved.completed >= self.ticket.opens
            )
        ):
            raise ValueError("Different reference ticket or strategy.")
        return reg.scope, reg.order.selections[0].evidence_rights

    def freeze(
        self, need: Need, approval: Approval, *, expected: Hash, at: datetime
    ) -> Checkpoint:
        batch, rights = self._subject()
        if (
            approval.rights != rights
            or self.ticket.stopped is not None
            or not max(self.ticket.opens, self.strategy.at) <= at < self.ticket.deadline
        ):
            raise ValueError("Unapproved or expired successor inventory.")
        return _freeze(
            need,
            self.collection,
            self.strategy,
            approval,
            expected=expected,
            batch=batch,
            at=at,
            deadline=self.destination.successor.order.closes,
            linked=True,
            inherited=len(self.ticket.references(self.destination.successor)) == 3,
        )

    def verify(self, entry: Entry, *, expected: Hash) -> None:
        batch, rights = self._subject()
        if (
            entry.ticket != self.ticket.ticket
            or not max(self.ticket.opens, self.strategy.at)
            <= entry.recorded
            < self.ticket.deadline
        ):
            raise ValueError("Unrelated inventory checkpoint.")
        entry.check()
        verify_seal(
            entry,
            expected=expected,
            batch=batch,
            rights=rights,
            collection=self.collection.key,
            strategy=self.strategy.key,
        )
