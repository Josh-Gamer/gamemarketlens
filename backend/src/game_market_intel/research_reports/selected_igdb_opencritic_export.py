"""Independent versioned critic annex over the unchanged IGDB report schema."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.models import AutomaticResearchReportExport
from game_market_intel.research_reports.opencritic_evidence import (
    OpenCriticEvidence,
    render_critic_evidence,
)
from game_market_intel.sources.itad_projection import Closed


def render_opencritic_markdown(
    report: AutomaticResearchReportExport,
    evidence: OpenCriticEvidence,
) -> str:
    return report.markdown.rstrip("\n") + "\n\n" + render_critic_evidence(evidence)


class SelectedIgdbOpenCriticExport(Closed):
    schema_version: Literal["selected_igdb_opencritic_critic_evidence_v1"] = (
        "selected_igdb_opencritic_critic_evidence_v1"
    )
    report: AutomaticResearchReportExport
    critic_evidence: OpenCriticEvidence
    markdown: str = Field(min_length=1, max_length=1_048_576)

    @model_validator(mode="after")
    def exact_evidence(self) -> Self:
        source = self.critic_evidence.source
        binding = source.projection.binding
        obj = self.report.research_object
        if (
            source.report_id != self.report.report_id
            or source.research_object_id != obj.research_object_id
            or obj.canonical_source != "IGDB"
            or obj.canonical_source_id != str(binding.igdb_id)
            or obj.revision != binding.selection_revision
            or len(self.report.source_records) != 1
            or self.report.source_records[0].source_type != "igdb_game_profile"
            or self.markdown
            != render_opencritic_markdown(self.report, self.critic_evidence)
        ):
            raise ValueError("Critic outer artifact does not match its report.")
        return self
