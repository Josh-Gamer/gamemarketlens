"""Fourteen-section public joint report, with canonical evidence and originals."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import (
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
    model_validator,
)

from game_market_intel.research_reports.edition_subjects import edition_base_note
from game_market_intel.research_reports.joint_contract import (
    FACT_CAPS,
    JOINT_SECTIONS,
    STREAMS,
    JointClaim,
    JointDescriptor,
    JointFact,
    JointSection,
    JointSourceRecord,
    SourceOutcome,
    utc,
)
from game_market_intel.research_reports.joint_critic import (
    JointCriticEvidence,
    render_joint_critic,
)
from game_market_intel.research_reports.models import (
    ReportId,
    ResearchObject,
    ResearchReportProviderMetadata,
)
from game_market_intel.research_reports.official_site_record import OfficialSiteRecord
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    translation_sources,
)
from game_market_intel.research_reports.steam_purchase_evidence import (
    SteamPurchaseEvidence,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionV1
from game_market_intel.sources.itad_projection import Closed, ItadSnapshot
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileProjectionV1,
)


class JointReport(Closed):
    schema_version: Literal["automatic_joint_game_report_v1"] = (
        "automatic_joint_game_report_v1"
    )
    report_contract_version: Literal["joint_game_report_v1"] = "joint_game_report_v1"
    report_id: ReportId
    research_object: ResearchObject
    source_records: tuple[JointSourceRecord, ...] = Field(min_length=1, max_length=9)
    structured_facts: tuple[JointFact, ...] = Field(min_length=1, max_length=64)
    report_claims: tuple[JointClaim, ...] = Field(min_length=1, max_length=64)
    sections: tuple[JointSection, ...] = Field(min_length=14, max_length=14)
    top_finding_claim_ids: tuple[str, ...] = Field(min_length=1, max_length=5)
    provider_metadata: ResearchReportProviderMetadata
    generated_at: datetime
    markdown: str = Field(min_length=1, max_length=1_048_576)

    _utc = field_validator("generated_at")(utc)

    @model_validator(mode="after")
    def evidence_integrity(self) -> Self:
        if tuple(s.section_id for s in self.sections) != JOINT_SECTIONS:
            raise ValueError("Joint report requires exactly fourteen ordered sections.")
        sources = {s.source_id: s for s in self.source_records}
        facts = {f.fact_id: f for f in self.structured_facts}
        claims = {c.claim_id: c for c in self.report_claims}
        if (
            len(sources) != len(self.source_records)
            or len(facts) != len(self.structured_facts)
            or len(claims) != len(self.report_claims)
        ):
            raise ValueError("Joint evidence identifiers must be unique.")
        counts = Counter(f.stream for f in facts.values())
        if any(counts[s] > FACT_CAPS[s] for s in STREAMS):
            raise ValueError("Joint fact partition exceeded.")
        for fact in facts.values():
            source = sources.get(fact.source_id)
            if source is None or source.stream != fact.stream:
                raise ValueError("Joint fact source is invalid.")
            if fact.kind == "player_text" and (
                fact.language not in ("english", "schinese") or fact.polarity is None
            ):
                raise ValueError("Player evidence requires stratum provenance.")
        player_sections = {
            "strengths",
            "weaknesses_and_player_pain_points",
            "player_feedback_themes",
        }
        for claim in claims.values():
            if len(set(claim.fact_ids)) != len(claim.fact_ids) or any(
                f not in facts for f in claim.fact_ids
            ):
                raise ValueError("Joint claim references invalid facts.")
            selected = tuple(facts[key] for key in claim.fact_ids)
            if claim.classification != "analysis_inference":
                if len(selected) != 1 or claim.statement != selected[0].statement:
                    raise ValueError("Observation must preserve its original fact.")
                expected = (
                    "quotation" if selected[0].kind == "player_text" else "observation"
                )
                if claim.classification != expected:
                    raise ValueError("Claim classification differs from its source.")
            elif claim.section_id != "professional_critic_evaluation":
                raise ValueError("Only the bounded critic opinion is adopted.")
            if claim.section_id in player_sections and any(
                fact.kind != "player_text" for fact in selected
            ):
                raise ValueError("Player conclusions require player evidence.")
            if claim.section_id == "professional_critic_evaluation" and any(
                fact.stream != "opencritic" for fact in selected
            ):
                raise ValueError("Critic claims require critic evidence.")
            if claim.section_id == "pricing_and_promotions" and any(
                fact.stream != "itad"
                and not (fact.stream == "steam_store" and fact.kind == "steam_offer")
                for fact in selected
            ):
                raise ValueError("Pricing claims require offer evidence.")
        referenced: list[str] = []
        for section in self.sections:
            owned = tuple(
                c for c in claims.values() if c.section_id == section.section_id
            )
            if tuple(c.claim_id for c in owned) != section.claim_ids:
                raise ValueError("Section claim ownership mismatch.")
            if section.title != section.section_id.replace(
                "_", " "
            ).capitalize() or section.summary != (
                owned[0].statement if owned else None
            ):
                raise ValueError("Section title or summary differs from its evidence.")
            expected_facts = tuple(dict.fromkeys(f for c in owned for f in c.fact_ids))
            expected_sources = tuple(
                dict.fromkeys(facts[f].source_id for f in expected_facts)
            )
            if (
                section.fact_ids != expected_facts
                or section.source_ids != expected_sources
            ):
                raise ValueError("Section evidence graph mismatch.")
            referenced.extend(section.claim_ids)
        if len(referenced) != len(claims) or self.top_finding_claim_ids != tuple(
            c.claim_id for c in claims.values() if c.section_id == "executive_summary"
        ):
            raise ValueError("Joint report claim coverage mismatch.")
        return self


class JointReportExport(Closed):
    schema_version: Literal["selected_joint_game_evidence_v1"] = (
        "selected_joint_game_evidence_v1"
    )
    family: Literal["joint_game_evidence"] = "joint_game_evidence"
    descriptor: JointDescriptor
    report: JointReport
    outcomes: tuple[SourceOutcome, ...] = Field(min_length=6, max_length=6)
    coverage: Literal["complete", "partial", "limited"]
    critic_evidence: JointCriticEvidence | None
    pricing: ItadSnapshot | None
    steam_purchase: SteamPurchaseEvidence | None = None
    official_site_records: tuple[OfficialSiteRecord, ...] = Field(
        default=(), max_length=2
    )
    igdb_projection: IgdbGameProfileProjectionV1 | None
    edition_base_projection: IgdbGameProfileProjectionV1 | None = None
    wikidata_projection: WikidataGameProfileProjectionV1 | None
    presentation: JointReportPresentation | None = None
    # Derived reader selection only; the initial descriptor and saved bytes stay fixed.
    reader_language: ReportLanguage | None = None
    markdown: str = Field(min_length=1, max_length=1_048_576)

    @model_serializer(mode="wrap")
    def stable_original(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        value: dict[str, object] = handler(self)
        if not self.official_site_records:
            value.pop("official_site_records", None)
        if self.steam_purchase is None:
            value.pop("steam_purchase", None)
        if self.edition_base_projection is None:
            value.pop("edition_base_projection", None)
        if self.presentation is None:
            value.pop("presentation", None)
        if self.reader_language is None:
            value.pop("reader_language", None)
        return value

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if tuple(o.stream for o in self.outcomes) != STREAMS:
            raise ValueError("Joint source outcomes must cover six unique streams.")
        language = self.reader_language or self.descriptor.report_language
        if self.reader_language is not None and self.presentation is None:
            from game_market_intel.research_reports.original_report_language import (
                original_has_language,
            )

            if not original_has_language(self, self.reader_language):
                raise ValueError("The original is not a complete reader language.")
        if language is None:
            if self.presentation is not None:
                raise ValueError("Report translation requires an explicit language.")
        elif self.presentation is not None and self.presentation.language != language:
            raise ValueError("Report language differs from its saved presentation.")
        if self.presentation is not None:
            self.presentation.validate_sources(
                translation_sources(
                    self.report.structured_facts,
                    self.report.report_claims,
                    self.critic_evidence,
                    version=self.presentation.version,
                )
            )
        scope = self.descriptor.scope
        if self.report.research_object != scope.research_object:
            raise ValueError("Joint report scope mismatch.")
        acquired = {o.stream for o in self.outcomes if o.disposition == "acquired"}
        if acquired != {s.stream for s in self.report.source_records} or acquired != {
            f.stream for f in self.report.structured_facts
        }:
            raise ValueError("Acquired streams require substantive evidence.")
        bindings = {b.stream: b for b in scope.bindings}
        uses = {u.stream: u for u in scope.use_versions}
        for source in self.report.source_records:
            binding = bindings.get(source.stream)
            use = uses.get(source.stream)
            if (
                binding is None
                or use is None
                or source.provider_source_id != binding.provider_id
                or not (use.storage and use.display and use.export)
            ):
                raise ValueError("Source is outside the admitted binding or use.")
        if len({row.stream for row in self.official_site_records}) != len(
            self.official_site_records
        ):
            raise ValueError("Duplicate official website source.")
        for record in self.official_site_records:
            record.require_source(
                self.descriptor, self.report.source_records, self.outcomes
            )
        for fact in self.report.structured_facts:
            use = uses[fact.stream]
            text = fact.kind in (
                "metadata_text",
                "store_text",
                "player_text",
                "critic_entry",
            )
            permitted = use.model_text if text else use.model_metrics
            if fact.model_eligible and not permitted:
                raise ValueError("Fact exceeds its admitted model use.")
        for outcome in self.outcomes:
            if outcome.requested != (outcome.stream in scope.requested_streams):
                raise ValueError("Requested scope cannot change during acquisition.")
            if outcome.stream == scope.canonical_stream and outcome.reason in {
                "identity_conflict",
                "binding_unverified",
            }:
                raise ValueError("Rejected canonical identity cannot publish a report.")
        expected = (
            "limited"
            if len(acquired) == 1
            else (
                "complete"
                if acquired == set(scope.requested_streams)
                and all(o.coverage == "complete" for o in self.outcomes if o.requested)
                else "partial"
            )
        )
        if self.coverage != expected:
            raise ValueError("Joint coverage is inconsistent.")
        if ("opencritic" in acquired) != (self.critic_evidence is not None):
            raise ValueError("Missing typed critic projection.")
        if self.critic_evidence is not None:
            self.critic_evidence.validate_facts(self.report.structured_facts)
        if ("itad" in acquired) != (self.pricing is not None):
            raise ValueError("Missing typed price projection.")
        from game_market_intel.research_reports.joint_integrity import (
            validate_joint_originals,
        )

        validate_joint_originals(self)
        rendered = render_joint_markdown(self)
        if self.markdown != self.report.markdown or (
            self.markdown != rendered
            and self.markdown != render_joint_markdown(self, _legacy_price_wording=True)
        ):
            raise ValueError("Joint Markdown differs from its evidence render.")
        return self


def render_joint_markdown(
    value: JointReportExport, *, _legacy_price_wording: bool = False
) -> str:
    from game_market_intel.publication.steam_purchase import (
        purchase_catalog_note,
        purchase_selection_text,
        purchase_text,
    )

    # Immutable exports predate derivative-aware price wording. Verify
    # the exact prior renderer too; never rewrite saved evidence or accept drift.
    from game_market_intel.research_reports.joint_rendering import (
        fact_text,
        plain,
        render_prices,
    )

    report = value.report
    facts = {f.fact_id: f for f in report.structured_facts}

    def claim_text(claim: JointClaim) -> str:
        if len(claim.fact_ids) == 1 and claim.classification != "analysis_inference":
            return fact_text(facts[claim.fact_ids[0]])
        return claim.statement

    lines = [
        "# " + plain(report.research_object.title),
        "",
        "Joint game evidence report — " + value.coverage,
        "",
        "Five provider groups / six independent evidence streams.",
        "",
        "## Contents",
        "",
    ]
    for section in report.sections:
        anchor = section.section_id.replace("_", "-")
        lines.append(f"- [{plain(section.title)}](#{anchor})")
    lines.extend(
        [
            "",
            "## Source coverage",
            "",
            "| Stream | Requested | Disposition | Coverage | Reason |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for outcome in value.outcomes:
        lines.append(
            f"| {outcome.stream} | {str(outcome.requested).lower()} | "
            f"{outcome.disposition} | {outcome.coverage or 'not applicable'} | "
            f"{outcome.reason} |"
        )
    supplement = value.descriptor.steam_supplement
    if supplement is not None:
        lines.extend(
            [
                "",
                "## Optional Steam store page supplement",
                "",
                "Explicit user-supplied public fields; zero Store HTTP requests.",
                "New input scope / new root report; saved originals are unchanged.",
                f"- [Steam page](<{supplement.page_url}>)",
                f"- Received: {supplement.received_at.isoformat()}.",
                f"- Projection SHA-256: {supplement.content_sha256}.",
                "- Previous saved report: "
                + (supplement.previous_report_id or "None")
                + ".",
            ]
        )
    claims = {c.claim_id: c for c in report.report_claims}
    for section in report.sections:
        lines.extend(
            [
                "",
                f"## {plain(section.title)}",
                "",
                f"Section: {section.section_id}; status: {section.status}",
                "",
            ]
        )
        note = edition_base_note(value, section)
        if note is not None:
            lines.extend([plain(note), ""])
        for key in section.claim_ids:
            claim = claims[key]
            lines.append(
                f"- {plain(claim_text(claim))} [{claim.claim_id}; "
                f"facts: {', '.join(claim.fact_ids)}]"
            )
        if section.limitation:
            lines.extend(["", "Limitation: " + plain(section.limitation)])
        if (
            section.section_id == "professional_critic_evaluation"
            and value.critic_evidence
        ):
            lines.extend(
                [
                    "",
                    render_joint_critic(
                        value.critic_evidence,
                        report.structured_facts,
                    ).rstrip("\n"),
                ]
            )
        selection = value.descriptor.scope.purchase_selection
        if section.section_id == "pricing_and_promotions" and selection:
            lines.extend(
                [
                    "",
                    "### " + purchase_text("selected"),
                    plain(purchase_selection_text(selection)),
                    f"[{plain(selection.title)}](<{selection.product.canonical_url}>)",
                ]
            )
            if value.steam_purchase is None:
                lines.append(purchase_text("selection_price_missing"))
        if section.section_id == "pricing_and_promotions" and value.steam_purchase:
            lines.extend(
                [
                    "",
                    "### " + purchase_text("catalog"),
                    purchase_catalog_note(value.steam_purchase.catalog),
                ]
            )
            for offer in value.steam_purchase.catalog.offers:
                lines.append(
                    f"- [{plain(offer.title)}](<{offer.product.canonical_url}>)"
                )
        if value.pricing and section.section_id == "pricing_and_promotions":
            lines.extend(
                [
                    "",
                    render_prices(
                        value.pricing,
                        selected_product=value.descriptor.scope.steam_edition
                        is not None
                        or any(
                            b.game_type == "single_game_bundle"
                            if _legacy_price_wording
                            else b.stream == "igdb"
                            and value.descriptor.scope.base_for("itad") is None
                            and b.game_type not in {"base_game", "unknown"}
                            for b in value.descriptor.scope.bindings
                        ),
                    ),
                ]
            )
        if section.section_id == "evidence_and_limitations":
            for fact in report.structured_facts:
                lines.append(
                    f"- {fact.fact_id} / {fact.source_id} / "
                    f"{plain(fact.locator)}: {plain(fact_text(fact))}"
                )
            for source in report.source_records:
                lines.append(
                    f"- {source.source_id}: [{plain(source.attribution)}]"
                    f"(<{source.canonical_url}>), "
                    f"retrieved {source.retrieved_at.isoformat()}; "
                    f"synthetic={str(source.synthetic).lower()}"
                )
    return "\n".join(lines).rstrip("\n") + "\n"


class JointRunMetadata(Closed):
    schema_version: Literal["automatic_joint_game_report_v1"] = (
        "automatic_joint_game_report_v1"
    )
    report_contract_version: Literal["joint_game_report_v1"] = "joint_game_report_v1"
    report_id: ReportId
    generated_at: datetime
    provider: Literal["mock", "openai"]
    provider_mode: Literal["offline", "online"]
    extractor_model: str = Field(min_length=1, max_length=200)
    extractor_prompt_version: str = Field(min_length=1, max_length=200)
    synthesizer_model: str = Field(min_length=1, max_length=200)
    synthesizer_prompt_version: str = Field(min_length=1, max_length=200)
    provider_call_count: int = Field(ge=0, le=2)

    _utc = field_validator("generated_at")(utc)


class JointOperationMetadata(Closed):
    report_family: Literal["joint_game_evidence"] = "joint_game_evidence"
    run_id: UUID
    manifest_id: UUID
    scope_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    browser_assisted: Literal[False] = False


class JointSectionStatusSummary(Closed):
    available: int = Field(ge=0, le=14)
    insufficient_evidence: int = Field(ge=0, le=14)
    not_collected: int = Field(ge=0, le=14)
    source_unavailable: int = Field(ge=0, le=14)
    conflicting_sources: int = Field(ge=0, le=14)

    @model_validator(mode="after")
    def total(self) -> Self:
        if sum(self.model_dump().values()) != 14:
            raise ValueError("Joint section status counts must total fourteen.")
        return self
