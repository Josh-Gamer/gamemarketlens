"""Bounded read-only admission for the three application PostgreSQL logins."""

from __future__ import annotations

from typing import Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.storage.postgresql import POSTGRESQL_METADATA
from game_market_intel.storage.postgresql.account_disablement_catalog import (
    DISABLEMENT_FUNCTIONS,
    DISABLEMENT_TABLES,
    admit_disablement_catalog,
)
from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
    AUTOMATIC_RECOVERY_CONTRACT,
    admit_automatic_recovery,
)
from game_market_intel.storage.postgresql.automatic_recovery_schema import (
    FUNCTIONS as AUTOMATIC_RECOVERY_FUNCTIONS,
)
from game_market_intel.storage.postgresql.automatic_recovery_schema import (
    PUBLIC_FUNCTIONS as AUTOMATIC_RECOVERY_RUNTIME,
)
from game_market_intel.storage.postgresql.automatic_recovery_schema import (
    TABLES as AUTOMATIC_RECOVERY_TABLES,
)
from game_market_intel.storage.postgresql.cost_input_catalog import (
    COST_INPUT_SECURITY_CONTRACT,
    admit_cost_input_catalog,
)
from game_market_intel.storage.postgresql.cost_input_schema import (
    FUNCTIONS as COST_INPUT_FUNCTIONS,
)
from game_market_intel.storage.postgresql.daily_product_catalog import (
    FUNCTIONS as DAILY_PRODUCT_FUNCTIONS,
)
from game_market_intel.storage.postgresql.daily_product_catalog import (
    TABLES as DAILY_PRODUCT_TABLES,
)
from game_market_intel.storage.postgresql.discovery_alias_catalog import (
    ALIAS_SECURITY_CONTRACT,
    admit_alias_catalog,
)
from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    RECOVERY_SECURITY_CONTRACT,
    admit_recovery_catalog,
)
from game_market_intel.storage.postgresql.finite_model_risk_catalog import (
    # SC18 remains independently admitted during a staged rollout.
    FINITE_RISK_SECURITY_CONTRACT,
    admit_finite_risk_catalog,
)
from game_market_intel.storage.postgresql.joint_recovery_catalog import (
    JOINT_RECOVERY_SECURITY_CONTRACT,
    admit_joint_recovery_catalog,
)
from game_market_intel.storage.postgresql.model_execution_catalog import (
    MODEL_EXECUTION_SECURITY_CONTRACT,
    admit_model_execution_catalog,
)
from game_market_intel.storage.postgresql.model_execution_schema import (
    FUNCTIONS as MODEL_EXECUTION_FUNCTIONS,
)
from game_market_intel.storage.postgresql.model_execution_schema import (
    TABLES as MODEL_EXECUTION_TABLES,
)
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    PRODUCT_EXECUTION_CONTRACTS,
    admit_product_execution_catalog,
)
from game_market_intel.storage.postgresql.model_queue_catalog import (
    MODEL_QUEUE_SECURITY_CONTRACT,
    admit_model_queue_catalog,
)
from game_market_intel.storage.postgresql.model_queue_schema import (
    FUNCTIONS as MODEL_QUEUE_FUNCTIONS,
)
from game_market_intel.storage.postgresql.model_queue_schema import (
    TABLES as MODEL_QUEUE_TABLES,
)
from game_market_intel.storage.postgresql.model_recovery_catalog import (
    MODEL_RECOVERY_SECURITY_CONTRACT,
    admit_model_recovery_catalog,
)
from game_market_intel.storage.postgresql.model_recovery_schema import (
    FUNCTIONS as MODEL_RECOVERY_FUNCTIONS,
)
from game_market_intel.storage.postgresql.model_risk_catalog import (
    MODEL_RISK_SECURITY_CONTRACT,
    admit_model_risk_catalog,
)
from game_market_intel.storage.postgresql.model_risk_schema import (
    FUNCTIONS as MODEL_RISK_FUNCTIONS,
)
from game_market_intel.storage.postgresql.model_risk_schema import (
    TABLES as MODEL_RISK_TABLES,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    ALL_FUNCTIONS,
    ALL_TABLES,
    JOINT_FUNCTIONS,
    JOINT_SOURCE_FUNCTIONS,
    JOINT_SOURCE_TABLES,
    JOINT_TABLES,
    PASSWORD_FUNCTIONS,
    PASSWORD_TABLES,
    TRANSITION_FUNCTIONS,
    TRANSITION_TABLES,
    USABILITY_FUNCTIONS,
    USABILITY_SOURCE_FUNCTIONS,
    USABILITY_SOURCE_TABLES,
    USABILITY_TABLES,
    admit_password_catalog,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    ABSENCE_FUNCTIONS,
    ABSENCE_TABLES,
    REVALIDATION_FUNCTIONS,
    REVALIDATION_TABLES,
)
from game_market_intel.storage.postgresql.report_family_catalog import (
    admit_report_family_catalog,
)
from game_market_intel.storage.postgresql.report_language_catalog import (
    FUNCTIONS as LANGUAGE_FUNCTIONS,
)
from game_market_intel.storage.postgresql.report_language_catalog import (
    LANGUAGE_SECURITY_CONTRACT,
    admit_language_catalog,
)
from game_market_intel.storage.postgresql.report_translation_catalog import (
    FUNCTIONS as TRANSLATION_FUNCTIONS,
)
from game_market_intel.storage.postgresql.report_translation_catalog import (
    TRANSLATION_SECURITY_CONTRACT,
    admit_translation_catalog,
)
from game_market_intel.storage.postgresql.report_translation_schema import (
    TABLES as TRANSLATION_TABLES,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    COST_FUNCTIONS,
    COST_TABLES,
    admit_cost_catalog,
)
from game_market_intel.storage.postgresql.security_roles import (
    ENVIRONMENT_LOGIN_MEMBERSHIPS,
)
from game_market_intel.storage.postgresql.strategy_catalog import (
    FUNCTIONS as STRATEGY_FUNCTIONS,
)
from game_market_intel.storage.postgresql.strategy_catalog import (
    STRATEGY_SECURITY_CONTRACT,
    admit_strategy_catalog,
)
from game_market_intel.storage.postgresql.strategy_schema import (
    TABLES as STRATEGY_TABLES,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)
from game_market_intel.storage.postgresql.test_account_schema import (
    FUNCTIONS as TEST_ACCOUNT_FUNCTIONS,
)
from game_market_intel.storage.postgresql.test_account_schema import (
    TABLES as TEST_ACCOUNT_TABLES,
)
from game_market_intel.storage.postgresql.visual_read_catalog import (
    VISUAL_READ_SECURITY_CONTRACT,
    admit_visual_read_catalog,
)

ApplicationLogin = Literal["authenticated", "pre_auth", "auth"]
_AUTH_FUNCTIONS = frozenset(
    {
        "rotate_application_session",
        "touch_current_application_session",
        "revoke_current_application_session",
        "revoke_one_other_own_application_session",
        "revoke_all_application_sessions",
        "create_oidc_authorization_attempt",
        "consume_oidc_authorization_attempt",
        "record_oidc_authorization_attempt_failure",
        "cleanup_oidc_authorization_attempts",
        "activate_verified_self_registered_account",
        "sign_in_existing_binding_and_issue_application_session",
    }
)
_PREAUTH_FUNCTIONS = frozenset(
    {"preauth_resolve_external_identity", "preauth_resolve_application_session"}
)
_FUNCTIONS = _AUTH_FUNCTIONS | _PREAUTH_FUNCTIONS | {"lock_automatic_report_owner"}
# Fixed interfaces called by the existing PostgreSQL adapters at g17aj0013.
_FUNCTION_SIGNATURES = {
    "preauth_resolve_external_identity": (
        "text, text",
        "TABLE(external_identity_id uuid, user_id uuid, user_role text, "
        "user_status text, user_updated_at timestamptz, user_deleted_at "
        "timestamptz)",
    ),
    "preauth_resolve_application_session": (
        "bytea",
        "TABLE(session_id uuid, user_id uuid, created_at timestamptz, "
        "last_seen_at timestamptz, idle_expires_at timestamptz, "
        "absolute_expires_at timestamptz, revoked_at timestamptz, "
        "user_role text, user_status text, user_updated_at timestamptz, "
        "user_deleted_at timestamptz)",
    ),
    "create_oidc_authorization_attempt": (
        "uuid, bytea, text, text, text, bytea, bytea, bytea, text, text, "
        "timestamptz, timestamptz, uuid, uuid, uuid",
        "TABLE(authorization_attempt_id uuid, created_at timestamptz, "
        "expires_at timestamptz, replayed boolean)",
    ),
    "consume_oidc_authorization_attempt": (
        "bytea, bytea, timestamptz, uuid, uuid",
        "TABLE(outcome text, authorization_attempt_id uuid, "
        "provider_issuer text, client_identity text, intent text, "
        "nonce_digest bytea, sealed_pkce_verifier bytea, sealing_key_id "
        "text, return_destination text, created_at timestamptz, "
        "expires_at timestamptz, consumed_at timestamptz)",
    ),
    "record_oidc_authorization_attempt_failure": (
        "uuid, text, timestamptz, uuid, uuid",
        "TABLE(outcome text, failed_at timestamptz, replayed boolean)",
    ),
    "cleanup_oidc_authorization_attempts": (
        "timestamptz, integer",
        "TABLE(deleted_count integer)",
    ),
    "activate_verified_self_registered_account": (
        "uuid, text, text, bigint, bigint, bigint, uuid, uuid, uuid, "
        "bytea, bytea, jsonb, timestamptz, uuid, uuid, uuid, uuid, uuid",
        "TABLE(outcome text, authorization_attempt_id uuid, user_id "
        "uuid, external_identity_id uuid, session_id uuid, activated_at "
        "timestamptz, session_created_at timestamptz, idle_expires_at "
        "timestamptz, absolute_expires_at timestamptz, replayed boolean)",
    ),
    "sign_in_existing_binding_and_issue_application_session": (
        "uuid, text, text, bigint, bigint, bigint, bigint, uuid, uuid, "
        "uuid, bytea, bytea, jsonb, timestamptz, uuid, uuid, uuid, uuid",
        "TABLE(outcome text, authorization_attempt_id uuid, user_id "
        "uuid, external_identity_id uuid, session_id uuid, signed_in_at "
        "timestamptz, session_created_at timestamptz, idle_expires_at "
        "timestamptz, absolute_expires_at timestamptz, replayed boolean)",
    ),
    "touch_current_application_session": (
        "uuid, uuid, bytea, bigint, timestamptz, uuid, uuid",
        "TABLE(outcome text, user_id uuid, session_id uuid, last_seen_at "
        "timestamptz, idle_expires_at timestamptz, timestamps_updated "
        "boolean)",
    ),
    "revoke_current_application_session": (
        "uuid, uuid, bytea, bigint, timestamptz, uuid, uuid",
        "TABLE(outcome text, user_id uuid, session_id uuid, revoked_at "
        "timestamptz, revocation_reason text)",
    ),
    "rotate_application_session": (
        "uuid, uuid, bytea, bytea, bigint, bigint, jsonb, timestamptz, uuid, uuid",
        "TABLE(outcome text, user_id uuid, session_id uuid, last_seen_at "
        "timestamptz, idle_expires_at timestamptz, absolute_expires_at "
        "timestamptz, rotation_counter integer)",
    ),
    "revoke_one_other_own_application_session": (
        "uuid, uuid, bytea, uuid, bigint, timestamptz, uuid, uuid",
        "TABLE(outcome text, user_id uuid, session_id uuid, revoked_at "
        "timestamptz, revocation_reason text)",
    ),
    "revoke_all_application_sessions": (
        "uuid, uuid, bytea, bigint, timestamptz, uuid, uuid",
        "TABLE(outcome text, user_id uuid, revoked_at timestamptz, "
        "revoked_count integer)",
    ),
    "lock_automatic_report_owner": (
        "uuid",
        "boolean",
    ),
}


class BffDatabaseAdmissionError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("BFF database admission failed.")


def admit_application_database(engine: Engine, category: ApplicationLogin) -> str:
    """Inspect metadata only, with no provisioning, migration or business probe.

    This is startup compatibility and capability separation, not a complete
    deployment ACL, function-body, RLS-policy or backup/restore acceptance gate.
    """
    try:
        expected = next(
            item
            for item in ENVIRONMENT_LOGIN_MEMBERSHIPS
            if item.login_class == category
        )
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            identity = connection.execute(
                text(
                    "SELECT current_database(), session_user, current_user, "
                    "rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
                    "rolreplication, rolbypassrls "
                    "FROM pg_catalog.pg_roles WHERE rolname = session_user"
                )
            ).one()
            if tuple(identity) != (
                engine.url.database,
                engine.url.username,
                engine.url.username,
                True,
                False,
                False,
                False,
                False,
                False,
            ):
                raise BffDatabaseAdmissionError()
            capability = connection.execute(
                text(
                    "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
                    "rolreplication, rolbypassrls "
                    "FROM pg_catalog.pg_roles WHERE rolname = :role"
                ),
                {"role": expected.target},
            ).one()
            if tuple(capability) != (False,) * 6:
                raise BffDatabaseAdmissionError()
            memberships = connection.execute(
                text(
                    "SELECT granted.rolname, member.rolname, m.admin_option, "
                    "m.inherit_option, m.set_option "
                    "FROM pg_catalog.pg_auth_members m "
                    "JOIN pg_catalog.pg_roles granted ON granted.oid=m.roleid "
                    "JOIN pg_catalog.pg_roles member ON member.oid=m.member "
                    "WHERE member.rolname IN (session_user, :role) LIMIT 3"
                ),
                {"role": expected.target},
            ).all()
            if [tuple(row) for row in memberships] != [
                (expected.target, engine.url.username, False, True, False)
            ]:
                raise BffDatabaseAdmissionError()
            schema = connection.execute(
                text(
                    "SELECT pg_catalog.pg_get_userbyid(nspowner), "
                    "has_schema_privilege(current_user, oid, 'USAGE'), "
                    "has_schema_privilege(current_user, oid, 'CREATE'), "
                    "has_database_privilege(current_user, "
                    "current_database(), 'CREATE') "
                    "FROM pg_catalog.pg_namespace WHERE nspname='gmi'"
                )
            ).one()
            if tuple(schema) != ("gmi_schema_owner", True, False, False):
                raise BffDatabaseAdmissionError()
            tables = connection.execute(
                text(
                    "SELECT c.relname, c.relkind, c.relrowsecurity, "
                    "c.relforcerowsecurity, pg_catalog.pg_get_userbyid(c.relowner), "
                    "has_any_column_privilege(current_user, c.oid, "
                    "'SELECT,INSERT,UPDATE,REFERENCES'), "
                    "has_table_privilege(current_user, c.oid, "
                    "'DELETE,TRUNCATE,TRIGGER') "
                    "FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n "
                    "ON n.oid=c.relnamespace WHERE n.nspname='gmi' "
                    "AND c.relkind IN ('r','p','v','m','f') ORDER BY c.relname LIMIT 76"
                )
            ).all()
            if any(row[0] == "administration_grants" for row in tables):
                # Both exact supported catalogs freeze every object and ACL.
                # Principal/role/schema guards above still apply.
                from game_market_intel.storage.postgresql import (
                    controlled_policy_catalog,
                )

                admitted = controlled_policy_catalog.admit_administration_version(
                    connection
                )
                if admitted in {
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
                    from game_market_intel.storage.postgresql import (
                        experiment_registration,
                    )

                    experiment_registration.require_closed(connection)
                return admitted
            from game_market_intel.storage.postgresql.discovery_recovery_schema import (
                RECOVERY_TABLE,
            )
            from game_market_intel.storage.postgresql.native_identity_catalog import (
                NATIVE_SECURITY_CONTRACT,
                admit_native_catalog,
            )
            from game_market_intel.storage.postgresql.private_research_catalog import (
                PRIVATE_CATALOG_FUNCTIONS,
                PRIVATE_SECURITY_CONTRACT,
                PRIVATE_TABLES,
                admit_private_catalog,
            )
            from game_market_intel.storage.postgresql.research_trial_catalog import (
                TRIAL_FUNCTIONS,
                TRIAL_SECURITY_CONTRACT,
                TRIAL_TABLES,
                admit_trial_catalog,
            )
            from game_market_intel.storage.postgresql.visual_catalog import (
                VISUAL_AUTHENTICATED_FUNCTIONS,
                VISUAL_FUNCTIONS,
                VISUAL_TABLE,
                admit_visual_catalog,
            )
            from game_market_intel.storage.postgresql.wikidata_response_catalog import (
                WIKIDATA_SECURITY_CONTRACT,
                admit_wikidata_catalog,
            )

            private_rows = any(row[0] == "private_research_members" for row in tables)
            execution_profile = risk_profile = queue_profile = False
            daily_product_profile = automatic_recovery_profile = False
            product_execution_profile = ""
            source_schedule_profile = False
            from game_market_intel.storage.postgresql.source_schedule_catalog import (
                FUNCTIONS as SOURCE_FUNCTIONS,
            )
            from game_market_intel.storage.postgresql.source_schedule_schema import (
                TABLES as SOURCE_TABLES,
            )

            cost_input_profile = finite_risk_profile = False
            trial_tables = PRIVATE_TABLES if private_rows else TRIAL_TABLES
            trial_functions_set = (
                PRIVATE_CATALOG_FUNCTIONS if private_rows else TRIAL_FUNCTIONS
            )
            trial_rows = [row for row in tables if row[0] in trial_tables]
            if trial_rows:
                if len(trial_rows) != len(trial_tables) or any(
                    tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                    or row[5]
                    or row[6]
                    for row in trial_rows
                ):
                    raise BffDatabaseAdmissionError()
                if private_rows:
                    from game_market_intel.storage.postgresql.security_contract import (
                        latest_security_profile,
                    )

                    profile = latest_security_profile(connection)
                    if profile in PRODUCT_EXECUTION_CONTRACTS:
                        admit_product_execution_catalog(connection)
                        product_execution_profile = profile
                        source_schedule_profile = profile in {
                            "gml-security-v23-source-schedule",
                            "gml-security-v24-session-intent",
                            "gml-security-v25-session-idle60",
                        }
                        daily_product_profile = automatic_recovery_profile = True
                        cost_input_profile = finite_risk_profile = True
                        execution_profile = risk_profile = queue_profile = True
                        profile = MODEL_RECOVERY_SECURITY_CONTRACT
                    elif profile == AUTOMATIC_RECOVERY_CONTRACT:
                        admit_automatic_recovery(connection)
                        automatic_recovery_profile = True
                        cost_input_profile = finite_risk_profile = True
                        execution_profile = risk_profile = queue_profile = True
                        profile = MODEL_RECOVERY_SECURITY_CONTRACT
                    elif profile == COST_INPUT_SECURITY_CONTRACT:
                        admit_cost_input_catalog(connection)
                        cost_input_profile = finite_risk_profile = True
                        execution_profile = risk_profile = queue_profile = True
                        profile = MODEL_RECOVERY_SECURITY_CONTRACT
                    elif profile == FINITE_RISK_SECURITY_CONTRACT:
                        admit_finite_risk_catalog(connection)
                        finite_risk_profile = True
                        execution_profile = risk_profile = queue_profile = True
                        profile = MODEL_RECOVERY_SECURITY_CONTRACT
                    elif profile == MODEL_QUEUE_SECURITY_CONTRACT:
                        admit_model_queue_catalog(connection)
                        execution_profile = risk_profile = queue_profile = True
                        profile = MODEL_RECOVERY_SECURITY_CONTRACT
                    elif profile == MODEL_RISK_SECURITY_CONTRACT:
                        admit_model_risk_catalog(connection)
                        execution_profile = risk_profile = True
                        profile = MODEL_RECOVERY_SECURITY_CONTRACT
                    elif profile == MODEL_EXECUTION_SECURITY_CONTRACT:
                        admit_model_execution_catalog(connection)
                        execution_profile = True
                        # After exact SC15 admission, inherited structural checks
                        # use SC14. Additional execution objects are checked below.
                        profile = MODEL_RECOVERY_SECURITY_CONTRACT
                    elif profile == MODEL_RECOVERY_SECURITY_CONTRACT:
                        admit_model_recovery_catalog(connection)
                    elif profile == STRATEGY_SECURITY_CONTRACT:
                        admit_strategy_catalog(connection)
                    elif profile == VISUAL_READ_SECURITY_CONTRACT:
                        admit_visual_read_catalog(connection)
                    elif profile == LANGUAGE_SECURITY_CONTRACT:
                        admit_language_catalog(connection)
                    elif profile == JOINT_RECOVERY_SECURITY_CONTRACT:
                        admit_joint_recovery_catalog(connection)
                    elif profile == TRANSLATION_SECURITY_CONTRACT:
                        admit_translation_catalog(connection)
                    elif profile == ALIAS_SECURITY_CONTRACT:
                        admit_alias_catalog(connection)
                    elif profile == RECOVERY_SECURITY_CONTRACT:
                        admit_recovery_catalog(connection)
                    elif profile == "gml-security-v6-native-visual":
                        from game_market_intel.storage.postgresql import (
                            native_visual_catalog,
                        )

                        native_visual_catalog.admit_native_visual_catalog(connection)
                    elif profile == WIKIDATA_SECURITY_CONTRACT:
                        admit_wikidata_catalog(connection)
                    elif profile == NATIVE_SECURITY_CONTRACT:
                        admit_native_catalog(connection)
                    else:
                        admit_private_catalog(connection)
                else:
                    admit_trial_catalog(connection)
                tables = [row for row in tables if row[0] not in trial_tables]
            recovery_rows = [row for row in tables if row[0] == RECOVERY_TABLE]
            if recovery_rows:
                if (
                    not private_rows
                    or profile
                    not in {
                        RECOVERY_SECURITY_CONTRACT,
                        ALIAS_SECURITY_CONTRACT,
                        TRANSLATION_SECURITY_CONTRACT,
                        JOINT_RECOVERY_SECURITY_CONTRACT,
                        LANGUAGE_SECURITY_CONTRACT,
                        VISUAL_READ_SECURITY_CONTRACT,
                        STRATEGY_SECURITY_CONTRACT,
                        MODEL_RECOVERY_SECURITY_CONTRACT,
                    }
                    or len(recovery_rows) != 1
                    or tuple(recovery_rows[0][1:5])
                    != ("r", True, True, "gmi_schema_owner")
                    or recovery_rows[0][5]
                    or recovery_rows[0][6]
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] != RECOVERY_TABLE]
            translation_rows = [row for row in tables if row[0] in TRANSLATION_TABLES]
            if translation_rows:
                if (
                    not private_rows
                    or profile
                    not in {
                        TRANSLATION_SECURITY_CONTRACT,
                        JOINT_RECOVERY_SECURITY_CONTRACT,
                        LANGUAGE_SECURITY_CONTRACT,
                        VISUAL_READ_SECURITY_CONTRACT,
                        STRATEGY_SECURITY_CONTRACT,
                        MODEL_RECOVERY_SECURITY_CONTRACT,
                    }
                    or len(translation_rows) != len(TRANSLATION_TABLES)
                    or any(
                        tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                        or row[5]
                        != (
                            category == "authenticated"
                            and row[0] == "report_translation_control"
                        )
                        or row[6]
                        for row in translation_rows
                    )
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] not in TRANSLATION_TABLES]
            model_recovery_rows = [
                row for row in tables if row[0] == "model_cost_recoveries"
            ]
            if model_recovery_rows:
                if (
                    not private_rows
                    or profile != MODEL_RECOVERY_SECURITY_CONTRACT
                    or len(model_recovery_rows) != 1
                    or tuple(model_recovery_rows[0][1:5])
                    != ("r", True, True, "gmi_schema_owner")
                    or model_recovery_rows[0][5]
                    or model_recovery_rows[0][6]
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] != "model_cost_recoveries"]
            execution_rows = [row for row in tables if row[0] in MODEL_EXECUTION_TABLES]
            if bool(execution_rows) != execution_profile:
                raise BffDatabaseAdmissionError()
            if execution_rows:
                if len(execution_rows) != len(MODEL_EXECUTION_TABLES) or any(
                    tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                    or row[5]
                    or row[6]
                    for row in execution_rows
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] not in MODEL_EXECUTION_TABLES]
            risk_rows = [row for row in tables if row[0] in MODEL_RISK_TABLES]
            if bool(risk_rows) != risk_profile:
                raise BffDatabaseAdmissionError()
            if risk_rows:
                if len(risk_rows) != len(MODEL_RISK_TABLES) or any(
                    tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                    or row[5]
                    or row[6]
                    for row in risk_rows
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] not in MODEL_RISK_TABLES]
            queue_rows = [row for row in tables if row[0] in MODEL_QUEUE_TABLES]
            if bool(queue_rows) != queue_profile:
                raise BffDatabaseAdmissionError()
            if queue_rows:
                if len(queue_rows) != len(MODEL_QUEUE_TABLES) or any(
                    tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                    or row[5]
                    or row[6]
                    for row in queue_rows
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] not in MODEL_QUEUE_TABLES]
            automatic_rows = [
                row for row in tables if row[0] in AUTOMATIC_RECOVERY_TABLES
            ]
            if bool(automatic_rows) != automatic_recovery_profile:
                raise BffDatabaseAdmissionError()
            if automatic_rows:
                if len(automatic_rows) != len(AUTOMATIC_RECOVERY_TABLES) or any(
                    tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                    or row[5]
                    or row[6]
                    for row in automatic_rows
                ):
                    raise BffDatabaseAdmissionError()
                tables = [
                    row for row in tables if row[0] not in AUTOMATIC_RECOVERY_TABLES
                ]
            daily_rows = [row for row in tables if row[0] in DAILY_PRODUCT_TABLES]
            if bool(daily_rows) != daily_product_profile:
                raise BffDatabaseAdmissionError()
            if daily_rows:
                if len(daily_rows) != len(DAILY_PRODUCT_TABLES) or any(
                    tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                    or row[5]
                    != (
                        category == "authenticated"
                        and row[0] != "daily_product_policy_changes"
                    )
                    or row[6]
                    for row in daily_rows
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] not in DAILY_PRODUCT_TABLES]
            source_rows = [row for row in tables if row[0] in SOURCE_TABLES]
            if bool(source_rows) != source_schedule_profile:
                raise BffDatabaseAdmissionError()
            if source_rows:
                if len(source_rows) != len(SOURCE_TABLES) or any(
                    tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                    or row[5]
                    or row[6]
                    for row in source_rows
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] not in SOURCE_TABLES]
            strategy_tables = {*STRATEGY_TABLES, "strategy_recoveries"}
            strategy_rows = [row for row in tables if row[0] in strategy_tables]
            if strategy_rows:
                if (
                    not private_rows
                    or profile
                    not in {
                        STRATEGY_SECURITY_CONTRACT,
                        MODEL_RECOVERY_SECURITY_CONTRACT,
                    }
                    or len(strategy_rows) != len(strategy_tables)
                    or any(
                        tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                        or row[5]
                        != (
                            category == "authenticated" and row[0] == "strategy_control"
                        )
                        or row[6]
                        for row in strategy_rows
                    )
                ):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] not in strategy_tables]
            test_account_rows = [row for row in tables if row[0] in TEST_ACCOUNT_TABLES]
            if test_account_rows:
                if (
                    not private_rows
                    or profile
                    not in {
                        JOINT_RECOVERY_SECURITY_CONTRACT,
                        LANGUAGE_SECURITY_CONTRACT,
                        VISUAL_READ_SECURITY_CONTRACT,
                        STRATEGY_SECURITY_CONTRACT,
                        MODEL_RECOVERY_SECURITY_CONTRACT,
                    }
                    or len(test_account_rows) != len(TEST_ACCOUNT_TABLES)
                    or any(
                        tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner")
                        or row[5]
                        or row[6]
                        for row in test_account_rows
                    )
                ):
                    raise BffDatabaseAdmissionError()
                admit_test_account_catalog(connection)
                tables = [row for row in tables if row[0] not in TEST_ACCOUNT_TABLES]
            visual_rows = [row for row in tables if row[0] == VISUAL_TABLE]
            if visual_rows:
                admit_visual_catalog(connection, application_inventory=True)
                if any(row[5] or row[6] for row in visual_rows):
                    raise BffDatabaseAdmissionError()
                tables = [row for row in tables if row[0] != VISUAL_TABLE]
            from game_market_intel.storage.postgresql import preparation_visual_catalog

            prepared_rows = [
                row for row in tables if row[0] == preparation_visual_catalog.TABLE
            ]
            if prepared_rows:
                if (
                    not private_rows
                    or profile
                    not in {
                        "gml-security-v6-native-visual",
                        RECOVERY_SECURITY_CONTRACT,
                        ALIAS_SECURITY_CONTRACT,
                        TRANSLATION_SECURITY_CONTRACT,
                        JOINT_RECOVERY_SECURITY_CONTRACT,
                        LANGUAGE_SECURITY_CONTRACT,
                        VISUAL_READ_SECURITY_CONTRACT,
                        STRATEGY_SECURITY_CONTRACT,
                        MODEL_RECOVERY_SECURITY_CONTRACT,
                    }
                    or len(prepared_rows) != 1
                    or tuple(prepared_rows[0][1:5])
                    != ("r", True, True, "gmi_schema_owner")
                    or prepared_rows[0][5]
                    or prepared_rows[0][6]
                ):
                    raise BffDatabaseAdmissionError()
                preparation_visual_catalog.admit_preparation_visual_catalog(connection)
                tables = [
                    row for row in tables if row[0] != preparation_visual_catalog.TABLE
                ]
            names = {table.name for table in POSTGRESQL_METADATA.tables.values()}
            observed_names = {row[0] for row in tables}
            absence = observed_names == (
                USABILITY_TABLES | REVALIDATION_TABLES | ABSENCE_TABLES
            )
            independent = (
                absence or observed_names == USABILITY_TABLES | REVALIDATION_TABLES
            )
            usability = independent or observed_names == USABILITY_TABLES
            joint = usability or observed_names == JOINT_TABLES
            recovery = observed_names in {
                ALL_TABLES,
                TRANSITION_TABLES,
                JOINT_TABLES,
                USABILITY_TABLES,
                USABILITY_TABLES | REVALIDATION_TABLES,
                USABILITY_TABLES | REVALIDATION_TABLES | ABSENCE_TABLES,
            }
            disablement = recovery or (
                observed_names == names | COST_TABLES | DISABLEMENT_TABLES
            )
            durable = disablement or observed_names == names | COST_TABLES
            revision = "g17aj0013"
            physical_revision = revision
            admitted_profile = revision
            if durable:
                if recovery:
                    admit_password_catalog(connection)
                else:
                    admit_cost_catalog(connection)
                revision = connection.execute(
                    text("SELECT gmi.research_cost_revision()")
                ).scalar_one()
                physical_revision = revision
                from game_market_intel.storage.postgresql.security_contract import (
                    SECURITY_FUNCTION,
                    SECURITY_PROFILES,
                    security_profile,
                )

                admitted_profile = security_profile(connection, revision)
                if queue_profile:
                    expected_queue = (
                        product_execution_profile
                        if daily_product_profile
                        else AUTOMATIC_RECOVERY_CONTRACT
                        if automatic_recovery_profile
                        else COST_INPUT_SECURITY_CONTRACT
                        if cost_input_profile
                        else FINITE_RISK_SECURITY_CONTRACT
                        if finite_risk_profile
                        else MODEL_QUEUE_SECURITY_CONTRACT
                    )
                    if admitted_profile != expected_queue:
                        raise BffDatabaseAdmissionError()
                    admitted_profile = MODEL_RECOVERY_SECURITY_CONTRACT
                elif risk_profile:
                    if admitted_profile != MODEL_RISK_SECURITY_CONTRACT:
                        raise BffDatabaseAdmissionError()
                    admitted_profile = MODEL_RECOVERY_SECURITY_CONTRACT
                elif execution_profile:
                    if admitted_profile != MODEL_EXECUTION_SECURITY_CONTRACT:
                        raise BffDatabaseAdmissionError()
                    admitted_profile = MODEL_RECOVERY_SECURITY_CONTRACT
                # Structural capabilities are a profile, never the physical head.
                revision = (
                    "r5na0027"
                    if admitted_profile in SECURITY_PROFILES
                    else admitted_profile
                )
                if (
                    revision
                    in {
                        "r4ad0015",
                        "r4it0016",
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
                    }
                ) != disablement:
                    raise BffDatabaseAdmissionError()
                if recovery != (
                    revision
                    in {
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
                    }
                ) or joint != (
                    revision
                    in {
                        "r4jg0020",
                        "r5su0021",
                        "r5ir0022",
                        "r5pc0023",
                        "r5pt0024",
                        "r5ae0025",
                        "r5ri0026",
                        "r5na0027",
                    }
                ):
                    raise BffDatabaseAdmissionError()
                if independent != (
                    revision
                    in {
                        "r5ir0022",
                        "r5pc0023",
                        "r5pt0024",
                        "r5ae0025",
                        "r5ri0026",
                        "r5na0027",
                    }
                ):
                    raise BffDatabaseAdmissionError()
                if usability != (
                    revision
                    in {
                        "r5su0021",
                        "r5ir0022",
                        "r5pc0023",
                        "r5pt0024",
                        "r5ae0025",
                        "r5ri0026",
                        "r5na0027",
                    }
                ):
                    raise BffDatabaseAdmissionError()
                if (
                    revision in {"r1lm0018", "r4oc0019"}
                    and observed_names != TRANSITION_TABLES
                ):
                    raise BffDatabaseAdmissionError()
                if revision == "r5ps0017" and observed_names != ALL_TABLES:
                    raise BffDatabaseAdmissionError()
            if (
                absence != (revision == "r5na0027")
                or (visual_rows and revision != "r5na0027")
                or bool(trial_rows)
                != (
                    admitted_profile
                    in {
                        TRIAL_SECURITY_CONTRACT,
                        MODEL_RECOVERY_SECURITY_CONTRACT,
                        STRATEGY_SECURITY_CONTRACT,
                        VISUAL_READ_SECURITY_CONTRACT,
                        LANGUAGE_SECURITY_CONTRACT,
                        TRANSLATION_SECURITY_CONTRACT,
                        JOINT_RECOVERY_SECURITY_CONTRACT,
                        PRIVATE_SECURITY_CONTRACT,
                        NATIVE_SECURITY_CONTRACT,
                        ALIAS_SECURITY_CONTRACT,
                        RECOVERY_SECURITY_CONTRACT,
                        "gml-security-v6-native-visual",
                        WIKIDATA_SECURITY_CONTRACT,
                    }
                )
                or private_rows
                != (
                    admitted_profile
                    in {
                        LANGUAGE_SECURITY_CONTRACT,
                        MODEL_RECOVERY_SECURITY_CONTRACT,
                        STRATEGY_SECURITY_CONTRACT,
                        VISUAL_READ_SECURITY_CONTRACT,
                        TRANSLATION_SECURITY_CONTRACT,
                        JOINT_RECOVERY_SECURITY_CONTRACT,
                        PRIVATE_SECURITY_CONTRACT,
                        NATIVE_SECURITY_CONTRACT,
                        ALIAS_SECURITY_CONTRACT,
                        RECOVERY_SECURITY_CONTRACT,
                        "gml-security-v6-native-visual",
                        WIKIDATA_SECURITY_CONTRACT,
                    }
                )
            ):
                raise BffDatabaseAdmissionError()
            admit_report_family_catalog(connection, revision)
            if disablement and not recovery:
                admit_disablement_catalog(connection)
            expected_names = names | COST_TABLES if durable else names
            if disablement:
                expected_names = expected_names | DISABLEMENT_TABLES
            if recovery:
                expected_names = expected_names | PASSWORD_TABLES
            if revision in {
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
            }:
                expected_names = expected_names | {"research_cost_policy_transitions"}
            if independent:
                expected_names = expected_names | REVALIDATION_TABLES
            if absence:
                expected_names = expected_names | ABSENCE_TABLES
            if usability:
                expected_names = expected_names | USABILITY_SOURCE_TABLES
            if joint:
                expected_names = expected_names | JOINT_SOURCE_TABLES
            if len(tables) != len(expected_names) or observed_names != expected_names:
                raise BffDatabaseAdmissionError()
            for row in tables:
                if tuple(row[1:5]) != ("r", True, True, "gmi_schema_owner"):
                    raise BffDatabaseAdmissionError()
                if category != "authenticated" and (row[5] or row[6]):
                    raise BffDatabaseAdmissionError()
            # No login-specific table or column privilege can broaden its capability.
            extra = connection.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_class c "
                    "JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                    "CROSS JOIN (VALUES ('SELECT'),('INSERT'),('UPDATE'),"
                    "('REFERENCES'),('DELETE'),('TRUNCATE'),('TRIGGER')) "
                    "AS p(privilege) "
                    "WHERE n.nspname='gmi' AND c.relkind='r' AND "
                    "has_table_privilege(current_user,c.oid,p.privilege) <> "
                    "has_table_privilege(:role,c.oid,p.privilege)) OR EXISTS ("
                    "SELECT 1 FROM pg_catalog.pg_attribute a "
                    "JOIN pg_catalog.pg_class c ON c.oid=a.attrelid "
                    "JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                    "CROSS JOIN (VALUES ('SELECT'),('INSERT'),('UPDATE'),"
                    "('REFERENCES')) AS p(privilege) "
                    "WHERE n.nspname='gmi' AND a.attnum>0 AND NOT a.attisdropped AND "
                    "has_column_privilege(current_user,c.oid,a.attnum,p.privilege) <> "
                    "has_column_privilege(:role,c.oid,a.attnum,p.privilege))"
                ),
                {"role": expected.target},
            ).scalar_one()
            if extra:
                raise BffDatabaseAdmissionError()
            columns = connection.execute(
                text(
                    "SELECT c.relname,a.attname,a.attnotnull, "
                    "pg_catalog.format_type(a.atttypid,a.atttypmod), "
                    "CASE WHEN coll.collname='default' "
                    "THEN NULL ELSE coll.collname END "
                    "FROM pg_catalog.pg_attribute a "
                    "JOIN pg_catalog.pg_class c ON c.oid=a.attrelid "
                    "JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                    "LEFT JOIN pg_catalog.pg_collation coll "
                    "ON coll.oid=a.attcollation "
                    "WHERE n.nspname='gmi' AND c.relkind='r' AND a.attnum>0 "
                    "AND NOT a.attisdropped ORDER BY c.relname,a.attnum LIMIT "
                    + (
                        "613"
                        if source_rows
                        else "592"
                        if daily_rows
                        else "553"
                        if automatic_rows
                        else "521"
                        if queue_rows
                        else "505"
                        if risk_rows
                        else "487"
                        if execution_rows
                        else "471"
                        if model_recovery_rows
                        else "459"
                        if strategy_rows
                        else "425"
                        if test_account_rows
                        else "413"
                        if translation_rows
                        else "383"
                        if recovery_rows
                        else "377"
                        if prepared_rows
                        else "371"
                    )
                )
            ).all()
            required_columns = {
                (
                    table.name,
                    column.name,
                    not column.nullable,
                    column.type.compile(dialect=engine.dialect)
                    .lower()
                    .replace("varchar", "character varying")
                    .split(" collate ", 1)[0],
                    getattr(column.type, "collation", None),
                )
                for table in POSTGRESQL_METADATA.tables.values()
                for column in table.columns
            }
            extension_tables = (
                COST_TABLES
                | (DISABLEMENT_TABLES if disablement else set())
                | (PASSWORD_TABLES if recovery else set())
                | (
                    {"research_cost_policy_transitions"}
                    if revision
                    in {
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
                    }
                    else set()
                )
                | (JOINT_SOURCE_TABLES if joint else set())
                | (USABILITY_SOURCE_TABLES if usability else set())
                | (REVALIDATION_TABLES if independent else set())
                | (ABSENCE_TABLES if absence else set())
                | ({VISUAL_TABLE} if visual_rows else set())
                | ({preparation_visual_catalog.TABLE} if prepared_rows else set())
                | ({RECOVERY_TABLE} if recovery_rows else set())
                | (set(TRANSLATION_TABLES) if translation_rows else set())
                | (set(TEST_ACCOUNT_TABLES) if test_account_rows else set())
                | (strategy_tables if strategy_rows else set())
                | ({"model_cost_recoveries"} if model_recovery_rows else set())
                | (set(MODEL_EXECUTION_TABLES) if execution_rows else set())
                | (set(MODEL_RISK_TABLES) if risk_rows else set())
                | (set(MODEL_QUEUE_TABLES) if queue_rows else set())
                | (set(AUTOMATIC_RECOVERY_TABLES) if automatic_rows else set())
                | (set(DAILY_PRODUCT_TABLES) if daily_rows else set())
                | (set(SOURCE_TABLES) if source_rows else set())
                | (trial_tables if trial_rows else set())
            )
            old_columns = [row for row in columns if row[0] not in extension_tables]
            if {tuple(row) for row in old_columns} != required_columns or len(
                old_columns
            ) != len(required_columns):
                raise BffDatabaseAdmissionError()
            functions = connection.execute(
                text(
                    "SELECT p.proname,p.prokind,p.prosecdef,"
                    "pg_catalog.pg_get_userbyid(p.proowner), "
                    "has_function_privilege(current_user,p.oid,'EXECUTE'), "
                    "has_function_privilege(:role,p.oid,'EXECUTE'), "
                    "pg_catalog.oidvectortypes(p.proargtypes), "
                    "pg_catalog.pg_get_function_result(p.oid) "
                    "FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n "
                    "ON n.oid=p.pronamespace "
                    "WHERE n.nspname='gmi' "
                    "ORDER BY p.proname, p.oid LIMIT "
                    + (
                        "130"
                        if source_schedule_profile
                        else "126"
                        if daily_product_profile
                        else "116"
                        if automatic_recovery_profile
                        else "110"
                        if cost_input_profile
                        else "108"
                        if queue_profile
                        else "104"
                        if risk_profile
                        else "100"
                        if execution_profile
                        else "97"
                        if admitted_profile == MODEL_RECOVERY_SECURITY_CONTRACT
                        else "94"
                        if admitted_profile == STRATEGY_SECURITY_CONTRACT
                        else "89"
                        if admitted_profile
                        in {LANGUAGE_SECURITY_CONTRACT, VISUAL_READ_SECURITY_CONTRACT}
                        else "86"
                        if test_account_rows
                        else "83"
                        if translation_rows
                        else "78"
                        if recovery_rows
                        else "75"
                        if prepared_rows
                        else "74"
                        if private_rows
                        else "70"
                        if trial_rows
                        else "64"
                        if admitted_profile == "gml-security-v1"
                        else "63"
                    )
                ),
                {"role": expected.target},
            ).all()
            if admitted_profile in {
                MODEL_RECOVERY_SECURITY_CONTRACT,
                "gml-security-v1",
                TRIAL_SECURITY_CONTRACT,
                PRIVATE_SECURITY_CONTRACT,
                NATIVE_SECURITY_CONTRACT,
                WIKIDATA_SECURITY_CONTRACT,
                "gml-security-v6-native-visual",
                RECOVERY_SECURITY_CONTRACT,
                ALIAS_SECURITY_CONTRACT,
                TRANSLATION_SECURITY_CONTRACT,
                JOINT_RECOVERY_SECURITY_CONTRACT,
                LANGUAGE_SECURITY_CONTRACT,
                VISUAL_READ_SECURITY_CONTRACT,
                STRATEGY_SECURITY_CONTRACT,
            }:
                marker = [row for row in functions if row[0] == SECURITY_FUNCTION]
                if len(marker) != 1 or marker[0][4] or marker[0][5]:
                    raise BffDatabaseAdmissionError()
                functions = [row for row in functions if row[0] != SECURITY_FUNCTION]
            from game_market_intel.storage.postgresql import private_visual_schedule

            schedule_functions = [
                row for row in functions if row[0] == private_visual_schedule.FUNCTION
            ]
            if (
                physical_revision in {"r6vs0048", "r4fr0049", "r1ci0050", "r1ar0051"}
                and not schedule_functions
            ):
                raise BffDatabaseAdmissionError()
            if schedule_functions:
                if not queue_profile or len(schedule_functions) != 1:
                    raise BffDatabaseAdmissionError()
                private_visual_schedule.admit(connection)
                permitted = category == "authenticated"
                if any(
                    row[4] != permitted or row[5] != permitted
                    for row in schedule_functions
                ):
                    raise BffDatabaseAdmissionError()
                functions = [
                    row
                    for row in functions
                    if row[0] != private_visual_schedule.FUNCTION
                ]
            from game_market_intel.storage.postgresql import saved_image_read_catalog

            image_read_functions = [
                row for row in functions if row[0] == saved_image_read_catalog.FUNCTION
            ]
            if image_read_functions:
                if not queue_profile or len(image_read_functions) != 1:
                    raise BffDatabaseAdmissionError()
                saved_image_read_catalog.admit(connection)
                permitted = category == "authenticated"
                if any(
                    row[4] != permitted or row[5] != permitted
                    for row in image_read_functions
                ):
                    raise BffDatabaseAdmissionError()
                functions = [
                    row
                    for row in functions
                    if row[0] != saved_image_read_catalog.FUNCTION
                ]
            source_functions = [row for row in functions if row[0] in SOURCE_FUNCTIONS]
            if bool(source_functions) != source_schedule_profile:
                raise BffDatabaseAdmissionError()
            if source_functions:
                if len(source_functions) != len(SOURCE_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in source_functions:
                    permitted = (
                        category == "authenticated" and row[0] == "source_turn_command"
                    )
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [row for row in functions if row[0] not in SOURCE_FUNCTIONS]
            daily_functions = [
                row for row in functions if row[0] in DAILY_PRODUCT_FUNCTIONS
            ]
            if bool(daily_functions) != daily_product_profile:
                raise BffDatabaseAdmissionError()
            if daily_functions:
                if len(daily_functions) != len(DAILY_PRODUCT_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in daily_functions:
                    permitted = category == "authenticated" and row[0] in {
                        "abandon_model_request",
                        "maintain_owned_daily_products",
                        "synchronize_closed_daily_product",
                        "daily_product_operation",
                        "lock_daily_product_execution",
                    }
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in DAILY_PRODUCT_FUNCTIONS
                ]
            automatic_functions = [
                row for row in functions if row[0] in AUTOMATIC_RECOVERY_FUNCTIONS
            ]
            if bool(automatic_functions) != automatic_recovery_profile:
                raise BffDatabaseAdmissionError()
            if automatic_functions:
                if len(automatic_functions) != len(AUTOMATIC_RECOVERY_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                permitted_names = {
                    signature.split("(", 1)[0]
                    for signature in AUTOMATIC_RECOVERY_RUNTIME
                }
                for row in automatic_functions:
                    permitted = (
                        category == "authenticated" and row[0] in permitted_names
                    )
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row
                    for row in functions
                    if row[0] not in AUTOMATIC_RECOVERY_FUNCTIONS
                ]
            cost_input_functions = [
                row for row in functions if row[0] in COST_INPUT_FUNCTIONS
            ]
            if bool(cost_input_functions) != cost_input_profile:
                raise BffDatabaseAdmissionError()
            if cost_input_functions:
                if len(cost_input_functions) != len(COST_INPUT_FUNCTIONS) or any(
                    row[4] or row[5] for row in cost_input_functions
                ):
                    raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in COST_INPUT_FUNCTIONS
                ]
            if queue_rows:
                # Queue capabilities are unchanged by the cost-input transition.
                queue_functions = [
                    row for row in functions if row[0] in MODEL_QUEUE_FUNCTIONS
                ]
                if len(queue_functions) != len(MODEL_QUEUE_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in queue_functions:
                    permitted = (
                        category == "authenticated" and row[0] == "model_queue_command"
                    )
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in MODEL_QUEUE_FUNCTIONS
                ]
            if risk_rows:
                risk_functions = [
                    row for row in functions if row[0] in MODEL_RISK_FUNCTIONS
                ]
                if len(risk_functions) != len(MODEL_RISK_FUNCTIONS) or any(
                    row[4] or row[5] for row in risk_functions
                ):
                    raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in MODEL_RISK_FUNCTIONS
                ]
            if execution_rows:
                execution_functions = [
                    row for row in functions if row[0] in MODEL_EXECUTION_FUNCTIONS
                ]
                if len(execution_functions) != len(MODEL_EXECUTION_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in execution_functions:
                    permitted = category == "authenticated" and row[0] in {
                        "record_model_execution",
                        "release_model_execution",
                    }
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in MODEL_EXECUTION_FUNCTIONS
                ]
            if model_recovery_rows:
                model_functions = [
                    row for row in functions if row[0] in MODEL_RECOVERY_FUNCTIONS
                ]
                if len(model_functions) != len(MODEL_RECOVERY_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in model_functions:
                    permitted = (
                        category == "authenticated"
                        and row[0] == "research_cost_availability"
                    )
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in MODEL_RECOVERY_FUNCTIONS
                ]
            if strategy_rows:
                strategy_functions = [
                    row for row in functions if row[0] in STRATEGY_FUNCTIONS
                ]
                if len(strategy_functions) != len(STRATEGY_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in strategy_functions:
                    permitted = category == "authenticated" and row[0] in {
                        "strategy_command",
                        "read_strategy",
                    }
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in STRATEGY_FUNCTIONS
                ]
            if test_account_rows:
                policy_functions = [
                    row for row in functions if row[0] in TEST_ACCOUNT_FUNCTIONS
                ]
                if len(policy_functions) != len(TEST_ACCOUNT_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in policy_functions:
                    permitted = (
                        category == "authenticated"
                        and row[0] == "read_public_product_policy"
                    )
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in TEST_ACCOUNT_FUNCTIONS
                ]
            if admitted_profile in {
                MODEL_RECOVERY_SECURITY_CONTRACT,
                LANGUAGE_SECURITY_CONTRACT,
                VISUAL_READ_SECURITY_CONTRACT,
                STRATEGY_SECURITY_CONTRACT,
            }:
                language_functions = [
                    row for row in functions if row[0] in LANGUAGE_FUNCTIONS
                ]
                if len(language_functions) != len(LANGUAGE_FUNCTIONS) or any(
                    row[4] != (category == "authenticated")
                    or row[5] != (category == "authenticated")
                    for row in language_functions
                ):
                    raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in LANGUAGE_FUNCTIONS
                ]
            if translation_rows:
                translation_functions = [
                    row for row in functions if row[0] in TRANSLATION_FUNCTIONS
                ]
                if len(translation_functions) != len(TRANSLATION_FUNCTIONS):
                    raise BffDatabaseAdmissionError()
                for row in translation_functions:
                    permitted = category == "authenticated" and row[0] in {
                        "report_translation_command",
                        "read_report_translation",
                    }
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in TRANSLATION_FUNCTIONS
                ]
            if recovery_rows:
                recovery_names = {
                    "inspect_discovery_recovery",
                    "pending_discovery_recovery",
                    "recover_discovery_operation",
                }
                recovery_functions = [
                    row for row in functions if row[0] in recovery_names
                ]
                if len(recovery_functions) != 3 or any(
                    row[4] or row[5] for row in recovery_functions
                ):
                    raise BffDatabaseAdmissionError()
                functions = [row for row in functions if row[0] not in recovery_names]
            if visual_rows:
                visual_functions = VISUAL_FUNCTIONS
                visual_authenticated = VISUAL_AUTHENTICATED_FUNCTIONS
                if product_execution_profile == "gml-security-v42-durable-artwork":
                    from game_market_intel.storage.postgresql.visual_catalog import (
                        ARTWORK_AUTHENTICATED_FUNCTIONS,
                        ARTWORK_FUNCTIONS,
                    )

                    visual_functions = ARTWORK_FUNCTIONS
                    visual_authenticated = ARTWORK_AUTHENTICATED_FUNCTIONS
                for row in functions:
                    if row[0] in visual_functions:
                        permitted = category == "authenticated" and (
                            row[0] in visual_authenticated
                        )
                        if row[4] != permitted or row[5] != permitted:
                            raise BffDatabaseAdmissionError()
                functions = [row for row in functions if row[0] not in visual_functions]
            if prepared_rows:
                prepared_functions = [
                    row
                    for row in functions
                    if row[0] == preparation_visual_catalog.FUNCTION
                ]
                permitted = category == "authenticated"
                if len(prepared_functions) != 1 or any(
                    row[4] != permitted or row[5] != permitted
                    for row in prepared_functions
                ):
                    raise BffDatabaseAdmissionError()
                functions = [
                    row
                    for row in functions
                    if row[0] != preparation_visual_catalog.FUNCTION
                ]
            if trial_rows:
                trial_functions = [
                    row for row in functions if row[0] in trial_functions_set
                ]
                if len(trial_functions) != len(trial_functions_set):
                    raise BffDatabaseAdmissionError()
                for row in trial_functions:
                    permitted = category == "authenticated" and row[0] in {
                        "research_trial_window",
                        "research_trial_manifest",
                        "research_trial_discovery_command",
                        "private_report_visual",
                        "expire_private_report_visuals",
                    }
                    if row[4] != permitted or row[5] != permitted:
                        raise BffDatabaseAdmissionError()
                functions = [
                    row for row in functions if row[0] not in trial_functions_set
                ]
            expected_functions = _FUNCTIONS | COST_FUNCTIONS if durable else _FUNCTIONS
            if disablement:
                expected_functions = expected_functions | DISABLEMENT_FUNCTIONS
            if recovery:
                expected_functions = (
                    USABILITY_FUNCTIONS | REVALIDATION_FUNCTIONS
                    if independent
                    else USABILITY_FUNCTIONS
                    if usability
                    else JOINT_FUNCTIONS
                    if joint
                    else TRANSITION_FUNCTIONS
                    if revision in {"r1lm0018", "r4oc0019"}
                    else ALL_FUNCTIONS
                )
            if absence:
                expected_functions = expected_functions | ABSENCE_FUNCTIONS
            if revision == "r5ir0022":
                expected_functions = expected_functions - {
                    "expand_password_revalidation"
                }
            if (
                len(functions) != len(expected_functions)
                or {row[0] for row in functions} != expected_functions
            ):
                raise BffDatabaseAdmissionError()
            allowed = (
                _AUTH_FUNCTIONS
                if category == "auth"
                else _PREAUTH_FUNCTIONS
                if category == "pre_auth"
                else frozenset({"lock_automatic_report_owner"})
            )
            for (
                name,
                kind,
                security_definer,
                owner,
                login_execute,
                role_execute,
                argument_types,
                result_type,
            ) in functions:
                if absence and name in ABSENCE_FUNCTIONS:
                    if login_execute or role_execute:
                        raise BffDatabaseAdmissionError()
                    continue
                if independent and name in REVALIDATION_FUNCTIONS:
                    permitted = name == "password_revalidation_state" or (
                        category == "auth" and name == "password_logout_state"
                    )
                    if login_execute != permitted or role_execute != permitted:
                        raise BffDatabaseAdmissionError()
                    continue
                if usability and name in USABILITY_SOURCE_FUNCTIONS:
                    permitted = name == "inspect_research_session_policy" or (
                        category == "auth"
                        and name
                        in {
                            "research_session_basis",
                            "research_session_state",
                            "session_revocation_intent",
                            "rebind_session_revocation_intent",
                        }
                    )
                    if login_execute != permitted or role_execute != permitted:
                        raise BffDatabaseAdmissionError()
                    # Exact body, owner, signature and ACL matched the catalog.
                    continue
                if joint and name in JOINT_SOURCE_FUNCTIONS:
                    permitted = category == "authenticated" and name in {
                        "joint_source_command",
                        "read_joint_sources",
                    }
                    if login_execute != permitted or role_execute != permitted:
                        raise BffDatabaseAdmissionError()
                    # Definition, signature, owner and ACL matched the exact catalog.
                    continue
                if recovery and name in PASSWORD_FUNCTIONS:
                    if login_execute != role_execute:
                        raise BffDatabaseAdmissionError()
                    # Complete body, owner, signature and ACL matched the R5 catalog.
                    continue
                if name in {
                    "transition_research_cost_policy",
                    "inspect_research_cost_transition",
                }:
                    if login_execute or role_execute:
                        raise BffDatabaseAdmissionError()
                    continue
                if name in COST_FUNCTIONS:
                    # Its complete definition and ACL already matched above.
                    if login_execute != role_execute:
                        raise BffDatabaseAdmissionError()
                    continue
                if name in DISABLEMENT_FUNCTIONS:
                    if login_execute or role_execute:
                        raise BffDatabaseAdmissionError()
                    # Complete R4 definition/ACL already matched; Web cannot call it.
                    continue
                function_owner = (
                    "gmi_preauth_function_owner"
                    if name in _PREAUTH_FUNCTIONS
                    else "gmi_auth_function_owner"
                )
                if (
                    kind != "f"
                    or owner != function_owner
                    or not security_definer
                    or login_execute != (name in allowed)
                    or role_execute != login_execute
                    or (
                        argument_types.replace(
                            "timestamp with time zone", "timestamptz"
                        ),
                        result_type.replace("timestamp with time zone", "timestamptz"),
                    )
                    != _FUNCTION_SIGNATURES[name]
                ):
                    raise BffDatabaseAdmissionError()
            if product_execution_profile == "gml-security-v125-coverage-editions":
                from game_market_intel.storage.postgresql import experiment_registration

                experiment_registration.require_closed(connection)
            return (
                product_execution_profile
                if daily_product_profile
                else AUTOMATIC_RECOVERY_CONTRACT
                if automatic_recovery_profile
                else COST_INPUT_SECURITY_CONTRACT
                if cost_input_profile
                else FINITE_RISK_SECURITY_CONTRACT
                if finite_risk_profile
                else MODEL_QUEUE_SECURITY_CONTRACT
                if queue_profile
                else MODEL_RISK_SECURITY_CONTRACT
                if risk_profile
                else MODEL_EXECUTION_SECURITY_CONTRACT
                if execution_profile
                else str(admitted_profile)
            )
    except Exception:
        raise BffDatabaseAdmissionError() from None
