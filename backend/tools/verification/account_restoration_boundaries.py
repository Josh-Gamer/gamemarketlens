"""Narrow restoration refuses live sessions and every separate entitlement."""

from sqlalchemy import text

from tools.verification.native_identity_pg import snapshot_data


def verify(resources, values, retained):
    from tools.verification.account_restoration_business import refused

    admin, runtime, *_ = resources
    params = dict(o=values["owner"], i=retained[0])
    before = snapshot_data(admin)
    changes = (
        (
            "UPDATE gmi.users SET role='operator_admin' WHERE user_id=:o",
            "UPDATE gmi.users SET role='user' WHERE user_id=:o",
            "Account restoration state",
        ),
        (
            "UPDATE gmi.users SET status='deletion_pending' WHERE user_id=:o",
            "UPDATE gmi.users SET status='disabled' WHERE user_id=:o",
            "Account restoration state",
        ),
        (
            "UPDATE gmi.external_identities SET email_verified=false WHERE user_id=:o",
            "UPDATE gmi.external_identities SET email_verified=true WHERE user_id=:o",
            "Account restoration identity",
        ),
        (
            "INSERT INTO gmi.research_cost_owners"
            "(owner_user_id,eligible,limit_units,max_active) VALUES(:o,false,0,1)",
            "DELETE FROM gmi.research_cost_owners WHERE owner_user_id=:o",
            "Account restoration requires",
        ),
        (
            "INSERT INTO gmi.private_research_members(trial_id,owner_user_id,enabled)"
            " SELECT trial_id,:o,true FROM gmi.research_trials "
            "ORDER BY trial_id LIMIT 1",
            "DELETE FROM gmi.private_research_members WHERE owner_user_id=:o",
            "Account restoration requires",
        ),
        (
            "INSERT INTO gmi.designated_test_accounts"
            "(slot,owner_user_id,external_identity_id,issuer,subject,enabled)"
            " SELECT (SELECT min(n) FROM generate_series(1,8) n WHERE "
            "NOT EXISTS(SELECT 1 FROM gmi.designated_test_accounts WHERE slot=n)),"
            ":o,:i,issuer,subject,true FROM gmi.external_identities WHERE user_id=:o",
            "DELETE FROM gmi.designated_test_accounts WHERE owner_user_id=:o",
            "Account restoration requires",
        ),
        (
            "INSERT INTO gmi.administration_grants"
            "(user_id,external_identity_id,issuer_sha256,"
            "subject_sha256,revision,capabilities,changed_at) "
            "VALUES(:o,:i,repeat('0',64),repeat('0',64),1,"
            "ARRAY['observe'],clock_timestamp())",
            "DELETE FROM gmi.administration_grants WHERE user_id=:o",
            "Account restoration requires",
        ),
        (
            "UPDATE gmi.password_security_policy SET active=false WHERE singleton=1",
            "UPDATE gmi.password_security_policy SET active=true WHERE singleton=1",
            "Account restoration security policy",
        ),
        (
            "UPDATE gmi.research_cost_control SET enabled=true WHERE singleton=1",
            "UPDATE gmi.research_cost_control SET enabled=false WHERE singleton=1",
            "Close idle admission",
        ),
    )
    for change, undo, prefix in changes:
        with admin.begin() as c:
            assert c.execute(text(change), params).rowcount == 1
        changed = snapshot_data(admin)
        refused(runtime.operator_engine, values, prefix=prefix)
        assert snapshot_data(admin) == changed
        with admin.begin() as c:
            assert c.execute(text(undo), params).rowcount == 1
        assert snapshot_data(admin) == before
    return len(changes)
