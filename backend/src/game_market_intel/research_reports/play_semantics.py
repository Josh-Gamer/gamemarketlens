"""Exact retained play structure; no collection, inference or renewed authority."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from game_market_intel.research_reports.strategy_contract import StrategyEvidence
from game_market_intel.sources.igdb_language_profile import RetainedLanguageProfile
from game_market_intel.sources.igdb_multiplayer_modes import MultiplayerRow

type PlayChannel = Literal["model", "web", "pdf"]

PLAY_LIMITATIONS = (
    "IGDB multiplayer rows describe the exact game record and only their stated "
    "platform. An unspecified platform is unknown, not all platforms or editions.",
    "Offline, online, LAN co-op, campaign co-op, drop-in and split-screen are "
    "distinct supplied fields; they do not establish cross-play or "
    "service availability.",
    "Missing flags or rows are unknown, not non-support. Explicit false is "
    "source-stated only. Omitted or contradictory rows support no conclusion.",
    "Positive player ceilings retain their exact platform and offline/online, "
    "co-op/total meaning. Zero is an unknown ceiling, not zero supported players. "
    "Ceilings do not prove current participation, demand or session quality.",
)
_LIMIT = 6000
_PREFIX = (
    json.dumps(
        {
            "scope": "exact_igdb_game_record; each_row_platform_only",
            "absence": "unknown_not_unsupported",
            "zero_ceiling": "retained_not_a_known_player_limit",
        },
        separators=(",", ":"),
    )[:-1]
    + ',"multiplayer_rows":['
)


@dataclass(frozen=True, slots=True)
class PlaySemanticChunk:
    evidence: StrategyEvidence
    rows: tuple[MultiplayerRow, ...]


@dataclass(frozen=True, slots=True)
class PlaySemanticMaterial:
    subject_id: str
    source: RetainedLanguageProfile
    chunks: tuple[PlaySemanticChunk, ...]

    @property
    def evidence(self) -> tuple[StrategyEvidence, ...]:
        return tuple(chunk.evidence for chunk in self.chunks)

    def permitted(self, channel: PlayChannel) -> bool:
        use = self.source.use.profile_use
        return {"model": use.model_text, "web": use.display, "pdf": use.export}[channel]

    def status(self, channel: PlayChannel) -> dict[str, object]:
        if not self.permitted(channel):
            return {"subject_id": self.subject_id, "state": "purpose_not_permitted"}
        coverage = self.source.multiplayer
        assert coverage is not None
        return {
            "subject_id": self.subject_id,
            "state": coverage.state,
            "reason": coverage.reason,
            "returned_relations": coverage.returned_count,
            "omissions": [row.model_dump(mode="json") for row in coverage.omissions],
            "evidence_ids": [row.evidence_id for row in self.evidence],
            "scope": coverage.scope,
            "absence": coverage.absence,
            "zero_ceiling": coverage.zero_ceiling,
            "completeness": coverage.completeness,
        }


def play_semantics(
    source: RetainedLanguageProfile, subject_id: str, *, now: datetime
) -> PlaySemanticMaterial:
    """Losslessly chunk valid typed rows; retain unknowns and exact source indices."""
    saved = RetainedLanguageProfile.model_validate_json(source.model_dump_json())
    saved.require_retained(now)
    coverage = saved.multiplayer
    if coverage is None:
        raise ValueError("Play evidence requires the explicitly collected v2 profile.")
    grouped: list[tuple[list[str], list[MultiplayerRow]]] = []
    texts: list[str] = []
    rows: list[MultiplayerRow] = []
    overhead = len(_PREFIX) + 2
    size = overhead
    for row in coverage.rows:
        text = json.dumps(
            row.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":")
        )
        if overhead + len(text) > _LIMIT:
            raise ValueError("Play relation exceeds the evidence boundary.")
        added = len(text) + bool(texts)
        if size + added > _LIMIT:
            grouped.append((texts, rows))
            texts, rows, size = [text], [row], overhead + len(text)
        else:
            texts.append(text)
            rows.append(row)
            size += added
    if texts:
        grouped.append((texts, rows))
    use = saved.use.profile_use
    profile = saved.identity.profile.content.profile
    chunks = []
    for index, (texts, rows) in enumerate(grouped):
        statement = _PREFIX + ",".join(texts) + "]}"
        evidence = StrategyEvidence(
            evidence_id=f"e-play-{subject_id}-{index}",
            subject_id=subject_id,
            source_id=f"s-play-{subject_id}",
            source_url=profile.canonical_url,
            attribution="IGDB",
            original_fact_id=f"play-relations-{index}",
            locator="/multiplayer_modes",
            section="core_experience_and_differentiation",
            statement=statement,
            observed_at=coverage.retrieved_at,
            time_basis="retrieved_snapshot",
            retrieved_at=coverage.retrieved_at,
            original_sha256=saved.content_sha256,
            content_sha256=hashlib.sha256(statement.encode("utf-8")).hexdigest(),
            nature="source_fact",
            reading_extent="retained_fact",
            model_allowed=use.model_text,
            web_allowed=use.display,
            pdf_allowed=use.export,
        )
        chunks.append(PlaySemanticChunk(evidence, tuple(rows)))
    return PlaySemanticMaterial(
        subject_id=subject_id, source=saved, chunks=tuple(chunks)
    )
