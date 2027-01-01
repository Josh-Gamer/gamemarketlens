"""Single transaction attempt; no retries, secret discovery or Web identity reuse."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, Literal

from game_market_intel.account_disablement import (
    REVISION,
    DisablementError,
    DisablementRequest,
    DisablementResult,
    InspectionResult,
    utc_now,
)
from game_market_intel.account_export import ExportError, ExportTarget
from game_market_intel.storage.postgresql.account_disablement_catalog import (
    CATALOG_TABLES,
    DISABLEMENT_CATALOG_SHA256,
    DISABLEMENT_CATALOG_SQL,
    DISABLEMENT_FUNCTIONS,
)
from game_market_intel.storage.postgresql.account_export import (
    Connection,
    remote_connection,
)
from game_market_intel.storage.postgresql.discovery_alias_catalog import (
    ALIAS_CATALOG_SHA256,
)
from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    RECOVERY_CATALOG_SHA256,
    RECOVERY_CATALOG_SQL,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    _JOINT_SQL,
    _R1_SQL,
    _R5_SQL,
    _USABILITY_SQL,
    ALL_FUNCTIONS,
    ALL_TABLES,
    JOINT_CATALOG_SHA256,
    JOINT_FUNCTIONS,
    JOINT_TABLES,
    OPENCRITIC_CATALOG_SHA256,
    PASSWORD_CATALOG_SHA256,
    TRANSITION_CATALOG_SHA256,
    TRANSITION_FUNCTIONS,
    TRANSITION_TABLES,
    USABILITY_CATALOG_SHA256,
    USABILITY_FUNCTIONS,
    USABILITY_TABLES,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    CATALOG_SQL,
    COST_FUNCTIONS,
    COST_TABLES,
    catalog_fingerprint,
)


class CommittedDisablementError(DisablementError):
    def __init__(self, result: DisablementResult) -> None:
        self.result = result
        super().__init__("committed_receipt_incomplete")


def connect_operator(request: DisablementRequest, password: str) -> Connection:
    # Reuse only explicit TLS transport validation, never export reader admission.
    target = ExportTarget(
        host=request.target.host,
        port=request.target.port,
        database=request.target.database,
        reader=request.target.operator,
        ca_file=request.target.ca_file,
    )
    try:
        return remote_connection(target, password)
    except ExportError as error:
        raise DisablementError(error.category) from None


def _catalog(
    connection: Connection, sql: str, tables: list[str], functions: list[str]
) -> str:
    statement = sql.replace(":tables", "%(tables)s").replace(
        ":functions", "%(functions)s"
    )
    row = connection.execute(
        statement, {"tables": tables, "functions": functions}
    ).fetchone()
    if row is None:
        raise DisablementError("denied")
    catalog = next(iter(row.values()))
    return catalog_fingerprint(catalog)


def _password_catalog(connection: Connection, revision: str) -> None:
    if revision in {
        "gml-security-v26-administration",
        "gml-security-v27-controlled-policy",
        "gml-security-v28-account-restoration",
        "gml-security-v29-administration-notifications",
        "gml-security-v30-bound-completion",
        "gml-security-v31-competition",
        "gml-security-v32-competition-product",
        "gml-security-v33-automatic-research",
        "gml-security-v34-report-custody",
        "gml-security-v35-ordinary-research",
        "gml-security-v36-product-expiry",
        "gml-security-v37-strategy-timing",
        "gml-security-v38-semantic-validation",
        "gml-security-v39-product-queue",
        "gml-security-v40-model-capacity",
        "gml-security-v41-historical-risk",
        "gml-security-v42-durable-artwork",
        "gml-security-v43-news-product",
        "gml-security-v44-administration-freshness",
        "gml-security-v45-product-outcomes",
        "gml-security-v46-commercial-product",
        "gml-security-v47-official-events",
        "gml-security-v48-continuing-web",
        "gml-security-v49-web-wait",
        "gml-security-v50-wait-verification",
        "gml-security-v51-news-recovery",
        "gml-security-v52-strategic-wait",
        "gml-security-v53-event-semantics",
        "gml-security-v54-commercial-regeneration",
        "gml-security-v55-root-wait",
        "gml-security-v56-password-probe",
        "gml-security-v57-saved-read-locks",
        "gml-security-v58-model-followup",
        "gml-security-v60-selected-sites",
        "gml-security-v61-site-accounting",
        "gml-security-v62-event-funding",
        "gml-security-v63-event-review-output",
        "gml-security-v64-saved-event-review",
        "gml-security-v65-saved-review-budget",
        "gml-security-v66-event-source-isolation",
        "gml-security-v67-device-sessions",
        "gml-security-v68-historical-search",
        "gml-security-v69-report-stage-recovery",
        "gml-security-v70-verified-official-sites",
        "gml-security-v71-request-site-refresh",
        "gml-security-v72-market-differences",
        "gml-security-v73-quality-study",
        "gml-security-v74-paired-report-trial",
        "gml-security-v75-price-refresh",
        "gml-security-v76-paired-followup",
        "gml-security-v77-eligible-price-refresh",
        "gml-security-v78-site-claim-binding",
        "gml-security-v79-late-usage-wait",
        "gml-security-v80-closed-source-fees",
        "gml-security-v81-event-reservation",
        "gml-security-v82-post-review-study",
        "gml-security-v83-saved-quality-study",
        "gml-security-v84-reader-final-study",
        "gml-security-v85-reader-item-study",
        "gml-security-v86-second-game-study",
        "gml-security-v87-corrected-game-study",
        "gml-security-v88-factorio-study",
        "gml-security-v89-hollow-knight-study",
        "gml-security-v90-language-finals",
        "gml-security-v91-final-repair",
        "gml-security-v92-receipt-binding",
        "gml-security-v93-traditional-final",
        "gml-security-v94-simplified-repair",
        "gml-security-v95-traditional-repair",
        "gml-security-v96-reviewed-reading",
        "gml-security-v97-cohort-study",
        "gml-security-v98-valley-review",
        "gml-security-v99-valley-redelivery",
        "gml-security-v100-valley-pdf-delivery",
        "gml-security-v101-valley-quote-review",
        "gml-security-v102-returned-steam-readings",
        "gml-security-v103-scoped-language-finals",
        "gml-security-v104-scoped-reading",
        "gml-security-v105-remaining-language-finals",
        "gml-security-v106-first-editions",
        "gml-security-v107-attribution-finals",
        "gml-security-v108-save-feedback-final",
        "gml-security-v109-remaining-editions",
        "gml-security-v110-valley-passage-repair",
        "gml-security-v111-factorio-synthesis",
        "gml-security-v112-factorio-comparison",
        "gml-security-v113-qualified-feedback",
        "gml-security-v114-literal-feedback",
        "gml-security-v115-blind-editions",
        "gml-security-v116-after-final",
        "gml-security-v117-edition-scope",
        "gml-security-v118-first-delivery",
        "gml-security-v119-reading-history",
        "gml-security-v120-closed-edition-reading",
        "gml-security-v121-saved-reading-amendment",
        "gml-security-v122-reading-continuation",
        "gml-security-v123-verified-reading",
        "gml-security-v124-reading-recovery",
        "gml-security-v125-coverage-editions",
        "gml-security-v126-controlled-pairs",
        "gml-security-v127-source-checkpoints",
        "gml-security-v128-application-lookup",
        "gml-security-v129-provider-turns",
        "gml-security-v130-search-observation",
        "gml-security-v131-product-observation",
        "gml-security-v132-provider-intervals",
        "gml-security-v133-provider-disposition",
        "gml-security-v134-provider-intake",
        "gml-security-v135-study-continuation",
        "gml-security-v136-cited-custody",
        "gml-security-v137-source-review",
        "gml-security-v138-study-transfer",
        "gml-security-v139-acquisition-lease",
        "gml-security-v140-retained-draft",
        "gml-security-v141-draft-recheck",
        "gml-security-v142-review-resume",
        "gml-security-v143-review-revisit",
        "gml-security-v144-inventory-transfer",
        "gml-security-v145-review-transfer",
        "gml-security-v146-key-order",
        "gml-security-v147-scoped-review",
        "gml-security-v148-client-delivery",
        "gml-security-v149-sealed-pair",
        "gml-security-v150-lookup-retry",
        "gml-security-v151-source-lease",
        "gml-security-v152-observer-retry",
        "gml-security-v153-comparison-resume",
        "gml-security-v154-citation-recovery",
        "gml-security-v155-dispatch-recovery",
        "gml-security-v156-registered-recovery",
        "gml-security-v157-standing-extension",
        "gml-security-v158-operator-recovery",
        "gml-security-v159-seal-recovery",
        "gml-security-v160-third-recovery",
        "gml-security-v161-frozen-segments",
        "gml-security-v162-independent-panel",
        "gml-security-v163-combined-panel",
        "gml-security-v164-ordered-panel",
        "gml-security-v165-citation-panel",
        "gml-security-v166-replacement-panel",
        "gml-security-v167-choice-panel",
        "gml-security-v168-panel-execution",
        "gml-security-v169-panel-recovery",
        "gml-security-v170-panel-inline",
        "gml-security-v171-panel-blocks",
        "gml-security-v172-panel-renewal",
        "gml-security-v173-panel-assessment",
        "gml-security-v174-standing-followon",
        "gml-security-v175-review-preparation",
        "gml-security-v176-observation-validity",
        "gml-security-v177-standing-final",
        "gml-security-v178-standing-continuation",
        "gml-security-v179-standing-successor",
        "gml-security-v180-standing-resume",
        "gml-security-v181-standing-reentry",
        "gml-security-v182-standing-return",
        "gml-security-v183-position-zero",
        "gml-security-v184-standing-tenth",
        "gml-security-v185-standing-eleventh",
        "gml-security-v186-standing-twelfth",
        "gml-security-v187-standing-successions",
        "gml-security-v188-standing-expired",
        "gml-security-v189-standing-replacement",
    }:
        from game_market_intel.storage.postgresql import administration_operator_catalog

        try:
            administration_operator_catalog.admit_operator_administration_catalog(
                connection,
                controlled=revision == "gml-security-v27-controlled-policy",
                restoration=revision == "gml-security-v28-account-restoration",
                notifications=revision
                == "gml-security-v29-administration-notifications",
                completion=revision == "gml-security-v30-bound-completion",
                competition=revision == "gml-security-v31-competition",
                competition_product=revision == "gml-security-v32-competition-product",
                automatic_research=revision == "gml-security-v33-automatic-research",
                report_custody=revision == "gml-security-v34-report-custody",
                ordinary_research=revision == "gml-security-v35-ordinary-research",
                product_expiry=revision == "gml-security-v36-product-expiry",
                strategy_timing=revision == "gml-security-v37-strategy-timing",
                semantic_validation=revision == "gml-security-v38-semantic-validation",
                product_queue=revision == "gml-security-v39-product-queue",
                model_capacity=revision == "gml-security-v40-model-capacity",
                historical_risk=revision == "gml-security-v41-historical-risk",
                durable_artwork=revision == "gml-security-v42-durable-artwork",
                news_product=revision == "gml-security-v43-news-product",
                administration_freshness=(
                    revision == "gml-security-v44-administration-freshness"
                ),
                product_outcomes=revision == "gml-security-v45-product-outcomes",
                commercial_product=revision == "gml-security-v46-commercial-product",
                official_events=revision == "gml-security-v47-official-events",
                continuing_web=revision == "gml-security-v48-continuing-web",
                web_wait=revision == "gml-security-v49-web-wait",
                wait_verification=revision == "gml-security-v50-wait-verification",
                news_recovery=revision == "gml-security-v51-news-recovery",
                strategic_wait=revision == "gml-security-v52-strategic-wait",
                event_semantics=revision == "gml-security-v53-event-semantics",
                commercial_regeneration=revision
                == "gml-security-v54-commercial-regeneration",
                root_wait=revision == "gml-security-v55-root-wait",
                password_probe=(revision == "gml-security-v56-password-probe"),
                saved_read_locks=revision == "gml-security-v57-saved-read-locks",
                model_followup=revision == "gml-security-v58-model-followup",
                selected_sites=revision == "gml-security-v60-selected-sites",
                site_accounting=revision == "gml-security-v61-site-accounting",
                event_funding=revision == "gml-security-v62-event-funding",
                event_review_output=revision == "gml-security-v63-event-review-output",
                saved_event_review=revision == "gml-security-v64-saved-event-review",
                saved_review_budget=revision == "gml-security-v65-saved-review-budget",
                event_source_isolation=revision
                == "gml-security-v66-event-source-isolation",
                device_sessions=revision == "gml-security-v67-device-sessions",
                historical_search=revision == "gml-security-v68-historical-search",
                report_stage_recovery=revision
                == "gml-security-v69-report-stage-recovery",
                verified_sites=revision == "gml-security-v70-verified-official-sites",
                request_site_refresh=revision
                == "gml-security-v71-request-site-refresh",
                market_versions=revision == "gml-security-v72-market-differences",
                quality_study=revision == "gml-security-v73-quality-study",
                paired_report=revision == "gml-security-v74-paired-report-trial",
                price_refresh=revision == "gml-security-v75-price-refresh",
                followup_study=revision == "gml-security-v76-paired-followup",
                eligible_price_refresh=revision
                == "gml-security-v77-eligible-price-refresh",
                site_claim_binding=revision == "gml-security-v78-site-claim-binding",
                late_usage_wait=revision == "gml-security-v79-late-usage-wait",
                closed_source_fees=revision == "gml-security-v80-closed-source-fees",
                event_reservation=revision == "gml-security-v81-event-reservation",
                postreview_study=revision == "gml-security-v82-post-review-study",
                saved_study=revision == "gml-security-v83-saved-quality-study",
                reader_study=revision == "gml-security-v84-reader-final-study",
                row_study=revision == "gml-security-v85-reader-item-study",
                game_study=revision == "gml-security-v86-second-game-study",
                corrected_game=revision == "gml-security-v87-corrected-game-study",
                factorio=revision == "gml-security-v88-factorio-study",
                hollow_knight=revision == "gml-security-v89-hollow-knight-study",
                language_finals=revision == "gml-security-v90-language-finals",
                final_repair=revision == "gml-security-v91-final-repair",
                receipt_binding=revision == "gml-security-v92-receipt-binding",
                traditional_final=revision == "gml-security-v93-traditional-final",
                simplified_repair=revision == "gml-security-v94-simplified-repair",
                traditional_repair=revision == "gml-security-v95-traditional-repair",
                reviewed_reading=revision == "gml-security-v96-reviewed-reading",
                cohort_study=revision == "gml-security-v97-cohort-study",
                valley_review=revision == "gml-security-v98-valley-review",
                valley_redelivery=revision == "gml-security-v99-valley-redelivery",
                valley_pdf_delivery=revision == "gml-security-v100-valley-pdf-delivery",
                valley_quote_review=revision == "gml-security-v101-valley-quote-review",
                returned_quotes=revision == "gml-security-v102-returned-steam-readings",
                scoped_finals=revision == "gml-security-v103-scoped-language-finals",
                scoped_reading=revision == "gml-security-v104-scoped-reading",
                remaining_finals=revision
                == "gml-security-v105-remaining-language-finals",
                first_editions=revision == "gml-security-v106-first-editions",
                attribution_finals=revision == "gml-security-v107-attribution-finals",
                save_feedback=revision == "gml-security-v108-save-feedback-final",
                remaining_editions=revision == "gml-security-v109-remaining-editions",
                valley_passage_repair=revision
                == "gml-security-v110-valley-passage-repair",
                factorio_synthesis=revision == "gml-security-v111-factorio-synthesis",
                factorio_comparison=revision == "gml-security-v112-factorio-comparison",
                qualified_feedback=revision == "gml-security-v113-qualified-feedback",
                literal_feedback=revision == "gml-security-v114-literal-feedback",
                blind_editions=revision == "gml-security-v115-blind-editions",
                after_final=revision == "gml-security-v116-after-final",
                edition_scope=revision == "gml-security-v117-edition-scope",
                prepublication=revision == "gml-security-v118-first-delivery",
                reading_history=revision == "gml-security-v119-reading-history",
                closed_reading=revision == "gml-security-v120-closed-edition-reading",
                reading_amendment=revision
                == "gml-security-v121-saved-reading-amendment",
                reading_continuation=revision
                == "gml-security-v122-reading-continuation",
                verified_reading=revision == "gml-security-v123-verified-reading",
                reading_recovery=revision == "gml-security-v124-reading-recovery",
                coverage_editions=revision == "gml-security-v125-coverage-editions",
                controlled_pairs=revision == "gml-security-v126-controlled-pairs",
                source_checkpoints=revision == "gml-security-v127-source-checkpoints",
                application_lookup=revision == "gml-security-v128-application-lookup",
                provider_turns=revision == "gml-security-v129-provider-turns",
                search_observation=revision == "gml-security-v130-search-observation",
                product_observation=revision == "gml-security-v131-product-observation",
                provider_intervals=revision == "gml-security-v132-provider-intervals",
                provider_disposition=revision
                == "gml-security-v133-provider-disposition",
                provider_intake=revision == "gml-security-v134-provider-intake",
                study_continuation=revision == "gml-security-v135-study-continuation",
                cited_custody=revision == "gml-security-v136-cited-custody",
                source_review=revision == "gml-security-v137-source-review",
                transfer=revision == "gml-security-v138-study-transfer",
                acquisition=revision == "gml-security-v139-acquisition-lease",
                draft=revision == "gml-security-v140-retained-draft",
                recheck=revision == "gml-security-v141-draft-recheck",
                resume=revision == "gml-security-v142-review-resume",
                revisit=revision == "gml-security-v143-review-revisit",
                inventory_transfer=revision == "gml-security-v144-inventory-transfer",
                review_transfer=revision == "gml-security-v145-review-transfer",
                key_order=revision == "gml-security-v146-key-order",
                recheck_transfer=revision == "gml-security-v147-scoped-review",
                standing_delivery=revision == "gml-security-v148-client-delivery",
                sealed_pair=revision == "gml-security-v149-sealed-pair",
                lookup_retry=revision == "gml-security-v150-lookup-retry",
                source_lease=revision == "gml-security-v151-source-lease",
                observer_retry=revision == "gml-security-v152-observer-retry",
                comparison_resume=revision == "gml-security-v153-comparison-resume",
                citation_recovery=revision == "gml-security-v154-citation-recovery",
                dispatch_recovery=revision == "gml-security-v155-dispatch-recovery",
                registered_recovery=revision == "gml-security-v156-registered-recovery",
                standing_extension=revision == "gml-security-v157-standing-extension",
                operator_recovery=revision == "gml-security-v158-operator-recovery",
                seal_recovery=revision == "gml-security-v159-seal-recovery",
                third_recovery=revision == "gml-security-v160-third-recovery",
                frozen_segments=revision == "gml-security-v161-frozen-segments",
                independent_panel=revision == "gml-security-v162-independent-panel",
                combined_panel=revision == "gml-security-v163-combined-panel",
                ordered_panel=revision == "gml-security-v164-ordered-panel",
                citation_panel=revision == "gml-security-v165-citation-panel",
                replacement_panel=revision == "gml-security-v166-replacement-panel",
                choice_panel=revision == "gml-security-v167-choice-panel",
                panel_execution=revision == "gml-security-v168-panel-execution",
                panel_recovery=revision == "gml-security-v169-panel-recovery",
                panel_inline=revision == "gml-security-v170-panel-inline",
                panel_blocks=revision == "gml-security-v171-panel-blocks",
                panel_renewal=revision == "gml-security-v172-panel-renewal",
                panel_retirement=revision == "gml-security-v173-panel-assessment",
                standing_followon=revision == "gml-security-v174-standing-followon",
                review_preparation=revision == "gml-security-v175-review-preparation",
                observation_validity=revision
                == "gml-security-v176-observation-validity",
                standing_final=revision == "gml-security-v177-standing-final",
                standing_continuation=revision
                == "gml-security-v178-standing-continuation",
                standing_successor=revision == "gml-security-v179-standing-successor",
                standing_resume=revision == "gml-security-v180-standing-resume",
                standing_reentry=revision == "gml-security-v181-standing-reentry",
                standing_return=revision == "gml-security-v182-standing-return",
                position_zero=revision == "gml-security-v183-position-zero",
                standing_tenth=revision == "gml-security-v184-standing-tenth",
                standing_eleventh=revision == "gml-security-v185-standing-eleventh",
                standing_twelfth=revision == "gml-security-v186-standing-twelfth",
                standing_successions=revision
                == "gml-security-v187-standing-successions",
                standing_expired=revision == "gml-security-v188-standing-expired",
                standing_replacement=revision
                == "gml-security-v189-standing-replacement",
            )
        except ValueError:
            raise DisablementError("denied") from None
        return
    trial = revision == "gml-security-v2-trial"
    wikidata = revision == "gml-security-v5-wikidata"
    native = revision == "gml-security-v4-native"
    visual = revision == "gml-security-v6-native-visual"
    discovery_recovery = revision == "gml-security-v7-discovery-recovery"
    session_idle60 = revision == "gml-security-v25-session-idle60"
    session_intent = session_idle60 or revision == "gml-security-v24-session-intent"
    source_schedule = session_intent or revision == "gml-security-v23-source-schedule"
    queue_budget = source_schedule or revision == "gml-security-v22-queue-budget"
    daily_product = queue_budget or revision == "gml-security-v21-daily-product"
    automatic_recovery = daily_product or revision == "gml-security-v20-auto-recovery"
    cost_input = automatic_recovery or revision == "gml-security-v19-cost-input"
    finite_risk = cost_input or revision == "gml-security-v18-finite-risk"
    model_queue = finite_risk or revision == "gml-security-v17-model-queue"
    model_risk = model_queue or revision == "gml-security-v16-model-risk"
    model_execution = model_risk or revision == "gml-security-v15-model-execution"
    model_recovery = model_execution or revision == "gml-security-v14-model-recovery"
    strategy = model_recovery or revision == "gml-security-v13-strategic-research"
    visual_read = strategy or revision == "gml-security-v12-visual-read"
    language_versions = visual_read or revision == "gml-security-v11-language-versions"
    joint_recovery = language_versions or revision == "gml-security-v10-joint-recovery"
    translation = joint_recovery or revision == "gml-security-v9-report-translation"
    discovery_alias = translation or revision == "gml-security-v8-discovery-alias"
    private = (
        discovery_alias
        or discovery_recovery
        or visual
        or wikidata
        or native
        or revision == "gml-security-v3-private"
    )
    if trial or private:
        revision = "gml-security-v1"
    if revision in {
        "r5ir0022",
        "r5pc0023",
        "r5pt0024",
        "r5ae0025",
        "r5ri0026",
        "r5na0027",
        "gml-security-v1",
    }:
        from game_market_intel.storage.postgresql.password_revalidation_catalog import (
            ABSENCE_CATALOG_SHA256,
            ABSENCE_FUNCTIONS,
            ABSENCE_SQL,
            ABSENCE_TABLES,
            ACCOUNT_ERRORS_CATALOG_SHA256,
            CAPACITY_CATALOG_SHA256,
            CAPACITY_SQL,
            REVALIDATION_CATALOG_SHA256,
            REVALIDATION_FUNCTIONS,
            REVALIDATION_SQL,
            REVALIDATION_TABLES,
            REVOCATION_READ_CATALOG_SHA256,
            TOKEN_PACING_CATALOG_SHA256,
        )
        from game_market_intel.storage.postgresql.security_contract import (
            SECURITY_CATALOG_SHA256,
            SECURITY_FUNCTION,
            SECURITY_SQL,
        )

        sql, tables, functions, expected = (
            REVALIDATION_SQL if revision == "r5ir0022" else CAPACITY_SQL,
            USABILITY_TABLES | REVALIDATION_TABLES,
            USABILITY_FUNCTIONS | REVALIDATION_FUNCTIONS,
            {
                "r5ir0022": REVALIDATION_CATALOG_SHA256,
                "r5pc0023": CAPACITY_CATALOG_SHA256,
                "r5pt0024": TOKEN_PACING_CATALOG_SHA256,
                "r5ae0025": ACCOUNT_ERRORS_CATALOG_SHA256,
                "r5ri0026": REVOCATION_READ_CATALOG_SHA256,
                "r5na0027": ABSENCE_CATALOG_SHA256,
                "gml-security-v1": SECURITY_CATALOG_SHA256,
            }[revision],
        )
        if revision in {"r5na0027", "gml-security-v1"}:
            sql = ABSENCE_SQL
            tables = tables | ABSENCE_TABLES
            functions = functions | ABSENCE_FUNCTIONS
        if revision == "gml-security-v1":
            sql = SECURITY_SQL
            functions = functions | {SECURITY_FUNCTION}
    elif revision == "r5su0021":
        sql, tables, functions, expected = (
            _USABILITY_SQL,
            USABILITY_TABLES,
            USABILITY_FUNCTIONS,
            USABILITY_CATALOG_SHA256,
        )
    elif revision == "r4jg0020":
        sql, tables, functions, expected = (
            _JOINT_SQL,
            JOINT_TABLES,
            JOINT_FUNCTIONS,
            JOINT_CATALOG_SHA256,
        )
    elif revision in {"r1lm0018", "r4oc0019"}:
        sql, tables, functions, expected = (
            _R1_SQL,
            TRANSITION_TABLES,
            TRANSITION_FUNCTIONS,
            OPENCRITIC_CATALOG_SHA256
            if revision == "r4oc0019"
            else TRANSITION_CATALOG_SHA256,
        )
    else:
        sql, tables, functions, expected = (
            _R5_SQL,
            ALL_TABLES,
            ALL_FUNCTIONS,
            PASSWORD_CATALOG_SHA256,
        )
    statement = sql.replace(":tables", "%(tables)s").replace(
        ":functions", "%(functions)s"
    )
    row = connection.execute(
        statement, {"tables": sorted(tables), "functions": sorted(functions)}
    ).fetchone()
    if row is None:
        raise DisablementError("denied")
    triggers = connection.execute("""
        SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid) AS definition
        FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='gmi' AND NOT t.tgisinternal
        ORDER BY c.relname,t.tgname LIMIT 4
    """).fetchall()
    snapshot = {
        "catalog": next(iter(row.values())),
        "triggers": [
            [item["relname"], item["tgname"], item["definition"]] for item in triggers
        ],
    }
    if private:
        from game_market_intel.storage.postgresql.private_research_catalog import (
            PRIVATE_CATALOG_FUNCTIONS,
            PRIVATE_CATALOG_SHA256,
            PRIVATE_CATALOG_SQL,
            PRIVATE_TABLES,
        )

        private_row = connection.execute(
            PRIVATE_CATALOG_SQL.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": sorted(PRIVATE_TABLES),
                "functions": sorted(PRIVATE_CATALOG_FUNCTIONS),
            },
        ).fetchone()
        if private_row is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "private": next(iter(private_row.values()))}
        if discovery_recovery or discovery_alias:
            from game_market_intel.storage.postgresql.discovery_recovery_schema import (
                RECOVERY_TABLE,
            )

            recovery_row = connection.execute(
                RECOVERY_CATALOG_SQL.replace(":tables", "%(tables)s").replace(
                    ":functions", "%(functions)s"
                ),
                {
                    "tables": [RECOVERY_TABLE],
                    "functions": [
                        "inspect_discovery_recovery",
                        "pending_discovery_recovery",
                        "recover_discovery_operation",
                    ],
                },
            ).fetchone()
            if recovery_row is None:
                raise DisablementError("denied")
            snapshot = {"base": snapshot, "recovery": next(iter(recovery_row.values()))}
            expected = (
                ALIAS_CATALOG_SHA256 if discovery_alias else RECOVERY_CATALOG_SHA256
            )
        elif visual:
            from game_market_intel.storage.postgresql.native_visual_catalog import (
                NATIVE_VISUAL_CATALOG_SHA256,
            )

            expected = NATIVE_VISUAL_CATALOG_SHA256
        elif wikidata:
            from game_market_intel.storage.postgresql.wikidata_response_catalog import (
                WIKIDATA_CATALOG_SHA256,
            )

            expected = WIKIDATA_CATALOG_SHA256
        elif native:
            from game_market_intel.storage.postgresql.native_identity_catalog import (
                NATIVE_CATALOG_SHA256,
            )

            expected = NATIVE_CATALOG_SHA256
        else:
            expected = PRIVATE_CATALOG_SHA256
    elif trial:
        from game_market_intel.storage.postgresql.research_trial_catalog import (
            TRIAL_CATALOG_SHA256,
            TRIAL_CATALOG_SQL,
            TRIAL_FUNCTIONS,
            TRIAL_TABLES,
        )

        trial_row = connection.execute(
            TRIAL_CATALOG_SQL.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {"tables": sorted(TRIAL_TABLES), "functions": sorted(TRIAL_FUNCTIONS)},
        ).fetchone()
        if trial_row is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "trial": next(iter(trial_row.values()))}
        expected = TRIAL_CATALOG_SHA256
    if translation:
        from game_market_intel.storage.postgresql.report_translation_catalog import (
            ALL_TRIGGERS_SQL,
            FUNCTIONS,
            TRANSLATION_CATALOG_SHA256,
            TRANSLATION_CATALOG_SQL,
            TRIGGERS_SQL,
        )
        from game_market_intel.storage.postgresql.report_translation_schema import (
            TABLES,
        )

        translation_sql = TRANSLATION_CATALOG_SQL
        if language_versions:
            from game_market_intel.storage.postgresql.report_language_catalog import (
                LANGUAGE_TRANSLATION_SQL,
            )

            translation_sql = LANGUAGE_TRANSLATION_SQL
        if strategy:
            from game_market_intel.storage.postgresql.strategy_catalog import (
                ALL_TRIGGERS_SQL as STRATEGY_TRIGGERS_SQL,
            )

            ALL_TRIGGERS_SQL = STRATEGY_TRIGGERS_SQL
        projections: dict[str, Any] = {}
        queries: tuple[tuple[str, str, dict[str, Any] | None], ...] = (
            (
                "translation",
                translation_sql,
                {"tables": list(TABLES), "functions": list(FUNCTIONS)},
            ),
            ("retention_triggers", TRIGGERS_SQL, None),
            ("all_triggers", ALL_TRIGGERS_SQL, None),
        )
        for key, query, parameters in queries:
            result = connection.execute(
                query.replace(":tables", "%(tables)s").replace(
                    ":functions", "%(functions)s"
                ),
                parameters,
            ).fetchone()
            if result is None:
                raise DisablementError("denied")
            projections[key] = next(iter(result.values()))
        snapshot = {"base": snapshot, **projections}
        expected = TRANSLATION_CATALOG_SHA256
        if joint_recovery:
            from game_market_intel.storage.postgresql.joint_recovery_catalog import (
                JOINT_RECOVERY_CATALOG_SHA256,
            )

            expected = JOINT_RECOVERY_CATALOG_SHA256
    if language_versions:
        from game_market_intel.storage.postgresql import (
            report_language_catalog,
            test_account_catalog,
            test_account_schema,
        )

        additions: dict[str, Any] = {}
        for key, query, parameters in (
            (
                "product_policy",
                test_account_catalog.TEST_ACCOUNT_CATALOG_SQL,
                {
                    "tables": list(test_account_schema.TABLES),
                    "functions": list(test_account_schema.FUNCTIONS),
                },
            ),
            (
                "language_versions",
                report_language_catalog.LANGUAGE_CATALOG_SQL,
                {"tables": [], "functions": list(report_language_catalog.FUNCTIONS)},
            ),
        ):
            result = connection.execute(
                query.replace(":tables", "%(tables)s").replace(
                    ":functions", "%(functions)s"
                ),
                parameters,
            ).fetchone()
            if result is None:
                raise DisablementError("denied")
            additions[key] = next(iter(result.values()))
        snapshot = {"base": snapshot, **additions}
        if visual_read:
            from game_market_intel.storage.postgresql.visual_read_catalog import (
                VISUAL_READ_CATALOG_SHA256,
            )

            expected = VISUAL_READ_CATALOG_SHA256
        else:
            expected = report_language_catalog.LANGUAGE_CATALOG_SHA256
    if strategy:
        from game_market_intel.storage.postgresql import strategy_catalog
        from game_market_intel.storage.postgresql.strategy_schema import (
            TABLES as STRATEGY_TABLES,
        )

        query = strategy_catalog.STRATEGY_CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": [*STRATEGY_TABLES, "strategy_recoveries"],
                "functions": list(strategy_catalog.FUNCTIONS),
            },
        ).fetchone()
        if result is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "strategy": next(iter(result.values()))}
        expected = strategy_catalog.STRATEGY_CATALOG_SHA256
    if model_recovery:
        from game_market_intel.storage.postgresql import (
            model_recovery_catalog,
            model_recovery_schema,
        )

        query = model_recovery_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": list(model_recovery_schema.TABLES),
                "functions": list(model_recovery_schema.FUNCTIONS),
            },
        ).fetchone()
        if result is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "model_recovery": next(iter(result.values()))}
        expected = model_recovery_catalog.MODEL_RECOVERY_CATALOG_SHA256
    if model_execution:
        from game_market_intel.storage.postgresql import (
            model_execution_catalog,
            model_execution_schema,
        )

        query = model_execution_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": list(model_execution_schema.TABLES),
                "functions": list(model_execution_schema.FUNCTIONS),
            },
        ).fetchone()
        if result is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "model_execution": next(iter(result.values()))}
        expected = model_execution_catalog.MODEL_EXECUTION_CATALOG_SHA256
    if model_risk:
        from game_market_intel.storage.postgresql import (
            model_risk_catalog,
            model_risk_schema,
        )

        query = model_risk_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": list(model_risk_schema.TABLES),
                "functions": list(model_risk_schema.FUNCTIONS),
            },
        ).fetchone()
        risk_triggers = connection.execute(model_risk_catalog.TRIGGERS_SQL).fetchone()
        if result is None or risk_triggers is None:
            raise DisablementError("denied")
        snapshot = {
            "base": snapshot,
            "model_risk": next(iter(result.values())),
            "triggers": next(iter(risk_triggers.values())),
        }
        expected = model_risk_catalog.MODEL_RISK_CATALOG_SHA256
    if model_queue:
        from game_market_intel.storage.postgresql import (
            model_queue_catalog,
            model_queue_schema,
        )

        query = model_queue_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": list(model_queue_schema.TABLES),
                "functions": list(model_queue_schema.FUNCTIONS),
            },
        ).fetchone()
        queue_triggers = connection.execute(
            model_queue_catalog.QUEUE_TRIGGERS_SQL
        ).fetchone()
        if result is None or queue_triggers is None:
            raise DisablementError("denied")
        snapshot = {
            "base": snapshot,
            "model_queue": next(iter(result.values())),
            "triggers": next(iter(queue_triggers.values())),
        }
        expected = model_queue_catalog.MODEL_QUEUE_CATALOG_SHA256
    if finite_risk:
        from game_market_intel.storage.postgresql.finite_model_risk_catalog import (
            FINITE_RISK_CATALOG_SHA256,
        )

        expected = FINITE_RISK_CATALOG_SHA256
    if cost_input:
        from game_market_intel.storage.postgresql import (
            cost_input_catalog,
            cost_input_schema,
        )

        query = cost_input_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {"tables": [], "functions": list(cost_input_schema.FUNCTIONS)},
        ).fetchone()
        if result is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "cost_input": next(iter(result.values()))}
        expected = cost_input_catalog.COST_INPUT_CATALOG_SHA256
    if automatic_recovery:
        from game_market_intel.storage.postgresql import (
            automatic_recovery_catalog,
            automatic_recovery_schema,
        )

        query = automatic_recovery_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": list(automatic_recovery_schema.TABLES),
                "functions": list(automatic_recovery_schema.FUNCTIONS),
            },
        ).fetchone()
        if result is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "automatic_recovery": next(iter(result.values()))}
        expected = automatic_recovery_catalog.AUTOMATIC_RECOVERY_SHA256
    if daily_product:
        from game_market_intel.storage.postgresql import daily_product_catalog

        query = daily_product_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": list(daily_product_catalog.TABLES),
                "functions": list(daily_product_catalog.FUNCTIONS),
            },
        ).fetchone()
        all_triggers = connection.execute(daily_product_catalog.TRIGGERS_SQL).fetchone()
        if result is None or all_triggers is None:
            raise DisablementError("denied")
        snapshot = {
            "base": snapshot,
            "daily_product": next(iter(result.values())),
            "all_triggers": next(iter(all_triggers.values())),
        }
        expected = daily_product_catalog.DAILY_PRODUCT_SHA256
        if queue_budget:
            from game_market_intel.storage.postgresql import model_queue_budget_catalog

            expected = model_queue_budget_catalog.QUEUE_BUDGET_SHA256
    if source_schedule:
        from game_market_intel.storage.postgresql import source_schedule_catalog

        query = source_schedule_catalog.CATALOG_SQL
        result = connection.execute(
            query.replace(":tables", "%(tables)s").replace(
                ":functions", "%(functions)s"
            ),
            {
                "tables": list(source_schedule_catalog.TABLES),
                "functions": list(source_schedule_catalog.FUNCTIONS),
            },
        ).fetchone()
        if result is None:
            raise DisablementError("denied")
        snapshot = {"base": snapshot, "source_schedule": next(iter(result.values()))}
        expected = source_schedule_catalog.SOURCE_SCHEDULE_SHA256
        if session_intent:
            from game_market_intel.storage.postgresql import session_intent_read_catalog

            expected = session_intent_read_catalog.SESSION_INTENT_SHA256
        if session_idle60:
            from game_market_intel.storage.postgresql import session_idle60_catalog

            expected = session_idle60_catalog.SESSION_IDLE60_SHA256
    if catalog_fingerprint(snapshot) != expected:
        raise DisablementError("denied")


def admit_operator(connection: Connection, request: DisablementRequest) -> None:
    identity = connection.execute("""
        SELECT current_database() AS database,session_user AS login,
            current_user AS current,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,
            rolreplication,rolbypassrls
        FROM pg_catalog.pg_roles WHERE rolname=session_user
    """).fetchone()
    if identity != dict(
        database=request.target.database,
        login=request.target.operator,
        current=request.target.operator,
        rolcanlogin=True,
        rolsuper=False,
        rolcreatedb=False,
        rolcreaterole=False,
        rolreplication=False,
        rolbypassrls=False,
    ):
        raise DisablementError("denied")
    memberships = connection.execute("""
        SELECT c.rolname AS capability,r.rolname AS member,
            m.inherit_option,m.set_option,m.admin_option
        FROM pg_catalog.pg_auth_members m
        JOIN pg_catalog.pg_roles r ON r.oid=m.member
        JOIN pg_catalog.pg_roles c ON c.oid=m.roleid
        WHERE r.rolname IN (session_user,'gmi_operator_runtime') LIMIT 3
    """).fetchall()
    if memberships != [
        dict(
            capability="gmi_operator_runtime",
            member=request.target.operator,
            inherit_option=True,
            set_option=False,
            admin_option=False,
        )
    ]:
        raise DisablementError("denied")
    attributes = connection.execute("""
        SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,
            rolreplication,rolbypassrls
        FROM pg_catalog.pg_roles WHERE rolname IN
          ('gmi_operator_runtime','gmi_operator_function_owner') LIMIT 3
    """).fetchall()
    if len(attributes) != 2 or any(any(row.values()) for row in attributes):
        raise DisablementError("denied")
    schema = connection.execute("""
        SELECT pg_get_userbyid(nspowner) AS owner,
            has_schema_privilege(current_user,oid,'USAGE') AS usage,
            has_schema_privilege(current_user,oid,'CREATE') AS ddl,
            has_database_privilege(current_database(),'CREATE') AS database_ddl
        FROM pg_catalog.pg_namespace WHERE nspname='gmi'
    """).fetchone()
    if schema != dict(
        owner="gmi_schema_owner", usage=True, ddl=False, database_ddl=False
    ):
        raise DisablementError("denied")
    # No mutation admission on any old/unknown schema; never fallback to direct DML.
    functions = connection.execute("""
        SELECT p.proname,has_function_privilege(current_user,p.oid,'EXECUTE') AS execute
        FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
        WHERE n.nspname='gmi' AND p.proname IN
            ('disable_account','inspect_account_disablement') LIMIT 3
    """).fetchall()
    if not functions:
        raise DisablementError("schema_not_ready")
    if {row["proname"] for row in functions} != DISABLEMENT_FUNCTIONS or len(
        functions
    ) != 2:
        raise DisablementError("denied")
    if not all(row["execute"] for row in functions):
        raise DisablementError("denied")
    version = connection.execute(
        "SELECT gmi.research_cost_revision() AS revision"
    ).fetchone()
    if version is None:
        raise DisablementError("schema_not_ready")
    revision = version["revision"]
    from game_market_intel.storage.postgresql.security_contract import (
        LEGACY_PROFILES,
        MARKER_BODY_SQL,
        marker_profile,
    )

    if revision not in LEGACY_PROFILES:
        marker = connection.execute(MARKER_BODY_SQL + " AS body").fetchone()
        try:
            revision = marker_profile(None if marker is None else marker["body"])
        except ValueError:
            raise DisablementError("schema_not_ready") from None
    if revision in {
        "r5ps0017",
        "r1lm0018",
        "r4oc0019",
        "r4jg0020",
        "r5su0021",
        "r5ir0022",
        "r5pc0023",
        "r5pt0024",
        "r5ae0025",
        "r5ri0026",
        "r5na0027",
        "gml-security-v1",
        "gml-security-v2-trial",
        "gml-security-v3-private",
        "gml-security-v4-native",
        "gml-security-v5-wikidata",
        "gml-security-v6-native-visual",
        "gml-security-v7-discovery-recovery",
        "gml-security-v8-discovery-alias",
        "gml-security-v9-report-translation",
        "gml-security-v10-joint-recovery",
        "gml-security-v11-language-versions",
        "gml-security-v12-visual-read",
        "gml-security-v13-strategic-research",
        "gml-security-v14-model-recovery",
        "gml-security-v16-model-risk",
        "gml-security-v17-model-queue",
        "gml-security-v18-finite-risk",
        "gml-security-v19-cost-input",
        "gml-security-v20-auto-recovery",
        "gml-security-v21-daily-product",
        "gml-security-v22-queue-budget",
        "gml-security-v23-source-schedule",
        "gml-security-v24-session-intent",
        "gml-security-v25-session-idle60",
        "gml-security-v27-controlled-policy",
        "gml-security-v28-account-restoration",
        "gml-security-v29-administration-notifications",
        "gml-security-v30-bound-completion",
        "gml-security-v31-competition",
        "gml-security-v32-competition-product",
        "gml-security-v33-automatic-research",
        "gml-security-v34-report-custody",
        "gml-security-v35-ordinary-research",
        "gml-security-v36-product-expiry",
        "gml-security-v37-strategy-timing",
        "gml-security-v38-semantic-validation",
        "gml-security-v39-product-queue",
        "gml-security-v40-model-capacity",
        "gml-security-v41-historical-risk",
        "gml-security-v42-durable-artwork",
        "gml-security-v43-news-product",
        "gml-security-v44-administration-freshness",
        "gml-security-v45-product-outcomes",
        "gml-security-v46-commercial-product",
        "gml-security-v47-official-events",
        "gml-security-v48-continuing-web",
        "gml-security-v49-web-wait",
        "gml-security-v50-wait-verification",
        "gml-security-v51-news-recovery",
        "gml-security-v52-strategic-wait",
        "gml-security-v53-event-semantics",
        "gml-security-v54-commercial-regeneration",
        "gml-security-v55-root-wait",
        "gml-security-v56-password-probe",
        "gml-security-v57-saved-read-locks",
        "gml-security-v58-model-followup",
        "gml-security-v60-selected-sites",
        "gml-security-v61-site-accounting",
        "gml-security-v62-event-funding",
        "gml-security-v63-event-review-output",
        "gml-security-v64-saved-event-review",
        "gml-security-v65-saved-review-budget",
        "gml-security-v66-event-source-isolation",
        "gml-security-v67-device-sessions",
        "gml-security-v68-historical-search",
        "gml-security-v69-report-stage-recovery",
        "gml-security-v70-verified-official-sites",
        "gml-security-v71-request-site-refresh",
        "gml-security-v72-market-differences",
        "gml-security-v73-quality-study",
        "gml-security-v74-paired-report-trial",
        "gml-security-v75-price-refresh",
        "gml-security-v76-paired-followup",
        "gml-security-v77-eligible-price-refresh",
        "gml-security-v78-site-claim-binding",
        "gml-security-v79-late-usage-wait",
        "gml-security-v80-closed-source-fees",
        "gml-security-v81-event-reservation",
        "gml-security-v82-post-review-study",
        "gml-security-v83-saved-quality-study",
        "gml-security-v84-reader-final-study",
        "gml-security-v85-reader-item-study",
        "gml-security-v86-second-game-study",
        "gml-security-v87-corrected-game-study",
        "gml-security-v88-factorio-study",
        "gml-security-v89-hollow-knight-study",
        "gml-security-v90-language-finals",
        "gml-security-v91-final-repair",
        "gml-security-v92-receipt-binding",
        "gml-security-v93-traditional-final",
        "gml-security-v94-simplified-repair",
        "gml-security-v95-traditional-repair",
        "gml-security-v96-reviewed-reading",
        "gml-security-v97-cohort-study",
        "gml-security-v98-valley-review",
        "gml-security-v99-valley-redelivery",
        "gml-security-v100-valley-pdf-delivery",
        "gml-security-v101-valley-quote-review",
        "gml-security-v102-returned-steam-readings",
        "gml-security-v103-scoped-language-finals",
        "gml-security-v104-scoped-reading",
        "gml-security-v105-remaining-language-finals",
        "gml-security-v106-first-editions",
        "gml-security-v107-attribution-finals",
        "gml-security-v108-save-feedback-final",
        "gml-security-v109-remaining-editions",
        "gml-security-v110-valley-passage-repair",
        "gml-security-v111-factorio-synthesis",
        "gml-security-v112-factorio-comparison",
        "gml-security-v113-qualified-feedback",
        "gml-security-v114-literal-feedback",
        "gml-security-v115-blind-editions",
        "gml-security-v116-after-final",
        "gml-security-v117-edition-scope",
        "gml-security-v118-first-delivery",
        "gml-security-v119-reading-history",
        "gml-security-v120-closed-edition-reading",
        "gml-security-v121-saved-reading-amendment",
        "gml-security-v122-reading-continuation",
        "gml-security-v123-verified-reading",
        "gml-security-v124-reading-recovery",
        "gml-security-v125-coverage-editions",
        "gml-security-v126-controlled-pairs",
        "gml-security-v127-source-checkpoints",
        "gml-security-v128-application-lookup",
        "gml-security-v129-provider-turns",
        "gml-security-v130-search-observation",
        "gml-security-v131-product-observation",
        "gml-security-v132-provider-intervals",
        "gml-security-v133-provider-disposition",
        "gml-security-v134-provider-intake",
        "gml-security-v135-study-continuation",
        "gml-security-v136-cited-custody",
        "gml-security-v137-source-review",
        "gml-security-v138-study-transfer",
        "gml-security-v139-acquisition-lease",
        "gml-security-v140-retained-draft",
        "gml-security-v141-draft-recheck",
        "gml-security-v142-review-resume",
        "gml-security-v143-review-revisit",
        "gml-security-v144-inventory-transfer",
        "gml-security-v145-review-transfer",
        "gml-security-v146-key-order",
        "gml-security-v147-scoped-review",
        "gml-security-v148-client-delivery",
        "gml-security-v149-sealed-pair",
        "gml-security-v150-lookup-retry",
        "gml-security-v151-source-lease",
        "gml-security-v152-observer-retry",
        "gml-security-v153-comparison-resume",
        "gml-security-v154-citation-recovery",
        "gml-security-v155-dispatch-recovery",
        "gml-security-v156-registered-recovery",
        "gml-security-v157-standing-extension",
        "gml-security-v158-operator-recovery",
        "gml-security-v159-seal-recovery",
        "gml-security-v160-third-recovery",
        "gml-security-v161-frozen-segments",
        "gml-security-v162-independent-panel",
        "gml-security-v163-combined-panel",
        "gml-security-v164-ordered-panel",
        "gml-security-v165-citation-panel",
        "gml-security-v166-replacement-panel",
        "gml-security-v167-choice-panel",
        "gml-security-v168-panel-execution",
        "gml-security-v169-panel-recovery",
        "gml-security-v170-panel-inline",
        "gml-security-v171-panel-blocks",
        "gml-security-v172-panel-renewal",
        "gml-security-v173-panel-assessment",
        "gml-security-v174-standing-followon",
        "gml-security-v175-review-preparation",
        "gml-security-v176-observation-validity",
        "gml-security-v177-standing-final",
        "gml-security-v178-standing-continuation",
        "gml-security-v179-standing-successor",
        "gml-security-v180-standing-resume",
        "gml-security-v181-standing-reentry",
        "gml-security-v182-standing-return",
        "gml-security-v183-position-zero",
        "gml-security-v184-standing-tenth",
        "gml-security-v185-standing-eleventh",
        "gml-security-v186-standing-twelfth",
        "gml-security-v187-standing-successions",
        "gml-security-v188-standing-expired",
        "gml-security-v189-standing-replacement",
        "gml-security-v26-administration",
        "gml-security-v15-model-execution",
    }:
        _password_catalog(connection, revision)
    elif revision in {REVISION, "r4it0016"}:
        from game_market_intel.storage.postgresql.research_cost_catalog import (
            DISABLEMENT_COST_CATALOG_SHA256,
        )

        cost_hash = _catalog(
            connection, CATALOG_SQL, sorted(COST_TABLES), sorted(COST_FUNCTIONS)
        )
        disablement_hash = _catalog(
            connection,
            DISABLEMENT_CATALOG_SQL,
            CATALOG_TABLES,
            sorted(DISABLEMENT_FUNCTIONS),
        )
        if (cost_hash, disablement_hash) != (
            DISABLEMENT_COST_CATALOG_SHA256,
            DISABLEMENT_CATALOG_SHA256,
        ):
            raise DisablementError("denied")
    else:
        raise DisablementError("schema_not_ready")
    excessive = connection.execute("""
        SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_class c
          JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='gmi' AND c.relkind='r' AND
          (has_any_column_privilege(current_user,c.oid,'INSERT,UPDATE,REFERENCES')
           OR has_table_privilege(current_user,c.oid,'DELETE,TRUNCATE,TRIGGER')))
          AS write_access
    """).fetchone()
    if excessive != {"write_access": False}:
        raise DisablementError("denied")
    request.validate_at(utc_now())


class PostgresqlAccountDisablement:
    def __init__(self, connect: Callable[[], Connection]) -> None:
        self._connect = connect

    def run(
        self, request: DisablementRequest, mode: Literal["disable", "inspect"]
    ) -> DisablementResult | InspectionResult:
        request.validate_at(utc_now())
        if mode not in ("disable", "inspect"):
            raise DisablementError("invalid_request")
        connection: Connection | None = None
        result: DisablementResult | InspectionResult | None = None
        failure: DisablementError | None = None
        committing = False
        committed = False
        try:
            connection = self._connect()
            if not connection.autocommit:
                raise DisablementError("denied")
            connection.execute(
                "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY"
                if mode == "inspect"
                else "BEGIN ISOLATION LEVEL READ COMMITTED"
            )
            connection.execute("SET LOCAL search_path = pg_catalog")
            connection.execute("SET LOCAL timezone = 'UTC'")
            connection.execute("SET LOCAL row_security = on")
            connection.execute("SET LOCAL statement_timeout = '5s'")
            connection.execute("SET LOCAL lock_timeout = '2s'")
            connection.execute("SET LOCAL idle_in_transaction_session_timeout = '5s'")
            admit_operator(connection, request)
            params: tuple[Any, ...] = (
                request.operation_id,
                request.owner,
                request.action,
                request.reason,
            )
            if mode == "inspect":
                row = connection.execute(
                    "SELECT gmi.inspect_account_disablement(%s,%s,%s,%s) AS result",
                    params,
                ).fetchone()
                if row is None:
                    raise DisablementError("inspection_uncertain")
                result = InspectionResult.model_validate_json(json.dumps(row["result"]))
            else:
                row = connection.execute(
                    "SELECT gmi.disable_account(%s,%s,%s,%s,%s,%s) AS result",
                    (*params, request.valid_from, request.valid_until),
                ).fetchone()
                if row is None:
                    raise DisablementError("unavailable")
                result = DisablementResult.model_validate_json(
                    json.dumps(row["result"])
                )
                if result.operation_id != request.operation_id:
                    raise DisablementError("unavailable")
                committing = True
                connection.commit()
                committed = True
        except BaseException as error:
            failure = (
                DisablementError("commit_uncertain")
                if committing
                else (
                    error
                    if isinstance(error, DisablementError)
                    else DisablementError(
                        "inspection_uncertain"
                        if mode == "inspect"
                        else "unavailable"
                        if connection is None
                        else "rolled_back"
                    )
                )
            )
        finally:
            if connection is not None:
                if not committed:
                    try:
                        connection.rollback()
                    except BaseException:
                        if not committing:
                            failure = DisablementError(
                                "inspection_uncertain"
                                if mode == "inspect"
                                else "rollback_unconfirmed"
                            )
                try:
                    connection.close()
                except BaseException:
                    if committed and isinstance(result, DisablementResult):
                        failure = CommittedDisablementError(result)
                    elif failure is None:
                        failure = DisablementError("inspection_uncertain")
        if failure is not None:
            raise failure from None
        if result is None:
            raise DisablementError("unavailable")
        return result
