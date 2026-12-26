"""R4 ordered paragraph choices, shared by the two voters and arbitration."""

from __future__ import annotations

import json
import re
from copy import deepcopy

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.strategy_agents import _prompt

from .content import Row
from .core import wire
from .editions import LOCALE
from .experiment_batch import charges, output_caps
from .experiment_diagnostic import PanelRejection
from .experiment_panel_compact import (
    ORDERED,
    Assessment,
    CombinedResponse,
    expand,
    project,
)
from .experiment_panel_relations import LinkedResponse


def template() -> Row:
    """The reviewed base plus a versioned recipe, never a sendable fallback."""
    prompt = _prompt("experiment_combined")
    prompt = prompt.replace(
        "Use [] when no paragraph",
        "Append ; after each selected paragraph id in one string without spaces. "
        "Use the empty string when no paragraph",
    ).replace("location array is empty", "location string is empty")
    value = wire(prompt, "", CombinedResponse, output_caps()[-1]).wire
    value.update(background=False, store=False)
    value["text"]["format"]["name"] = "OrderedResponse"
    if fingerprint(value) != ORDERED:
        raise ValueError("Changed ordered ballot contract.")
    return value


def fingerprint(value: Row) -> str:
    return digest(
        [
            "private-ordered-v4",
            value,
            charges()[-1],
            list(LOCALE.items()),
            ["left", "right"],
            "side+Entry; exact rubric count or zero; ^(?:label1;)?...$",
        ]
    )


def payload(body: str) -> Row:
    """Issue choices from this anonymous packet alone. Never put prose in a pattern."""
    base = template()
    base["input"] = project(body)
    doc = json.loads(base["input"])
    schema = base["text"]["format"]["schema"]
    assessment = schema["$defs"].pop("Assessment")
    if not doc["rubric"] or doc["language"] not in LOCALE:
        raise ValueError("Missing ordered assessment.")
    for side in ("left", "right"):
        entry = deepcopy(assessment)
        versions = doc[side]
        count = len(doc["rubric"]) if versions else 0
        for i, field in enumerate(LOCALE.values()):
            sections = versions[i]["sections"] if versions else []
            # project() creates unique ASCII labels in section and paragraph order.
            terms = (
                "(?:" + p["id"] + ";)?"
                for section in sections
                for p in section["paragraphs"]
            )
            entry["properties"][field] = {
                "type": "string",
                "pattern": "^" + "".join(terms) + "$",
            }
        schema["$defs"][side + "Entry"] = entry
        schema["properties"][side].update(
            items={"$ref": "#/$defs/" + side + "Entry"},
            minItems=count,
            maxItems=count,
        )
    return base


def _ids(raw: object) -> list[str]:
    if raw == "":
        return []
    if not isinstance(raw, str) or not raw.endswith(";"):
        raise PanelRejection("panel_location_format")
    codes = raw[:-1].split(";")
    if any(not re.fullmatch("[LR][ECT][0-9a-f]{6}[1-9][0-9]*", x) for x in codes):
        raise PanelRejection("panel_location_format")
    return codes


def decode(body: str, answer: Row) -> LinkedResponse:
    """Invert delimiters only. expand and validate still check every original id."""
    if not CombinedResponse.model_fields.keys() <= answer.keys():
        raise PanelRejection("panel_missing_field")
    result = answer.copy()
    for side in ("left", "right"):
        items = answer.get(side)
        if not isinstance(items, list):
            raise PanelRejection("panel_schema")
        entries = []
        for item in items:
            if not isinstance(item, dict):
                raise PanelRejection("panel_schema")
            if not Assessment.model_fields.keys() <= item.keys():
                raise PanelRejection("panel_missing_field")
            entry = item.copy()
            for field in LOCALE.values():
                entry[field] = _ids(item.get(field))
            entries.append(entry)
        result[side] = entries
    return expand(body, result)
