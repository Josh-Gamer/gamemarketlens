"""Bounded source projections into joint facts; identity bookkeeping is not evidence."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from game_market_intel.research_reports.critic_cross_id import (
    steam_critic_cross_id,
    wikidata_critic_cross_id,
)
from game_market_intel.research_reports.fact_budgets import OwnedFactDraft
from game_market_intel.research_reports.igdb_fact_projector import (
    IgdbStructuredFactProjector,
)
from game_market_intel.research_reports.joint_configuration import ONE_ROOT_APPROVAL
from game_market_intel.research_reports.joint_contract import (
    FACT_CAPS,
    JointFact,
    JointScope,
    JointSectionId,
    JointSourceRecord,
    JointStop,
    SourceUseVersion,
    Stream,
    digest,
)
from game_market_intel.research_reports.joint_native_identity import native_edge
from game_market_intel.research_reports.joint_wikidata_context import (
    contextual_statement,
)
from game_market_intel.research_reports.official_site_record import (
    STEAM_SITE_LOCATOR,
    OfficialSiteRecord,
    OfficialSiteValue,
)
from game_market_intel.research_reports.opencritic_evidence import safe_critic_text
from game_market_intel.research_reports.selected_game_scope import (
    require_selected_profile,
)
from game_market_intel.research_reports.steam_catalog_binding import (
    inherited_price_aliases,
)
from game_market_intel.research_reports.steam_purchase_evidence import (
    SteamPurchaseEvidence,
)
from game_market_intel.research_reports.steam_supplement import SteamSupplement
from game_market_intel.research_reports.synthesis import FACT_TYPE_SECTION_MATRIX
from game_market_intel.research_reports.wikidata_fact_projector import (
    WikidataStructuredFactProjector,
)
from game_market_intel.services.selected_igdb_research_report import (
    build_igdb_validated_material,
)
from game_market_intel.services.selected_wikidata_research_report import (
    build_wikidata_validated_material,
)
from game_market_intel.sources.igdb_critic_identity import CriticBoundIgdbProfile
from game_market_intel.sources.igdb_edition_profile import (
    EditionBoundIgdbProfile,
    validate_base_profile,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileProjectionV1,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.itad_prices import _title as itad_title
from game_market_intel.sources.itad_projection import ItadBinding, ItadSnapshot
from game_market_intel.sources.joint_native_bindings import (
    NativeCriticBinding,
    NativePriceBinding,
)
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticSnapshot,
)
from game_market_intel.sources.steam_store_html import SteamStoreProductPageProjectionV1
from game_market_intel.sources.steam_user_reviews import SteamUserReviewsCollection
from game_market_intel.sources.wikidata_game_profile import (
    ProjectedWikidataGameProfile,
    WikidataGameProfileProjectionV1,
)
from game_market_intel.sources.wikidata_igdb_links import qualified_igdb_pairs


@dataclass(frozen=True)
class JointCollected:
    source: JointSourceRecord
    facts: tuple[JointFact, ...]
    partial: bool
    limitations: tuple[str, ...]
    received: int | None = None
    excluded: int | None = None
    critic: OpenCriticSnapshot | None = None
    prices: ItadSnapshot | None = None
    igdb: IgdbGameProfileProjectionV1 | None = None
    edition_base: IgdbGameProfileProjectionV1 | None = None
    wikidata: WikidataGameProfileProjectionV1 | None = None
    steam_purchase: SteamPurchaseEvidence | None = None
    official_site_record: OfficialSiteRecord | None = None

    @property
    def has_substantive_evidence(self) -> bool:
        """Keep useful tags, but never use identity/taxonomy alone to dispatch."""
        for fact in self.facts:
            if fact.kind != "metadata":
                return True
            pointer = fact.locator.removeprefix("/edition_base/").split("#")[-1]
            if pointer in {
                "/first_release_date",
                "/release_dates",
                "/publication_dates",
                "/developers",
                "/publishers",
            }:
                return True
            if (
                pointer == "/statement_contexts"
                and self.wikidata is not None
                and (
                    self.wikidata.publication_dates
                    or self.wikidata.developers
                    or self.wikidata.publishers
                )
            ):
                return True
        return False


def steam_supplement_attribution(scope: JointScope) -> str:
    attribution = "Steam Store — user-supplied public product page"
    base = scope.base_for("steam_store")
    if base is not None:
        attribution += " — base game: " + base.title
    return attribution[:200]


def source_identifier(scope: JointScope, stream: Stream, content: str) -> str:
    """Tie a normalized source to its complete, authorized manifest."""
    return "src-" + digest([scope.sha256, stream, content])[:12]


def _source(
    scope: JointScope,
    stream: Stream,
    provider_id: str,
    url: str,
    attribution: str,
    retrieved: datetime,
    payload: object,
    synthetic: bool,
) -> JointSourceRecord:
    binding = next(b for b in scope.bindings if b.stream == stream)
    if provider_id != binding.provider_id:
        raise JointStop("identity_conflict")
    content = digest(payload)
    base = scope.base_for(stream)
    if base is not None:
        attribution = (attribution + " — base game: " + base.title)[:200]
    return JointSourceRecord(
        source_id=source_identifier(scope, stream, content),
        stream=stream,
        provider_source_id=provider_id,
        canonical_url=url,
        attribution=attribution,
        retrieved_at=retrieved,
        language=None,
        platform=binding.platform,
        region=binding.region,
        content_sha256=content,
        synthetic=synthetic,
    )


def _fact(
    source: JointSourceRecord,
    kind: Literal[
        "metadata",
        "metadata_text",
        "store_text",
        "player_text",
        "critic_metric",
        "critic_entry",
        "offer",
        "steam_offer",
    ],
    section: JointSectionId,
    locator: str,
    statement: str,
    eligible: bool,
    *,
    language: str | None = None,
    polarity: Literal["positive", "negative"] | None = None,
) -> JointFact:
    return JointFact(
        fact_id="fact-" + digest([source.source_id, locator, statement])[:12],
        source_id=source.source_id,
        stream=source.stream,
        kind=kind,
        section_id=section,
        locator=locator,
        statement=statement,
        model_eligible=eligible,
        language=language,
        polarity=polarity,
    )


def _metadata_facts(
    source: JointSourceRecord,
    drafts: tuple[OwnedFactDraft, ...],
    use: SourceUseVersion,
    wikidata: WikidataGameProfileProjectionV1 | None = None,
) -> tuple[JointFact, ...]:
    excluded = {
        "igdb.identity",
        "igdb.version_relationship",
        "wikidata.identity",
        "wikidata.instance",
        "wikidata.official_external",
    }
    facts: list[JointFact] = []
    for owned in drafts:
        draft = owned.draft
        if owned.owner_key in excluded or draft.fact_type == "limitation":
            continue
        locator = draft.source_references[0].locator
        if owned.owner_key == "igdb.taxonomy" and "/genres" not in locator:
            continue
        statement = (
            contextual_statement(owned.owner_key, draft.statement, wikidata)
            if wikidata is not None
            else draft.statement
        )
        if statement != draft.statement:
            locator = "json:wikidata_game_profile_source_v1#/statement_contexts"
        facts.append(
            _fact(
                source,
                "metadata",
                FACT_TYPE_SECTION_MATRIX[draft.fact_type],
                locator,
                statement,
                use.model_metrics,
            )
        )
    return tuple(facts[: FACT_CAPS[source.stream]])


def _igdb_facts(
    source: JointSourceRecord,
    value: ProjectedIgdbGameProfile,
    use: SourceUseVersion,
    *,
    revision: int,
    subject: str | None = None,
) -> tuple[JointFact, ...]:
    _, material = build_igdb_validated_material(value, revision=revision)
    projection = value.structured_projection
    facts = _metadata_facts(
        source,
        IgdbStructuredFactProjector().project(material),
        use,
    )
    text_rows: tuple[tuple[str, str | None, JointSectionId], ...] = (
        ("summary", projection.summary, "product_positioning"),
        ("storyline", projection.storyline, "core_experience_and_differentiation"),
    )
    text_facts = tuple(
        _fact(
            source,
            "metadata_text",
            section,
            "/" + name,
            text[:4000],
            use.model_text and safe_critic_text(text[:4000], 4000),
        )
        for name, text, section in text_rows
        if text is not None and text.strip()
    )
    facts = (*facts[: 12 - len(text_facts)], *text_facts)
    if subject is None:
        return facts
    prefix = f"Base game — {subject}: "
    return tuple(
        _fact(
            source,
            fact.kind,
            fact.section_id,
            "/edition_base/" + fact.locator,
            prefix + fact.statement[: 4000 - len(prefix)],
            fact.model_eligible and safe_critic_text(prefix + fact.statement, 4200),
        )
        for fact in facts
    )


def project_joint_source(
    scope: JointScope,
    stream: Stream,
    value: (
        ProjectedIgdbGameProfile
        | ProjectedWikidataGameProfile
        | SteamStoreProductPageProjectionV1
        | SteamUserReviewsCollection
        | OpenCriticSnapshot
        | ItadSnapshot
    ),
    use: SourceUseVersion,
    *,
    synthetic: bool,
    supplement: SteamSupplement | None = None,
) -> JointCollected:
    if supplement is not None and stream != "steam_store":
        raise JointStop("identity_conflict")
    selected = scope.research_object
    if stream == "igdb" and isinstance(value, ProjectedIgdbGameProfile):
        projection = value.structured_projection
        require_selected_profile(scope, value)
        base = scope.edition_base
        parent = (
            value.base_profile if isinstance(value, EditionBoundIgdbProfile) else None
        )
        if (base is None) != (parent is None):
            raise JointStop("identity_conflict")
        if base is not None and parent is not None:
            if not base.bundle_members and projection.version_parent != (
                base.igdb_id,
                base.title,
            ):
                raise JointStop("identity_conflict")
            validate_base_profile(base, parent)
        source = _source(
            scope,
            stream,
            str(value.source_game_id),
            value.canonical_url,
            "IGDB — selected edition and verified base-game metadata"
            if parent is not None
            else "IGDB — third-party metadata",
            value.retrieved_at,
            {
                "selected": projection.canonical_dict(),
                "edition_base": parent.structured_projection.canonical_dict(),
                **(
                    {
                        "bundle_members": [
                            row.model_dump(mode="json") for row in base.bundle_members
                        ]
                    }
                    if base is not None and base.bundle_members
                    else {}
                ),
            }
            if parent is not None
            else projection.canonical_dict(),
            synthetic,
        )
        facts = _igdb_facts(source, value, use, revision=selected.revision)
        limitations = tuple(
            json.dumps(event, ensure_ascii=False, sort_keys=True)[:500]
            for event in projection.projection_limitations
        )
        if parent is not None:
            base_facts = _igdb_facts(
                source,
                parent,
                use,
                revision=selected.revision,
                subject=parent.title,
            )
            # Reserve space for both subjects within the existing stream budget.
            facts = (*facts[:6], *base_facts[:6], *facts[6:], *base_facts[6:])[:12]
            limitations = (
                "Base-game information is labelled separately "
                "from the selected edition.",
                *limitations,
                *(
                    json.dumps(event, ensure_ascii=False, sort_keys=True)[:500]
                    for event in parent.structured_projection.projection_limitations
                ),
            )
        return JointCollected(
            source,
            facts,
            len(projection.projection_limitations) > 1
            or bool(
                parent and len(parent.structured_projection.projection_limitations) > 1
            ),
            limitations[:12],
            igdb=projection,
            edition_base=parent.structured_projection if parent is not None else None,
            official_site_record=(
                OfficialSiteRecord(
                    stream="igdb",
                    provider_source_id=source.provider_source_id,
                    source_id=source.source_id,
                    values=tuple(
                        OfficialSiteValue(locator=f"/websites/{index}/url", url=url)
                        for index, url in value.website_relations
                    ),
                )
                if isinstance(value, CriticBoundIgdbProfile)
                and value.website_relations
                and scope.base_for("igdb") is None
                else None
            ),
        )
    if stream == "wikidata" and isinstance(value, ProjectedWikidataGameProfile):
        wd = value.structured_projection
        bindings = {b.stream: b for b in scope.bindings}
        if scope.canonical_stream == "wikidata" and (
            wd.qid != selected.canonical_source_id
            or "Q7889" not in {kind.qid for kind in wd.instance_of}
        ):
            raise JointStop("identity_conflict")
        igdb = bindings.get("igdb")
        if (
            igdb is not None
            and wd.igdb_game_ids
            and set(wd.igdb_game_ids) != {scope.subject_igdb_id("wikidata")}
        ):
            base = scope.base_for("wikidata")
            subject_url = (
                base.canonical_url
                if base is not None
                else str(selected.canonical_url)
                if scope.canonical_stream == "igdb"
                else next(
                    (
                        ref
                        for ref in igdb.evidence_references
                        if ref.startswith("https://www.igdb.com/games/")
                    ),
                    "",
                )
            )
            if (
                scope.subject_igdb_id("wikidata"),
                subject_url.removesuffix("/"),
            ) not in qualified_igdb_pairs(wd):
                raise JointStop("identity_conflict")
        steam = bindings.get("steam_store") or bindings.get("steam_reviews")
        if (
            steam
            and scope.steam_edition is None
            and scope.subject_igdb_id("wikidata") == scope.subject_igdb_id(steam.stream)
            and wd.steam_application_ids
            and set(wd.steam_application_ids)
            != {
                steam.provider_id,
            }
        ):
            raise JointStop("identity_conflict")
        _, wd_material = build_wikidata_validated_material(
            value,
            revision=selected.revision,
            joint_context=True,
        )
        source = _source(
            scope,
            stream,
            value.qid,
            value.canonical_url,
            "Wikidata — community structured data (CC0)",
            value.retrieved_at,
            wd.canonical_dict(),
            synthetic,
        )
        facts = _metadata_facts(
            source,
            WikidataStructuredFactProjector().project(wd_material),
            use,
            wd,
        )
        if wd.description:
            description = _fact(
                source,
                "metadata_text",
                "product_positioning",
                "/description",
                wd.description[:4000],
                use.model_text and safe_critic_text(wd.description[:4000], 4000),
                language=wd.description_language,
            )
            facts = (*facts[:7], description)
        return JointCollected(
            source,
            facts,
            bool(wd.projection_limitations),
            (
                "Statement-local qualifiers and reference provenance are retained "
                "within declared bounds; references were not independently fetched; "
                "missing labels are not guessed."
                if wd.statement_contexts is not None
                else (
                    "QIDs retained; qualifiers/references are not interpreted or "
                    "retained; missing labels are not guessed."
                ),
            ),
            wikidata=wd,
        )
    if stream == "steam_store" and isinstance(value, SteamStoreProductPageProjectionV1):
        store_binding = next(b for b in scope.bindings if b.stream == "steam_store")
        expected_title = (
            scope.steam_edition.title
            if scope.steam_edition
            else store_binding.selected_title or selected.title
        )
        accepted_store_titles = (expected_title,) + (
            () if scope.steam_edition else store_binding.verified_title_aliases
        )
        if value.validated_title.casefold() not in {
            title.casefold() for title in accepted_store_titles
        }:
            raise JointStop("identity_conflict")
        source = _source(
            scope,
            stream,
            str(value.steam_app_id),
            value.canonical_source_url,
            "Steam Store — first-party product description",
            value.retrieved_at,
            value.canonical_dict(),
            synthetic,
        )
        if supplement is not None:
            if (
                source.content_sha256 != supplement.content_sha256
                or source.retrieved_at != supplement.received_at
                or value.steam_app_id != supplement.steam_app_id
            ):
                raise JointStop("identity_conflict")
            source = source.model_copy(
                update={"attribution": steam_supplement_attribution(scope)}
            )
        text_fields: tuple[tuple[str, str, JointSectionId], ...] = (
            ("short_description", value.short_description, "product_positioning"),
            ("about_text", value.about_text, "core_experience_and_differentiation"),
        )
        facts = tuple(
            _fact(
                source,
                "store_text",
                section,
                "/" + name,
                text[:4000],
                use.model_text and safe_critic_text(text[:4000], 4000),
            )
            for name, text, section in text_fields
            if text.strip()
        )
        truncated = (
            bool(value.projection_limitation_events) or len(value.about_text) > 4000
        )
        notes: tuple[str, ...] = (
            "Store descriptions are marketing statements, not player testimony.",
        )
        if truncated:
            notes += ("Store text was truncated to the declared 4000-character bound.",)
        purchase = (
            SteamPurchaseEvidence.from_projection(value)
            if value.purchase_options is not None
            else None
        )
        if purchase is not None:
            if scope.purchase_selection is not None and not (
                scope.purchase_selection.matches_catalog(purchase.catalog)
            ):
                raise JointStop("identity_conflict")
            facts += tuple(
                _fact(
                    source,
                    "steam_offer",
                    "pricing_and_promotions",
                    f"/purchase_options/offers/{index}",
                    offer.model_dump_json(),
                    use.model_metrics,
                )
                for index, offer in enumerate(purchase.catalog.offers)
            )
            notes += (
                "Steam purchase products are dated page observations, not checkout "
                "quotes. Package, bundle and application IDs are distinct; "
                "unknown contents and country remain unverified.",
            )
        return JointCollected(
            source,
            facts,
            truncated,
            notes + ("Explicit browser supplement; zero Store HTTP requests.",)
            if supplement is not None
            else notes,
            steam_purchase=purchase,
            official_site_record=(
                OfficialSiteRecord(
                    stream="steam_store",
                    source_id=source.source_id,
                    provider_source_id=source.provider_source_id,
                    values=(
                        OfficialSiteValue(
                            locator=STEAM_SITE_LOCATOR, url=value.website_url
                        ),
                    ),
                )
                if supplement is None
                and value.website_url is not None
                and scope.base_for("steam_store") is None
                else None
            ),
        )
    if stream == "steam_reviews" and isinstance(value, SteamUserReviewsCollection):
        strata = value.collected_strata
        if not strata:
            from game_market_intel.research_reports.joint_contract import JointMissing

            raise JointMissing("no_data")
        source = _source(
            scope,
            stream,
            str(value.steam_app_id),
            strata[0].endpoint,
            "Steam Reviews — bounded language and polarity sample",
            max(s.retrieved_at for s in strata),
            [s.canonical_dict() for s in strata],
            synthetic,
        )
        facts = tuple(
            _fact(
                source,
                "player_text",
                "player_feedback_themes",
                f"/{s.language_code}/{s.polarity}/{item.locator}",
                item.text,
                use.model_text,
                language=s.language_code,
                polarity=s.polarity,
            )
            for s in strata
            for item in s.items
        )
        # Discarded failed language pairs do not prove a whole-run received total.
        received = (
            sum(s.counts.received_count for s in strata) if len(strata) == 4 else None
        )
        excluded = received - len(facts) if received is not None else None
        return JointCollected(
            source,
            facts,
            len(strata) < 4 or received != len(facts),
            ("Four first-page strata; not a representative player population.",),
            received,
            excluded,
        )
    if stream == "opencritic" and isinstance(value, OpenCriticSnapshot):
        binding = value.binding
        bindings = {row.stream: row for row in scope.bindings}
        critic_binding = bindings[stream]
        steam = bindings.get("steam_store") or bindings.get("steam_reviews")
        igdb = bindings.get("igdb")
        legacy = selected.canonical_source == "IGDB"
        if legacy:
            if igdb is None or not isinstance(binding, OpenCriticBinding):
                raise JointStop("identity_conflict")
            if str(binding.igdb_id) != scope.subject_igdb_id("opencritic"):
                raise JointStop("identity_conflict")
        else:
            edge = native_edge(scope, "opencritic")
            if (
                not isinstance(binding, NativeCriticBinding)
                or binding.native_identity != edge
            ):
                raise JointStop("identity_conflict")
            if (
                edge == "wikidata"
                and binding.wikidata_id != bindings["wikidata"].provider_id
            ):
                raise JointStop("identity_conflict")
        wiki_critic = wikidata_critic_cross_id(
            scope.bindings,
            scope.subject_igdb_id("opencritic"),
            base=scope.base_for("opencritic"),
        )
        expected_method = (
            "wikidata_cross_id"
            if wiki_critic
            else "author_confirmed_candidate"
            if critic_binding.method == "author_confirmed_candidate"
            else "official_steam_cross_id"
        )
        missing_type = "opencritic_game_type_not_supplied" in (value.limitation or "")
        accepted_titles = {(critic_binding.selected_title or selected.title).casefold()}
        if wiki_critic and scope.base_for("opencritic") is None:
            accepted_titles.add(selected.title.casefold())
        if (
            str(binding.opencritic_game_id) != critic_binding.provider_id
            or binding.selection_revision != selected.revision
            or binding.steam_app_id
            != (
                int(steam.provider_id)
                if steam is not None
                and scope.steam_edition is None
                and scope.subject_igdb_id(stream) == scope.subject_igdb_id(steam.stream)
                else None
            )
            or binding.selection_method != expected_method
            or value.title.casefold() not in accepted_titles
            or (
                missing_type
                and not wiki_critic
                and not steam_critic_cross_id(scope)
                and (
                    selected.canonical_source_id != "14593"
                    or selected.title != "Hollow Knight"
                    or binding.steam_app_id != 367520
                    or binding.opencritic_game_id != 4002
                    or critic_binding.game_type != "unknown"
                    or ONE_ROOT_APPROVAL not in critic_binding.evidence_references
                    or use.version != ONE_ROOT_APPROVAL + ":opencritic"
                    or value.coverage != "partial"
                )
            )
        ):
            raise JointStop("identity_conflict")
        source = _source(
            scope,
            stream,
            str(binding.opencritic_game_id),
            value.canonical_url,
            "OpenCritic — professional critic aggregator",
            value.retrieved_at,
            value.model_dump(mode="json"),
            synthetic,
        )
        facts_list: list[JointFact] = []
        metrics = (
            ("top_critic_average", "Top Critic Average / 100"),
            ("all_numeric_review_average", "All numeric review average / 100"),
            ("critics_recommend_percent", "Critics recommend percent"),
        )
        for name, label in metrics:
            number = getattr(value, name)
            if number is not None:
                facts_list.append(
                    _fact(
                        source,
                        "critic_metric",
                        "professional_critic_evaluation",
                        "/" + name,
                        f"OpenCritic {label}: {number}; denominator unknown; "
                        "mixed-platform aggregate.",
                        use.model_metrics,
                    )
                )
        # Counts alone cannot cross the substantive evidence gate.
        for ordinal, entry in enumerate(value.reviews):
            if entry.snippet is not None and safe_critic_text(entry.snippet, 800):
                statement = json.dumps(
                    entry.model_dump(mode="json"),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                facts_list.append(
                    _fact(
                        source,
                        "critic_entry",
                        "professional_critic_evaluation",
                        f"/reviews/{ordinal}",
                        statement,
                        use.model_text,
                    )
                )
        return JointCollected(
            source,
            tuple(facts_list),
            value.coverage == "partial",
            ("High/low are score order, not sentiment; not player evidence.",)
            + ((value.limitation,) if value.limitation else ()),
            value.returned_review_count,
            value.excluded_review_count,
            critic=value,
        )
    if stream == "itad" and isinstance(value, ItadSnapshot):
        price_binding = value.binding
        edition = scope.steam_edition
        bindings = {row.stream: row for row in scope.bindings}
        igdb = bindings.get("igdb")
        steam = bindings.get("steam_store") or bindings.get("steam_reviews")
        legacy = (
            selected.canonical_source == "IGDB"
            and steam is not None
            and bindings[stream].method != "author_confirmed_candidate"
        )
        if legacy:
            if igdb is None or not isinstance(price_binding, ItadBinding):
                raise JointStop("identity_conflict")
            if str(price_binding.igdb_id) != (
                edition.igdb_id if edition else scope.subject_igdb_id("itad")
            ):
                raise JointStop("identity_conflict")
        else:
            native_edge(scope, "itad")
            if not isinstance(price_binding, NativePriceBinding):
                raise JointStop("identity_conflict")
        if (
            price_binding.itad_id != bindings[stream].provider_id
            or (
                price_binding.steam_app_id
                != (int(steam.provider_id) if steam is not None else None)
                and not (
                    isinstance(price_binding, NativePriceBinding)
                    and price_binding.native_identity == "provider"
                    and native_edge(scope, "itad") == "provider"
                )
            )
            or price_binding.selection_revision != selected.revision
            or itad_title(value.title)
            not in {
                itad_title(title)
                for title in (
                    edition.title
                    if edition
                    else bindings[stream].selected_title or selected.title,
                    *inherited_price_aliases(scope),
                )
            }
            or edition is not None
            and (
                value.title.casefold() != edition.title.casefold()
                or price_binding.steam_app_id != edition.steam_app_id
            )
        ):
            raise JointStop("identity_conflict")
        source = _source(
            scope,
            stream,
            price_binding.itad_id,
            value.canonical_url,
            "IsThereAnyDeal — dated US/Windows offers",
            value.retrieved_at,
            value.model_dump(mode="json"),
            synthetic,
        )
        if any(offer.price.currency != scope.currency for offer in value.offers):
            raise JointStop("internal_contract")
        facts = tuple(
            _fact(
                source,
                "offer",
                "pricing_and_promotions",
                f"/offers/{i}",
                json.dumps(
                    {"country": "US", **offer.model_dump(mode="json")},
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
                use.model_metrics,
            )
            for i, offer in enumerate(value.offers)
        )
        return JointCollected(
            source,
            facts,
            value.coverage == "partial",
            ("Dated US/USD/Windows offers; affiliate URLs preserved.",),
            len(value.offers) + len(value.omissions),
            len(value.omissions),
            prices=value,
        )
    raise JointStop("internal_contract")
