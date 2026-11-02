"""Permission-bound language evidence, derived only from exact retained rows.

No collection or authority renewal. Missing entries remain unknown; the caller
owns subject/request binding, current execution authority and total input bounds.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from game_market_intel.research_reports.strategy_contract import StrategyEvidence
from game_market_intel.sources.igdb_language_profile import RetainedLanguageProfile
from game_market_intel.sources.igdb_language_support import IgdbLanguageSupportRow

type LanguageChannel = Literal["model", "web", "pdf"]

LANGUAGE_LIMITATIONS = (
    "IGDB lists language relations for the exact game record, not a verified "
    "platform, edition or current storefront.",
    "Interface, subtitles and audio are separate supplied support types; other "
    "type labels remain literal and are not interpreted.",
    "An absent language or support type is unknown, not proof of non-support. "
    "Invalid or omitted rows cannot support positive or negative conclusions.",
    "Country shares do not identify player languages, unmet demand or "
    "localization return. A listed language does not establish translation quality.",
)
_COLUMNS = ("source_indices", "language", "native_name", "locale", "support", "kind")
_STATEMENT_LIMIT = 6000


def _entry(row: IgdbLanguageSupportRow) -> list[str | int | None]:
    return [
        row.source_index,
        row.language.name,
        row.language.native_name,
        row.language.locale,
        row.language_support_type.name,
        row.language_support_type.kind,
    ]


_STATEMENT_PREFIX = (
    json.dumps(
        {
            "scope": "exact_igdb_game_record; platform_and_edition_not_supplied",
            "absence": "unknown_not_unsupported",
            "columns": _COLUMNS,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )[:-1]
    + ',"listed_relations":['
)


def _statement(entries: list[str]) -> str:
    return _STATEMENT_PREFIX + ",".join(entries) + "]}"


@dataclass(frozen=True, slots=True)
class LanguageSemanticMaterial:
    subject_id: str
    source: RetainedLanguageProfile
    evidence: tuple[StrategyEvidence, ...]

    def permitted(self, channel: LanguageChannel) -> bool:
        use = self.source.use.profile_use
        return {"model": use.model_text, "web": use.display, "pdf": use.export}[channel]

    def status(self, channel: LanguageChannel) -> dict[str, object]:
        """No source rows, counts, labels or omission details across denied use."""
        if not self.permitted(channel):
            return {"subject_id": self.subject_id, "state": "purpose_not_permitted"}
        coverage = self.source.coverage
        return {
            "subject_id": self.subject_id,
            "state": coverage.state,
            "reason": coverage.reason,
            "returned_relations": coverage.returned_count,
            "omissions": [row.model_dump(mode="json") for row in coverage.omissions],
            "evidence_ids": [item.evidence_id for item in self.evidence],
            "scope": coverage.scope,
            "platform_scope": coverage.platform_scope,
            "absence": coverage.absence,
            "completeness": coverage.completeness,
        }


def language_semantics(
    source: RetainedLanguageProfile, subject_id: str, *, now: datetime
) -> LanguageSemanticMaterial:
    """Keep every valid source position, with deterministic evidence-sized groups.

    Chunks are a lossless representation, not a selection or byte-budget fallback.
    Exact original bytes, authority and row-level omissions remain in the bundle.
    A denied purpose is filtered by the caller using evidence flags and status().
    Reading checks retention, never extends the original collection permission.
    """
    saved = RetainedLanguageProfile.model_validate_json(source.model_dump_json())
    saved.require_retained(now)
    # Equal displayed facts can share text, but keep every original position.
    # This neither merges IGDB language identities nor changes stored source rows.
    groups: dict[tuple[str | int | None, ...], list[int]] = {}
    for row in saved.coverage.rows:
        key = tuple(_entry(row)[1:])
        groups.setdefault(key, []).append(row.source_index)
    chunks: list[list[str]] = []
    current: list[str] = []
    overhead = len(_STATEMENT_PREFIX) + 2
    size = overhead
    for values, indices in groups.items():
        entry = json.dumps(
            [indices, *values], ensure_ascii=False, separators=(",", ":")
        )
        if overhead + len(entry) > _STATEMENT_LIMIT:
            raise ValueError("Language relation exceeds the evidence boundary.")
        added = len(entry) + bool(current)
        if size + added > _STATEMENT_LIMIT:
            chunks.append(current)
            current = [entry]
            size = overhead + len(entry)
        else:
            current.append(entry)
            size += added
    if current:
        chunks.append(current)
    profile = saved.identity.profile.content.profile
    use = saved.use.profile_use
    evidence = []
    for index, chunk in enumerate(chunks):
        statement = _statement(chunk)
        evidence.append(
            StrategyEvidence(
                evidence_id=f"e-language-{subject_id}-{index}",
                subject_id=subject_id,
                source_id=f"s-language-{subject_id}",
                source_url=profile.canonical_url,
                attribution="IGDB",
                original_fact_id=f"language-relations-{index}",
                locator="/language_supports",
                section="game_profile",
                statement=statement,
                observed_at=saved.coverage.retrieved_at,
                time_basis="retrieved_snapshot",
                retrieved_at=saved.coverage.retrieved_at,
                original_sha256=saved.content_sha256,
                content_sha256=hashlib.sha256(statement.encode("utf-8")).hexdigest(),
                nature="source_fact",
                reading_extent="retained_fact",
                model_allowed=use.model_text,
                web_allowed=use.display,
                pdf_allowed=use.export,
            )
        )
    return LanguageSemanticMaterial(subject_id, saved, tuple(evidence))
