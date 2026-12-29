"""Offline BoundLocationsV2 ballots, bound to a frozen SC171 request.

The original nonce, roster and arm assignment stay private. This codec cannot
dispatch, authorize spending, seal a result or change the historical reader.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from pydantic import ValidationError

from .. import blind_wire
from ..automatic_model_lookup import _no_nonfinite, _unique_object
from ..automatic_model_recovery import ResponseLookupInvalid
from ..controlled_research import calibrated_cost_policy
from ..cost_policy import (
    LUNA_INPUT_POLICY_VERSION,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from ..model_recovery import canonical_sha256 as digest
from . import experiment_panel_blocks as blocks
from . import experiment_panel_choice as choice
from .content import Row
from .core import encoded
from .experiment_batch import charges, output_caps
from .experiment_diagnostic import PanelRejection
from .experiment_panel_compact import CHOICE, _project
from .experiment_panel_relations import LinkedResponse, validate
from .experiment_rounds import Request

VERSION = "bound-locations-v2"
_NAME = "BoundLocationsV2"
_TARGET = r"^(?:[LR][ECT][0-9a-f]{6}[1-9][0-9]*;)+$"
_PART = r"(?:[LR][ECT][0-9a-f]{6}1:[01]{1,8}(?:,[1-9][0-9]*:[01]{1,8})*)?"
_SIBLINGS = f"^{_PART}/{_PART}/(?:stable|gap|shift|uncertain)$"


def _reason() -> Row:
    return {
        "type": "string",
        "minLength": 1,
        "maxLength": 2000,
        "pattern": r"[^\s\u001c-\u001f]",
    }


def _judgment(opposed: bool) -> Row:
    options = []
    for mode in ("empty", "some", "full", "uniform"):
        grade = choice._grade("full" if mode == "uniform" else mode, opposed)
        target = (
            {"type": "string", "enum": [""]}
            if mode == "empty"
            else {"type": "string", "minLength": 1, "pattern": _TARGET}
        )
        options.append(
            choice._object(
                {
                    mode: target,
                    "siblings": {
                        "type": "string",
                        "minLength": 2,
                        "pattern": _SIBLINGS,
                    },
                    "assessment": choice._pattern(grade),
                    "reason": _reason(),
                }
            )
        )
    return {"anyOf": options}


def _schema(doc: Row) -> Row:
    kinds = {
        row["id"]: "counter" if row["contrary"] else "plain" for row in doc["rubric"]
    }

    def arm(side: str) -> Row:
        if not doc[side]:
            return {
                "type": "array",
                "minItems": 0,
                "maxItems": 0,
                "items": {"type": "string"},
            }
        return choice._object(
            {key: {"$ref": "#/$defs/" + kind} for key, kind in kinds.items()}
        )

    prefs = ["left", "right", "tie"] if doc["left"] and doc["right"] else ["tie"]
    root = choice._object(
        {
            "packet": {"type": "string", "enum": [doc["packet"]]},
            "left": arm("left"),
            "right": arm("right"),
            "preference": {"type": "string", "enum": prefs},
            "reason": _reason(),
        }
    )
    root["$defs"] = {
        kind: _judgment(kind == "counter") for kind in sorted(set(kinds.values()))
    }
    return root


def _read(text: str) -> Row:
    try:
        if type(text) is str and len(text.encode("utf-8")) <= 1048576:
            value = json.loads(
                text, object_pairs_hook=_unique_object, parse_constant=_no_nonfinite
            )
            if isinstance(value, dict):
                return value
    except (ValueError, ResponseLookupInvalid, RecursionError):
        raise PanelRejection("panel_json") from None
    raise PanelRejection("panel_json")


def _payload(ask: Request) -> Row:
    packet = ask.packet
    source = _read(packet.body)
    if (
        ask.review_protocol != CHOICE
        or ask.blocks is not True
        or ask.inline is not False
        or source.keys()
        != {"packet", "language", "subject", "rubric", "evidence", "left", "right"}
        or source["packet"] != packet.code
        or source["language"] != packet.assignment.display.language
        or not packet.units
        or tuple(row["id"] for row in source["rubric"]) != packet.units
        or not (source["left"] or source["right"])
    ):
        raise PanelRejection("panel_binding")
    for side, status in zip(("left", "right"), packet.outcomes, strict=True):
        if bool(source[side]) != (status in ("delivered", "partial")):
            raise PanelRejection("panel_binding")
    projected, _ = _project(packet.body)
    payload = blocks.template()
    payload["input"] = encoded(projected)
    payload["text"]["format"].update(name=_NAME, schema=_schema(projected))
    return payload


def _projected_input(ask: Request) -> Row:
    """Rebuild every private label from source position, independently of _project."""
    source = _read(ask.packet.body)
    prefix = ask.packet.code[:6]
    for n, criterion in enumerate(source["rubric"], 1):
        criterion["id"] = f"Q{prefix}{n}"
    for arm, side in (("left", "L"), ("right", "R")):
        for edition in source[arm]:
            lang = {"en": "E", "zh-CN": "C", "zh-TW": "T"}[edition["language"]]
            n = 0
            for section in edition["sections"]:
                for paragraph in section["paragraphs"]:
                    n += 1
                    paragraph["id"] = f"{side}{lang}{prefix}{n}"
    return source


def _price(ask: Request, operation: UUID, body: bytes) -> int:
    """Synthetic V2 only. Preserve the calibrated blind SDK limit and slot cost."""
    if type(ask.ordinal) is not int or not 1 <= ask.ordinal <= 18:
        raise PanelRejection("panel_binding")
    actual = _read(body.decode("utf-8"))
    metadata = actual.pop("metadata", None)
    projected = _projected_input(ask)
    expected = blocks.template()
    expected["input"] = encoded(projected)
    expected["text"]["format"].update(name=_NAME, schema=_schema(projected))
    if encoded(actual) != encoded(dict(sorted(expected.items()))) or metadata != {
        "gml_operation_id": str(operation),
        "gml_stage": "synthesis",
        "gml_request_sha256": digest(actual),
    }:
        raise PanelRejection("panel_binding")
    slot = 22 + ask.ordinal
    policy = calibrated_cost_policy(synthetic=True)
    cost = ResearchCostPolicy.model_validate(
        {**policy.model_dump(), "synthesis_output": output_caps()[slot]}
    )
    cost.check_execution()
    amount = cost.reserve("synthesis")
    # The 262144 policy field is the historical ASCII limit. A custom cap
    # can still tighten the complete SDK body limit, as for ChoiceResponse.
    if (
        cost.synthetic is not True
        or cost.version != LUNA_INPUT_POLICY_VERSION
        or actual["model"] != cost.model
        or actual["max_output_tokens"] != cost.synthesis_output
        or amount != charges()[slot]
        or len(body) > blind_wire.POLICY.limit
        or (cost.request_bytes != 262_144 and len(body) > cost.request_bytes)
    ):
        raise ResearchCostUnavailable()
    return amount


@dataclass(frozen=True, slots=True, repr=False)
class ReviewWire:
    """Store the exact bytes once. Rebuild from the original request on readback."""

    request: str
    operation: UUID
    version: str
    body: bytes
    commitment: str

    @classmethod
    def build(
        cls, ask: Request, operation: UUID, *, synthetic: bool = False
    ) -> ReviewWire:
        if synthetic is not True:
            raise PermissionError("Synthetic review only.")
        if not isinstance(operation, UUID) or not operation.int:
            raise PanelRejection("panel_binding")
        payload = _payload(ask)
        metadata = {
            "gml_operation_id": str(operation),
            "gml_stage": "synthesis",
            "gml_request_sha256": digest(payload),
        }
        body = blind_wire.request_body({**payload, "metadata": metadata})
        commitment = digest(
            [
                VERSION,
                blocks.FORMAT_PIN,
                ask.key,
                ask.packet.key,
                metadata,
                blind_wire.SDK_VERSION,
                sha256(body).hexdigest(),
                len(body),
                _price(ask, operation, body),
            ]
        )
        return cls(ask.key, operation, VERSION, body, commitment)

    def verify_envelope(self, ask: Request, original_envelope: Row) -> None:
        """Verify the native journal independently, without sending its payload."""
        self.check(ask, self.operation, self.body)
        native = blocks.payload(ask.packet.body)
        native["metadata"] = {
            "gml_operation_id": str(self.operation),
            "gml_stage": "synthesis",
            "gml_request_sha256": digest(native),
        }
        if (
            native["input"] != self.envelope["input"]
            or original_envelope != native
            or digest(original_envelope) != digest(native)
        ):
            raise PanelRejection("panel_binding")

    @property
    def envelope(self) -> Row:
        """Return a fresh object for an isolated SDK transport."""
        return _read(self.body.decode("utf-8"))

    def check(self, ask: Request, operation: UUID, actual: bytes) -> None:
        expected = ReviewWire.build(ask, operation, synthetic=True)
        if (
            self != expected
            or type(self.body) is not bytes
            or type(actual) is not bytes
        ):
            raise PanelRejection("panel_binding")
        blind_wire.require_body(expected.body, actual)

    def received(self, ask: Request, operation: UUID, actual: bytes) -> str:
        """Reconstruct the anonymous input from the captured SDK request itself."""
        self.check(ask, operation, actual)
        data = _read(_read(actual.decode("utf-8"))["input"])
        _, original = _project(ask.packet.body)
        for unit in data["rubric"]:
            unit["id"] = original[unit["id"]]
        for side in ("left", "right"):
            for edition in data[side]:
                for section in edition["sections"]:
                    for row in section["paragraphs"]:
                        row["id"] = original[row["id"]]
        if data != _read(ask.packet.body):
            raise PanelRejection("panel_binding")
        return encoded(data)

    def decode(
        self, ask: Request, operation: UUID, actual: bytes, answer: str
    ) -> LinkedResponse:
        self.check(ask, operation, actual)
        value = _read(answer)
        try:
            reply = blocks.decode(ask.packet.body, value)
            validate(ask.packet, reply, linked=True, detailed=True)
        except ValidationError:
            raise PanelRejection("panel_schema") from None
        return reply
