"""Bound, retained commercial material for an independent PDF chapter."""

from __future__ import annotations

import re
from typing import Self

from pydantic import model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Key
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.commercial_read_snapshot import (
    CommercialReportPresentation,
)

COMMERCIAL_CHAPTER = "commercial_context"
AUDIENCE_CHAPTER = "audience_context"


def selection(value: CommercialReportPresentation | None) -> str:
    """Public immutable phase seals; permissions are separately rechecked for PDF."""
    if value is None:
        return "none"
    phases = [
        slot.phase
        + ":"
        + (slot.material.saved_sha256 if slot.material else "not_saved")
        for slot in value.phases
    ]
    if value.audience is not None:
        phases.append(
            "audience:"
            + (
                value.audience.material.bundle_sha256
                if value.audience.material is not None
                else "not_saved"
            )
        )
    return ",".join(phases)


def valid_selection(value: str) -> bool:
    return (
        value == "none"
        or re.fullmatch(
            r"commercial_target:(?:[0-9a-f]{64}|not_saved)"
            r"(?:,commercial_comparisons:(?:[0-9a-f]{64}|not_saved))?"
            r"(?:,audience:(?:[0-9a-f]{64}|not_saved))?",
            value,
        )
        is not None
    )


class PublicationCommercial(Closed):
    report_id: Key
    presentation: CommercialReportPresentation

    @model_validator(mode="after")
    def complete_projection(self) -> Self:
        slots = self.presentation.phases
        if tuple(s.phase for s in slots) not in (
            ("commercial_target",),
            ("commercial_target", "commercial_comparisons"),
        ):
            raise ValueError("Commercial phase order differs.")
        evidence: set[str] = set()
        for slot in slots:
            if (slot.state == "saved") != (slot.material is not None):
                raise ValueError("Commercial saved state differs.")
            material = slot.material
            if material is None:
                continue
            utc(material.completed_at)
            if material.phase != slot.phase:
                raise ValueError("Commercial material phase differs.")
            identities = [s.subject_id for s in material.subjects]
            if len(set(identities)) != len(identities):
                raise ValueError("Commercial subjects repeat.")
            if slot.phase == "commercial_target" and (
                identities != ["subject-0"] or material.discovery_unavailable
            ):
                raise ValueError("Commercial target differs.")
            for subject in material.subjects:
                if slot.phase == "commercial_comparisons" and not re.fullmatch(
                    r"igdb-[1-9][0-9]*", subject.subject_id
                ):
                    raise ValueError("Commercial comparison identity differs.")
                source = subject.source
                if subject.state not in ("available", "no_qualified_material"):
                    if (
                        subject.reason is None
                        or source is not None
                        or subject.metrics
                        or subject.description
                        or subject.countries
                        or subject.field_gaps
                    ):
                        raise ValueError("Unavailable commercial material has content.")
                    continue
                if source is None or subject.reason is not None:
                    raise ValueError("Commercial provenance is missing.")
                if (
                    source.source_id != f"s-gamalytic-{source.steam_app_id}"
                    or source.retrieved_at > material.completed_at
                ):
                    raise ValueError("Commercial source identity or time differs.")
                if (subject.state == "available") != bool(
                    subject.metrics
                    or subject.description
                    or (subject.countries and subject.countries.outcome.rows)
                ):
                    raise ValueError("Commercial material availability differs.")
                fields: list[str] = [m.estimate.field for m in subject.metrics]
                fields += [g.field for g in subject.field_gaps]
                if subject.description:
                    fields.append("description")
                if subject.countries:
                    fields.append("countryData")
                expected = {
                    "copiesSold",
                    "players",
                    "owners",
                    "avgPlaytime",
                    "description",
                    "revenue",
                    "totalRevenue",
                }
                if "countryData" in fields:
                    expected.add("countryData")
                if len(fields) != len(expected) or set(fields) != expected:
                    raise ValueError("Commercial field coverage differs.")
                entries = (
                    *subject.metrics,
                    *((subject.description,) if subject.description else ()),
                    *((subject.countries,) if subject.countries else ()),
                )
                for row in entries:
                    if row.source_id != source.source_id or row.evidence_id in evidence:
                        raise ValueError(
                            "Commercial evidence source or identity differs."
                        )
                    evidence.add(row.evidence_id)
        return self
