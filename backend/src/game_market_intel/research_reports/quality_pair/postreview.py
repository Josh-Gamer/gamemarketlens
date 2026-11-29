"""Two fixed operations on the three returned readings of Clockwork Orchard."""

import json
from collections.abc import Generator
from dataclasses import dataclass
from importlib.resources import files
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from game_market_intel.research_reports.strategy_contract import fingerprint

from .core import Answer, Packet, encoded, wire
from .graph import LANGUAGES, OUTPUT, HistoricalNode
from .workflow import Awaiting

type Row = dict[str, Any]
MATERIAL_SHA256 = "067f1e86a83932d02a7b0c09c06563f0bc525876cb50bb3b1005027d3a98bec4"


@dataclass(frozen=True)
class ReviewNode(HistoricalNode):
    operation_id: UUID

    @property
    def operation(self) -> UUID:
        return self.operation_id


NODES = (
    ReviewNode(
        9,
        "candidate",
        "content_revision",
        None,
        None,
        None,
        UUID("d5bbefae-ee82-5a70-9b74-64c4aebada78"),
    ),
    ReviewNode(
        10,
        "candidate",
        "content_review",
        None,
        9,
        "usable",
        UUID("0b6a24ee-b0c9-5420-b8d2-0ffc02f59caf"),
    ),
)


class _Languages[T](BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    en: T
    simplified: T = Field(alias="zh-CN")
    traditional: T = Field(alias="zh-TW")


class _Items[T](BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    steam: _Languages[T] = Field(alias="claim-a0367c894c6d")
    gog: _Languages[T] = Field(alias="claim-33f4e99ac871")
    advice: _Languages[T] = Field(alias="finding-4")


class _Vote(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    verdict: Literal["accept", "exclude"]
    reason: str
    evidence_ids: list[str]


def material() -> Row:
    data: Row = json.loads(
        files(__package__).joinpath("postreview_material.json").read_bytes()
    )
    if fingerprint(data) != MATERIAL_SHA256:
        raise ValueError("Post-review source or instruction differs.")
    return data


def _packet(
    instruction: str,
    source: Row,
    schema: Row,
    cap: int,
    name: str,
    parser: type[BaseModel],
) -> Packet:
    packet = wire(instruction, encoded(source), parser, cap)
    packet.wire["text"] = {
        "format": {
            "type": "json_schema",
            "name": name,
            "schema": schema,
            "strict": True,
        }
    }
    return packet


def _answer(packet: Packet, response: Answer) -> Row:
    if response.request_hash != packet.fingerprint or not response.response_id:
        raise ValueError("Unexpected model response binding.")
    return response.value


def run() -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    data = material()
    original = data["first"]
    entries = original["entries"]
    revision = _packet(
        original["instruction"],
        {"subject": original["subject"], "entries": entries},
        original["schema"],
        OUTPUT["content_revision"],
        "TargetedReadings",
        _Items[str],
    )
    first = yield Awaiting(9, revision)
    patch = revision.validate(_answer(revision, first)).model_dump(by_alias=True)
    items = {}
    for key, entry in entries.items():
        revised = {}
        for lang in LANGUAGES:
            text = patch[key][lang]
            if not text.strip() or len(text) > 4000:
                raise ValueError("Empty rewritten reading.")
            revised[lang] = (
                {**entry["prior_readings"][lang], "rationale": text}
                if entry["editable_field"] == "rationale"
                else text
            )
        items[key] = {"readings": revised, "evidence": entry["evidence"]}
    review = _packet(
        data["second_instruction"],
        {
            "subject": original["subject"],
            "revision_sha256": fingerprint(patch),
            "items": items,
        },
        data["second_schema"],
        OUTPUT["content_review"],
        "IndependentReadingDecisions",
        _Items[_Vote],
    )
    second = yield Awaiting(10, review)
    votes = review.validate(_answer(review, second)).model_dump(by_alias=True)
    if second.response_id == first.response_id:
        raise ValueError("Independent response or unit coverage differs.")
    for key, item in items.items():
        for vote in votes[key].values():
            refs = vote["evidence_ids"]
            if (
                not vote["reason"].strip()
                or len(refs) != len(item["evidence"])
                or set(refs) != item["evidence"].keys()
            ):
                raise ValueError("Invalid decision or evidence for this item.")
    return {}, {
        "rewrites": patch,
        "decisions": votes,
        "revision_sha256": fingerprint(patch),
    }
