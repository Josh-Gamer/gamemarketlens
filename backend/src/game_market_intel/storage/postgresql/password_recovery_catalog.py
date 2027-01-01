"""Exact R5 schema admission, independent of policy data and task login names."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.authentication.password_recovery_security import (
    POLICY_VERSION,
    PasswordChangeConfiguration,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

PASSWORD_TABLES = frozenset(
    {
        "password_security_policy",
        "owner_password_security",
        "password_change_receipts",
        "password_auth_attempts",
        "password_session_evidence",
        "password_cost_bindings",
    }
)
PASSWORD_FUNCTIONS = frozenset(
    {
        "password_policy_lock",
        "password_policy_state",
        "configure_password_security",
        "mark_password_auth_attempt",
        "prepare_password_authentication",
        "password_issue_guard",
        "password_session_guard",
        "password_business_guard",
        "password_session_insert",
        "password_session_record",
        "password_session_update",
        "apply_password_change",
        "inspect_password_change",
    }
)
ALL_TABLES = PASSWORD_TABLES | frozenset(
    {
        "users",
        "external_identities",
        "application_sessions",
        "security_audit_events",
        "authentication_control_state",
        "oidc_authorization_attempts",
        "automatic_reports",
        "automatic_report_artifacts",
        "research_cost_control",
        "research_cost_owners",
        "research_cost_operations",
        "account_disablement_operations",
    }
)
ALL_FUNCTIONS = PASSWORD_FUNCTIONS | frozenset(
    {
        "preauth_resolve_external_identity",
        "preauth_resolve_application_session",
        "create_oidc_authorization_attempt",
        "consume_oidc_authorization_attempt",
        "record_oidc_authorization_attempt_failure",
        "cleanup_oidc_authorization_attempts",
        "activate_verified_self_registered_account",
        "sign_in_existing_binding_and_issue_application_session",
        "touch_current_application_session",
        "revoke_current_application_session",
        "rotate_application_session",
        "revoke_one_other_own_application_session",
        "revoke_all_application_sessions",
        "lock_automatic_report_owner",
        "research_cost_command",
        "configure_research_cost",
        "research_cost_revision",
        "disable_account",
        "inspect_account_disablement",
    }
)
# Reviewed against the migration's functions, column ACLs and FORCE RLS policies.
# Limits are legal projection counts plus one overflow sentinel.
PASSWORD_CATALOG_SHA256 = (
    "9ab639d4ab2d78543abc97216016d04c1498fceeadc8b875b539dbb76f4cf9a5"
)
TRANSITION_CATALOG_SHA256 = (
    "653155daa33aeef84aa1c8bdd27335fbdb46dcf38d7ec099616ebfe43a8ecd48"
)
OPENCRITIC_CATALOG_SHA256 = (
    "710c3e1910a2f815e764c082ea87d6ec70b846fb16d32e3e30e1825462801107"
)
TRANSITION_TABLES = ALL_TABLES | {"research_cost_policy_transitions"}
TRANSITION_FUNCTIONS = ALL_FUNCTIONS | {
    "transition_research_cost_policy",
    "inspect_research_cost_transition",
}
_R5_LIMITS = CatalogLimits(19, 185, 318, 52, 75, 33)
_R1_LIMITS = CatalogLimits(20, 193, 334, 53, 77, 35)
_R5_SQL = _CATALOG_TEMPLATE.format(**_R5_LIMITS._asdict())
_R1_SQL = _CATALOG_TEMPLATE.format(**_R1_LIMITS._asdict())
JOINT_SOURCE_TABLES = frozenset(
    {
        "joint_identity_manifests",
        "joint_source_grants",
        "joint_runs",
        "joint_source_permits",
    }
)
JOINT_SOURCE_FUNCTIONS = frozenset(
    {
        "joint_source_command",
        "read_joint_sources",
        "configure_joint_sources",
        "revoke_joint_sources",
    }
)
JOINT_TABLES = TRANSITION_TABLES | JOINT_SOURCE_TABLES
JOINT_FUNCTIONS = TRANSITION_FUNCTIONS | JOINT_SOURCE_FUNCTIONS
JOINT_CATALOG_SHA256 = (
    "05f6079bb2059a6482be1876b828aab0e511afd16cf5d2e9aa1cddd755e485dc"
)
_JOINT_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(24, 235, 409, 62, 81, 39)._asdict()
)
USABILITY_SOURCE_TABLES = frozenset(
    {"session_policy_transition", "session_revocation_intents"}
)
USABILITY_TABLES = JOINT_TABLES | USABILITY_SOURCE_TABLES
USABILITY_SOURCE_FUNCTIONS = frozenset(
    {
        "research_session_basis",
        "research_session_state",
        "session_revocation_intent",
        "rebind_session_revocation_intent",
        "require_session_revocation_intent",
        "transition_research_session_policy",
        "inspect_research_session_policy",
    }
)
USABILITY_FUNCTIONS = JOINT_FUNCTIONS | USABILITY_SOURCE_FUNCTIONS
# Filled only after reviewing the task-PG projection of this additive migration.
USABILITY_CATALOG_SHA256 = (
    "3844b81f388bd1a66d5516b8e29a063ea1b55af4312a66d8ca6e95f6d239c7d0"
)
_USABILITY_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(26, 253, 445, 67, 87, 46)._asdict()
)


def password_catalog_snapshot(
    connection: Connection, *, revision: str | None = None
) -> object:
    if revision is None:
        revision = connection.execute(
            text("SELECT gmi.research_cost_revision()")
        ).scalar_one()
        from game_market_intel.storage.postgresql.security_contract import (
            security_profile,
        )

        revision = security_profile(connection, revision)
    if revision in {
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
    }:
        from game_market_intel.storage.postgresql import report_stage_recovery_catalog

        return report_stage_recovery_catalog.snapshot(connection)
    if revision == "gml-security-v164-ordered-panel":
        from game_market_intel.storage.postgresql import ordered_panel_catalog

        return ordered_panel_catalog.snapshot(connection)
    if revision == "gml-security-v165-citation-panel":
        from game_market_intel.storage.postgresql import citation_panel_catalog

        return citation_panel_catalog.snapshot(connection)
    if revision == "gml-security-v166-replacement-panel":
        from game_market_intel.storage.postgresql import replacement_panel_catalog

        return replacement_panel_catalog.snapshot(connection)
    if revision == "gml-security-v167-choice-panel":
        from game_market_intel.storage.postgresql import choice_panel_catalog

        return choice_panel_catalog.snapshot(connection)
    if revision == "gml-security-v168-panel-execution":
        from game_market_intel.storage.postgresql import panel_execution_catalog

        return panel_execution_catalog.snapshot(connection)
    if revision == "gml-security-v169-panel-recovery":
        from game_market_intel.storage.postgresql import panel_recovery_catalog

        return panel_recovery_catalog.snapshot(connection)
    if revision == "gml-security-v170-panel-inline":
        from game_market_intel.storage.postgresql import panel_inline_catalog

        return panel_inline_catalog.snapshot(connection)
    if revision == "gml-security-v171-panel-blocks":
        from game_market_intel.storage.postgresql import panel_blocks_catalog

        return panel_blocks_catalog.snapshot(connection)
    if revision == "gml-security-v172-panel-renewal":
        from game_market_intel.storage.postgresql import panel_renewal_catalog

        return panel_renewal_catalog.snapshot(connection)
    if revision == "gml-security-v173-panel-assessment":
        from game_market_intel.storage.postgresql import panel_retirement_catalog

        return panel_retirement_catalog.snapshot(connection)
    if revision == "gml-security-v174-standing-followon":
        from game_market_intel.storage.postgresql import standing_followon_catalog

        return standing_followon_catalog.snapshot(connection)
    if revision == "gml-security-v175-review-preparation":
        from game_market_intel.storage.postgresql import review_preparation_catalog

        return review_preparation_catalog.snapshot(connection)
    if revision == "gml-security-v176-observation-validity":
        from game_market_intel.storage.postgresql import observation_validity_catalog

        return observation_validity_catalog.snapshot(connection)
    if revision == "gml-security-v177-standing-final":
        from game_market_intel.storage.postgresql import standing_final_catalog

        return standing_final_catalog.snapshot(connection)
    if revision == "gml-security-v178-standing-continuation":
        from game_market_intel.storage.postgresql import standing_continuation_catalog

        return standing_continuation_catalog.snapshot(connection)
    if revision == "gml-security-v179-standing-successor":
        from game_market_intel.storage.postgresql import standing_successor_catalog

        return standing_successor_catalog.snapshot(connection)
    if revision == "gml-security-v180-standing-resume":
        from game_market_intel.storage.postgresql import standing_resume_catalog

        return standing_resume_catalog.snapshot(connection)
    if revision == "gml-security-v181-standing-reentry":
        from game_market_intel.storage.postgresql import standing_reentry_catalog

        return standing_reentry_catalog.snapshot(connection)
    if revision == "gml-security-v182-standing-return":
        from game_market_intel.storage.postgresql import standing_return_catalog

        return standing_return_catalog.snapshot(connection)
    if revision == "gml-security-v183-position-zero":
        from game_market_intel.storage.postgresql import position_zero_catalog

        return position_zero_catalog.snapshot(connection)
    if revision == "gml-security-v184-standing-tenth":
        from game_market_intel.storage.postgresql import standing_tenth_catalog

        return standing_tenth_catalog.snapshot(connection)
    if revision == "gml-security-v185-standing-eleventh":
        from game_market_intel.storage.postgresql import standing_eleventh_catalog

        return standing_eleventh_catalog.snapshot(connection)
    if revision == "gml-security-v186-standing-twelfth":
        from game_market_intel.storage.postgresql import standing_twelfth_catalog

        return standing_twelfth_catalog.snapshot(connection)
    if revision == "gml-security-v187-standing-successions":
        from game_market_intel.storage.postgresql import standing_successions_catalog

        return standing_successions_catalog.snapshot(connection)
    if revision == "gml-security-v188-standing-expired":
        from game_market_intel.storage.postgresql import standing_expired_catalog

        return standing_expired_catalog.snapshot(connection)
    if revision == "gml-security-v189-standing-replacement":
        from game_market_intel.storage.postgresql import standing_replacement_catalog

        return standing_replacement_catalog.snapshot(connection)
    if revision in {
        "gml-security-v67-device-sessions",
        "gml-security-v68-historical-search",
    }:
        from game_market_intel.storage.postgresql import device_session_catalog

        return device_session_catalog.snapshot(connection)
    if revision in {
        "gml-security-v64-saved-event-review",
        "gml-security-v65-saved-review-budget",
        "gml-security-v66-event-source-isolation",
    }:
        from game_market_intel.storage.postgresql.saved_event_review_catalog import (
            snapshot,
        )

        return snapshot(connection)
    if revision in {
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
    }:
        from game_market_intel.storage.postgresql.official_web_wait_catalog import (
            web_wait_snapshot,
        )

        return web_wait_snapshot(connection)
    elif revision in {
        "gml-security-v47-official-events",
        "gml-security-v48-continuing-web",
    }:
        from game_market_intel.storage.postgresql.event_product_catalog import (
            event_snapshot,
        )

        return event_snapshot(connection)
    elif revision == "gml-security-v46-commercial-product":
        from game_market_intel.storage.postgresql.commercial_product_catalog import (
            commercial_snapshot,
        )

        return commercial_snapshot(connection)
    elif revision == "gml-security-v45-product-outcomes":
        from game_market_intel.storage.postgresql import product_outcome_catalog

        return product_outcome_catalog.product_outcome_snapshot(connection)
    elif revision == "gml-security-v44-administration-freshness":
        from game_market_intel.storage.postgresql import (
            administration_freshness_catalog,
        )

        return administration_freshness_catalog.freshness_snapshot(connection)
    elif revision == "gml-security-v43-news-product":
        from game_market_intel.storage.postgresql.news_product_catalog import (
            news_snapshot,
        )

        return news_snapshot(connection)
    elif revision == "gml-security-v42-durable-artwork":
        from game_market_intel.storage.postgresql.durable_artwork_catalog import (
            artwork_snapshot,
        )

        return artwork_snapshot(connection)
    elif revision == "gml-security-v41-historical-risk":
        from game_market_intel.storage.postgresql.historical_risk_catalog import (
            historical_risk_snapshot,
        )

        return historical_risk_snapshot(connection)
    elif revision in {
        "gml-security-v39-product-queue",
        "gml-security-v40-model-capacity",
    }:
        from game_market_intel.storage.postgresql.product_queue_catalog import (
            product_queue_snapshot,
        )

        return product_queue_snapshot(connection)
    elif revision in {
        "gml-security-v35-ordinary-research",
        "gml-security-v36-product-expiry",
        "gml-security-v37-strategy-timing",
        "gml-security-v38-semantic-validation",
    }:
        from game_market_intel.storage.postgresql.ordinary_research_catalog import (
            ordinary_research_snapshot,
        )

        return ordinary_research_snapshot(connection)
    elif revision == "gml-security-v34-report-custody":
        from game_market_intel.storage.postgresql.report_custody_catalog import (
            report_custody_snapshot,
        )

        return report_custody_snapshot(connection)
    elif revision == "gml-security-v33-automatic-research":
        from game_market_intel.storage.postgresql.automatic_research_catalog import (
            automatic_research_snapshot,
        )

        return automatic_research_snapshot(connection)
    elif revision == "gml-security-v32-competition-product":
        from game_market_intel.storage.postgresql.competition_product_catalog import (
            competition_product_snapshot,
        )

        return competition_product_snapshot(connection)
    elif revision == "gml-security-v31-competition":
        from game_market_intel.storage.postgresql.competition_catalog import (
            competition_snapshot,
        )

        return competition_snapshot(connection)
    if revision == "gml-security-v30-bound-completion":
        from game_market_intel.storage.postgresql import (
            daily_product_completion_catalog as completion,
        )

        return completion.completion_snapshot(connection)
    if revision == "gml-security-v29-administration-notifications":
        from game_market_intel.storage.postgresql import (
            administration_notification_catalog as notifications,
        )

        return notifications.notification_snapshot(connection)
    if revision == "gml-security-v28-account-restoration":
        from game_market_intel.storage.postgresql.account_restoration_catalog import (
            restoration_snapshot,
        )

        return restoration_snapshot(connection)
    elif revision == "gml-security-v27-controlled-policy":
        from game_market_intel.storage.postgresql.controlled_policy_catalog import (
            controlled_policy_snapshot,
        )

        return controlled_policy_snapshot(connection)
    elif revision == "gml-security-v26-administration":
        from game_market_intel.storage.postgresql.administration_catalog import (
            administration_snapshot,
        )

        return administration_snapshot(connection)
    elif revision in {
        "gml-security-v23-source-schedule",
        "gml-security-v24-session-intent",
        "gml-security-v25-session-idle60",
    }:
        from game_market_intel.storage.postgresql.source_schedule_catalog import (
            source_schedule_snapshot,
        )

        return source_schedule_snapshot(connection)
    elif revision in {
        "gml-security-v21-daily-product",
        "gml-security-v22-queue-budget",
    }:
        from game_market_intel.storage.postgresql.daily_product_catalog import (
            daily_product_snapshot,
        )

        return daily_product_snapshot(connection)
    elif revision == "gml-security-v20-auto-recovery":
        from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
            automatic_recovery_snapshot,
        )

        return automatic_recovery_snapshot(connection)
    elif revision == "gml-security-v19-cost-input":
        from game_market_intel.storage.postgresql.cost_input_catalog import (
            cost_input_catalog_snapshot,
        )

        return cost_input_catalog_snapshot(connection)
    elif revision == "gml-security-v18-finite-risk":
        from game_market_intel.storage.postgresql.model_queue_catalog import (
            model_queue_catalog_snapshot,
        )

        return model_queue_catalog_snapshot(connection)
    elif revision == "gml-security-v17-model-queue":
        from game_market_intel.storage.postgresql.model_queue_catalog import (
            model_queue_catalog_snapshot,
        )

        return model_queue_catalog_snapshot(connection)
    elif revision == "gml-security-v16-model-risk":
        from game_market_intel.storage.postgresql.model_risk_catalog import (
            model_risk_catalog_snapshot,
        )

        return model_risk_catalog_snapshot(connection)
    elif revision == "gml-security-v15-model-execution":
        from game_market_intel.storage.postgresql.model_execution_catalog import (
            model_execution_catalog_snapshot,
        )

        return model_execution_catalog_snapshot(connection)
    elif revision == "gml-security-v14-model-recovery":
        from game_market_intel.storage.postgresql.model_recovery_catalog import (
            model_recovery_catalog_snapshot,
        )

        return model_recovery_catalog_snapshot(connection)
    elif revision == "gml-security-v13-strategic-research":
        from game_market_intel.storage.postgresql.strategy_catalog import (
            strategy_catalog_snapshot,
        )

        return strategy_catalog_snapshot(connection)
    if revision in {
        "gml-security-v11-language-versions",
        "gml-security-v12-visual-read",
    }:
        from game_market_intel.storage.postgresql.report_language_catalog import (
            language_catalog_snapshot,
        )

        return language_catalog_snapshot(connection)
    elif revision in {
        "gml-security-v9-report-translation",
        "gml-security-v10-joint-recovery",
    }:
        from game_market_intel.storage.postgresql.report_translation_catalog import (
            translation_catalog_snapshot,
        )

        return translation_catalog_snapshot(connection)
    elif revision in {
        "gml-security-v7-discovery-recovery",
        "gml-security-v8-discovery-alias",
    }:
        from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
            recovery_catalog_snapshot,
        )

        return recovery_catalog_snapshot(connection)
    elif revision == "gml-security-v6-native-visual":
        from game_market_intel.storage.postgresql.native_visual_catalog import (
            native_visual_catalog_snapshot,
        )

        return native_visual_catalog_snapshot(connection)
    elif revision == "gml-security-v5-wikidata":
        from game_market_intel.storage.postgresql.wikidata_response_catalog import (
            wikidata_catalog_snapshot,
        )

        return wikidata_catalog_snapshot(connection)
    elif revision == "gml-security-v4-native":
        from game_market_intel.storage.postgresql.native_identity_catalog import (
            native_catalog_snapshot,
        )

        return native_catalog_snapshot(connection)
    elif revision == "gml-security-v3-private":
        from game_market_intel.storage.postgresql.private_research_catalog import (
            private_catalog_snapshot,
        )

        return private_catalog_snapshot(connection)
    elif revision == "gml-security-v2-trial":
        from game_market_intel.storage.postgresql.research_trial_catalog import (
            trial_catalog_snapshot,
        )

        return trial_catalog_snapshot(connection)
    elif revision == "r5ps0017":
        sql, tables, functions = _R5_SQL, ALL_TABLES, ALL_FUNCTIONS
    elif revision in {"r1lm0018", "r4oc0019"}:
        sql, tables, functions = _R1_SQL, TRANSITION_TABLES, TRANSITION_FUNCTIONS
    elif revision == "r4jg0020":
        sql, tables, functions = _JOINT_SQL, JOINT_TABLES, JOINT_FUNCTIONS
    elif revision == "r5su0021":
        sql, tables, functions = _USABILITY_SQL, USABILITY_TABLES, USABILITY_FUNCTIONS
    elif revision in {
        "r5ir0022",
        "r5pc0023",
        "r5pt0024",
        "r5ae0025",
        "r5ri0026",
        "r5na0027",
        "gml-security-v1",
    }:
        from game_market_intel.storage.postgresql.password_revalidation_catalog import (
            ABSENCE_FUNCTIONS,
            ABSENCE_SQL,
            ABSENCE_TABLES,
            CAPACITY_SQL,
            REVALIDATION_FUNCTIONS,
            REVALIDATION_SQL,
            REVALIDATION_TABLES,
        )

        sql = REVALIDATION_SQL if revision == "r5ir0022" else CAPACITY_SQL
        tables = USABILITY_TABLES | REVALIDATION_TABLES
        functions = USABILITY_FUNCTIONS | REVALIDATION_FUNCTIONS
        if revision in {"r5na0027", "gml-security-v1"}:
            sql = ABSENCE_SQL
            tables = tables | ABSENCE_TABLES
            functions = functions | ABSENCE_FUNCTIONS
        if revision == "gml-security-v1":
            from game_market_intel.storage.postgresql.security_contract import (
                SECURITY_FUNCTION,
                SECURITY_SQL,
            )

            sql = SECURITY_SQL
            functions = functions | {SECURITY_FUNCTION}
    else:
        raise ValueError("Password security revision is incompatible.")
    catalog = connection.execute(
        text(sql), {"tables": sorted(tables), "functions": sorted(functions)}
    ).scalar_one()
    triggers = connection.execute(
        text(
            "SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid) "
            "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
            "JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname='gmi' AND NOT t.tgisinternal "
            "ORDER BY c.relname,t.tgname LIMIT 4"
        )
    ).all()
    return {"catalog": catalog, "triggers": [list(row) for row in triggers]}


def admit_password_catalog(
    connection: Connection, *, revision: str | None = None
) -> None:
    if revision is None:
        revision = connection.execute(
            text("SELECT gmi.research_cost_revision()")
        ).scalar_one()
        from game_market_intel.storage.postgresql.security_contract import (
            security_profile,
        )

        revision = security_profile(connection, revision)
    if revision == "gml-security-v155-dispatch-recovery":
        from game_market_intel.storage.postgresql import dispatch_recovery_catalog

        dispatch_recovery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v156-registered-recovery":
        from game_market_intel.storage.postgresql import registered_recovery_catalog

        registered_recovery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v157-standing-extension":
        from game_market_intel.storage.postgresql import standing_extension_catalog

        standing_extension_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v158-operator-recovery":
        from game_market_intel.storage.postgresql import operator_recovery_catalog

        operator_recovery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v159-seal-recovery":
        from game_market_intel.storage.postgresql import seal_recovery_catalog

        seal_recovery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v160-third-recovery":
        from game_market_intel.storage.postgresql import third_recovery_catalog

        third_recovery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v161-frozen-segments":
        from game_market_intel.storage.postgresql import frozen_segments_catalog

        frozen_segments_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v162-independent-panel":
        from game_market_intel.storage.postgresql import independent_panel_catalog

        independent_panel_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v163-combined-panel":
        from game_market_intel.storage.postgresql import combined_panel_catalog

        combined_panel_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v164-ordered-panel":
        from game_market_intel.storage.postgresql import ordered_panel_catalog

        ordered_panel_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v165-citation-panel":
        from game_market_intel.storage.postgresql import citation_panel_catalog

        citation_panel_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v166-replacement-panel":
        from game_market_intel.storage.postgresql import replacement_panel_catalog

        replacement_panel_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v167-choice-panel":
        from game_market_intel.storage.postgresql import choice_panel_catalog

        choice_panel_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v168-panel-execution":
        from game_market_intel.storage.postgresql import panel_execution_catalog

        panel_execution_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v169-panel-recovery":
        from game_market_intel.storage.postgresql import panel_recovery_catalog

        panel_recovery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v170-panel-inline":
        from game_market_intel.storage.postgresql import panel_inline_catalog

        panel_inline_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v171-panel-blocks":
        from game_market_intel.storage.postgresql import panel_blocks_catalog

        panel_blocks_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v172-panel-renewal":
        from game_market_intel.storage.postgresql import panel_renewal_catalog

        panel_renewal_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v173-panel-assessment":
        from game_market_intel.storage.postgresql import panel_retirement_catalog

        panel_retirement_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v174-standing-followon":
        from game_market_intel.storage.postgresql import standing_followon_catalog

        standing_followon_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v175-review-preparation":
        from game_market_intel.storage.postgresql import review_preparation_catalog

        review_preparation_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v176-observation-validity":
        from game_market_intel.storage.postgresql import observation_validity_catalog

        observation_validity_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v177-standing-final":
        from game_market_intel.storage.postgresql import standing_final_catalog

        standing_final_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v178-standing-continuation":
        from game_market_intel.storage.postgresql import standing_continuation_catalog

        standing_continuation_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v179-standing-successor":
        from game_market_intel.storage.postgresql import standing_successor_catalog

        standing_successor_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v180-standing-resume":
        from game_market_intel.storage.postgresql import standing_resume_catalog

        standing_resume_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v181-standing-reentry":
        from game_market_intel.storage.postgresql import standing_reentry_catalog

        standing_reentry_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v182-standing-return":
        from game_market_intel.storage.postgresql import standing_return_catalog

        standing_return_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v183-position-zero":
        from game_market_intel.storage.postgresql import position_zero_catalog

        position_zero_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v184-standing-tenth":
        from game_market_intel.storage.postgresql import standing_tenth_catalog

        standing_tenth_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v185-standing-eleventh":
        from game_market_intel.storage.postgresql import standing_eleventh_catalog

        standing_eleventh_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v186-standing-twelfth":
        from game_market_intel.storage.postgresql import standing_twelfth_catalog

        standing_twelfth_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v187-standing-successions":
        from game_market_intel.storage.postgresql import standing_successions_catalog

        standing_successions_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v188-standing-expired":
        from game_market_intel.storage.postgresql import standing_expired_catalog

        standing_expired_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v189-standing-replacement":
        from game_market_intel.storage.postgresql import standing_replacement_catalog

        standing_replacement_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v154-citation-recovery":
        from game_market_intel.storage.postgresql import citation_recovery_catalog

        citation_recovery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v153-comparison-resume":
        from game_market_intel.storage.postgresql import comparison_resume_catalog

        comparison_resume_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v152-observer-retry":
        from game_market_intel.storage.postgresql import observer_retry_catalog

        observer_retry_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v151-source-lease":
        from game_market_intel.storage.postgresql import source_lease_catalog

        source_lease_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v150-lookup-retry":
        from game_market_intel.storage.postgresql import lookup_retry_catalog

        lookup_retry_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v149-sealed-pair":
        from game_market_intel.storage.postgresql import sealed_pair_catalog

        sealed_pair_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v148-client-delivery":
        from game_market_intel.storage.postgresql import standing_delivery_catalog

        standing_delivery_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v147-scoped-review":
        from game_market_intel.storage.postgresql import recheck_transfer_catalog

        recheck_transfer_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v146-key-order":
        from game_market_intel.storage.postgresql import key_order_catalog

        key_order_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v145-review-transfer":
        from game_market_intel.storage.postgresql import review_transfer_catalog

        review_transfer_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v144-inventory-transfer":
        from game_market_intel.storage.postgresql import inventory_transfer_catalog

        inventory_transfer_catalog.admit_catalog(connection)
        return
    if revision in (
        "gml-security-v143-review-revisit",
        "gml-security-v142-review-resume",
    ):
        from game_market_intel.storage.postgresql import resume_catalog, revisit_catalog

        if revision == revisit_catalog.CONTRACT:
            revisit_catalog.admit_catalog(connection)
        else:
            resume_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v141-draft-recheck":
        from game_market_intel.storage.postgresql import recheck_catalog

        recheck_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v140-retained-draft":
        from game_market_intel.storage.postgresql import draft_catalog

        draft_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v139-acquisition-lease":
        from game_market_intel.storage.postgresql import acquisition_catalog

        acquisition_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v138-study-transfer":
        from game_market_intel.storage.postgresql import transfer_catalog

        transfer_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v137-source-review":
        from game_market_intel.storage.postgresql import reviewed_catalog

        reviewed_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v136-cited-custody":
        from game_market_intel.storage.postgresql import cited_catalog

        cited_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v135-study-continuation":
        from game_market_intel.storage.postgresql import continuation_catalog

        continuation_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v134-provider-intake":
        from game_market_intel.storage.postgresql import intake_catalog

        intake_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v133-provider-disposition":
        from game_market_intel.storage.postgresql import disposition_catalog

        disposition_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v132-provider-intervals":
        from game_market_intel.storage.postgresql import standing_catalog

        standing_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v131-product-observation":
        from game_market_intel.storage.postgresql import product_observation_catalog

        product_observation_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v130-search-observation":
        from game_market_intel.storage.postgresql import search_catalog

        search_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v129-provider-turns":
        from game_market_intel.storage.postgresql import provider_catalog

        provider_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v128-application-lookup":
        from game_market_intel.storage.postgresql import lookup_catalog

        lookup_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v127-source-checkpoints":
        from game_market_intel.storage.postgresql import source_checkpoint_catalog

        source_checkpoint_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v126-controlled-pairs":
        from game_market_intel.storage.postgresql import evaluation_catalog

        evaluation_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v125-coverage-editions":
        from game_market_intel.storage.postgresql import coverage_editions_catalog

        coverage_editions_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v124-reading-recovery":
        from game_market_intel.storage.postgresql import reading_recovery_catalog

        reading_recovery_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v123-verified-reading":
        from game_market_intel.storage.postgresql import verified_reading_catalog

        verified_reading_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v122-reading-continuation":
        from game_market_intel.storage.postgresql import reading_continuation_catalog

        reading_continuation_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v121-saved-reading-amendment":
        from game_market_intel.storage.postgresql import saved_reading_amendment_catalog

        saved_reading_amendment_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v120-closed-edition-reading":
        from game_market_intel.storage.postgresql import closed_edition_reading_catalog

        closed_edition_reading_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v119-reading-history":
        from game_market_intel.storage.postgresql import prepublication_history_catalog

        prepublication_history_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v118-first-delivery":
        from game_market_intel.storage.postgresql import prepublication_catalog

        prepublication_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v117-edition-scope":
        from game_market_intel.storage.postgresql import edition_scope_catalog

        edition_scope_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v116-after-final":
        from game_market_intel.storage.postgresql import after_final_catalog

        after_final_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v115-blind-editions":
        from game_market_intel.storage.postgresql import blind_editions_catalog

        blind_editions_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v114-literal-feedback":
        from game_market_intel.storage.postgresql import literal_feedback_catalog

        literal_feedback_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v113-qualified-feedback":
        from game_market_intel.storage.postgresql import qualified_feedback_catalog

        qualified_feedback_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v112-factorio-comparison":
        from game_market_intel.storage.postgresql import factorio_comparison_catalog

        factorio_comparison_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v111-factorio-synthesis":
        from game_market_intel.storage.postgresql import factorio_synthesis_catalog

        factorio_synthesis_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v110-valley-passage-repair":
        from game_market_intel.storage.postgresql import valley_passage_repair_catalog

        valley_passage_repair_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v109-remaining-editions":
        from game_market_intel.storage.postgresql import remaining_editions_catalog

        remaining_editions_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v108-save-feedback-final":
        from game_market_intel.storage.postgresql import save_feedback_catalog

        save_feedback_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v107-attribution-finals":
        from game_market_intel.storage.postgresql import attribution_finals_catalog

        attribution_finals_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v106-first-editions":
        from game_market_intel.storage.postgresql import first_editions_catalog

        first_editions_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v105-remaining-language-finals":
        from game_market_intel.storage.postgresql import remaining_finals_catalog

        remaining_finals_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v104-scoped-reading":
        from game_market_intel.storage.postgresql import scoped_reading_catalog

        scoped_reading_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v103-scoped-language-finals":
        from game_market_intel.storage.postgresql import scoped_final_catalog

        scoped_final_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v102-returned-steam-readings":
        from game_market_intel.storage.postgresql import valley_returned_catalog

        valley_returned_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v101-valley-quote-review":
        from game_market_intel.storage.postgresql import valley_quote_review_catalog

        valley_quote_review_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v100-valley-pdf-delivery":
        from game_market_intel.storage.postgresql import valley_pdf_delivery_catalog

        valley_pdf_delivery_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v99-valley-redelivery":
        from game_market_intel.storage.postgresql import valley_redelivery_catalog

        valley_redelivery_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v98-valley-review":
        from game_market_intel.storage.postgresql import (
            valley_review_catalog,
        )

        valley_review_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v97-cohort-study":
        from game_market_intel.storage.postgresql import (
            cohort_study_catalog,
        )

        cohort_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v96-reviewed-reading":
        from game_market_intel.storage.postgresql import (
            reviewed_reading_catalog,
        )

        reviewed_reading_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v95-traditional-repair":
        from game_market_intel.storage.postgresql import (
            traditional_repair_catalog,
        )

        traditional_repair_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v94-simplified-repair":
        from game_market_intel.storage.postgresql import (
            hollow_simplified_study_catalog,
        )

        hollow_simplified_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v93-traditional-final":
        from game_market_intel.storage.postgresql import (
            hollow_traditional_study_catalog,
        )

        hollow_traditional_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v92-receipt-binding":
        from game_market_intel.storage.postgresql import hollow_receipt_study_catalog

        hollow_receipt_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v91-final-repair":
        from game_market_intel.storage.postgresql import hollow_repair_study_catalog

        hollow_repair_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v90-language-finals":
        from game_market_intel.storage.postgresql import hollow_final_study_catalog

        hollow_final_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v89-hollow-knight-study":
        from game_market_intel.storage.postgresql import hollow_knight_study_catalog

        hollow_knight_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v88-factorio-study":
        from game_market_intel.storage.postgresql import factorio_study_catalog

        factorio_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v87-corrected-game-study":
        from game_market_intel.storage.postgresql import corrected_game_study_catalog

        corrected_game_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v86-second-game-study":
        from game_market_intel.storage.postgresql import second_game_study_catalog

        second_game_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v85-reader-item-study":
        from game_market_intel.storage.postgresql import reader_row_catalog

        reader_row_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v84-reader-final-study":
        from game_market_intel.storage.postgresql import reader_study_catalog

        reader_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v83-saved-quality-study":
        from game_market_intel.storage.postgresql import saved_study_catalog

        saved_study_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v82-post-review-study":
        from game_market_intel.storage.postgresql import postreview_catalog

        postreview_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v81-event-reservation":
        from game_market_intel.storage.postgresql import event_reservation_catalog

        event_reservation_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v80-closed-source-fees":
        from game_market_intel.storage.postgresql import closed_web_fee_catalog

        closed_web_fee_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v79-late-usage-wait":
        from game_market_intel.storage.postgresql import late_usage_wait_catalog

        late_usage_wait_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v78-site-claim-binding":
        from game_market_intel.storage.postgresql import site_claim_catalog

        site_claim_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v77-eligible-price-refresh":
        from game_market_intel.storage.postgresql import formal_price_refresh_catalog

        formal_price_refresh_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v76-paired-followup":
        from game_market_intel.storage.postgresql import paired_followup_catalog

        paired_followup_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v75-price-refresh":
        from game_market_intel.storage.postgresql import price_refresh_catalog

        price_refresh_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v74-paired-report-trial":
        from game_market_intel.storage.postgresql import paired_report_catalog

        paired_report_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v73-quality-study":
        from game_market_intel.storage.postgresql import quality_study_catalog

        quality_study_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v72-market-differences":
        from game_market_intel.storage.postgresql import market_version_catalog

        market_version_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v71-request-site-refresh":
        from game_market_intel.storage.postgresql import request_site_catalog

        request_site_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v70-verified-official-sites":
        from game_market_intel.storage.postgresql import verified_site_catalog

        verified_site_catalog.admit_catalog(connection)
        return
    if revision == "gml-security-v69-report-stage-recovery":
        from game_market_intel.storage.postgresql import report_stage_recovery_catalog

        report_stage_recovery_catalog.admit_catalog(connection)
        return
    elif revision == "gml-security-v68-historical-search":
        from game_market_intel.storage.postgresql import historical_search_catalog

        historical_search_catalog.admit_historical_search_catalog(connection)
        return
    elif revision == "gml-security-v67-device-sessions":
        from game_market_intel.storage.postgresql import device_session_catalog

        device_session_catalog.admit_device_session_catalog(connection)
        return
    elif revision == "gml-security-v66-event-source-isolation":
        from game_market_intel.storage.postgresql import event_source_isolation_catalog

        event_source_isolation_catalog.admit_event_source_isolation_catalog(connection)
        return
    elif revision == "gml-security-v65-saved-review-budget":
        from game_market_intel.storage.postgresql import saved_review_budget_catalog

        saved_review_budget_catalog.admit_saved_review_budget_catalog(connection)
        return
    elif revision == "gml-security-v64-saved-event-review":
        from game_market_intel.storage.postgresql import saved_event_review_catalog

        saved_event_review_catalog.admit_saved_event_review_catalog(connection)
        return
    elif revision == "gml-security-v63-event-review-output":
        from game_market_intel.storage.postgresql import event_review_output_catalog

        event_review_output_catalog.admit_event_review_output_catalog(connection)
        return
    elif revision == "gml-security-v62-event-funding":
        from game_market_intel.storage.postgresql import event_funding_catalog

        event_funding_catalog.admit_event_funding_catalog(connection)
        return
    elif revision == "gml-security-v61-site-accounting":
        from game_market_intel.storage.postgresql import site_accounting_catalog

        site_accounting_catalog.admit_site_accounting_catalog(connection)
        return
    elif revision == "gml-security-v60-selected-sites":
        from game_market_intel.storage.postgresql import official_site_catalog

        official_site_catalog.admit_selected_sites_catalog(connection)
        return
    elif revision == "gml-security-v58-model-followup":
        from game_market_intel.storage.postgresql import model_followup_catalog

        model_followup_catalog.admit_followup_catalog(connection)
        return
    elif revision == "gml-security-v57-saved-read-locks":
        from game_market_intel.storage.postgresql import saved_read_lock_catalog

        saved_read_lock_catalog.admit_saved_read_catalog(connection)
        return
    elif revision == "gml-security-v56-password-probe":
        from game_market_intel.storage.postgresql import password_probe_catalog

        password_probe_catalog.admit_password_probe_catalog(connection)
        return
    elif revision == "gml-security-v55-root-wait":
        from game_market_intel.storage.postgresql import root_wait_catalog

        root_wait_catalog.admit_root_wait_catalog(connection)
        return
    elif revision == "gml-security-v54-commercial-regeneration":
        from game_market_intel.storage.postgresql import commercial_regeneration_catalog

        commercial_regeneration_catalog.admit_commercial_regeneration_catalog(
            connection
        )
        return
    elif revision == "gml-security-v53-event-semantics":
        from game_market_intel.storage.postgresql import event_semantic_catalog

        event_semantic_catalog.admit_event_semantic_catalog(connection)
        return
    elif revision == "gml-security-v52-strategic-wait":
        from game_market_intel.storage.postgresql import strategic_wait_catalog

        strategic_wait_catalog.admit_strategic_wait_catalog(connection)
        return
    elif revision == "gml-security-v51-news-recovery":
        from game_market_intel.storage.postgresql import news_recovery_catalog

        news_recovery_catalog.admit_news_recovery_catalog(connection)
        return
    elif revision == "gml-security-v50-wait-verification":
        from game_market_intel.storage.postgresql import wait_verification_catalog

        wait_verification_catalog.admit_wait_verification_catalog(connection)
        return
    elif revision == "gml-security-v49-web-wait":
        from game_market_intel.storage.postgresql import official_web_wait_catalog

        official_web_wait_catalog.admit_web_wait_catalog(connection)
        return
    elif revision == "gml-security-v48-continuing-web":
        from game_market_intel.storage.postgresql import (
            continuing_web_allowance_catalog,
        )

        continuing_web_allowance_catalog.admit_continuing_web_catalog(connection)
        return
    elif revision == "gml-security-v47-official-events":
        from game_market_intel.storage.postgresql.event_product_catalog import (
            admit_event_catalog,
        )

        admit_event_catalog(connection)
        return
    elif revision == "gml-security-v46-commercial-product":
        from game_market_intel.storage.postgresql.commercial_product_catalog import (
            admit_commercial_catalog,
        )

        admit_commercial_catalog(connection)
        return
    elif revision == "gml-security-v45-product-outcomes":
        from game_market_intel.storage.postgresql import product_outcome_catalog

        product_outcome_catalog.admit_product_outcome_catalog(connection)
        return
    elif revision == "gml-security-v44-administration-freshness":
        from game_market_intel.storage.postgresql import (
            administration_freshness_catalog,
        )

        administration_freshness_catalog.admit_freshness_catalog(connection)
        return
    elif revision == "gml-security-v43-news-product":
        from game_market_intel.storage.postgresql.news_product_catalog import (
            admit_news_catalog,
        )

        admit_news_catalog(connection)
        return
    elif revision == "gml-security-v42-durable-artwork":
        from game_market_intel.storage.postgresql import durable_artwork_catalog

        durable_artwork_catalog.admit_artwork_catalog(connection)
        return
    elif revision == "gml-security-v41-historical-risk":
        from game_market_intel.storage.postgresql import historical_risk_catalog

        historical_risk_catalog.admit_historical_risk_catalog(connection)
        return
    elif revision == "gml-security-v40-model-capacity":
        from game_market_intel.storage.postgresql import model_capacity_catalog

        model_capacity_catalog.admit_model_capacity_catalog(connection)
        return
    elif revision == "gml-security-v39-product-queue":
        from game_market_intel.storage.postgresql import product_queue_catalog

        product_queue_catalog.admit_product_queue_catalog(connection)
        return
    elif revision == "gml-security-v38-semantic-validation":
        from game_market_intel.storage.postgresql import semantic_validation_catalog

        semantic_validation_catalog.admit_semantic_validation_catalog(connection)
        return
    elif revision == "gml-security-v37-strategy-timing":
        from game_market_intel.storage.postgresql import strategy_timing_catalog

        strategy_timing_catalog.admit_strategy_timing_catalog(connection)
        return
    elif revision == "gml-security-v36-product-expiry":
        from game_market_intel.storage.postgresql import product_expiry_recovery_catalog

        product_expiry_recovery_catalog.admit_product_expiry_catalog(connection)
        return
    elif revision == "gml-security-v35-ordinary-research":
        from game_market_intel.storage.postgresql.ordinary_research_catalog import (
            admit_ordinary_research_catalog,
        )

        admit_ordinary_research_catalog(connection)
        return
    elif revision == "gml-security-v34-report-custody":
        from game_market_intel.storage.postgresql.report_custody_catalog import (
            admit_report_custody_catalog,
        )

        admit_report_custody_catalog(connection)
        return
    elif revision == "gml-security-v33-automatic-research":
        from game_market_intel.storage.postgresql.automatic_research_catalog import (
            admit_automatic_research_catalog,
        )

        admit_automatic_research_catalog(connection)
        return
    elif revision == "gml-security-v32-competition-product":
        from game_market_intel.storage.postgresql.competition_product_catalog import (
            admit_competition_product_catalog,
        )

        admit_competition_product_catalog(connection)
        return
    elif revision == "gml-security-v31-competition":
        from game_market_intel.storage.postgresql.competition_catalog import (
            admit_competition_catalog,
        )

        admit_competition_catalog(connection)
        return
    if revision == "gml-security-v30-bound-completion":
        from game_market_intel.storage.postgresql import (
            daily_product_completion_catalog as completion,
        )

        completion.admit_completion_catalog(connection)
        return
    if revision == "gml-security-v29-administration-notifications":
        from game_market_intel.storage.postgresql import (
            administration_notification_catalog as notifications,
        )

        notifications.admit_notification_catalog(connection)
        return
    if revision == "gml-security-v28-account-restoration":
        from game_market_intel.storage.postgresql.account_restoration_catalog import (
            admit_restoration_catalog,
        )

        admit_restoration_catalog(connection)
        return
    elif revision == "gml-security-v27-controlled-policy":
        from game_market_intel.storage.postgresql.controlled_policy_catalog import (
            admit_controlled_policy_catalog,
        )

        admit_controlled_policy_catalog(connection)
        return
    elif revision == "gml-security-v26-administration":
        from game_market_intel.storage.postgresql.administration_catalog import (
            admit_administration_catalog,
        )

        admit_administration_catalog(connection)
        return
    elif revision == "gml-security-v25-session-idle60":
        from game_market_intel.storage.postgresql.session_idle60_catalog import (
            admit_session_idle60_catalog,
        )

        admit_session_idle60_catalog(connection)
        return
    elif revision == "gml-security-v24-session-intent":
        from game_market_intel.storage.postgresql.session_intent_read_catalog import (
            admit_session_intent_catalog,
        )

        admit_session_intent_catalog(connection)
        return
    elif revision == "gml-security-v23-source-schedule":
        from game_market_intel.storage.postgresql.source_schedule_catalog import (
            admit_source_schedule_catalog,
        )

        admit_source_schedule_catalog(connection)
        return
    elif revision == "gml-security-v22-queue-budget":
        from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
            admit_queue_budget_catalog,
        )

        admit_queue_budget_catalog(connection)
        return
    elif revision == "gml-security-v21-daily-product":
        from game_market_intel.storage.postgresql.daily_product_catalog import (
            admit_daily_product_catalog,
        )

        admit_daily_product_catalog(connection)
        return
    elif revision == "gml-security-v20-auto-recovery":
        from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
            admit_automatic_recovery,
        )

        admit_automatic_recovery(connection)
        return
    elif revision == "gml-security-v19-cost-input":
        from game_market_intel.storage.postgresql.cost_input_catalog import (
            admit_cost_input_catalog,
        )

        admit_cost_input_catalog(connection)
        return
    elif revision == "gml-security-v18-finite-risk":
        from game_market_intel.storage.postgresql.finite_model_risk_catalog import (
            admit_finite_risk_catalog,
        )

        admit_finite_risk_catalog(connection)
        return
    elif revision == "gml-security-v17-model-queue":
        from game_market_intel.storage.postgresql.model_queue_catalog import (
            admit_model_queue_catalog,
        )

        admit_model_queue_catalog(connection)
        return
    elif revision == "gml-security-v16-model-risk":
        from game_market_intel.storage.postgresql.model_risk_catalog import (
            admit_model_risk_catalog,
        )

        admit_model_risk_catalog(connection)
        return
    elif revision == "gml-security-v15-model-execution":
        from game_market_intel.storage.postgresql.model_execution_catalog import (
            admit_model_execution_catalog,
        )

        admit_model_execution_catalog(connection)
        return
    elif revision == "gml-security-v14-model-recovery":
        from game_market_intel.storage.postgresql.model_recovery_catalog import (
            admit_model_recovery_catalog,
        )

        admit_model_recovery_catalog(connection)
        return
    elif revision == "gml-security-v13-strategic-research":
        from game_market_intel.storage.postgresql.strategy_catalog import (
            admit_strategy_catalog,
        )

        admit_strategy_catalog(connection)
        return
    from game_market_intel.storage.postgresql.discovery_alias_catalog import (
        ALIAS_CATALOG_SHA256,
        ALIAS_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
        RECOVERY_CATALOG_SHA256,
        RECOVERY_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.joint_recovery_catalog import (
        JOINT_RECOVERY_CATALOG_SHA256,
        JOINT_RECOVERY_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.native_identity_catalog import (
        NATIVE_CATALOG_SHA256,
        NATIVE_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.native_visual_catalog import (
        NATIVE_VISUAL_CATALOG_SHA256,
        NATIVE_VISUAL_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.password_revalidation_catalog import (
        ABSENCE_CATALOG_SHA256,
        ACCOUNT_ERRORS_CATALOG_SHA256,
        CAPACITY_CATALOG_SHA256,
        REVALIDATION_CATALOG_SHA256,
        REVOCATION_READ_CATALOG_SHA256,
        TOKEN_PACING_CATALOG_SHA256,
    )
    from game_market_intel.storage.postgresql.private_research_catalog import (
        PRIVATE_CATALOG_SHA256,
        PRIVATE_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.report_language_catalog import (
        LANGUAGE_CATALOG_SHA256,
        LANGUAGE_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.report_translation_catalog import (
        TRANSLATION_CATALOG_SHA256,
        TRANSLATION_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.research_trial_catalog import (
        TRIAL_CATALOG_SHA256,
        TRIAL_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.security_contract import (
        SECURITY_CATALOG_SHA256,
        SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.visual_read_catalog import (
        VISUAL_READ_CATALOG_SHA256,
        VISUAL_READ_SECURITY_CONTRACT,
    )
    from game_market_intel.storage.postgresql.wikidata_response_catalog import (
        WIKIDATA_CATALOG_SHA256,
        WIKIDATA_SECURITY_CONTRACT,
    )

    expected = {
        VISUAL_READ_SECURITY_CONTRACT: VISUAL_READ_CATALOG_SHA256,
        LANGUAGE_SECURITY_CONTRACT: LANGUAGE_CATALOG_SHA256,
        JOINT_RECOVERY_SECURITY_CONTRACT: JOINT_RECOVERY_CATALOG_SHA256,
        TRANSLATION_SECURITY_CONTRACT: TRANSLATION_CATALOG_SHA256,
        ALIAS_SECURITY_CONTRACT: ALIAS_CATALOG_SHA256,
        RECOVERY_SECURITY_CONTRACT: RECOVERY_CATALOG_SHA256,
        NATIVE_VISUAL_SECURITY_CONTRACT: NATIVE_VISUAL_CATALOG_SHA256,
        WIKIDATA_SECURITY_CONTRACT: WIKIDATA_CATALOG_SHA256,
        NATIVE_SECURITY_CONTRACT: NATIVE_CATALOG_SHA256,
        PRIVATE_SECURITY_CONTRACT: PRIVATE_CATALOG_SHA256,
        TRIAL_SECURITY_CONTRACT: TRIAL_CATALOG_SHA256,
        SECURITY_CONTRACT: SECURITY_CATALOG_SHA256,
        "r5na0027": ABSENCE_CATALOG_SHA256,
        "r5ri0026": REVOCATION_READ_CATALOG_SHA256,
        "r5ae0025": ACCOUNT_ERRORS_CATALOG_SHA256,
        "r5pt0024": TOKEN_PACING_CATALOG_SHA256,
        "r5pc0023": CAPACITY_CATALOG_SHA256,
        "r5ir0022": REVALIDATION_CATALOG_SHA256,
        "r5ps0017": PASSWORD_CATALOG_SHA256,
        "r1lm0018": TRANSITION_CATALOG_SHA256,
        "r4oc0019": OPENCRITIC_CATALOG_SHA256,
        "r4jg0020": JOINT_CATALOG_SHA256,
        "r5su0021": USABILITY_CATALOG_SHA256,
    }.get(revision)
    if (
        expected is None
        or catalog_fingerprint(password_catalog_snapshot(connection, revision=revision))
        != expected
    ):
        raise ValueError("Password security catalog is incompatible.")


def require_policy_configuration(
    engine: Engine,
    configuration: PasswordChangeConfiguration | None,
    *,
    issuance_policy: str = POLICY_VERSION,
) -> bool:
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        present = connection.execute(
            text("SELECT to_regprocedure('gmi.password_policy_state()')")
        ).scalar_one()
        if present is None:
            if configuration is not None:
                raise ValueError("Password security schema is unavailable.")
            return False
        state = connection.execute(
            text("SELECT gmi.password_policy_state()")
        ).scalar_one()
        from game_market_intel.authentication.research_session_policy import (
            DEFAULT_POLICIES,
            RESEARCH_POLICIES,
        )

        if (
            issuance_policy not in DEFAULT_POLICIES
            or type(state) is not dict
            or state.get("version") != issuance_policy
            or (
                issuance_policy in RESEARCH_POLICIES and state.get("active") is not True
            )
        ):
            raise ValueError("Password security policy is incompatible.")
        if state.get("active") is True:
            if configuration is None or any(
                state.get(name) != value
                for name, value in (
                    ("issuer", configuration.issuer),
                    ("tenant", configuration.tenant),
                    ("connection_id", configuration.connection_id),
                    ("target_origin", configuration.target_origin),
                )
            ):
                raise ValueError("Active password security configuration is required.")
        elif state.get("active") is not False:
            raise ValueError("Password security policy is incompatible.")
        return state["active"] is True


def admit_password_receiver(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        identity = connection.execute(
            text(
                "SELECT current_user=session_user,rolcanlogin,rolsuper,rolcreatedb,"
                "rolcreaterole,rolreplication,rolbypassrls FROM pg_roles "
                "WHERE rolname=session_user"
            )
        ).one()
        if tuple(identity) != (True, True, False, False, False, False, False):
            raise ValueError("Password receiver principal is invalid.")
        memberships = connection.execute(
            text(
                "SELECT granted.rolname,m.inherit_option,m.set_option,m.admin_option "
                "FROM pg_auth_members m JOIN pg_roles member ON member.oid=m.member "
                "JOIN pg_roles granted ON granted.oid=m.roleid "
                "WHERE member.rolname IN("
                "session_user,'gmi_password_receiver_runtime') LIMIT 2"
            )
        ).all()
        if [tuple(row) for row in memberships] != [
            ("gmi_password_receiver_runtime", True, False, False)
        ]:
            raise ValueError("Password receiver membership is invalid.")
        capabilities = connection.execute(
            text(
                "SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,"
                "rolcreaterole,rolreplication,"
                "rolbypassrls FROM pg_roles WHERE rolname IN("
                "'gmi_password_receiver_runtime','gmi_password_function_owner') "
                "ORDER BY rolname"
            )
        ).all()
        if [tuple(row) for row in capabilities] != [
            ("gmi_password_function_owner", False, False, False, False, False, False),
            ("gmi_password_receiver_runtime", False, False, False, False, False, False),
        ]:
            raise ValueError("Password receiver capability is invalid.")
        broad = connection.execute(
            text(
                "SELECT EXISTS(SELECT 1 FROM pg_class c "
                "JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='gmi' AND c.relkind='r' AND ("
                "has_any_column_privilege(current_user,c.oid,"
                "'SELECT,INSERT,UPDATE,REFERENCES') OR "
                "has_table_privilege(current_user,c.oid,"
                "'DELETE,TRUNCATE,TRIGGER'))) OR "
                "has_schema_privilege(current_user,'gmi','CREATE') OR "
                "has_database_privilege(current_user,current_database(),'CREATE')"
            )
        ).scalar_one()
        if broad:
            raise ValueError("Password receiver has broad privileges.")
        permitted = {
            "password_policy_lock",
            "password_policy_state",
            "apply_password_change",
            "inspect_password_change",
        }
        functions = (
            connection.execute(
                text(
                    "SELECT p.proname FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname='gmi' AND "
                    "has_function_privilege(current_user,p.oid,'EXECUTE') "
                    "ORDER BY p.proname LIMIT 5"
                )
            )
            .scalars()
            .all()
        )
        if len(functions) != len(permitted) or set(functions) != permitted:
            raise ValueError("Password receiver executable surface is invalid.")
        # The receiver cannot execute research_cost_revision(); select the
        # catalog profile from metadata, then enforce its exact fingerprint.
        transition_present = connection.execute(
            text(
                "SELECT to_regclass('gmi.research_cost_policy_transitions') IS NOT NULL"
            )
        ).scalar_one()
        revision = "r1lm0018" if transition_present else "r5ps0017"
        if transition_present:
            from game_market_intel.storage.postgresql.report_family_catalog import (
                REPORT_CHECK_PROFILES,
                report_family_catalog_digest,
            )

            digest = report_family_catalog_digest(connection)
            if digest == REPORT_CHECK_PROFILES["r4jg0020"]:
                revision = "r4jg0020"
            elif digest == REPORT_CHECK_PROFILES["r4oc0019"]:
                revision = "r4oc0019"
        usability_present = connection.execute(
            text("SELECT to_regclass('gmi.session_policy_transition') IS NOT NULL")
        ).scalar_one()
        if usability_present:
            revision = "r5su0021"
        independent_present = connection.execute(
            text("SELECT to_regclass('gmi.password_revalidation_policy') IS NOT NULL")
        ).scalar_one()
        if independent_present:
            revision = "r5ir0022"
        capacity_present = connection.execute(
            text(
                "SELECT to_regprocedure("
                "'gmi.expand_password_revalidation(uuid,uuid)') IS NOT NULL"
            )
        ).scalar_one()
        if capacity_present:
            from game_market_intel.storage.postgresql import (
                password_revalidation_catalog as revalidation,
            )

            revision = revalidation.capacity_catalog_revision(connection)
        admit_password_catalog(connection, revision=revision)
