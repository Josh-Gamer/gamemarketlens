"""R6 B. Encode admissible judgments, never select evidence or assign a grade."""

from __future__ import annotations

import json
from collections import Counter
from itertools import product
from typing import Any, get_args

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

from . import experiment_panel_citation, experiment_panel_ordered
from .content import Row
from .experiment_batch import charges
from .experiment_diagnostic import PanelRejection
from .experiment_panel_compact import CHOICE, CITATION, project
from .experiment_panel_relations import Link, LinkedResponse
from .experiment_scoring import Error

_ERRORS = get_args(Error.__value__)
_FORMAT = (
    "once in reading order. Decide which passages are relevant before classifying"
    """
support. Keep relevant counterexamples, limitations, unsupported assertions
and language differences. Never omit a passage to fit a higher grade.

Key each judgment by its rubric id. A location string lists the paragraph
ids in order, each followed by ; without spaces. Use exactly one target key.
Use empty with the empty string only for an absent target. Use some for
partial, unsupported or uncertain support. For complete support use uniform
if alignment is stable and full otherwise. Each nonempty selection must
include all relevant passages, even when that rules out complete support.
In siblings the two other languages follow en, zh-CN, zh-TW excluding the
target. Use first or second when only one has passages, both_first and
second when both do, and omit both location keys when neither does.
Always give alignment. Write assessment as
support/limits/opposition/points/retained/errors
with all five slashes, no spaces and lowercase true or false. End each
applicable error name with ; in this order, leaving the suffix empty
when no errors apply.
"""
)


def _base() -> Row:
    value = experiment_panel_ordered.template()
    start, _, tail = value["instructions"].partition("once in reading order.")
    _, marker, end = tail.partition("Assess support in the requested language.")
    if not marker:
        raise ValueError("Changed choice instructions.")
    value["instructions"] = (
        start.replace("copying its id into code", "using its id as the key")
        + _FORMAT
        + ", ".join(_ERRORS)
        + "\n\n"
        + marker
        + end.replace("empty\nerror list", "empty\nerror suffix")
    )
    form = value["text"]["format"]
    form["name"] = "ChoiceResponse"
    del form["schema"]
    return value


def fingerprint(value: Row) -> str:
    return digest(
        [
            "private-choice-v6",
            CITATION,
            value,
            charges()[-1],
            [_grade(m, o) for m in ("empty", "some", "full") for o in (False, True)],
            "ordered Q. target empty|some|full|uniform. sibling masks 00,01,10,11. "
            "complete requires target matches, uniform also checks siblings.",
        ]
    )


def template() -> Row:
    """The unsendable base. Bind the expanded schema in each request."""
    value = _base()
    if fingerprint(value) != CHOICE:
        raise ValueError("Changed choice ballot contract.")
    return value


def _either(options: list[str]) -> str:
    return options[0] if len(options) == 1 else "(?:" + "|".join(options) + ")"


def _grade(mode: str, opposed: bool) -> str:
    def errors(missed: bool) -> str:
        return "".join(
            "(?:" + key + ";)?"
            if key != "missed_counterevidence"
            else (key + ";" if missed else "")
            for key in _ERRORS
        )

    if mode == "empty":
        opposition = "uncertain" if opposed else "none"
        return "absent/uncertain/" + opposition + "/0/false/" + errors(False)
    all_support = "(?:partial|unsupported|uncertain)"
    positive = "(?:partial|uncertain)"
    high = "uncertain"
    if mode == "full":
        all_support = positive = high = "complete"
    limits = "/(?:kept|lost|uncertain)/"
    good = "(?:addressed_minor|addressed_material|uncertain)" if opposed else "none"
    ordinary = (
        "(?:addressed_minor|addressed_material|missed_minor|uncertain)"
        if opposed
        else "none"
    )
    cases = [all_support + limits + ordinary + "/0/false/" + errors(False)]
    if opposed:
        cases.append(all_support + limits + "missed_material/0/false/" + errors(True))
    cases.append(positive + limits + ordinary + "/1/(?:true|false)/")
    cases.append(high + "/(?:kept|uncertain)/" + good + "/2/(?:true|false)/")
    return _either(cases)


def _object(fields: Row) -> Row:
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def _pattern(value: str) -> Row:
    return {"type": "string", "pattern": "^" + value + "$"}


def _options(values: list[Row]) -> Row:
    return {"anyOf": values} if len(values) > 1 else values[0]


def _siblings(a: Row | None, b: Row | None, mode: str) -> Row:
    choices = []
    for first, second in product((0, 1), repeat=2):
        if (first and not a) or (second and not b):
            continue
        n = first + second + (mode != "empty")
        if mode == "uniform":
            if n != 3:
                continue
            allowed = ["stable"]
        elif n < 2:
            allowed = ["gap"]
        elif n == 2:
            allowed = ["gap", "shift", "uncertain"]
        else:
            allowed = ["shift", "uncertain"]
            if mode == "some":
                allowed.append("stable")
        fields: Row = {}
        if first:
            fields["both_first" if second else "first"] = a
        if second:
            fields["second"] = b
        fields["alignment"] = _pattern(_either(allowed))
        choices.append(_object(fields))
    return _options(choices)


def _schema(doc: Row) -> Row:
    languages = experiment_panel_citation._languages(doc)
    definitions: Row = {}
    names: dict[str, str] = {}

    def ref(node: Row) -> Row:
        key = json.dumps(node)
        if key not in names:
            name = "M" + str(len(definitions) + 1)
            names[key] = name
            definitions[name] = node
        return {"$ref": "#/$defs/" + names[key]}

    reason = ref(
        {
            "type": "string",
            "minLength": 1,
            "maxLength": 2000,
            "pattern": r"[^\s\u001c-\u001f]",
        }
    )

    def side(arm: str) -> Row:
        if not doc[arm]:
            return {
                "type": "array",
                "minItems": 0,
                "maxItems": 0,
                "items": {"type": "string"},
            }
        versions = {
            v["language"]: [p for s in v["sections"] for p in s["paragraphs"]]
            for v in doc[arm]
        }

        def menu(index: int, unit: Row | None = None) -> Row | None:
            labels = [
                p["id"]
                for p in versions[languages[index]]
                if unit is None or set(p["supporting"]).intersection(unit["supporting"])
            ]
            if not labels:
                return None
            pattern = "".join("(?:" + label + ";)?" for label in labels)
            return ref({**_pattern(pattern), "minLength": 1})

        target, a, b = (menu(i) for i in range(3))
        items: Row = {}
        for unit in doc["rubric"]:
            choices = []
            t, x, y = (
                (menu(i, unit) for i in range(3)) if target else (None, None, None)
            )
            location: Row | None
            for mode in ("empty", "some", "full", "uniform"):
                if mode == "empty":
                    location = ref(_pattern(""))
                elif mode == "some":
                    location = target
                else:
                    location = t
                uniform = mode == "uniform"
                if not location or (uniform and not (x and y)):
                    continue
                siblings = _siblings(x, y, mode) if uniform else _siblings(a, b, mode)
                grade = _grade("full" if uniform else mode, bool(unit["contrary"]))
                choices.append(
                    _object(
                        {
                            mode: location,
                            "siblings": ref(siblings),
                            "assessment": ref(_pattern(grade)),
                            "reason": reason,
                        }
                    )
                )
            items[unit["id"]] = (
                ref(_options(choices)) if len(choices) > 1 else choices[0]
            )
        return _object(items)

    preferences = ["left", "right", "tie"] if doc["left"] and doc["right"] else ["tie"]
    root = _object(
        {
            "packet": {"type": "string", "enum": [doc["packet"]]},
            "left": side("left"),
            "right": side("right"),
            "preference": {"type": "string", "enum": preferences},
            "reason": reason,
        }
    )
    return {**root, "$defs": definitions}


def _inline(schema: Row) -> Row:
    """Lower the R6 wire depth without changing a single ordered choice."""
    definitions: Row = schema["$defs"]

    def name(node: Row) -> str:
        ref = node["$ref"]
        if (
            len(node) != 1
            or not isinstance(ref, str)
            or not ref.startswith("#/$defs/")
            or ref[8:] not in definitions
        ):
            raise ValueError("Invalid ballot reference.")
        return ref[8:]

    root = {k: v for k, v in schema.items() if k != "$defs"}
    properties = root["properties"] = dict(root["properties"])
    for arm in ("left", "right"):
        side = properties[arm]
        if "properties" not in side:
            continue
        items = dict(side["properties"])
        for code, item in items.items():
            if "$ref" in item:
                choice = definitions[name(item)]
                if choice.keys() != {"anyOf"}:
                    raise ValueError("Missing ballot alternatives.")
                items[code] = choice
        properties[arm] = {**side, "properties": items}

    # Count direct uses in the reachable graph. A shared definition's own
    # references occur once in the wire, even if many fields point to it.
    uses: Counter[str] = Counter()

    def count(node: object) -> None:
        if isinstance(node, dict):
            if "$ref" in node:
                key = name(node)
                uses[key] += 1
                if uses[key] == 1:
                    count(definitions[key])
            else:
                for child in node.values():
                    count(child)
        elif isinstance(node, list):
            for child in node:
                count(child)

    def emit(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                key = name(node)
                return emit(definitions[key]) if uses[key] == 1 else node
            return {k: emit(v) for k, v in node.items()}
        if isinstance(node, list):
            return [emit(v) for v in node]
        return node

    count(root)
    kept = {k: emit(v) for k, v in definitions.items() if uses[k] > 1}
    return {**emit(root), "$defs": kept}


def payload(body: str, *, inline: bool = False) -> Row:
    if type(inline) is not bool:
        raise ValueError("Invalid ballot representation.")
    base = template()
    base["input"] = project(body)
    schema = _schema(json.loads(base["input"]))
    base["text"]["format"]["schema"] = _inline(schema) if inline else schema
    return base


def _locations(node: object) -> tuple[str, str, str]:
    if not isinstance(node, dict):
        raise PanelRejection("panel_siblings")
    if "alignment" not in node:
        raise PanelRejection("panel_missing_field")
    first = node.get("first", node.get("both_first", ""))
    second = node.get("second", "")
    if not isinstance(first, str) or not isinstance(second, str):
        raise PanelRejection("panel_location_format")
    fields: list[str] = []
    if first:
        fields.append("both_first" if second else "first")
    if second:
        fields.append("second")
    fields.append("alignment")
    if list(node) != fields or not isinstance(node["alignment"], str):
        raise PanelRejection("panel_siblings")
    return first, second, node["alignment"]


def _unpack(code: str, item: object) -> Row:
    """Parse explicit values only. Never grade using the generation patterns."""
    if not isinstance(item, dict):
        raise PanelRejection("panel_schema")
    if not {"siblings", "assessment", "reason"} <= item.keys() or len(item) < 4:
        raise PanelRejection("panel_missing_field")
    if len(item) != 4:
        raise PanelRejection("panel_schema")
    mode, *fields = item
    if fields != ["siblings", "assessment", "reason"]:
        raise PanelRejection("panel_schema")
    target = item[mode]
    if not isinstance(target, str):
        raise PanelRejection("panel_location_format")
    first, second, alignment = _locations(item["siblings"])
    packed = item["assessment"]
    if not isinstance(packed, str) or packed.count("/") != 5:
        raise PanelRejection("panel_assessment")
    support, limits, opposition, points, retained, suffix = packed.split("/")
    # Check the frozen reader's vocabulary before assigning a content failure.
    if (
        support not in get_args(Link.model_fields["support"].annotation)
        or limits not in get_args(Link.model_fields["limits"].annotation)
        or opposition not in get_args(Link.model_fields["opposition"].annotation)
        or alignment not in get_args(Link.model_fields["alignment"].annotation)
        or points not in ("0", "1", "2")
        or retained not in ("true", "false")
    ):
        raise PanelRejection("panel_assessment")
    errors = suffix[:-1].split(";") if suffix else []
    if (suffix and not suffix.endswith(";")) or errors != [
        key for key in _ERRORS if key in errors
    ]:
        raise PanelRejection("panel_errors")
    if mode not in ("empty", "some", "full", "uniform"):
        raise PanelRejection("panel_mode")
    if (support == "absent") == bool(target):
        # A malformed location cannot establish that a paragraph was chosen.
        for raw in (target, first, second):
            experiment_panel_ordered._ids(raw)
        raise PanelRejection(
            "panel_presence_selected_absent"
            if target
            else "panel_presence_missing_present"
        )
    if (
        (mode == "empty") != (support == "absent")
        or (mode == "uniform") != (support == "complete" and alignment == "stable")
        or (mode == "full") != (support == "complete" and alignment != "stable")
    ):
        raise PanelRejection("panel_mode")
    return {
        "relation": code + ":" + "/".join((target, first, second, support, alignment)),
        "limits": limits,
        "opposition": opposition,
        "points": int(points),
        "retained": retained == "true",
        "errors": errors,
        "reason": item["reason"],
    }


def decode(body: str, answer: Row) -> LinkedResponse:
    """Invert only R6 representation. Keep original packet, order and checks."""
    data = json.loads(project(body))
    required = ["packet", "left", "right", "preference", "reason"]
    if not set(required) <= answer.keys():
        raise PanelRejection("panel_missing_field")
    if list(answer) != required:
        raise PanelRejection("panel_schema")
    if not isinstance(answer["reason"], str) or not answer["reason"].strip():
        raise PanelRejection("panel_schema")
    if answer["packet"] != data["packet"]:
        raise PanelRejection("panel_binding")
    result = answer.copy()
    for arm in ("left", "right"):
        entries = answer[arm]
        if not data[arm]:
            if entries != []:
                raise PanelRejection("panel_empty_side")
            if answer["preference"] != "tie":
                raise PanelRejection("panel_binding")
            continue
        expected = [unit["id"] for unit in data["rubric"]]
        if not isinstance(entries, dict) or entries.keys() != set(expected):
            raise PanelRejection("panel_binding")
        if list(entries) != expected:
            raise PanelRejection("panel_criterion_order")
        result[arm] = [_unpack(key, value) for key, value in entries.items()]
    return experiment_panel_citation.decode(body, result)
