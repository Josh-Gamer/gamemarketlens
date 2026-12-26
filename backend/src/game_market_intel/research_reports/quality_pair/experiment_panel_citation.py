"""R5 choices bind support to the rule for each selected paragraph.

Select locations before expressing support. The final judgments still require
the independent checks on the original packet and unmodified linked response.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from copy import deepcopy

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

from ..report_language import ReportLanguage
from . import experiment_panel_ordered
from .content import Row
from .editions import LOCALE
from .experiment_batch import charges
from .experiment_diagnostic import PanelRejection
from .experiment_panel_compact import CITATION, ORDERED, Assessment, project
from .experiment_panel_relations import LinkedResponse

_PACKED = {"code", *LOCALE.values(), "support", "alignment"}
_FIELDS = ("relation", *(k for k in Assessment.model_fields if k not in _PACKED))


def template() -> Row:
    value = experiment_panel_ordered.template()
    value["text"]["format"]["name"] = "CitationResponse"
    value["instructions"] = (
        value["instructions"]
        .replace("copying its id into code", "starting relation with its rubric id")
        .replace(
            "English (en) goes in en, Simplified Chinese (zh-CN)\n"
            "in zh_cn, Traditional Chinese (zh-TW) in zh_tw.",
            "Write relation in the exact form\n"
            "code:target/other1/other2/support/alignment without spaces.\n"
            "Use the rubric id as code. The first location string is always "
            "the requested language.\n"
            "The other two follow packet order (en, zh-CN, zh-TW) excluding "
            "the requested language.\n"
            "Include all four / separators even for empty location strings.",
        )
    )
    if fingerprint(value) != CITATION:
        raise ValueError("Changed citation ballot contract.")
    return value


def fingerprint(value: Row) -> str:
    return digest(
        [
            "private-citation-v5",
            value,
            charges()[-1],
            list(LOCALE.items()),
            ["left", "right"],
            "code:target/other1/other2/support/alignment; complete checks target, "
            "stable includes siblings",
            ORDERED,
        ]
    )


def _languages(doc: Row) -> tuple[ReportLanguage, ...]:
    target = doc["language"]
    if not doc["rubric"] or target not in LOCALE:
        raise ValueError("Missing citation assessment.")
    return (target, *(lang for lang in LOCALE if lang != target))


def _either(options: Iterable[str]) -> str:
    return "(?:" + "|".join(options) + ")"


def _pattern(doc: Row, side: str) -> str:
    # project() supplies unique ASCII tokens in reading order. Evidence and
    # paragraph text never enter the expression, including on an empty side.
    languages = _languages(doc)
    versions = {
        version["language"]: [
            p for section in version["sections"] for p in section["paragraphs"]
        ]
        for version in doc[side]
    }
    units = doc["rubric"]

    def menu(index: int, unit: Row | None = None) -> str:
        allowed = None if unit is None else set(unit["supporting"])
        return "".join(
            "(?:" + p["id"] + ";)?"
            for p in versions.get(languages[index], ())
            if allowed is None or allowed.intersection(p["supporting"])
        )

    # Non-complete assessments can reference any relevant paragraphs.
    free = (
        _either(u["id"] for u in units)
        + ":"
        + "/".join(menu(i) for i in range(3))
        + "/(?:partial|unsupported|absent|uncertain)/(?:stable|shift|gap|uncertain)"
    )
    # For complete support, only stable alignment checks sibling references.
    target = (
        _either(u["id"] + ":" + menu(0, u) for u in units)
        + "/"
        + menu(1)
        + "/"
        + menu(2)
        + "/complete/(?:shift|gap|uncertain)"
    )
    stable = (
        _either(u["id"] + ":" + "/".join(menu(i, u) for i in range(3)) for u in units)
        + "/complete/stable"
    )
    return "^" + _either((free, target, stable)) + "$"


def payload(body: str) -> Row:
    """Build the exact schema from a single anonymous packet."""
    base = template()
    base["input"] = project(body)
    doc = json.loads(base["input"])
    schema = base["text"]["format"]["schema"]
    assessment = schema["$defs"].pop("Assessment")
    for side in ("left", "right"):
        entry = deepcopy(assessment)
        props = entry["properties"]
        entry["properties"] = {
            "relation": {"type": "string", "pattern": _pattern(doc, side)},
            **{key: props[key] for key in _FIELDS[1:]},
        }
        entry["required"] = list(_FIELDS)
        schema["$defs"][side + "Entry"] = entry
        count = len(doc["rubric"]) if doc[side] else 0
        schema["properties"][side].update(
            items={"$ref": "#/$defs/" + side + "Entry"},
            minItems=count,
            maxItems=count,
        )
    return base


def _unpack(item: object, fields: tuple[str, ...]) -> Row:
    if not isinstance(item, dict):
        raise PanelRejection("panel_schema")
    if not set(_FIELDS) <= item.keys():
        raise PanelRejection("panel_missing_field")
    if len(item) != len(_FIELDS):
        # Never overwrite or silently discard a second version of a field.
        raise PanelRejection("panel_schema")
    entry = item.copy()
    raw = entry.pop("relation")
    if not isinstance(raw, str) or raw.count(":") != 1:
        raise PanelRejection("panel_location_format")
    code, rest = raw.split(":")
    if "/" in code or rest.count("/") != 4:
        raise PanelRejection("panel_location_format")
    entry["code"] = code
    entry.update(zip((*fields, "support", "alignment"), rest.split("/"), strict=True))
    return entry


def decode(body: str, answer: Row) -> LinkedResponse:
    """Invert only delimiters. Do not use the generation regex to grade itself."""
    fields = tuple(LOCALE[lang] for lang in _languages(json.loads(body)))
    result = answer.copy()
    for side in ("left", "right"):
        if side not in answer:
            raise PanelRejection("panel_missing_field")
        if not isinstance(answer[side], list):
            raise PanelRejection("panel_schema")
        result[side] = [_unpack(item, fields) for item in answer[side]]
    return experiment_panel_ordered.decode(body, result)
