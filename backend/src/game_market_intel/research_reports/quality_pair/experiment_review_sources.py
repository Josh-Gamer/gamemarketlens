"""Check only the cited occurrences, in the scope of each anonymous vote."""

from __future__ import annotations

import json

from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from .editions import LOCALE
from .experiment_panel_relations import LinkedResponse
from .experiment_review_evidence import Assessment, Claim, EvidenceSet, Observation
from .experiment_rounds import Case, Request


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
    position = digest(
        [
            case.key,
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
    return position, digest([case.inputs.spec.original_sha256, source])


type _Selected = tuple[dict[Hash, Hash], set[Hash], Assessment]


def _choices(
    case: Case, ask: Request, reply: LinkedResponse, claim: Claim
) -> _Selected:
    packet = ask.packet
    data = json.loads(packet.body)
    side = packet.assignment.candidate
    if claim.side == "control":
        side = "right" if side == "left" else "left"
    links = reply.left_links if side == "left" else reply.right_links
    ratings = reply.left if side == "left" else reply.right
    if claim.rubric >= min(len(links), len(ratings)):
        raise ValueError("Missing claim rating.")
    link, rating = links[claim.rubric], ratings[claim.rubric]
    rubric = case.plan.inventory[claim.rubric]
    records = case.inputs.packet["evidence"]
    names = {
        digest(["blind-v1", ask.nonce, i])[:20]: key
        for i, key in enumerate(sorted(records), 1)
    }
    if link.code != rating.code or link.code != packet.units[claim.rubric]:
        raise ValueError("Different review item.")
    expected = claim.comparison_language or packet.assignment.display.language
    available: dict[Hash, Hash] = {}
    selected: set[Hash] = set()
    for edition in data[side]:
        lang = edition["language"]
        if lang != expected:
            continue
        chosen = set(getattr(link, LOCALE[lang]))
        for sn, section in enumerate(edition["sections"]):
            for pn, line in enumerate(section["paragraphs"]):
                for code in line["supporting"] + line["opposing"]:
                    key = names[code]
                    if key in rubric.supporting or key in rubric.contrary:
                        location, origin = locate(case, claim, lang, sn, pn, key)
                        available[location] = origin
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
    selected: set[Hash],
) -> None:
    """Check a complete combination for one person, never a union of votes."""
    for location in claim.locations:
        row = evidence.get(location)
        if (
            not row
            or location not in available
            or (row.origin is not None and row.origin != available[location])
        ):
            raise ValueError("Different source or cited occurrence.")
        if location in selected:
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
    rows = {v.location: v for v in source.observations}
    for claim in source.claims:
        if claim.unit != unit:
            continue
        if claim.subject != case.key or claim.rubric >= len(case.plan.inventory):
            raise ValueError("Claim outside the registered sample.")
        judgments = [_choices(case, a, r, claim) for a, r in votes]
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
