"""No implicit IGDB prerequisite, with private-only alias requests on actual SQL."""

from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission


def verify(admin, factory, proof, clock, prior_trial):
    trial_id = uuid4()
    with admin.begin() as c:
        old = c.execute(
            text("SELECT * FROM gmi.research_trials WHERE trial_id=:t"),
            dict(t=prior_trial),
        ).one()
        c.execute(
            text("UPDATE gmi.research_trials SET closed=true WHERE trial_id=:t"),
            dict(t=prior_trial),
        )
        c.execute(
            text(
                "INSERT INTO gmi.research_trials(trial_id,owner_user_id,"
                "starts_at,ends_at,retention_until,prior_global_limit,"
                "prior_owner_limit,use_versions) SELECT :n,owner_user_id,"
                "transaction_timestamp(),transaction_timestamp()+interval '24 hours',"
                "transaction_timestamp()+interval '8 days',prior_global_limit,"
                "prior_owner_limit,use_versions FROM gmi.research_trials "
                "WHERE trial_id=:t"
            ),
            dict(n=trial_id, t=prior_trial),
        )
        c.execute(
            text(
                "INSERT INTO gmi.research_trial_sources(trial_id,provider,"
                "account_reference,permission_snapshot,request_limit,byte_limit) "
                "SELECT :n,provider,account_reference,permission_snapshot,"
                "request_limit,byte_limit FROM gmi.research_trial_sources "
                "WHERE trial_id=:t AND provider IN ('steam','wikidata')"
            ),
            dict(n=trial_id, t=prior_trial),
        )
    trial = ResearchTrialAdmission(
        lambda owner: factory(owner_user_id=owner), trial_id, clock=clock
    )

    def command(operation, action, **values):
        with authorization_scope(proof):
            return trial.discovery(old.owner_user_id, operation, action, **values)

    try:
        operation = uuid4()
        assert command(operation, "begin") == {"outcome": "admitted"}
        try:
            command(
                operation,
                "permit",
                permit=uuid4(),
                key="wikidata:alias_search",
                maximum_bytes=131072,
            )
        except JointStop as error:
            assert error.reason == "internal_contract"
        else:
            raise AssertionError("Alias search escaped the private profile.")
        permit = uuid4()
        assert (
            command(
                operation,
                "permit",
                permit=permit,
                key="steam:store",
                maximum_bytes=1048576,
            )["outcome"]
            == "permitted"
        )
        command(operation, "observe", permit=permit, maximum_bytes=0)
        command(operation, "close", failed=False)
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.research_trials SET private_enabled=true "
                    "WHERE trial_id=:t"
                ),
                dict(t=trial_id),
            )
            c.execute(
                text(
                    "INSERT INTO gmi.private_research_members(trial_id,owner_user_id,"
                    "enabled) VALUES(:t,:o,true)"
                ),
                dict(t=trial_id, o=old.owner_user_id),
            )
        operation = uuid4()
        assert command(operation, "begin") == {"outcome": "admitted"}
        permit = uuid4()
        assert (
            command(
                operation,
                "permit",
                permit=permit,
                key="wikidata:alias_search",
                maximum_bytes=131072,
            )["outcome"]
            == "permitted"
        )
        command(operation, "observe", permit=permit, maximum_bytes=0)
        command(operation, "close", failed=False)
        with admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.research_trial_sources "
                        "WHERE trial_id=:t AND provider='igdb'"
                    ),
                    dict(t=trial_id),
                )
                == 0
            )
    finally:
        with admin.begin() as c:
            c.execute(
                text("UPDATE gmi.research_trials SET closed=true WHERE trial_id=:t"),
                dict(t=trial_id),
            )
            c.execute(
                text("UPDATE gmi.research_trials SET closed=:v WHERE trial_id=:t"),
                dict(t=prior_trial, v=old.closed),
            )
            assert (
                c.execute(
                    text("SELECT * FROM gmi.research_trials WHERE trial_id=:t"),
                    dict(t=prior_trial),
                ).one()
                == old
            )
    print("Steam/Wikidata without IGDB; nonprivate alias denied PASS", flush=True)
