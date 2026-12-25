"""Opt-in review of complete frozen statements by claim-specific segment ID."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256

from pydantic import BaseModel

from ..model_recovery import canonical_sha256 as digest
from ..strategy_agents import _prompt
from .content import Row
from .core import Packet, encoded
from .experiment_diagnostic import ReviewRejection
from .experiment_field_review import FieldPacket
from .experiment_stream import Request

SEGMENT_REVIEW = "33e77ed578ce9bfbfb8f50143bd620ff1f1b1dfd42efc265d09f2b8e65e6e1a5"
REVIEWS = frozenset(
    {
        "content_review",
        "content_recheck",
        "final_review",
        "language_recheck",
        "adjudication",
    }
)


def _context(request: Request, original: Packet, payload: Row) -> None:
    """Bind the complete authorized context as well as the selected edits."""
    source = request
    if isinstance(original, FieldPacket) and original.scope:
        if request != original.scope.selected:
            raise ReviewRejection("targets")
        source = original.scope.original
    index = source.graph.index
    expected = dict(
        task=source.slot.purpose,
        language=source.slot.language,
        subject=source.packet["subject"],
        targets=request.targets,
        claims=[
            index[k].model_dump(mode="json", exclude={"version", "equivalent"})
            for k in source.targets
        ],
        sources={
            i: source.packet["evidence"][i]
            for k in source.targets
            for i in index[k].refs
        },
        readings=[
            row.model_dump(mode="json", exclude={"version"}) for row in source.readings
        ],
    )
    if digest(payload) != digest(expected):
        raise ReviewRejection("targets", "Different source or reading context.")


def _shape(schema: Row, groups: list[Row]) -> None:
    """Constrain each target to its own count, identities and grading schema."""
    defs = schema["$defs"]
    del defs["Citation"]
    decisions = schema["properties"]["decisions"]
    decisions["minItems"] = decisions["maxItems"] = len(groups)
    variants = {}
    for name in tuple(defs):
        if not name.startswith("Verdict"):
            continue
        source = defs.pop(name)
        props = source["properties"]
        for key in sorted(props.keys() - {"unit_id", "checked"}):
            ref = f"{name}_{key}"
            defs[ref] = props[key]
            props[key] = {"$ref": f"#/$defs/{ref}"}
        for unit in props["unit_id"].get("enum", [g["unit_id"] for g in groups]):
            if unit in variants:
                raise ReviewRejection("targets")
            variants[unit] = source
    options = []
    for group in groups:
        key = group["unit_id"]
        variant = deepcopy(variants.pop(key))
        props = variant["properties"]
        props["unit_id"]["enum"] = [key]
        ids = [s["id"] for s in group["checks"]]
        props["checked"] = {
            "type": "array",
            "minItems": len(ids),
            "maxItems": len(ids),
            "items": {"type": "string", "enum": ids},
        }
        options.append(variant)
    if variants:
        raise ReviewRejection("targets")
    decisions["items"] = options[0] if len(options) == 1 else {"anyOf": options}


def _segments(request: Request, payload: Row) -> list[Row]:
    """One complete statement is one unambiguous span, even for repeated text."""
    index = request.graph.index
    records = {f.evidence: f.record_sha256 for f in request.graph.facts}
    expected = request.packet["evidence"]
    basis = digest([payload["task"], payload["language"], payload["readings"]])
    seen: set[str] = set()
    groups = []
    if (
        not request.targets
        or len(set(request.targets)) != len(request.targets)
        or payload["targets"] != list(request.targets)
        or payload["task"] != request.slot.purpose
        or payload["language"] != request.slot.language
    ):
        raise ReviewRejection("targets")
    for key in request.targets:
        claim = index[key]
        checks = []
        for ordinal, source in enumerate(claim.refs):
            record = expected[source]
            statement = record["statement"]
            if (
                not isinstance(statement, str)
                or not statement.strip()
                or digest(record) != records[source]
                or payload["sources"].get(source) != record
            ):
                raise ReviewRejection("citation")
            role = "support" if source in claim.supports else "contrary"
            # IDs are local labels only. Full digests and the ordered assignment
            # are verified independently. Never resolve a colliding label.
            pin = [basis, key, claim.version, ordinal, source, records[source], role]
            label = "s" + digest(pin)[:10]
            if label in seen:
                raise ReviewRejection("references")
            seen.add(label)
            checks.append(dict(id=label, evidence=source, role=role))
        groups.append(dict(unit_id=key, checks=checks))
    return groups


@dataclass(frozen=True, repr=False)
class SegmentPacket(Packet):
    original: Packet
    selected: Request
    seal: str

    def validate(self, data: Row) -> BaseModel:
        if self.seal != digest([self.fingerprint, self.original.fingerprint]):
            raise ReviewRejection("citation")
        payload = json.loads(self.wire["input"])
        groups = _segments(self.selected, payload)
        if groups != payload["segments"]:
            raise ReviewRejection("references")
        votes = data.get("decisions")
        if (
            set(data) != {"decisions"}
            or not isinstance(votes, list)
            or len(votes) != len(groups)
        ):
            raise ReviewRejection("targets")
        result = []
        for group, vote in zip(groups, votes, strict=True):
            if not isinstance(vote, dict) or vote.get("unit_id") != group["unit_id"]:
                raise ReviewRejection("targets")
            if vote.get("checked") != [s["id"] for s in group["checks"]]:
                raise ReviewRejection("references")
            checks = []
            for segment in group["checks"]:
                key = segment["evidence"]
                citation = dict(evidence=key, role=segment["role"])
                # The scoped parser independently restores the pinned excerpt.
                if self.selected.slot.purpose != "language_recheck":
                    citation["excerpt"] = payload["sources"][key]["statement"]
                checks.append(citation)
            result.append(dict(vote, checked=checks))
        return self.original.validate(dict(decisions=result))


def bind_segments(request: Request, original: Packet) -> SegmentPacket:
    """Keep all semantic fields, the independent verdict and the original parser."""
    prompt = _prompt("experiment_segment_review")
    if (
        request.slot.purpose not in REVIEWS
        or sha256(prompt.encode()).hexdigest() != SEGMENT_REVIEW
    ):
        raise ValueError("Different segment review contract.")
    body = deepcopy(original.wire)
    body["instructions"] = prompt
    payload = json.loads(body["input"])
    groups = _segments(request, payload)
    if request.slot.purpose == "language_recheck":
        if not isinstance(original, FieldPacket) or not original.scope:
            raise ReviewRejection("targets")
        spans = original.scope.checked_spans()
        if spans != payload.pop("checked_spans"):
            raise ReviewRejection("citation")
        for group in spans:
            for span in group["checks"]:
                if span["excerpt"] != payload["sources"][span["evidence"]]["statement"]:
                    raise ReviewRejection("citation")
    _context(request, original, payload)
    payload["segments"] = groups
    body["input"] = encoded(payload)
    fmt = body["text"]["format"]
    schema = fmt["schema"]
    fmt["name"] = schema["title"] = "SegmentJudgments"
    _shape(schema, groups)
    return SegmentPacket(
        body,
        original.schema,
        original,
        request,
        digest([digest(body), original.fingerprint]),
    )
