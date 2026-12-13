"""Finite revision and re-review for the restricted shared-content candidate."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from ..competition_bundle import CompetitionBundle
from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from . import claim_review, content
from .claim_editions import Delivery, Final, publish, targets_for
from .claim_graph import Graph, Link, compile_graph
from .claim_review import Return, Review
from .content import ContentChanges, Row


@dataclass(frozen=True)
class SharedPass:
    packet: Row
    graph: Graph
    ballot: Review
    issues: tuple[Return, ...]
    previous: Graph | None = None

    @property
    def retained(self) -> tuple[str, ...]:
        return targets_for(self.graph, self.issues)


def inspect_content(
    canonical: bytes,
    packet: Row,
    links: tuple[Link, ...],
    ballot: Review,
    *,
    previous: Graph | None = None,
) -> SharedPass:
    graph = compile_graph(
        JointReportExport.model_validate_json(canonical),
        sha256(canonical).hexdigest(),
        packet,
        links,
        previous=previous,
    )
    issues = claim_review.assess(graph, packet["evidence"], tuple(graph.index), ballot)
    return SharedPass(packet, graph, ballot, issues, previous)


def repair_request(first: SharedPass) -> Row | None:
    """Return unsupported, omitted and mutual duplicate votes for review."""
    pending = {i.unit_id for i in first.issues if i.route == "shared"}
    if not pending or first.previous:
        return None
    packet = first.packet
    candidates = [u for u in packet["units"] if u["unit_id"] in pending]
    return content.edition(
        subject=packet["subject"],
        parent=first.graph.sha256,
        units=candidates,
        first_review=digest(first.ballot.model_dump(mode="json")),
        decisions={
            v.unit_id: v.model_dump(mode="json")
            for v in first.ballot.decisions
            if v.unit_id in pending
        },
        evidence=content.subset_evidence(packet, candidates),
    )


def revise_content(
    first: SharedPass,
    changes: ContentChanges,
    raw_draft: Row,
    bundle: CompetitionBundle,
    now: datetime,
) -> Row:
    """Run the same protected numeric templates and scope checks as the product."""
    request = repair_request(first)
    if request is None:
        raise ValueError("No remaining content revision.")
    patch, _ = content.revised_units(request, changes, raw_draft, bundle, now)
    # A declined edit may be an incorrect original verdict (e.g. an exact quote).
    # Preserve it for the second review. Only that review can accept it.
    updates = {u["unit_id"]: u for u in patch["units"]} if patch else {}
    return content.edition(
        subject=request["subject"],
        parent=first.graph.sha256,
        request=request["edition_sha256"],
        patch=digest(changes.model_dump(mode="json")),
        units=[updates.get(u["unit_id"], u) for u in first.packet["units"]],
        evidence=first.packet["evidence"],
    )


@dataclass(frozen=True)
class SecondLook:
    """Independently adjudicate language objections without editing prose."""

    objection_sha256: str
    review: Review


@dataclass(frozen=True)
class FirstDelivery:
    raw: Delivery
    automatic: Delivery | None
    first_visible: Delivery | None
    trace_sha256: str


# A disputed premise blocks corrections to its dependants until adjudicated.
def _resolve(
    graph: Graph,
    initial: Review,
    packet: Row,
    keys: tuple[str, ...],
    raw: Delivery,
    ruling: SecondLook | None,
) -> frozenset[str]:
    if not keys:
        if ruling is not None:
            raise ValueError("Unrequested shared adjudication.")
        return frozenset()
    if ruling is None:
        return graph.affected(claims=frozenset(keys))
    if ruling.objection_sha256 != raw.proof_sha256 or ruling.review == initial:
        raise ValueError("Unbound or reused adjudication.")
    disputed = claim_review.assess(graph, packet["evidence"], keys, ruling.review)
    return graph.affected(claims=frozenset(i.unit_id for i in disputed))


def _check_recheck(before: Final, after: Final, allowed: frozenset[str]) -> None:
    """No silently rewritten siblings, grades or deterministic amounts."""
    if before.language != after.language:
        raise ValueError("A correction changed language.")
    for old, new, a, b in zip(
        before.readings,
        after.readings,
        before.review.decisions,
        after.review.decisions,
        strict=True,
    ):
        if old.unit_id != new.unit_id or (old.deterministic and old != new):
            raise ValueError("Correction changes a typed fact or target.")
        if old.unit_id not in allowed and (old != new or a != b):
            raise ValueError("Correction exceeds the reviewed return.")


def finish(
    canonical: bytes,
    shared: SharedPass,
    finals: tuple[Final, ...],
    *,
    adjudication: SecondLook | None = None,
    corrections: tuple[Final, ...] = (),
) -> FirstDelivery:
    """At most one appeal and one repair pass per language, never an open loop."""
    links = tuple(c.link for c in shared.graph.claims)
    initial = publish(
        canonical, shared.packet, links, shared.ballot, finals, previous=shared.previous
    )
    if initial.graph != shared.graph:
        raise ValueError("Different shared content revision.")
    allowed = repair_scope(shared, finals, initial, adjudication)
    return _apply(
        canonical, shared, finals, initial, allowed, adjudication, corrections
    )


def repair_scope(
    shared: SharedPass,
    finals: tuple[Final, ...],
    initial: Delivery,
    adjudication: SecondLook | None,
) -> dict[ReportLanguage, frozenset[str]]:
    """Each language may repair only its own returns outside blocked subgraphs."""
    keys = shared.retained
    allowed: dict[ReportLanguage, frozenset[str]] = {}
    disputed: set[str] = set()
    for f in finals:
        returned = claim_review.assess(
            shared.graph,
            shared.packet["evidence"],
            keys,
            f.review,
            language=f.language,
            readings=f.readings,
        )
        allowed[f.language] = frozenset(v.unit_id for v in returned)
        disputed.update(v.unit_id for v in returned if v.route == "shared")
    appeal = tuple(k for k in keys if k in disputed)
    blocked = _resolve(
        shared.graph, shared.ballot, shared.packet, appeal, initial, adjudication
    )
    return {lang: keys_for_lang - blocked for lang, keys_for_lang in allowed.items()}


def _apply(
    canonical: bytes,
    shared: SharedPass,
    finals: tuple[Final, ...],
    initial: Delivery,
    allowed: dict[ReportLanguage, frozenset[str]],
    adjudication: SecondLook | None,
    corrections: tuple[Final, ...],
) -> FirstDelivery:
    links = tuple(c.link for c in shared.graph.claims)
    appeal = tuple(
        k
        for k in shared.retained
        if any(i.unit_id == k and i.route == "shared" for i in initial.issues)
    )
    updates = {item.language: item for item in corrections}
    if len(updates) != len(corrections) or not updates.keys() <= allowed.keys():
        raise ValueError("An independent final can only be amended once.")
    for prior in finals:
        lang = prior.language
        if lang not in updates:
            continue
        patch = updates[lang]
        permitted = allowed[lang]
        if not permitted or patch == prior:
            raise ValueError("No authorized language correction.")
        _check_recheck(prior, patch, permitted)
    automatic = None
    if updates:
        revised = tuple(updates.get(f.language, f) for f in finals)
        automatic = publish(
            canonical,
            shared.packet,
            links,
            shared.ballot,
            revised,
            previous=shared.previous,
        )
    visible = automatic or initial
    trace = digest(
        [
            initial.proof_sha256,
            appeal,
            adjudication.review.model_dump(mode="json") if adjudication else None,
            automatic.proof_sha256 if automatic else None,
        ]
    )
    return FirstDelivery(
        initial, automatic, visible if visible.readings else None, trace
    )


@dataclass(frozen=True)
class Followup:
    first_trace_sha256: str
    replacement: FirstDelivery

    def separate(self, first: FirstDelivery) -> tuple[Delivery, Delivery]:
        original = first.first_visible
        revision = self.replacement.first_visible
        if (
            self.first_trace_sha256 != first.trace_sha256
            or not original
            or not revision
            or original.state != "partial"
            or original.graph != revision.graph
            or original.proof_sha256 == revision.proof_sha256
        ):
            raise ValueError("Unbound follow-up or no returned readings.")
        allowed = original.graph.affected(
            claims=frozenset(i.unit_id for i in original.issues)
        )
        for old, new in zip(original.readings, revision.readings, strict=True):

            def kept(sections: Row) -> Row:
                return {k: v for k, v in sections.items() if k not in allowed}

            if old.language != new.language or kept(
                {p.unit_id: p for s in old.sections for p in s.paragraphs}
            ) != kept({p.unit_id: p for s in new.sections for p in s.paragraphs}):
                raise ValueError("Follow-up changed an accepted passage.")
        return original, revision
