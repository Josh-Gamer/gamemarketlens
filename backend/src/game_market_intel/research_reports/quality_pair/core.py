"""Reconstruct the two shared report stages and the strategy input from seeded
sources.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from openai.lib._parsing._responses import type_to_text_format_param
from pydantic import BaseModel

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_projection import JointCollected
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_synthesis import synthesize_joint
from game_market_intel.research_reports.joint_translation import translate_joint_report
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIParsedResponse,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
)
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    StrategySourceGrant,
    build_bundle,
)

from .material import Seed

MODEL = "gpt-6-luna"
ROOT_HASH = "460b34cbaeebff0da2f63719e5a97bbe56c2c0205421095e4c8e4f4c0cba2460"
RUN = UUID("e24c7668-0620-583e-9f62-11abb31c24ac")


def encoded(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True)
class Packet:
    wire: dict[str, Any]
    schema: type[BaseModel]

    @property
    def fingerprint(self) -> str:
        return canonical_sha256(self.wire)

    def validate(self, data: dict[str, Any]) -> BaseModel:
        return self.schema.model_validate_json(encoded(data))


def wire(prompt: str, material: str, schema: type[BaseModel], cap: int) -> Packet:
    return Packet(
        dict(
            model=MODEL,
            instructions=prompt,
            input=material,
            text={"format": type_to_text_format_param(schema)},
            store=True,
            stream=False,
            background=True,
            truncation="disabled",
            service_tier="default",
            max_output_tokens=cap,
            tools=[],
            tool_choice="none",
            reasoning={"effort": "medium", "mode": "standard"},
        ),
        schema,
    )


class NeedsReceipt(BaseException):
    def __init__(self, packet: Packet) -> None:
        self.packet = packet


@dataclass(frozen=True)
class Answer:
    request_hash: str
    response_id: str
    value: dict[str, Any]


class BoundReplies:
    """No network client; accept only an answer attributable to this exact request."""

    def __init__(self, replies: list[Answer], caps: list[int]) -> None:
        self.responses = self
        self.replies = iter(replies)
        self.caps = iter(caps)
        self.used_ids: set[str] = set()

    def parse(
        self,
        *,
        model: str,
        instructions: str,
        input: str,
        text_format: type[BaseModel],
        store: bool,
    ) -> OpenAIParsedResponse:
        if model != MODEL or store is not False:
            raise ValueError("Product model or request builder changed.")
        packet = wire(instructions, input, text_format, next(self.caps))
        reply = next(self.replies, None)
        if reply is None:
            raise NeedsReceipt(packet)
        if (
            reply.request_hash != packet.fingerprint
            or not reply.response_id
            or reply.response_id in self.used_ids
        ):
            raise ValueError("Unbound or repeated predecessor.")
        self.used_ids.add(reply.response_id)
        return SimpleNamespace(output_parsed=packet.validate(reply.value))


def collected(seed: Seed) -> tuple[JointCollected, ...]:
    outputs = {
        row.stream: row for row in seed.outcomes if row.disposition == "acquired"
    }
    records = seed.report.source_records
    if tuple(row.stream for row in records) != ("igdb", "steam_store", "itad"):
        raise ValueError("Unexpected collection in the study fixture.")
    sources = []
    for record in records:
        outcome = outputs[record.stream]
        sources.append(
            JointCollected(
                source=record,
                facts=tuple(
                    f
                    for f in seed.report.structured_facts
                    if f.source_id == record.source_id
                ),
                partial=outcome.coverage != "complete",
                limitations=outcome.limitations,
                received=outcome.received_count,
                excluded=outcome.excluded_count,
                prices=seed.pricing if record.stream == "itad" else None,
                igdb=seed.igdb_projection if record.stream == "igdb" else None,
                steam_purchase=None,
                official_site_record=None,
            )
        )
    return tuple(sources)


def report(
    seed: Seed, replies: list[Answer], *, run_id: UUID = RUN
) -> JointReportExport:
    if len(replies) > 2:
        raise ValueError("Unexpected predecessor.")
    return synthesize_joint(
        seed.descriptor,
        collected(seed),
        seed.outcomes,
        run_id=run_id,
        generated_at=seed.report.generated_at,
        model=MODEL,
        provider="openai",
        before_stage=lambda: None,
        client=BoundReplies(replies, [4096, 6144]),
    )


def translation(
    original: JointReportExport, language: ReportLanguage, replies: list[Answer]
) -> JointReportPresentation:
    if len(replies) > 1:
        raise ValueError("Unexpected edition predecessor.")
    return translate_joint_report(
        original,
        language,
        model=MODEL,
        before_stage=lambda: None,
        client=BoundReplies(replies, [32768]),
    )


def strategy_bundle(
    original: JointReportExport, captured: CompetitionBundle, now: datetime
) -> CompetitionBundle:
    """Use actual newly generated original bytes; carry only the unchanged
    synthetic B snapshots.
    """
    originals = original.model_dump_json().encode("utf-8")
    scope = captured.base.scope
    (subject,) = scope.subjects
    if scope.platform != "Windows" or scope.region != "US":
        raise ValueError("Paired study region or platform differs.")
    original_id = original.report.report_id
    selection = StrategySelection(
        report_id=original_id,
        original_sha256=hashlib.sha256(originals).hexdigest(),
        role="target",
        selection_reason=subject.selection_reason,
    )
    request = StrategyRequest(
        purpose=scope.purpose,
        platform="Windows",
        region="US",
        as_of=scope.as_of,
        recent_days=scope.recent_days,
        history_days=scope.history_days,
        selections=(selection,),
    )
    sources = {s.stream: s for s in original.report.source_records}
    grants = tuple(
        StrategySourceGrant(
            stream=u.stream,
            original_use_version=u.version,
            authorization_reference="paired-synthetic-clockwork-only",
            model_text=u.model_text,
            model_metrics=u.model_metrics,
            display=u.display,
            export=u.export,
            storage=u.storage,
            synthetic=sources[u.stream].synthetic,
            expires_at=now + timedelta(hours=3),
        )
        for u in original.descriptor.scope.use_versions
        if u.stream in sources
    )
    rebuilt = build_bundle(request, {original_id: originals}, grants, now=now)
    if rebuilt.limitations != captured.base.limitations or tuple(
        (r.evidence_id, r.content_sha256, r.model_allowed, r.pdf_allowed, r.web_allowed)
        for r in rebuilt.evidence
    ) != tuple(
        (r.evidence_id, r.content_sha256, r.model_allowed, r.pdf_allowed, r.web_allowed)
        for r in captured.base.evidence
    ):
        raise ValueError("Fixture evidence changed.")
    return CompetitionBundle.model_validate({**captured.model_dump(), "base": rebuilt})
