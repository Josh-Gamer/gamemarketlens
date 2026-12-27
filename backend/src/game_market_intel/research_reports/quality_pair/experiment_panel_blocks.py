"""SC171. Encode only the two sibling selections of a frozen R6 judgment.

The decoder uses the complete anonymous packet, independent of the generated
patterns. The caller still validates and seals the original LinkedResponse.
"""

from __future__ import annotations

import json
import re

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

from . import experiment_panel_choice as r6
from .content import Row
from .core import encoded
from .experiment_diagnostic import PanelRejection
from .experiment_panel_citation import _languages
from .experiment_panel_compact import CHOICE, project
from .experiment_panel_relations import LinkedResponse

FORMAT_PIN = "664e2c283337f5f777776905ffe029dc7726d4f7d90d33b0c7764416774547e8"
_FORMAT = (
    """For every mode write siblings as first/second/alignment with both
slashes. For each nonempty sibling location copy the first eight characters
of its paragraph ids (side, language, six packet characters). Append blocks
of eight bits separated by commas. Start each block with its first absolute
decimal position and a colon (1:, 9:, 17:, ...). Count all paragraphs of
that side and language across sections, including irrelevant ones. Use 1 for
included and 0 for excluded. Stop at the last 1. Thus positions 2 and 9 after
the prefix are 1:01000000,9:1. Leave the location entirely empty when none
apply. Count even unavailable positions. Never omit a relevant paragraph to
justify a stronger judgment. Target locations always use ids with semicolons."""
    " Always give alignment."
)


def fingerprint(value: Row) -> str:
    return digest(
        [
            "private-choice-blocks-v1",
            CHOICE,
            value,
            "first/second/alignment. absolute blocks of eight through last 1. "
            "V1+ in first-use order.",
        ]
    )


def template() -> Row:
    """The R6 base with the approved format instructions, still unsendable."""
    value = r6.template()
    prompt = value["instructions"].replace(
        "Copy each relevant id\nonce in reading order.",
        "Mark relevant positions once in reading order.",
    )
    prompt = prompt.replace(
        "A location string lists", "The target location string lists"
    )
    start = prompt.index("Use first or second when only one")
    end = prompt.index(" Write assessment", start)
    value["instructions"] = prompt[:start] + _FORMAT + prompt[end:]
    if fingerprint(value) != FORMAT_PIN:
        raise ValueError("Changed sibling ballot contract.")
    return value


def _marker(i: int) -> str:
    return ("," if i > 1 else "") + str(i) + ":" if i % 8 == 1 else ""


def _prefix(positions: tuple[int, ...], start: int, end: int) -> str:
    """Complete the indicated interval. Unavailable positions still consume bits."""
    parts = []
    allowed = set(positions)
    i = start
    while i <= end:
        parts.append(_marker(i))
        first = i
        selectable = i in allowed
        i += 1
        while i <= end and i % 8 != 1 and (i in allowed) == selectable:
            i += 1
        parts.append("[01]" if selectable else "0")
        if i - first > 1:
            parts.append("{" + str(i - first) + "}")
    return "".join(parts)


def _tail(positions: tuple[int, ...], start: int) -> str:
    """Split disjointly on the block containing the last selected paragraph."""
    first, last = positions[0], positions[-1]
    if len(positions) == last - first + 1 and (first - 1) // 8 == (last - 1) // 8:
        prefix = _prefix(positions, start, first - 1) + _marker(first)
        return prefix + ("1" if first == last else "[01]{0," + str(last - first) + "}1")
    mid = len(positions) // 2
    boundaries = [
        n
        for n in range(1, len(positions))
        if (positions[n] - 1) // 8 != (positions[n - 1] - 1) // 8
    ]
    split = min(boundaries, key=lambda n: abs(n - mid), default=mid)
    a, b = positions[:split], positions[split:]
    prefix = _prefix(a, start, a[-1])
    return r6._either([_tail(a, start), prefix + _tail(b, a[-1] + 1)])


def _selection(menu: Row) -> str:
    """Accept only an original R6 ordered menu of private paragraph labels."""
    ids: list[str] = re.findall(r"[LR][ECT][0-9a-f]{6}[1-9][0-9]*;", menu["pattern"])
    pattern = r6._pattern("".join("(?:" + label + ")?" for label in ids))
    if not ids or menu != {**pattern, "minLength": 1}:
        raise ValueError("Changed sibling menu.")
    tag = ids[0][:8]
    positions = tuple(int(label[8:-1]) for label in ids)
    if any(k[:8] != tag for k in ids) or tuple(sorted(set(positions))) != positions:
        raise ValueError("Inconsistent sibling menu.")
    return tag + _tail(positions, 1)


def _schema(doc: Row) -> Row:
    """Preserve mode, target, assessment and reason in original ballot order."""
    root = r6._schema(doc)
    definitions: dict[str, Row] = root.pop("$defs")
    shared: dict[str, str] = {}
    menus: dict[str, str] = {}

    def share(node: Row) -> Row:
        key = encoded(node)
        if key not in shared:
            shared[key] = "V" + str(len(shared) + 1)
        return {"$ref": "#/$defs/" + shared[key]}

    def resolve(node: Row) -> Row:
        if "$ref" not in node:
            return node
        return definitions[node["$ref"].removeprefix("#/$defs/")]

    def menu(node: Row | None) -> str:
        if node is None:
            return ""
        ref = node["$ref"]
        if ref not in menus:
            menus[ref] = _selection(resolve(node))
        return menus[ref]

    def siblings(source: Row) -> Row:
        choices = []
        for option in source.get("anyOf", [source]):
            props = option["properties"]
            a = menu(props.get("first", props.get("both_first")))
            b = menu(props.get("second"))
            alignment = props["alignment"]["pattern"][1:-1]
            choices.append(a + "/" + b + "/" + alignment)
        return r6._pattern(r6._either(choices))

    props = root["properties"]
    props["reason"] = resolve(props["reason"])
    for side in ("left", "right"):
        items = props[side].get("properties", {})
        for code, ref in items.items():
            item = resolve(ref)
            options = []
            for branch in item.get("anyOf", [item]):
                mode = branch["required"][0]
                fields = branch["properties"]
                options.append(
                    r6._object(
                        {
                            mode: share(resolve(fields[mode])),
                            "siblings": share(siblings(resolve(fields["siblings"]))),
                            "assessment": share(resolve(fields["assessment"])),
                            "reason": share(resolve(fields["reason"])),
                        }
                    )
                )
            items[code] = share(r6._options(options))
    root["$defs"] = {name: json.loads(key) for key, name in shared.items()}
    return root


def payload(body: str) -> Row:
    value = template()
    value["input"] = project(body)
    value["text"]["format"]["schema"] = _schema(json.loads(value["input"]))
    return value


def _locations(text: str, rows: list[Row], required: set[str] | None) -> str:
    """Read canonical blocks by absolute position, without using generator rules."""
    if not text:
        return ""
    if not rows or len(text) < 8:
        raise PanelRejection("panel_location_unknown")
    tag = rows[0]["id"][:8]
    if text[0] != tag[0]:
        raise PanelRejection("panel_location_side")
    if text[1] != tag[1]:
        raise PanelRejection("panel_location_language")
    if text[:8] != tag:
        raise PanelRejection("panel_binding")
    if not text.endswith("1"):
        raise PanelRejection("panel_location_format")
    selected = []
    blocks = text[8:].split(",")
    for number, block in enumerate(blocks):
        first = 8 * number
        key, colon, bits = block.partition(":")
        if not colon or key != str(first + 1):
            raise PanelRejection("panel_location_order")
        if not 1 <= len(bits) <= 8 or (number + 1 < len(blocks) and len(bits) != 8):
            raise PanelRejection("panel_location_format")
        if first + len(bits) > len(rows):
            raise PanelRejection("panel_location_unknown")
        for offset, bit in enumerate(bits):
            if bit not in "01":
                raise PanelRejection("panel_location_format")
            if bit == "1":
                row = rows[first + offset]
                if required is not None and required.isdisjoint(row["supporting"]):
                    raise PanelRejection("panel_citation_sibling")
                selected.append(row["id"] + ";")
    return "".join(selected)


def _restore(item: Row, unit: Row, first: list[Row], second: list[Row]) -> Row:
    if not isinstance(item, dict) or "siblings" not in item:
        raise PanelRejection("panel_missing_field")
    packed = item["siblings"]
    if not isinstance(packed, str) or packed.count("/") != 2:
        raise PanelRejection("panel_siblings")
    x, y, alignment = packed.split("/")
    uniform = "uniform" in item
    support = set(unit["supporting"]) if uniform else None
    a = _locations(x, first, support)
    b = _locations(y, second, support)
    if uniform:
        if alignment != "stable":
            raise PanelRejection("panel_mode")
        if not a or not b:
            raise PanelRejection("panel_alignment_stable_gap")
    restored = {}
    if a:
        restored["both_first" if b else "first"] = a
    if b:
        restored["second"] = b
    restored["alignment"] = alignment
    return {**item, "siblings": restored}


def decode(body: str, answer: Row) -> LinkedResponse:
    """Invert the two explicit selections only, then use the original R6 reader."""
    doc = json.loads(project(body))
    if not isinstance(answer, dict) or answer.get("packet") != doc["packet"]:
        raise PanelRejection("panel_binding")
    _, first, second = _languages(doc)
    result = answer.copy()
    for side in ("left", "right"):
        if side not in answer:
            raise PanelRejection("panel_missing_field")
        if not doc[side]:
            if answer[side] != []:
                raise PanelRejection("panel_empty_side")
            continue
        entries = answer[side]
        keys = [unit["id"] for unit in doc["rubric"]]
        if not isinstance(entries, dict) or entries.keys() != set(keys):
            raise PanelRejection("panel_binding")
        if list(entries) != keys:
            raise PanelRejection("panel_criterion_order")
        texts = {
            v["language"]: [p for s in v["sections"] for p in s["paragraphs"]]
            for v in doc[side]
        }
        result[side] = {
            unit["id"]: _restore(entries[unit["id"]], unit, texts[first], texts[second])
            for unit in doc["rubric"]
        }
    return r6.decode(body, result)
