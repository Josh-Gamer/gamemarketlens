"""Candidate structured output boundary. No dispatch or access to control editions."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel, Field

from ..model_recovery import canonical_sha256 as digest
from ..strategy_agents import _prompt
from ..strategy_contract import Key, Text, fingerprint
from . import claim_review
from .claim_graph import Claim, FieldText, Frozen, Relation
from .claim_review import Decision, FieldCheck, Review, SourceCheck
from .content import ContentChanges, Row
from .core import Packet, encoded, wire
from .editions import localized_fact_fields
from .experiment_diagnostic import ReviewRejection
from .experiment_field_review import (
    KEY_ORDER,
    PROTOCOL,
    SCOPED_REVIEW,
    FieldPacket,
    bind_fields,
)
from .experiment_scoped_review import NoReviewChange, Recheck, recheck
from .experiment_segments import REVIEWS, SEGMENT_REVIEW, SegmentPacket, bind_segments
from .experiment_stream import Request, Stream

PROMPT_SHA256 = "ab59b84a2b442fb0c8f322172aecf6dc67a49ac70b970a83639182ab743a320d"


class Citation(Frozen):
    evidence: Key
    role: Literal["support", "contrary"]
    excerpt: str = Field(min_length=1)


class Grade(Frozen):
    field: Key
    meaning: Literal["kept", "changed", "missing", "unsupported"]
    attribution: Literal["accurate", "changed", "missing"]
    limits: Literal["intact", "lost", "overstated"]
    figures: Literal["exact", "changed", "missing"]


class Verdict(Frozen):
    unit_id: Key
    action: Literal["accept", "unsupported", "revise", "omit", "exclude", "duplicate"]
    relation: Relation
    explanation: Text
    checked: tuple[Citation, ...] = Field(min_length=1, max_length=24)
    fields: tuple[Grade, ...] = Field(min_length=1, max_length=7)
    counterevidence: Literal["accounted", "ignored", "none"]
    shared_objection: bool


class Judgments(Frozen):
    decisions: tuple[Verdict, ...] = Field(min_length=1, max_length=144)


class Wording(Frozen):
    unit_id: Key
    fields: tuple[FieldText, ...] = Field(min_length=1, max_length=7)


class Language(Frozen):
    items: tuple[Wording, ...] = Field(max_length=144)


def _source(c: Citation, claim: Claim, evidence: Row) -> SourceCheck:
    text: str = evidence[c.evidence]["statement"]
    start = text.find(c.excerpt)
    if (
        not c.excerpt.strip()
        or start < 0
        or text.find(c.excerpt, start + 1) >= 0
        or c.role != ("support" if c.evidence in claim.supports else "contrary")
    ):
        raise ReviewRejection(
            "citation", "Evidence span or role is not uniquely bound."
        )
    return SourceCheck(
        evidence=c.evidence,
        role=c.role,
        start=start,
        end=start + len(c.excerpt),
        span_sha256=digest(c.excerpt),
    )


def _review(req: Request, verdicts: Judgments, scope: Recheck | None = None) -> Review:
    lang = req.slot.language
    frozen = {}
    if scope:
        frozen = {v.unit_id: v for v in scope.previous.decisions}
    index = req.graph.index
    evidence = req.packet["evidence"]
    words = {r.unit_id: r.fields for r in req.readings}
    if tuple(v.unit_id for v in verdicts.decisions) != req.targets:
        raise ReviewRejection("targets", "Unexpected decision inventory.")
    decisions = []
    for i, v in enumerate(verdicts.decisions):
        claim = index[v.unit_id]
        if tuple(c.evidence for c in v.checked) != claim.refs:
            raise ReviewRejection(
                "references", "Incomplete support or contrary evidence."
            )
        grades: list[FieldCheck] = []
        reading = words.get(v.unit_id, claim.fields)
        names = scope.fields[i] if scope else tuple(f.field for f in claim.fields)
        if len(v.fields) != len(names) or len(reading) != len(claim.fields):
            raise ReviewRejection("fields", "Changed field count.")
        if tuple(g.field for g in v.fields) != names:
            raise ReviewRejection("fields", "Changed field order.")
        supplied = {g.field: g for g in v.fields}
        for j, (a, b) in enumerate(zip(claim.fields, reading, strict=True)):
            if b.field != a.field:
                raise ReviewRejection("fields", "Changed reading order.")
            if scope and a.field not in supplied:
                grades.append(frozen[v.unit_id].fields[j])
                continue
            grade = supplied[a.field]
            grades.append(
                FieldCheck(
                    **grade.model_dump(),
                    source_sha256=digest(a.text),
                    reading_sha256=digest(b.text),
                )
            )
        decisions.append(
            Decision(
                **v.model_dump(exclude={"fields", "checked"}),
                version=claim.version,
                fields=tuple(grades),
                checked=tuple(_source(c, claim, evidence) for c in v.checked),
            )
        )
    return Review(
        graph_sha256=req.graph.sha256,
        language=lang,
        material_sha256=claim_review.material(
            req.graph, lang, req.targets, req.readings
        ),
        decisions=tuple(decisions),
    )


@dataclass(frozen=True, repr=False)
class Candidate:
    request: Request
    packet: Packet
    editable: tuple[str, ...]

    @property
    def scope(self) -> Recheck | None:
        packet = self.packet
        if isinstance(packet, SegmentPacket):
            packet = packet.original
        return packet.scope if isinstance(packet, FieldPacket) else None

    def decode(self, data: Row) -> str:
        req = self.request
        if isinstance(self.packet, SegmentPacket):
            scope = self.scope
            if self.packet.selected != (scope.selected if scope else req) or (
                scope and scope.original != req
            ):
                raise ReviewRejection("targets", "Changed review request.")
        used = self.packet.validate(data)
        if self.scope is not None:
            if not isinstance(used, Judgments):
                raise ReviewRejection("targets", "Missing recheck decisions.")
            delta = _review(self.scope.selected, used, self.scope)
            return self.scope.merge(req, delta).model_dump_json()
        if isinstance(used, ContentChanges):
            return used.model_dump_json()
        if isinstance(used, Judgments):
            return _review(req, used).model_dump_json()
        if (
            not isinstance(used, Language)
            or tuple(i.unit_id for i in used.items) != self.editable
        ):
            raise ValueError("Unexpected language edit scope.")
        # A repair supplies only changed prose. The server carries every other
        # field forward from the reviewed edition. Typed facts remain server owned.
        result: Row = {r.unit_id: r.draft for r in req.readings if not r.deterministic}
        index = req.graph.index
        for item in used.items:
            fields = item.fields
            if tuple(w.field for w in fields) != tuple(
                w.field for w in index[item.unit_id].fields
            ):
                raise ValueError("Changed field inventory.")
            result[item.unit_id] = (
                fields[0].text
                if len(fields) == 1
                else {w.field: w.text for w in fields}
            )
        return encoded(result)


def candidate(stream: Stream, *, protocol: str | None = None) -> Candidate:
    segmented = protocol == SEGMENT_REVIEW
    if segmented:
        protocol = SCOPED_REVIEW
    if protocol not in (None, PROTOCOL, KEY_ORDER, SCOPED_REVIEW):
        raise ValueError("Unknown candidate field contract.")
    req = stream.request()
    if not req:
        raise ValueError("No model step for a skipped operation.")
    purpose, lang = req.slot.purpose, req.slot.language
    prompt = _prompt("experiment_candidate")
    if sha256(prompt.encode()).hexdigest() != PROMPT_SHA256:
        raise ValueError("Unknown study prompt.")
    packet = req.packet
    original = stream.packet
    parts = {k: v for k, v in original.items() if k != "edition_sha256"}
    if (
        fingerprint(parts) != req.graph.packet_sha256
        or original["edition_sha256"] != req.graph.packet_sha256
    ):
        raise ValueError("Study material changed before submission.")
    index = req.graph.index
    editable: tuple[str, ...] = ()
    payload: Row = {
        "task": purpose,
        "language": lang,
        "subject": packet["subject"],
        "targets": req.targets,
    }
    schema: type[BaseModel]
    if purpose == "content_revision":
        payload["returned"] = packet
        schema = ContentChanges
    else:
        # Select only the target evidence. Control answers and the enclosing
        # inventory, owner and authorization are never model input.
        payload["claims"] = [
            index[k].model_dump(mode="json", exclude={"version", "equivalent"})
            for k in req.targets
        ]
        payload["sources"] = {
            i: packet["evidence"][i] for k in req.targets for i in index[k].refs
        }
        payload["readings"] = [
            r.model_dump(mode="json", exclude={"version"}) for r in req.readings
        ]
        if purpose in ("language", "language_revision"):
            if lang is None:
                raise ValueError("Missing target language.")
            typed = set(localized_fact_fields(stream.original, lang))
            offers = {fact.evidence for fact in req.graph.facts if fact.store}
            typed.update(
                k
                for k in req.targets
                if index[k].classification == "observation"
                and index[k].supports[0] in offers
            )
            editable = tuple(
                k
                for k in req.targets
                if k not in typed and (purpose == "language" or k in req.allowed)
            )
            payload["editable"] = editable
            if purpose == "language_revision":
                if protocol == SCOPED_REVIEW and not editable:
                    raise NoReviewChange(req.slot)
                payload["feedback"] = [
                    {"unit_id": v.unit_id, "explanation": v.explanation}
                    for f in stream.finals
                    if f.language == lang
                    for v in f.review.decisions
                    if v.unit_id in req.allowed
                ]
            schema = Language
        else:
            schema = Judgments
    scope = None
    selected = req
    if protocol == SCOPED_REVIEW and purpose == "language_recheck":
        scope = recheck(stream, req)
        selected = scope.selected
        payload["targets"] = selected.targets
        payload["checked_spans"] = scope.checked_spans()
    output = wire(prompt, encoded(payload), schema, req.slot.node.output_cap)
    if protocol is not None and purpose in ("final_review", "language_recheck"):
        output = bind_fields(selected, output, protocol=protocol, scope=scope)
    if segmented and purpose in REVIEWS:
        output = bind_segments(selected, output)
    return Candidate(req, output, editable)
