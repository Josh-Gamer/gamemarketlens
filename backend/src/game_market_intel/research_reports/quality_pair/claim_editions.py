"""Adjudicate a complete set of independent finals before any language publishes."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from game_market_intel.publication.study_reading import StudyReading, project_reading

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from . import claim_review, passage_vote, reading_coverage, saved_game_credit
from .claim_graph import Graph, Link, compile_graph
from .claim_review import Reading, Return, Review
from .content import Row
from .editions import LOCALE


@dataclass(frozen=True)
class Final:
    language: ReportLanguage
    readings: tuple[Reading, ...]
    review: Review


@dataclass(frozen=True)
class Delivery:
    state: Literal["complete", "partial", "failed"]
    graph: Graph
    readings: tuple[StudyReading, ...]
    issues: tuple[Return, ...]
    locations: Row
    proof_sha256: str


def targets_for(graph: Graph, issues: tuple[Return, ...]) -> tuple[str, ...]:
    withheld = graph.affected(claims=frozenset(i.unit_id for i in issues))
    return tuple(
        k for k, v in graph.destinations().items() if k == v and k not in withheld
    )


def _locations(graph: Graph, issues: tuple[Return, ...]) -> Row:
    causes: dict[str, list[str]] = {}
    for item in issues:
        for key in graph.affected(claims=frozenset({item.unit_id})):
            causes.setdefault(key, []).append(item.decision_sha256)
    index = graph.index
    plan: Row = {}
    for key, target in graph.destinations().items():
        if key in causes:
            plan[key] = dict(
                action="exclude", reason="review_withheld", causes=causes[key]
            )
        elif key == target:
            plan[key] = dict(action="retain", section=index[key].section)
        else:
            plan[key] = dict(
                action="duplicate", retained=target, section=index[target].section
            )
    return plan


def _project(
    original: JointReportExport,
    graph: Graph,
    packet: Row,
    final: Final,
    locations: Row,
    root: str,
) -> StudyReading:
    units = {row["unit_id"]: row for row in packet["units"]}
    evidence = packet["evidence"]
    lang = final.language
    plan = reading_coverage.checklist(
        units, saved_game_credit.critic_review_evidence(original, evidence)
    )
    entries = {r.unit_id: r for r in final.readings}
    accepted = {v.unit_id: v for v in final.review.decisions}
    index = graph.index
    published: Row = {}
    votes: Row = {}
    for key, place in locations.items():
        if place["action"] != "retain":
            continue
        reading = entries[key]
        votes[key] = claim_review.retained_vote(index[key], accepted[key])
        published[key] = {
            **units[key],
            "draft": reading.draft,
            "reader_visible_source_credit": reading.credit,
        }
    hashes = {k: passage_vote.duplicate_reading_digest(r) for k, r in published.items()}
    places = {
        key: (
            {**place, "reading_sha256": hashes[place["retained"]]}
            if place["action"] == "duplicate"
            else place
        )
        for key, place in locations.items()
    }
    proof: Row = dict(locations=places, decisions=votes, reviewed_sha256=hashes)
    proof["coverage"] = reading_coverage.reconcile(plan, published, proof)
    return project_reading(
        original,
        graph.original_sha256,
        "candidate",
        lang,
        {"candidate": {lang: published}},
        {"checklist": plan, "final": {lang: proof}},
        units,
        evidence,
        study_root=root,
    )


def publish(
    canonical: bytes,
    packet: Row,
    links: tuple[Link, ...],
    shared: Review,
    finals: tuple[Final, ...],
    *,
    previous: Graph | None = None,
) -> Delivery:
    """Reconstruct from authority on every read. No caller-supplied destinations."""
    original = JointReportExport.model_validate_json(canonical)
    graph = compile_graph(
        original, sha256(canonical).hexdigest(), packet, links, previous=previous
    )
    issues = claim_review.assess(graph, packet["evidence"], tuple(graph.index), shared)
    keys = targets_for(graph, issues)
    if tuple(f.language for f in finals) != (tuple(LOCALE) if keys else ()):
        raise ValueError("A partial set of language finals cannot publish.")
    for f in finals:
        prose = {r.unit_id: r.draft for r in f.readings if not r.deterministic}
        expected = claim_review.realize(
            original, graph, packet, f.language, prose, keys
        )
        if expected != f.readings:
            raise ValueError("Reading differs from the authorized projection.")
        issues += claim_review.assess(
            graph,
            packet["evidence"],
            keys,
            f.review,
            language=f.language,
            readings=expected,
        )
    locations = _locations(graph, issues)
    root = digest(
        [
            "claim-editions-v1",
            graph.sha256,
            shared.model_dump(mode="json"),
            [f.review.model_dump(mode="json") for f in finals],
            locations,
        ]
    )
    if not targets_for(graph, issues):
        return Delivery("failed", graph, (), issues, locations, root)
    published = tuple(
        _project(original, graph, packet, f, locations, root) for f in finals
    )
    return Delivery(
        "partial" if issues else "complete", graph, published, issues, locations, root
    )
