"""Compare the candidate against the frozen R6 ballot, before any charge."""

from __future__ import annotations

import json
from functools import cache
from itertools import groupby

from game_market_intel.research_reports.quality_pair.content import Row


def _run(start: int, end: int, allowed: frozenset[int]) -> str:
    """Encode forced zeros and free choices, splitting runs at absolute markers."""
    terms = []
    for group, values in groupby(range(start, end), lambda i: (i - 1) // 8):
        first = 8 * group + 1
        if first >= start:
            terms.append(("," if group else "") + str(first) + ":")
        for usable, span in groupby(values, allowed.__contains__):
            width = len(tuple(span))
            symbol = "[01]" if usable else "0"
            terms.append(symbol + (f"{{{width}}}" if width > 1 else ""))
    return "".join(terms)


def _pattern(positions: tuple[int, ...]) -> str:
    """Reconstruct a menu from the source ordinal domain, without the encoder."""
    allowed = frozenset(positions)

    def interval(lo: int, hi: int) -> str:
        first, last = positions[lo], positions[hi - 1]
        start = 1 if not lo else positions[lo - 1] + 1
        edges = [
            i
            for i in range(lo + 1, hi)
            if (positions[i - 1] - 1) // 8 != (positions[i] - 1) // 8
        ]
        if not edges and last - first == hi - lo - 1:
            span = _run(start, first, allowed)
            if first % 8 == 1:
                span += ("," if first > 1 else "") + str(first) + ":"
            suffix = "1" if first == last else f"[01]{{0,{last - first}}}1"
            return span + suffix
        center = (lo + hi) // 2
        mid = min(edges, key=lambda edge: abs(edge - center), default=center)
        fixed = _run(start, positions[mid - 1] + 1, allowed)
        return "(?:" + interval(lo, mid) + "|" + fixed + interval(mid, hi) + ")"

    return interval(0, len(positions))


def canonical_references(schema: Row) -> bool:
    """Check first-use numbering before expansion erases the reference names.

    The shape check has already resolved every reference. PostgreSQL assigns
    names to each mode's fields first, then to the complete criterion.
    """
    definitions = schema.get("$defs", {})
    if not definitions or any("$ref" in node for node in definitions.values()):
        return False
    seen: set[str] = set()
    values: set[str] = set()

    def visit(name: str) -> bool:
        if name in seen:
            return True
        key = json.dumps(definitions[name], sort_keys=True)
        if name != f"V{len(seen) + 1}" or key in values:
            return False
        seen.add(name)
        values.add(key)
        return True

    props = schema["properties"]
    if not {"left", "right"} <= props.keys() or any(
        "$ref" in node for node in props.values()
    ):
        return False
    for side in ("left", "right"):
        for item in props[side].get("properties", {}).values():
            if "$ref" not in item:
                return False
            name = item["$ref"][8:]
            if name in seen:
                continue
            row = definitions[name]
            for branch in row.get("anyOf", [row]):
                if "properties" not in branch:
                    return False
                for field in branch["properties"].values():
                    if "$ref" not in field or not visit(field["$ref"][8:]):
                        return False
            if not visit(name):
                return False
    return list(definitions) == [f"V{i + 1}" for i in range(len(seen))]


def equivalent(doc: Row, baseline: str, candidate: str) -> bool:
    """Both arguments are fully expanded ordered schemas, never model replies."""
    if len(candidate) >= len(baseline) or candidate.count('"anyOf":') >= baseline.count(
        '"anyOf":'
    ):
        return False
    tree = json.loads(baseline)
    languages = [lang for lang in ("en", "zh-CN", "zh-TW") if lang != doc["language"]]
    units = {u["id"]: frozenset(u["supporting"]) for u in doc["rubric"]}
    mask = cache(_pattern)
    for side in ("left", "right"):
        if not doc[side]:
            continue
        paragraphs = {
            ed["language"]: [p for sec in ed["sections"] for p in sec["paragraphs"]]
            for ed in doc[side]
        }
        rows = tree["properties"][side]["properties"]
        if list(rows) != list(units):
            return False
        for code, row in rows.items():
            for branch in row.get("anyOf", [row]):
                mode = branch["required"][0]
                props = branch["properties"]
                siblings = props["siblings"]
                variants = []
                for selection in siblings.get("anyOf", [siblings]):
                    pairs = selection["properties"]
                    parts: list[str] = []
                    for lang, name in zip(languages, ("first", "second"), strict=True):
                        if name == "first" and "both_first" in pairs:
                            name = "both_first"
                        if name not in pairs:
                            parts.append("")
                            continue
                        tag = (
                            side[0].upper()
                            + {"en": "E", "zh-CN": "C", "zh-TW": "T"}[lang]
                            + doc["packet"][:6]
                        )
                        positions = tuple(
                            i
                            for i, p in enumerate(paragraphs[lang], 1)
                            if mode != "uniform"
                            or units[code].intersection(p["supporting"])
                        )
                        if not positions:
                            return False
                        ids = [tag + str(i) for i in positions]
                        if ids != [paragraphs[lang][i - 1]["id"] for i in positions]:
                            return False
                        expected = (
                            "^" + "".join(f"(?:{label};)?" for label in ids) + "$"
                        )
                        if pairs[name] != {
                            "type": "string",
                            "pattern": expected,
                            "minLength": 1,
                        }:
                            return False
                        parts.append(tag + mask(positions))
                    parts.append(pairs["alignment"]["pattern"][1:-1])
                    variants.append("/".join(parts))
                expr = (
                    variants[0]
                    if len(variants) == 1
                    else "(?:" + "|".join(variants) + ")"
                )
                props["siblings"] = {"type": "string", "pattern": "^" + expr + "$"}
    return json.dumps(tree, ensure_ascii=False, allow_nan=False) == candidate
