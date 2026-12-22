"""Derive the paid recheck delta from the accepted prefix, never the model."""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..model_recovery import canonical_sha256 as digest
from . import claim_review
from .claim_editions import targets_for
from .claim_review import Review
from .claim_revision import finish, repair_scope
from .content import Row
from .experiment_diagnostic import ReviewRejection
from .experiment_protocol import SLOTS, Slot
from .experiment_stream import Request, Stream


class NoReviewChange(ReviewRejection):
    """A required repair cannot proceed. No model call or skip is eligible."""

    def __init__(self, slot: Slot) -> None:
        self.slot = slot
        if slot.purpose == "language_revision":
            self.reason = "no_editable_fields"
            message = "No editable fields for the required revision."
        elif slot.purpose == "language_recheck":
            self.reason = "unchanged_revision"
            message = "No changed reading to recheck."
        else:
            raise ValueError("Unexpected language repair slot.")
        super().__init__("targets", message)


@dataclass(frozen=True, repr=False)
class Recheck:
    """Server-only decisions. The model receives the full reading, no prior votes."""

    original: Request
    selected: Request
    previous: Review
    fields: tuple[tuple[str, ...], ...]
    receipt: str

    def checked_spans(self) -> list[Row]:
        """Verify retained offsets without searching for a replacement quote."""
        if digest(self.previous.model_dump(mode="json")) != self.receipt:
            raise ReviewRejection("citation", "Changed source review.")
        prior = {v.unit_id: v for v in self.previous.decisions}
        index = self.selected.graph.index
        evidence = self.selected.packet["evidence"]
        spans: list[Row] = []
        for key in self.selected.targets:
            claim, vote = index[key], prior[key]
            if (
                vote.version != claim.version
                or tuple(c.evidence for c in vote.checked) != claim.refs
            ):
                raise ReviewRejection("references", "Different original claim.")
            excerpts = []
            for c in vote.checked:
                text: str = evidence[c.evidence]["statement"]
                excerpt = text[c.start : c.end]
                role = "support" if c.evidence in claim.supports else "contrary"
                if (
                    c.role != role
                    or not 0 <= c.start < c.end <= len(text)
                    or not excerpt.strip()
                    or digest(excerpt) != c.span_sha256
                    or text.find(excerpt) != c.start
                    or text.find(excerpt, c.start + 1) >= 0
                ):
                    raise ReviewRejection("citation", "Invalid original citation.")
                excerpts.append(
                    dict(
                        evidence=c.evidence,
                        role=c.role,
                        start=c.start,
                        end=c.end,
                        excerpt=excerpt,
                    )
                )
            spans.append(dict(unit_id=key, checks=excerpts))
        return spans

    def bind_sources(self, votes: list[Row], observed: object) -> None:
        """Expand only private parser copies from the exact spans shown."""
        anchors = self.checked_spans()
        if digest(observed) != digest(anchors):
            raise ReviewRejection("citation", "Different supplied review spans.")
        for target, vote in zip(anchors, votes, strict=True):
            checks = vote.get("checked")
            expected = target["checks"]
            if (
                vote.get("unit_id") != target["unit_id"]
                or not isinstance(checks, list)
                or len(checks) != len(expected)
            ):
                raise ReviewRejection("references", "Different citation count.")
            expanded = []
            for anchor, item in zip(expected, checks, strict=True):
                if (
                    not isinstance(item, dict)
                    or item.get("evidence") != anchor["evidence"]
                ):
                    raise ReviewRejection("references", "Different citation order.")
                if set(item) != {"evidence", "role"} or item["role"] != anchor["role"]:
                    raise ReviewRejection("citation", "Unbound citation or role.")
                expanded.append(dict(item, excerpt=anchor["excerpt"]))
            vote["checked"] = expanded

    def merge(self, request: Request, delta: Review) -> Review:
        if (
            request != self.original
            or tuple(vote.unit_id for vote in delta.decisions) != self.selected.targets
            or delta.graph_sha256 != request.graph.sha256
            or delta.language != request.slot.language
        ):
            raise ReviewRejection("targets", "Recheck binding changed.")
        changes = {vote.unit_id: vote for vote in delta.decisions}
        for old in self.previous.decisions:
            new = changes.get(old.unit_id)
            if new and (new.checked != old.checked or new.version != old.version):
                raise ReviewRejection("citation", "Recheck changed a pinned span.")
        graph, lang = request.graph, request.slot.language
        full = Review(
            graph_sha256=graph.sha256,
            language=lang,
            material_sha256=claim_review.material(
                graph, lang, request.targets, request.readings
            ),
            decisions=tuple(
                changes.get(old.unit_id, old) for old in self.previous.decisions
            ),
        )
        # Revalidate every vote against the current reading and evidence. An
        # inherited accept cannot release a dependant of a still-disputed item.
        issues = claim_review.assess(
            graph,
            request.packet["evidence"],
            request.targets,
            full,
            language=lang,
            readings=request.readings,
        )
        retained = set(targets_for(graph, issues)) & set(request.targets)
        destinations = graph.destinations()
        index = graph.index
        for key in graph.affected(claims=frozenset(changes)) & retained:
            premises = {destinations[k] for k in index[key].link.depends_on}
            if not premises <= retained:
                raise ReviewRejection("content", "Unresolved review dependency.")
        return full


def recheck(stream: Stream, request: Request) -> Recheck:
    lang = request.slot.language
    shared = stream.shared
    if (
        request.slot.purpose != "language_recheck"
        or lang is None
        or request.graph != shared.graph
        or request.targets != shared.retained
        or any(f.language == lang for f in stream.fixes)
    ):
        raise ReviewRejection("targets", "Invalid recheck stage.")

    finals = tuple(stream.finals)
    initial = finish(
        stream.inputs.canonical, shared, finals, adjudication=stream.ruling
    )
    allowed = repair_scope(shared, finals, initial.raw, stream.ruling)[lang]
    prior = next(f for f in finals if f.language == lang)
    final = next(s for s in SLOTS if s.purpose == "final_review" and s.language == lang)
    reviewed = stream.steps[final.ordinal - 1]
    edited = stream.steps[-1]
    rows = request.readings
    if (
        reviewed is None
        or reviewed.output_sha256 != digest(prior.review.model_dump(mode="json"))
        or edited is None
        or edited.output_sha256 != digest([r.model_dump(mode="json") for r in rows])
    ):
        raise ReviewRejection("targets", "Different final or revision.")

    changed = []
    fields: list[tuple[str, ...]] = []
    for old, new in zip(prior.readings, rows, strict=True):
        if new == old:
            continue
        if (
            old.unit_id not in allowed
            or new.unit_id != old.unit_id
            or new.version != old.version
            or old.deterministic
            or new.deterministic
        ):
            raise ReviewRejection("targets", "Reading outside the authorized repair.")
        names = tuple(
            a.field for a, b in zip(old.fields, new.fields, strict=True) if a != b
        )
        if not names:
            raise ReviewRejection("fields", "No revised field for this reading.")
        changed.append(new)
        fields.append(names)
    if not changed:
        raise NoReviewChange(request.slot)
    selected = replace(
        request,
        targets=tuple(r.unit_id for r in changed),
        readings=tuple(changed),
    )
    return Recheck(
        request, selected, prior.review, tuple(fields), reviewed.output_sha256
    )
