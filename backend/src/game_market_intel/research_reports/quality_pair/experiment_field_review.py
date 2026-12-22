"""Bound grading keys for the opt-in language review protocol.

Only the wire representation of per-field grades changes. A verified
response is expanded back into the original sequence, then the same
verdict, source, attribution and semantic checks run on every unit.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from pydantic import BaseModel

from .core import Packet
from .experiment_diagnostic import ReviewRejection
from .experiment_stream import Request

PROTOCOL = "7457ce04fc2ed682c7ce64984077abdb348bf65e54b358a3dfff959ff89839e4"
_NOTE = (
    "\nFor final_review and language_recheck only, decisions must follow targets "
    "exactly. Use the fields object for that unit_id. Its keys are exactly the "
    "field values in that claim's fields array, in their listed order. Grade each "
    "once. For example, a single text field requires only the text key. Grade the "
    "reading against the matching claim field. Check credit as part of attribution. "
    "Do not add credit, metadata, evidence IDs or unit IDs as field keys. All "
    "existing review criteria still apply.\n"
)


@dataclass(frozen=True, repr=False)
class FieldPacket(Packet):
    """Reject missing, extra or reordered keys before decoding grades."""

    inventories: tuple[tuple[str, ...], ...]

    def validate(self, data: dict[str, Any]) -> BaseModel:
        decisions = data.get("decisions")
        if not isinstance(decisions, list) or len(decisions) != len(self.inventories):
            raise ReviewRejection("targets", "Missing decision inventory.")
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
        return super().validate(dict(data, decisions=expanded))


def bind_fields(request: Request, original: Packet) -> FieldPacket:
    """Group matching inventories to avoid a schema copy for every claim."""
    if request.slot.purpose not in ("final_review", "language_recheck"):
        raise ValueError("This operation has no language review.")
    grouped: dict[tuple[str, ...], list[str]] = {}
    index = request.graph.index
    for key, reading in zip(request.targets, request.readings, strict=True):
        expected = tuple(f.field for f in index[key].fields)
        if (
            reading.unit_id != key
            or reading.version != index[key].version
            or not expected
            or tuple(f.field for f in reading.fields) != expected
        ):
            raise ValueError("Mismatched language review input.")
        grouped.setdefault(expected, []).append(key)
    if not grouped or len(set(request.targets)) != len(request.targets):
        raise ValueError("Invalid language review inventory.")

    body = deepcopy(original.wire)
    body["instructions"] += _NOTE
    if sha256(body["instructions"].encode()).hexdigest() != PROTOCOL:
        raise ValueError("Unknown field review protocol.")
    fmt = body["text"]["format"]
    schema = fmt["schema"]
    fmt["name"] = schema["title"] = "FieldJudgments"
    definitions = schema["$defs"]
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
    return FieldPacket(
        body,
        original.schema,
        tuple(tuple(f.field for f in r.fields) for r in request.readings),
    )
