"""Bounded normalized source fields used only to publish the original report."""

from datetime import datetime
from typing import Self

from pydantic import Field

from game_market_intel.research_reports.joint_contract import (
    FACT_CAPS,
    JointFact,
    JointScope,
    JointSourceRecord,
    JointStop,
    SourceOutcome,
    digest,
)
from game_market_intel.research_reports.joint_projection import (
    JointCollected,
    source_identifier,
)
from game_market_intel.research_reports.official_site_record import OfficialSiteRecord
from game_market_intel.research_reports.steam_purchase_evidence import (
    SteamPurchaseEvidence,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionV1
from game_market_intel.sources.itad_projection import Closed, ItadSnapshot
from game_market_intel.sources.opencritic_critic import OpenCriticSnapshot
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileProjectionV1,
)


class PublicationSource(Closed):
    source: JointSourceRecord
    fact_order: tuple[str, ...] = Field(max_length=max(FACT_CAPS.values()))
    display_facts: tuple[JointFact, ...] = Field(
        max_length=max(FACT_CAPS.values()), repr=False
    )
    critic: OpenCriticSnapshot | None = None
    prices: ItadSnapshot | None = None
    igdb: IgdbGameProfileProjectionV1 | None = None
    edition_base: IgdbGameProfileProjectionV1 | None = None
    wikidata: WikidataGameProfileProjectionV1 | None = None
    steam_purchase: SteamPurchaseEvidence | None = None
    official_site_record: OfficialSiteRecord | None = None

    @classmethod
    def capture(cls, row: JointCollected) -> Self:
        return cls(
            source=row.source,
            fact_order=tuple(f.fact_id for f in row.facts),
            display_facts=tuple(f for f in row.facts if not f.model_eligible),
            critic=row.critic,
            prices=row.prices,
            igdb=row.igdb,
            edition_base=row.edition_base,
            wikidata=row.wikidata,
            steam_purchase=row.steam_purchase,
            official_site_record=row.official_site_record,
        )

    def require_binding(
        self, scope: JointScope, deadline: datetime, synthetic: bool
    ) -> None:
        """Check the source scope before using a checkpoint or a publication."""
        stream = self.source.stream
        binding = next((b for b in scope.bindings if b.stream == stream), None)
        use = next((u for u in scope.use_versions if u.stream == stream), None)
        if (
            use is None
            or not (use.storage and use.display and use.export)
            or (use.retention_until is not None and use.retention_until < deadline)
        ):
            raise JointStop("use_policy")
        if (
            binding is None
            or binding.provider_id != self.source.provider_source_id
            or self.source.synthetic != synthetic
            or self.source.source_id
            != source_identifier(scope, stream, self.source.content_sha256)
        ):
            raise JointStop("identity_conflict")

    def resolve(
        self,
        scope: JointScope,
        outcome: SourceOutcome,
        eligible: dict[str, JointFact],
        deadline: datetime,
        synthetic: bool,
    ) -> JointCollected:
        self.require_binding(scope, deadline, synthetic)
        stream = self.source.stream
        if outcome.stream != stream or outcome.disposition != "acquired":
            raise JointStop("identity_conflict")
        if (
            (self.critic is not None) != (stream == "opencritic")
            or (self.prices is not None) != (stream == "itad")
            or (self.igdb is not None) != (stream == "igdb")
            or (self.wikidata is not None) != (stream == "wikidata")
            or (self.edition_base is not None)
            != (stream == "igdb" and scope.edition_base is not None)
            or (self.steam_purchase is not None and stream != "steam_store")
            or (
                self.official_site_record is not None
                and self.official_site_record.stream != stream
            )
        ):
            raise JointStop("internal_contract")
        facts = {
            k: f for k, f in eligible.items() if f.source_id == self.source.source_id
        }
        for f in self.display_facts:
            if f.model_eligible or f.fact_id in facts:
                raise JointStop("identity_conflict")
            facts[f.fact_id] = f
        if (
            len(facts) != len(self.fact_order)
            or len(facts) > FACT_CAPS[stream]
            or set(facts) != set(self.fact_order)
            or (
                outcome.retained_count is not None
                and outcome.retained_count != len(facts)
            )
            or any(
                f.source_id != self.source.source_id
                or f.stream != stream
                or f.fact_id
                != "fact-" + digest([f.source_id, f.locator, f.statement])[:12]
                for f in facts.values()
            )
        ):
            raise JointStop("identity_conflict")
        return JointCollected(
            source=self.source,
            facts=tuple(facts[k] for k in self.fact_order),
            partial=outcome.coverage == "partial",
            limitations=outcome.limitations,
            received=outcome.received_count,
            excluded=outcome.excluded_count,
            critic=self.critic,
            prices=self.prices,
            igdb=self.igdb,
            edition_base=self.edition_base,
            wikidata=self.wikidata,
            steam_purchase=self.steam_purchase,
            official_site_record=self.official_site_record,
        )
