"""Bound grading keys for the opt-in language review protocol.

Only the wire representation of per-field grades changes. A verified
response is expanded back into the original sequence, then the same
verdict, source, attribution and semantic checks run on every unit.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from pydantic import BaseModel

from .core import Packet
from .experiment_diagnostic import ReviewRejection
from .experiment_scoped_review import Recheck
from .experiment_stream import Request

PROTOCOL = "7457ce04fc2ed682c7ce64984077abdb348bf65e54b358a3dfff959ff89839e4"
KEY_ORDER = "f392c66b37256338088f86ebb16a694ee0de8c8c5f8dfc7c6ffd956733186ab3"
_NOTE = (
    "\nFor final_review and language_recheck only, decisions must follow targets "
    "exactly. Use the fields object for that unit_id. Its keys are exactly the "
    "field values in that claim's fields array, in their listed order. Grade each "
    "once. For example, a single text field requires only the text key. Grade the "
    "reading against the matching claim field. Check credit as part of attribution. "
    "Do not add credit, metadata, evidence IDs or unit IDs as field keys. All "
    "existing review criteria still apply.\n"
)

SCOPED_REVIEW = "9d6a34bc0ce28b29250d388813fbc86fb480788507ea1166de4eed158c2262d1"
_GRADE_NOTE = (
    "Its keys must be exactly those required by the schema variant for that "
    "unit_id, in any key order. Preserve every other sequence. Check the entire "
    "claim. In language_recheck, grade only the changed fields required by that "
    "variant. All remaining fields are context only and retain their grades."
)
_SCOPE_NOTE = (
    "For final_review, review every target and copy a nonblank excerpt exactly from "
    "sources[evidence].statement, occurring exactly once. For language_recheck, "
    "return decisions only for targets, the authorized readings that actually "
    "changed. All other claims and readings are context only. In this task return "
    "only evidence and role for each checked item, without an excerpt. Use the "
    "exact excerpt and role for each target in checked_spans. Check that the "
    "revised claim is still supported by those spans in context and accounts for "
    "contrary evidence. Do not substitute another span. If support is lost, do not "
    "accept: mark unsupported or revise as appropriate. In both tasks, check "
    "dependencies and counterevidence before grading; flag any shared defect. For "
    "each target, checked must cover its supports then contradicts IDs, exactly "
    "once in listed order, with role support then contrary respectively.\n"
)


@dataclass(frozen=True, repr=False)
class FieldPacket(Packet):
    """Preserve ordered SC145 checks and normalize only named grade objects."""

    inventories: tuple[tuple[str, ...], ...]
    scope: Recheck | None = None

    def validate(self, data: dict[str, Any]) -> BaseModel:
        decisions = data.get("decisions")
        if not isinstance(decisions, list) or len(decisions) != len(self.inventories):
            raise ReviewRejection("targets", "Missing decision inventory.")
        if sha256(self.wire["instructions"].encode()).hexdigest() in (
            KEY_ORDER,
            SCOPED_REVIEW,
        ):
            decisions = self._ordered(data)["decisions"]
        expanded = []
        for item, names in zip(decisions, self.inventories, strict=True):
            fields = item.get("fields") if isinstance(item, dict) else None
            if not isinstance(fields, dict) or len(fields) != len(names):
                raise ReviewRejection("fields", "Changed field count.")
            if tuple(fields) != names:
                raise ReviewRejection("fields", "Changed field order.")
            grades = []
            for key, grade in fields.items():
                if not isinstance(grade, dict) or "field" in grade:
                    raise ReviewRejection("fields", "Unbound field grade.")
                grades.append(dict(grade, field=key))
            expanded.append(dict(item, fields=grades))
        if self.scope:
            observed = json.loads(self.wire["input"]).get("checked_spans")
            self.scope.bind_sources(expanded, observed)
        return super().validate(dict(data, decisions=expanded))

    def project_key_order(
        self, data: dict[str, Any], *, echoed_schema: object
    ) -> dict[str, Any]:
        """Diagnose a reversible key permutation after strict duplicate rejection.

        Explicit comparison only. The original parser and verdict stay in force.
        Callers must still bind the request, graph and response independently.
        """
        if (
            set(data) != {"decisions"}
            or echoed_schema != self.wire["text"]["format"]["schema"]
        ):
            raise ReviewRejection("fields", "Different review envelope.")
        try:
            self.validate(data)
        except ReviewRejection as exc:
            if exc.rule != "fields":
                raise
        else:
            raise ValueError("No field rejection to diagnose.")

        projected = self._ordered(data)
        self.validate(projected)
        return projected

    def _ordered(self, data: dict[str, Any]) -> dict[str, Any]:
        if set(data) != {"decisions"}:
            raise ReviewRejection("targets", "Changed review envelope.")
        targets = json.loads(self.wire["input"])["targets"]
        if not targets or len(set(targets)) != len(targets):
            raise ReviewRejection("targets", "Repeated review target.")
        projected = deepcopy(data)
        for item, names, target in zip(
            projected["decisions"], self.inventories, targets, strict=True
        ):
            if not isinstance(item, dict) or item.get("unit_id") != target:
                raise ReviewRejection("targets", "Changed review target.")
            fields = item.get("fields")
            if (
                not isinstance(fields, dict)
                or len(fields) != len(names)
                or fields.keys() != set(names)
            ):
                raise ReviewRejection("fields", "Different field membership.")
            item["fields"] = {name: fields[name] for name in names}
        return projected


def bind_fields(
    request: Request,
    original: Packet,
    *,
    protocol: str = PROTOCOL,
    scope: Recheck | None = None,
) -> FieldPacket:
    """Group matching inventories to avoid a schema copy for every claim."""
    if request.slot.purpose not in ("final_review", "language_recheck"):
        raise ValueError("This operation has no language review.")
    scoped = protocol == SCOPED_REVIEW and request.slot.purpose == "language_recheck"
    if scoped != (scope is not None) or (scope and scope.selected != request):
        raise ReviewRejection("fields", "Missing or unexpected field scope.")
    inventories = (
        scope.fields
        if scope
        else tuple(tuple(f.field for f in r.fields) for r in request.readings)
    )
    grouped: dict[tuple[str, ...], list[str]] = {}
    index = request.graph.index
    for key, reading, names in zip(
        request.targets, request.readings, inventories, strict=True
    ):
        expected = tuple(f.field for f in index[key].fields)
        if (
            reading.unit_id != key
            or reading.version != index[key].version
            or not names
            or names != tuple(k for k in expected if k in names)
            or tuple(f.field for f in reading.fields) != expected
        ):
            raise ValueError("Mismatched language review input.")
        grouped.setdefault(names, []).append(key)
    if not grouped or len(set(request.targets)) != len(request.targets):
        raise ValueError("Invalid language review inventory.")

    body = deepcopy(original.wire)
    note = _NOTE
    if protocol == KEY_ORDER:
        note = note.replace(
            "in their listed order.", "in any key order. Preserve every other sequence."
        )
    elif protocol == SCOPED_REVIEW:
        body["instructions"] = body["instructions"].replace(
            "Return its key, role and a verbatim contiguous excerpt of its statement "
            "that locates the check unambiguously. Use the entire statement if needed.",
            "Return its key and role. Except in language_recheck, also return an "
            "unambiguous verbatim contiguous excerpt of its statement; use the "
            "entire statement if needed.",
        )
        note = note.replace(
            "Its keys are exactly the field values in that claim's fields array, "
            "in their listed order.",
            _GRADE_NOTE,
        )
        note += _SCOPE_NOTE
    body["instructions"] += note
    if (
        protocol not in (PROTOCOL, KEY_ORDER, SCOPED_REVIEW)
        or sha256(body["instructions"].encode()).hexdigest() != protocol
    ):
        raise ValueError("Unknown field review protocol.")
    fmt = body["text"]["format"]
    schema = fmt["schema"]
    fmt["name"] = schema["title"] = "FieldJudgments"
    definitions = schema["$defs"]
    if scope:
        citation = definitions["Citation"]
        del citation["properties"]["excerpt"]
        citation["required"].remove("excerpt")
    grade = definitions["Grade"]
    del grade["properties"]["field"]
    grade["required"].remove("field")
    verdict = definitions.pop("Verdict")
    decisions = schema["properties"]["decisions"]
    decisions["minItems"] = decisions["maxItems"] = len(request.targets)
    variants = []
    for i, (keys, units) in enumerate(grouped.items()):
        name = f"Verdict{i}"
        variant = deepcopy(verdict)
        variant["title"] = name
        properties = variant["properties"]
        properties["unit_id"]["enum"] = units
        properties["fields"] = {
            "type": "object",
            "properties": {k: {"$ref": "#/$defs/Grade"} for k in keys},
            "required": list(keys),
            "additionalProperties": False,
        }
        definitions[name] = variant
        variants.append({"$ref": f"#/$defs/{name}"})
    decisions["items"] = variants[0] if len(variants) == 1 else {"anyOf": variants}
    return FieldPacket(body, original.schema, inventories, scope)
