"""Check only the cited occurrences, in the scope of each anonymous vote."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import Field

from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .editions import LOCALE
from .experiment_panel_relations import LinkedResponse
from .experiment_review_evidence import Assessment, Claim, EvidenceSet, Observation
from .experiment_rounds import Case, CitedPanel, Request, Round, _texts

type Address = tuple[int, str, int]


def _positions(panel: CitedPanel) -> tuple[dict[Address, Hash], dict[Hash, Hash]]:
    """Only an absent revision has a mechanically verifiable exclusion."""
    slots: dict[Address, Hash] = {}
    absent: dict[Hash, Hash] = {}
    if not panel.synthetic or panel.inherited is None or len(panel.cases) != 2:
        raise ValueError("Missing registered synthetic pair.")
    for game, case in enumerate(panel.cases):
        saved = case.restore(panel.opened)
        subject = case.key
        for unit in range(1, 12):
            if (unit // 3) % 2 != game:
                continue
            stage: Round = "first_visible" if unit < 6 else "raw"
            lang = tuple(LOCALE)[unit % 3]
            texts = _texts(saved, stage, lang)
            if texts is None:
                raise ValueError("Missing review originals.")
            for i, (side, pin) in enumerate(
                (("control", texts.base_pin), ("candidate", texts.other_pin))
            ):
                if i == 1 and stage == "raw" and texts.statuses[i] == "not_applicable":
                    if texts.other or pin != digest(
                        [texts.base_pin, lang, "not_applicable"]
                    ):
                        raise ValueError("Inconsistent revision history.")
                    key = digest([subject, stage, lang, side, pin])
                    absent[key] = digest(["no-revision", key, texts.base_pin])
                    continue
                if texts.statuses[i] not in ("delivered", "partial"):
                    raise ValueError("Unavailable review side.")
                for index, item in enumerate(case.plan.inventory):
                    slots[unit, side, index] = digest(
                        [subject, stage, lang, side, pin, index, item.key]
                    )
    return slots, absent


def review_positions(panel: CitedPanel) -> dict[Address, Hash]:
    """Derive applicable slots from the originals, never from submitted claims."""
    return _positions(panel)[0]


class Coverage(Frozen):
    """Separately preregister source obligations, exclusions and dependency edges.

    A position may require multiple claims. An exclusion is an explicit
    scoped reason, never an inferred pass or a replacement for a missing vote.
    """

    required: tuple[Hash, ...]
    excluded: tuple[tuple[Hash, Hash], ...]
    dependencies: Hash
    basis: Literal["applicable-v2"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    def verify(self, panel: CitedPanel, source: EvidenceSet) -> None:
        slots, absent = _positions(panel)
        excluded = dict(self.excluded)
        if (
            not self.required
            or len(set(self.required)) != len(self.required)
            or len(excluded) != len(self.excluded)
            or "0" * 64 in excluded.values()
            or len(source.claims) != len(self.required)
            or {row.key for row in source.claims} != set(self.required)
            or digest([c.model_dump(mode="json") for c in source.conclusions])
            != self.dependencies
        ):
            raise ValueError("Incomplete source obligations.")
        identities = {v.location: (v.subject, v.claim) for v in source.observations}
        if len(identities) != len(source.observations):
            raise ValueError("Repeated source location.")
        subjects = tuple(case.key for case in panel.cases)
        covered: set[Hash] = set()
        for row in source.claims:
            key = slots.get((row.unit, row.side, row.rubric))
            if key is None or row.subject != subjects[(row.unit // 3) % 2]:
                raise ValueError("Misplaced source obligation.")
            if len(set(row.locations)) != len(row.locations):
                raise ValueError("Repeated evidence location.")
            if any(
                identities.get(loc) != (row.subject, row.claim) for loc in row.locations
            ):
                raise ValueError("Different evidence binding.")
            covered.add(key)
        # Exclusions cannot silently remove an original, a delivered
        # comparison or a real revision, even from both submitted lists.
        if {(c.unit, c.side) for c in source.claims} != {
            (unit, side) for unit, side, _ in slots
        }:
            raise ValueError("Missing review side.")
        # A reason hash alone cannot waive a qualification, contrary
        # evidence or a delivered revision. Check actual editorial status
        # and keep the entire applicable inventory in the original denominator.
        if self.basis is None:
            # Historical subset. Only readback under its original seal.
            complete = covered.union(excluded) == set(slots.values())
        else:
            complete = (
                self.basis == "applicable-v2"
                and excluded == absent
                and covered == set(slots.values())
            )
        if covered.intersection(excluded) or not complete:
            raise ValueError("Unaccounted review position.")


def locate(
    case: Case,
    claim: Claim,
    language: ReportLanguage,
    section: int,
    paragraph: int,
    reference: str,
) -> tuple[Hash, Hash]:
    """Use the case checksum, the physical occurrence and its native source.

    Treat another projection or timestamp of the same source as one witness.
    Unknown source independence is never inferred from a paragraph count.
    """
    return (
        _position(case.key, claim, language, section, paragraph, reference),
        _origin(case, reference),
    )


def _origin(case: Case, reference: str) -> Hash:
    records = case.inputs.packet["evidence"]
    row = records[reference]
    original = case.inputs.spec.original_sha256
    root = records.get(row.get("original_fact_id", reference))
    # Use the inventory's exact projection rule. A supplemental observation
    # may legitimately have no matching fact in the target game's report.
    if "original_fact_id" in row and not (
        root
        and row.get("original_sha256") == original
        and root.get("url")
        and row.get("source_url") == root["url"]
        and all(row[k] == root[k] for k in ("statement", "locator", "retrieved_at"))
    ):
        if not row.get("subject_id") or not row.get("source_id"):
            raise ValueError("Unbound supplemental source.")
        source = ("supplement", row["subject_id"], row["source_id"])
    else:
        catalog = json.loads(case.inputs.canonical)["report"]["source_records"]
        sources = [
            item
            for item in catalog
            if root and item["source_id"] == root.get("source_id")
        ]
        if len(sources) != 1 or not root or root.get("stream") != sources[0]["stream"]:
            raise ValueError("Unbound original source.")
        source = ("native", sources[0]["stream"], sources[0]["provider_source_id"])
    return digest([original, source])


def _position(
    subject: Hash,
    claim: Claim,
    language: ReportLanguage,
    section: int,
    paragraph: int,
    reference: str,
) -> Hash:
    return digest(
        [
            subject,
            claim.unit,
            claim.side,
            claim.rubric,
            claim.claim,
            claim.scope,
            language,
            section,
            paragraph,
            reference,
        ]
    )


type _Selected = tuple[dict[Hash, Hash], set[Hash], Assessment]


class _Ballot:
    """Resolve the anonymous codebook once per ballot in this verification."""

    def __init__(self, case: Case, ask: Request, reply: LinkedResponse) -> None:
        self.packet = ask.packet
        self.reply = reply
        self.data = json.loads(ask.packet.body)
        self.names = {
            digest(["blind-v1", ask.nonce, i])[:20]: key
            for i, key in enumerate(sorted(case.inputs.packet["evidence"]), 1)
        }


def _choices(
    case: Case,
    ballot: _Ballot,
    claim: Claim,
    subject: Hash,
    origins: dict[str, Hash],
) -> _Selected:
    packet, reply = ballot.packet, ballot.reply
    side = packet.assignment.candidate
    if claim.side == "control":
        side = "right" if side == "left" else "left"
    links = reply.left_links if side == "left" else reply.right_links
    ratings = reply.left if side == "left" else reply.right
    if claim.rubric >= min(len(links), len(ratings)):
        raise ValueError("Missing claim rating.")
    link, rating = links[claim.rubric], ratings[claim.rubric]
    rubric = case.plan.inventory[claim.rubric]
    if link.code != rating.code or link.code != packet.units[claim.rubric]:
        raise ValueError("Different review item.")
    expected = claim.comparison_language or packet.assignment.display.language
    available: dict[Hash, Hash] = {}
    selected: set[Hash] = set()
    for edition in ballot.data[side]:
        lang = edition["language"]
        if lang != expected:
            continue
        chosen = set(getattr(link, LOCALE[lang]))
        for sn, section in enumerate(edition["sections"]):
            for pn, line in enumerate(section["paragraphs"]):
                for code in line["supporting"] + line["opposing"]:
                    key = ballot.names[code]
                    if key in rubric.supporting or key in rubric.contrary:
                        if key not in origins:
                            origins[key] = _origin(case, key)
                        location = _position(subject, claim, lang, sn, pn, key)
                        available[location] = origins[key]
                        if line["id"] in chosen:
                            selected.add(location)
    # A zero can also mean a critical error on a different dimension.
    if link.support == "unsupported":
        return available, selected, "oppose"
    if link.support == "complete":
        return available, selected, "support"
    return available, selected, "uncertain"


def _check_group(
    evidence: dict[Hash, Observation],
    claim: Claim,
    available: dict[Hash, Hash],
    selected: set[Hash] | None,
) -> None:
    """Check availability first, then the actual selection for a single vote."""
    for location in claim.locations:
        row = evidence.get(location)
        if (
            not row
            or location not in available
            or (row.origin is not None and row.origin != available[location])
        ):
            raise ValueError("Different source or cited occurrence.")
        if selected is None or location in selected:
            continue
        # Neither coincident wording nor a shared origin proves equivalence.
        if row.origin is None or not any(
            other.equivalent_to == location
            and other.location in selected
            and other.subject == row.subject
            and other.claim == row.claim
            and other.scope == row.scope
            and other.direction == row.direction
            and other.origin == row.origin == available.get(other.location)
            and other.upstream == row.upstream
            for other in evidence.values()
        ):
            raise ValueError("Different source or cited occurrence.")


def verify_locations(
    case: Case, source: EvidenceSet, unit: int, ask: Request, reply: LinkedResponse
) -> None:
    """Before a ruling, check only availability, not the disputed assessment."""
    subject = case.key
    origins: dict[str, Hash] = {}
    rows = {v.location: v for v in source.observations}
    ballot = _Ballot(case, ask, reply)
    for claim in source.claims:
        if claim.unit != unit:
            continue
        available, _, _ = _choices(case, ballot, claim, subject, origins)
        _check_group(rows, claim, available, None)


def verify_choices(
    case: Case,
    source: EvidenceSet,
    unit: int,
    votes: tuple[tuple[Request, LinkedResponse], ...],
) -> None:
    """Check factual assertions against actual choices before using a verdict.

    Native disagreements still require the native ruling. Unbound reviewer
    interpretations cannot override a sealed score or count as that ruling.
    """
    if len(votes) not in (2, 3):
        raise ValueError("Incomplete review pair.")
    # Reuse immutable source identities only within this verification.
    # Every occurrence and every ballot is still checked independently.
    subject = case.key
    origins: dict[str, Hash] = {}
    rows = {v.location: v for v in source.observations}
    ballots = [_Ballot(case, ask, reply) for ask, reply in votes]
    for claim in source.claims:
        if claim.unit != unit:
            continue
        if claim.subject != subject or claim.rubric >= len(case.plan.inventory):
            raise ValueError("Claim outside the registered sample.")
        judgments = [_choices(case, b, claim, subject, origins) for b in ballots]
        first, second = judgments[:2]
        if first[2] != second[2]:
            if len(judgments) != 3:
                raise ValueError("Missing disputed vote.")
            relevant = judgments[2:]
        else:
            # A ruling on another question does not become a third opinion.
            relevant = judgments[:2]
        for available, selected, direction in relevant:
            if direction != claim.assessment:
                raise ValueError("Claim does not reflect recorded judgment.")
            _check_group(rows, claim, available, selected)
