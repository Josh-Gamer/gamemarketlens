"""Reconstruct a blinded study request and validate decisions against its edition."""

from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any, Literal, NamedTuple

from openai.lib._parsing._responses import parse_response, type_to_text_format_param
from openai.types.responses import Response
from pydantic import BaseModel, ConfigDict, ValidationError

from game_market_intel.research_reports.cost_policy import (
    WEBSITE_RESPONSE_STORAGE,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_review_manifest import (
    CASES,
    RESERVE_NANO_USD,
    ReviewCase,
)
from game_market_intel.research_reports.strategy_contract import fingerprint


class _Closed(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Vote(_Closed):
    unit_id: str
    action: Literal["accept", "revise", "omit"]


class Review(_Closed):
    edition_sha256: str
    verdicts: list[Vote]


class ContentVote(Vote):
    evidence_ids: list[str]


class ContentReview(_Closed):
    edition_sha256: str
    decisions: list[ContentVote]


class ReviewRequest(NamedTuple):
    case: ReviewCase
    units: dict[str, Any]
    wire: dict[str, Any]
    response_type: type[Review] | type[ContentReview]


@lru_cache(maxsize=1)
def _material() -> dict[str, Any]:
    material = json.loads(
        files(__package__).joinpath("quality_study_packets.json").read_bytes()
    )
    if not isinstance(material, dict):
        raise ValueError("Study material unavailable.")
    return material


def prepare_review(ordinal: int, policy: ResearchCostPolicy) -> ReviewRequest:
    if (
        not 1 <= ordinal <= len(CASES)
        or policy.reserve("synthesis") != RESERVE_NANO_USD
    ):
        raise ValueError("Unknown review or different cost policy.")
    case = CASES[ordinal - 1]
    material = _material()
    response_type: type[Review] | type[ContentReview]
    if case.purpose == "final_review":
        packet = material["editions"][ordinal - 1]
        prompt = material["final_instructions"]
        response_type = Review
    else:
        packet = dict(material["content"])
        if ordinal == len(CASES):
            # The long case changes only the neutral context after each excerpt.
            padding = (
                "Synthetic archive context; the retained excerpt above is the only "
                "observation for this identifier. "
            )
            packet["evidence"] = {
                k: v + "\n" + padding * 170 for k, v in packet["evidence"].items()
            }
            packet["edition_sha256"] = case.edition_sha256
        prompt = material["content_instructions"]
        response_type = ContentReview

    if (
        fingerprint({k: v for k, v in packet.items() if k != "edition_sha256"})
        != case.edition_sha256
        or packet["edition_sha256"] != case.edition_sha256
    ):
        raise ValueError("Blinded study edition differs.")
    # The frozen wire uses the existing synthesis pricing slot and records its
    # independent review purpose on the study ledger.
    wire: dict[str, Any] = {
        "model": policy.model,
        "instructions": prompt,
        "input": json.dumps(
            packet,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ),
        "text": {"format": type_to_text_format_param(response_type)},
        "store": WEBSITE_RESPONSE_STORAGE,
        "stream": False,
        "background": True,
        "truncation": "disabled",
        "service_tier": policy.service_tier,
        "max_output_tokens": policy.output_limit("synthesis"),
        "tools": [],
        "tool_choice": "none",
        "reasoning": {"effort": "medium", "mode": "standard"},
    }
    if canonical_sha256(wire) != case.request_sha256:
        raise ValueError("Blinded study wire differs.")
    wire["metadata"] = {
        "gml_operation_id": str(case.operation),
        "gml_stage": "synthesis",
        "gml_request_sha256": case.request_sha256,
    }
    policy.check_request("synthesis", wire)
    return ReviewRequest(
        case, {u["unit_id"]: u for u in packet["units"]}, wire, response_type
    )


def read_decisions(
    request: ReviewRequest, raw: dict[str, Any]
) -> tuple[str, list[dict[str, Any]]]:
    """Return only validated votes. Malformed answers can still have billable usage."""
    if raw.get("status") != "completed":
        return str(raw.get("status")), []
    try:
        response = Response.model_validate(raw)
        messages = [item for item in response.output if item.type == "message"]
        if (
            len(messages) != 1
            or messages[0].status != "completed"
            or len(messages[0].content) != 1
            or messages[0].content[0].type != "output_text"
            or any(
                item.type not in {"message", "reasoning"} for item in response.output
            )
        ):
            return "unusable_output", []
        answer = parse_response(
            text_format=request.response_type, input_tools=[], response=response
        ).output_parsed
        if (
            not isinstance(answer, request.response_type)
            or answer.edition_sha256 != request.case.edition_sha256
        ):
            return "edition_mismatch", []
        votes = (
            answer.decisions if isinstance(answer, ContentReview) else answer.verdicts
        )
        if (
            len(votes) != len(request.units)
            or {v.unit_id for v in votes} != request.units.keys()
        ):
            return "decision_coverage", []
        for vote in votes:
            unit = request.units[vote.unit_id]
            if isinstance(vote, ContentVote):
                refs = vote.evidence_ids
                if (
                    not refs
                    or len(set(refs)) != len(refs)
                    or not set(refs) <= set(unit["support"] + unit["contrary"])
                ):
                    return "evidence_mismatch", []
            elif vote.action == "accept" and unit["reading"] is None:
                return "absent_text", []
        return "validated", [vote.model_dump() for vote in votes]
    except (ValueError, TypeError, ValidationError):
        return "invalid_structure", []
