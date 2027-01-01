"""Metadata-only admission for the independent, function-only security principal."""

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.authentication.password_revalidation import (
    ManagementConfiguration,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
)

# Reviewed complete PG 18.6 projection, including the three session triggers.
REVALIDATION_CATALOG_SHA256 = (
    "01f867adaffc16f830b2c23c9fe58cc6bf0abb9aff06b5faed398a7eb48e6f13"
)
REVALIDATION_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(30, 285, 489, 74, 92, 55)._asdict()
)
# Reviewed additive PG 18.6 projection; no direct runtime table privileges.
CAPACITY_CATALOG_SHA256 = (
    "be048630a780d5da09682ed4732fcaad0c493c199b79fb5fd24027b25f778299"
)
CAPACITY_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(30, 293, 498, 75, 92, 56)._asdict()
)
# PG18.6: only token pacing and the two adoption revision guards differ.
TOKEN_PACING_CATALOG_SHA256 = (
    "0fad2debbd347ed506d18d40f199132bdb9243833df254ed4cde6dd12d386f85"
)
# Exact three-body projection verified on an isolated PG18.6 cluster.
ACCOUNT_ERRORS_CATALOG_SHA256 = (
    "dbf73b9dc5f80c17478b437f6f2a2a9b8fd88a8597671cc51b870c13eb9c12cd"
)
# PG18.6: only the authorized empty revocation-read function body differs.
REVOCATION_READ_CATALOG_SHA256 = (
    "6589611f27b594a36ba1b7290d6c83c989d4f0b7df58b0d1b68405d1e77fef92"
)
# PG18.6 exact successor; the migration leaves adoption disabled.
ABSENCE_CATALOG_SHA256 = (
    "e421f1de0dd076c73b0c6497cb0e23b220d323fbbb4cb62bf084e4f696cfc66c"
)
ABSENCE_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(32, 306, 522, 81, 96, 58)._asdict()
)
ABSENCE_TABLES = frozenset({"password_first_bindings", "password_change_signals"})
ABSENCE_FUNCTIONS = frozenset({"password_absence_eligible", "adopt_password_absence"})

REVALIDATION_TABLES = frozenset(
    {
        "password_revalidation_policy",
        "password_revalidation_budget",
        "password_revalidation_requests",
        "password_revalidation_observations",
    }
)
REVALIDATION_FUNCTIONS = frozenset(
    {
        "password_revalidation_state",
        "password_revalidation_guard",
        "password_session_basis_guard",
        "claim_password_revalidation",
        "permit_password_revalidation",
        "complete_password_revalidation",
        "confirm_password_revalidation",
        "password_logout_state",
        "adopt_password_revalidation",
        "expand_password_revalidation",
    }
)


def capacity_catalog_revision(connection: Connection) -> str:
    """Metadata discrimination; full frozen catalog validation still follows."""
    paced = connection.execute(
        text(
            "SELECT position('token_interval_r5pt0024' IN pg_get_functiondef("
            "'gmi.permit_password_revalidation(uuid,text)'::regprocedure)) > 0"
        )
    ).scalar_one()
    account_errors = connection.execute(
        text(
            "SELECT position('account_denial_r5ae0025' IN pg_get_functiondef("
            "'gmi.confirm_password_revalidation(uuid)'::regprocedure)) > 0"
        )
    ).scalar_one()
    empty_read = connection.execute(
        text(
            "SELECT position('revocation_read_empty_r5ri0026' IN pg_get_functiondef("
            "'gmi.session_revocation_intent(text,uuid,uuid,bytea,uuid,text,uuid,uuid,bigint)'"
            "::regprocedure)) > 0"
        )
    ).scalar_one()
    typed_absence = connection.execute(
        text(
            "SELECT position('typed_absence_r5na0027' IN pg_get_functiondef("
            "'gmi.confirm_password_revalidation(uuid)'::regprocedure)) > 0"
        )
    ).scalar_one()
    if any(
        type(value) is not bool
        for value in (paced, account_errors, empty_read, typed_absence)
    ):
        raise ValueError("Password verification metadata unavailable.")
    if typed_absence:
        from game_market_intel.storage.postgresql.security_contract import (
            latest_security_profile,
        )

        return latest_security_profile(connection)
    if empty_read:
        return "r5ri0026"
    if account_errors:
        return "r5ae0025"
    return "r5pt0024" if paced else "r5pc0023"


def require_revalidation_configuration(
    engine: Engine,
    configuration: ManagementConfiguration | None,
) -> None:
    """Require the approved Management identity when compensation is enabled."""
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        state = connection.execute(
            text("SELECT gmi.password_revalidation_state()")
        ).scalar_one()
        if type(state) is not dict or type(state.get("required")) is not bool:
            raise ValueError("Password verification policy unavailable.")
        if state["required"] and (
            configuration is None
            or state["client_id"] != configuration.client_id
            or state["connection_name"] != configuration.connection
        ):
            raise ValueError("Adopted password verification configuration required.")


def admit_revalidation_principal(engine: Engine) -> bool:
    """Return probe availability only after complete principal/catalog admission."""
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
            raise ValueError("Password verification principal invalid.")
        membership = connection.execute(
            text(
                "SELECT c.rolname,m.inherit_option,m.set_option,m.admin_option "
                "FROM pg_auth_members m JOIN pg_roles c ON c.oid=m.roleid "
                "JOIN pg_roles u ON u.oid=m.member "
                "WHERE u.rolname IN(session_user,'gmi_password_revalidation_runtime') "
                "ORDER BY c.rolname LIMIT 2"
            )
        ).all()
        if [tuple(row) for row in membership] != [
            ("gmi_password_revalidation_runtime", True, False, False)
        ]:
            raise ValueError("Password verification membership invalid.")
        capabilities = connection.execute(
            text(
                "SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,"
                "rolreplication,rolbypassrls FROM pg_roles WHERE rolname IN("
                "'gmi_password_function_owner','gmi_password_revalidation_runtime') "
                "ORDER BY rolname"
            )
        ).all()
        if [tuple(row) for row in capabilities] != [
            ("gmi_password_function_owner", False, False, False, False, False, False),
            (
                "gmi_password_revalidation_runtime",
                False,
                False,
                False,
                False,
                False,
                False,
            ),
        ]:
            raise ValueError("Password verification capability invalid.")
        broad = connection.execute(
            text(
                "SELECT EXISTS(SELECT 1 FROM pg_class c "
                "JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='gmi' AND c.relkind='r' AND ("
                "has_any_column_privilege(current_user,c.oid,"
                "'SELECT,INSERT,UPDATE,REFERENCES') "
                "OR has_table_privilege(current_user,c.oid,"
                "'DELETE,TRUNCATE,TRIGGER'))) "
                "OR has_schema_privilege(current_user,'gmi','CREATE') "
                "OR has_database_privilege(current_user,current_database(),'CREATE')"
            )
        ).scalar_one()
        if broad:
            raise ValueError("Password verification privileges invalid.")
        functions = (
            connection.execute(
                text(
                    "SELECT p.proname FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname='gmi' "
                    "AND has_function_privilege(current_user,p.oid,'EXECUTE') "
                    "ORDER BY p.proname LIMIT 7"
                )
            )
            .scalars()
            .all()
        )
        expected = {
            "password_revalidation_state",
            "claim_password_revalidation",
            "permit_password_revalidation",
            "complete_password_revalidation",
            "confirm_password_revalidation",
        }
        shared_probe = "check_password_revalidation" in functions
        if shared_probe:
            expected.add("check_password_revalidation")
        if len(functions) != len(expected) or set(functions) != expected:
            raise ValueError("Password verification executable surface invalid.")
        capacity = connection.execute(
            text(
                "SELECT to_regprocedure("
                "'gmi.expand_password_revalidation(uuid,uuid)') IS NOT NULL"
            )
        ).scalar_one()
        revision = capacity_catalog_revision(connection) if capacity else "r5ir0022"
        admit_password_catalog(connection, revision=revision)
        if shared_probe != (
            revision
            in {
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
            }
        ):
            raise ValueError("Password probe differs from the admitted catalog.")
        return shared_probe
