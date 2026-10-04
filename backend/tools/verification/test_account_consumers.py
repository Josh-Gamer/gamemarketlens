"""Existing restricted consumers and additive-policy tamper rejection."""

from sqlalchemy import text

from game_market_intel.api.bff_application_database import (
    BffDatabaseAdmissionError,
    admit_application_database,
)
from game_market_intel.storage.postgresql.discovery_recovery import (
    pending_discovery_recoveries,
)
from game_market_intel.storage.postgresql.joint_recovery_catalog import (
    JOINT_RECOVERY_SECURITY_CONTRACT,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)
from tools.verification.password_session_scenarios import rejected
from tools.verification.research_trial_profiles import verify as profiles


def verify(resources, migration):
    admin, runtime, *_ = resources
    profiles(resources, JOINT_RECOVERY_SECURITY_CONTRACT)
    with admin.connect() as c:
        trial = c.scalar(text("SELECT trial_id FROM gmi.research_trials LIMIT 1"))
    assert trial is not None
    with migration.connect() as c:
        pending = pending_discovery_recoveries(c, trial)
        assert len(pending) <= 20
        c.rollback()

    # Exact catalog rejects weakened RLS, helper ACLs, signatures and partial DDL.
    for mutation in (
        "ALTER TABLE gmi.designated_test_accounts NO FORCE ROW LEVEL SECURITY",
        "GRANT SELECT ON gmi.test_account_events TO PUBLIC",
        "ALTER FUNCTION gmi.designated_test_account(uuid) SET search_path=public",
        "ALTER TABLE gmi.test_account_events RENAME TO omitted_policy_events",
    ):
        with admin.connect() as c:
            c.exec_driver_sql(mutation)
            rejected(lambda: admit_test_account_catalog(c), (ValueError,))
            c.rollback()
            admit_test_account_catalog(c)

    # A committed test-only corruption is visible to all three real login roles.
    # Restore the exact prior ACL in finally; no production target is accepted.
    try:
        with admin.begin() as c:
            c.exec_driver_sql(
                "GRANT EXECUTE ON FUNCTION "
                "gmi.read_public_product_policy(uuid) TO PUBLIC"
            )
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            rejected(
                lambda: admit_application_database(engine, category),
                (BffDatabaseAdmissionError,),
            )
    finally:
        with admin.begin() as c:
            c.exec_driver_sql(
                "REVOKE ALL ON FUNCTION "
                "gmi.read_public_product_policy(uuid) FROM PUBLIC"
            )
    profiles(resources, JOINT_RECOVERY_SECURITY_CONTRACT)
    print(
        "Three application roles, password consumers, operator catalog and "
        "discovery recovery passed; additive catalog tampering denied.",
        flush=True,
    )
