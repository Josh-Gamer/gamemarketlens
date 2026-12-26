"""Lossless projection of a single anonymous packet and its combined ballot.

This codec has no authority to score, dispatch, repair a vote or select evidence.
Only the original blinded packet supplies the inverse mapping. The caller still
checks the complete LinkedResponse against that packet and the signed rubric.
"""

from __future__ import annotations

import json
import re
from typing import Annotated, Literal

from pydantic import Field

from .claim_graph import Frozen
from .content import Row
from .core import encoded
from .editions import LOCALE
from .experiment_blind import Rating
from .experiment_diagnostic import PanelRejection
from .experiment_panel_relations import PROTOCOL, Code, Link, LinkedResponse

COMBINED = "a3a695860a948e94d11469d452364e531ef9e9afc266a4885d7a963d6069f904"
ORDERED = "1db62da6441875e99d7f677cd5c2840f647bd640fb96dbde76f00a45f7403242"
CITATION = "a72701867aa4ff7416d289b5067bcc00295b38d6b2c3da0321f950233bcea061"
CHOICE = "d16b2e57390531c49a70340281f142c1621e5de237ab3285913eca9635e133b2"
INHERITING = (CITATION, CHOICE)
PANEL_PROTOCOLS = (PROTOCOL, COMBINED, ORDERED, *INHERITING)

type Locator = Annotated[str, Field(pattern="^[LR][ECT][0-9a-f]{6}[1-9][0-9]*$")]
_LANG = {"en": "E", "zh-CN": "C", "zh-TW": "T"}


class Assessment(Rating, Link):
    """One criterion, one grade and one independent evidence assessment."""

    code: str = Field(pattern="^Q[0-9a-f]{6}[1-9][0-9]*$")
    en: tuple[Locator, ...]
    zh_cn: tuple[Locator, ...]
    zh_tw: tuple[Locator, ...]


class CombinedResponse(Frozen):
    packet: Code
    left: tuple[Assessment, ...]
    right: tuple[Assessment, ...]
    preference: Literal["left", "right", "tie"]
    reason: str = Field(min_length=1, max_length=2000)


def _project(body: str) -> tuple[Row, dict[str, str]]:
    data: Row = json.loads(body)
    packet = data["packet"]
    if not re.fullmatch("[0-9a-f]{20}", packet):
        raise ValueError("Invalid packet binding.")
    # Local labels only. The complete packet code, request digest and reviewer
    # nonce remain mandatory. No labels have cross-packet meaning.
    reverse: dict[str, str] = {}
    assigned = {packet}

    def label(item: Row, scope: str, position: int) -> None:
        key = f"{scope}{packet[:6]}{position}"
        original = item["id"]
        if (
            original in assigned
            or key in reverse
            or not re.fullmatch("[0-9a-f]{20}", original)
        ):
            raise ValueError("Ambiguous private label.")
        assigned.add(original)
        reverse[key] = original
        item["id"] = key

    for i, unit in enumerate(data["rubric"], 1):
        label(unit, "Q", i)
    for side, prefix in (("left", "L"), ("right", "R")):
        versions = data[side]
        if versions and tuple(v["language"] for v in versions) != tuple(LOCALE):
            raise ValueError("Invalid language binding.")
        for version in versions:
            scope = prefix + _LANG[version["language"]]
            paragraphs = (p for s in version["sections"] for p in s["paragraphs"])
            for i, paragraph in enumerate(paragraphs, 1):
                label(paragraph, scope, i)
    return data, reverse


def project(body: str) -> str:
    """Only rubric and location labels change. No text or source is selected."""
    data, _ = _project(body)
    return encoded(data)


def expand(body: str, answer: Row) -> LinkedResponse:
    """After strict unique-key parsing, restore labels without inferring judgments."""
    reply = CombinedResponse.model_validate_json(encoded(answer))
    data, reverse = _project(body)
    if reply.packet != data["packet"]:
        raise PanelRejection("panel_binding")
    result = reply.model_dump(mode="json")
    for side in ("left", "right"):
        entries = result[side]
        if entries and not data[side]:
            raise PanelRejection("panel_empty_side")
        expected = [u["id"] for u in data["rubric"]] if data[side] else []
        if [item["code"] for item in entries] != expected:
            raise PanelRejection("panel_binding")
        ratings: list[Row] = []
        links: list[Row] = []
        for item in entries:
            item["code"] = reverse[item["code"]]
            for field in LOCALE.values():
                try:
                    item[field] = [reverse[k] for k in item[field]]
                except KeyError:
                    raise PanelRejection("panel_location_unknown") from None
            ratings.append({k: item[k] for k in Rating.model_fields})
            links.append({k: item[k] for k in Link.model_fields})
        result[side] = ratings
        result[side + "_links"] = links
    return LinkedResponse.model_validate_json(encoded(result))
