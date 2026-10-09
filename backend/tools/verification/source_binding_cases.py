"""Real source-permit fences using finite synthetic PostgreSQL fixtures."""

import json
from dataclasses import replace
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.source_schedule_cases import COMMAND

DISCOVERY = text(
    "SELECT gmi.research_trial_discovery_command("
    ":owner,:trial,:operation,:action,:permit,:key,:bytes,:failed)"
)


def verify(resources, proofs):
    admin, runtime, *_, owners = resources
    trial = uuid4()
    with admin.begin() as c:
        # Catalog bootstrap supplies structure, not business fixtures. Add a
        # complete synthetic scope without rewriting any predecessor records.
        use = dict(
            stream="igdb",
            version="synthetic:source-fence",
            storage=True,
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
        )
        permission = dict(
            entitlement="free_allowance",
            plan="synthetic:free",
            approval_reference="synthetic:source-fence",
            incremental_spend_ceiling=0,
            overage_exposure=False,
            use_versions={"igdb": use["version"]},
        )
        c.execute(
            text(
                "INSERT INTO gmi.research_trials(trial_id,owner_user_id,starts_at,"
                "ends_at,retention_until,prior_global_limit,"
                "prior_owner_limit,use_versions) "
                "VALUES(:t,:o,statement_timestamp(),"
                "statement_timestamp()+interval '24 hours',"
                "statement_timestamp()+interval '8 days',0,0,CAST(:uses AS jsonb))"
            ),
            {"t": trial, "o": owners[0], "uses": json.dumps([use])},
        )
        c.execute(
            text(
                "INSERT INTO gmi.research_trial_sources(trial_id,provider,"
                "account_reference,permission_snapshot,request_limit,byte_limit) "
                "VALUES(:t,'igdb','synthetic:source-fence',"
                "CAST(:permission AS jsonb),1000,100000000)"
            ),
            {"t": trial, "permission": json.dumps(permission)},
        )
    before = snapshot_data(admin)
    passed = []
    created = []
    permits = []

    def parent(index=0, *, age=0):
        operation = uuid4()
        proof = proofs[index]
        # Only this new fixture's timestamps are synthetic. Earlier unknown
        # operations, receipts, permits and provider occupations are untouched.
        with admin.begin() as c:
            c.execute(
                text(
                    "INSERT INTO gmi.research_trial_discovery_runs("
                    "operation_id,trial_id,owner_user_id,session_id,credential_digest,"
                    "admitted_at) VALUES(:op,:trial,:owner,:session,:digest,"
                    "clock_timestamp()-make_interval(secs=>:age))"
                ),
                dict(
                    op=operation,
                    trial=trial,
                    owner=owners[index],
                    session=proof.session,
                    digest=proof.credential_digest,
                    age=age,
                ),
            )
        created.append(operation)
        return dict(
            owner=owners[index],
            request=uuid4(),
            operation=operation,
            provider="igdb",
            purpose="search",
            step="primary",
            remaining=120000,
        )

    def execute(value, sql, parameters, *, turn=True, proof=None):
        index = owners.index(value["owner"])
        with authorization_scope(proof or proofs[index]):
            with runtime.factories.authenticated() as session:
                session.execute(text("SET LOCAL lock_timeout='1s'"))
                session.execute(text("SET LOCAL statement_timeout='3s'"))
                set_transaction_local_owner_context(session, value["owner"])
                bind_transaction_authorization(session, value["owner"])
                if turn:
                    session.execute(
                        text("SELECT set_config('app.source_turn_id',:turn,true)"),
                        {"turn": str(value["request"])},
                    )
                result = session.scalar(sql, parameters)
                session.commit()
                return result

    def queue(value, action="enter", **options):
        return execute(value, COMMAND, dict(value, action=action), **options)

    def discovery(
        value,
        action="permit",
        *,
        key="token",
        cap=8192,
        permit=None,
        turn=True,
        proof=None,
    ):
        identity = permit or uuid4()
        result = execute(
            value,
            DISCOVERY,
            dict(
                owner=value["owner"],
                trial=trial,
                operation=value["operation"],
                action=action,
                permit=identity,
                key=key,
                bytes=cap,
                failed=None,
            ),
            turn=turn,
            proof=proof,
        )
        return identity, result

    def denied(function, *, code="P0001"):
        try:
            function()
        except DBAPIError as error:
            assert error.orig.sqlstate == code, error.orig.sqlstate
        else:
            raise AssertionError("Invalid source dispatch was admitted.")

    def observe(value, permit):
        assert discovery(value, "observe", permit=permit, cap=0)[1] == {
            "outcome": "completed"
        }

    def shift(value, seconds):
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.source_turns SET "
                    "arrived_at=arrived_at-make_interval(secs=>:seconds),"
                    "parent_deadline=parent_deadline-make_interval(secs=>:seconds),"
                    "wait_until=wait_until-make_interval(secs=>:seconds),"
                    "granted_at=granted_at-make_interval(secs=>:seconds),"
                    "lease_until=lease_until-make_interval(secs=>:seconds) "
                    "WHERE request_id=:request"
                ),
                dict(seconds=seconds, request=value["request"]),
            )

    missing = dict(parent(), operation=uuid4())
    denied(lambda: queue(missing))
    bound = parent(age=60)
    assert queue(bound)["outcome"] == "running"
    with admin.connect() as c:
        remaining, service = c.execute(
            text(
                "SELECT extract(epoch FROM parent_deadline-clock_timestamp()),"
                "extract(epoch FROM lease_until-granted_at) "
                "FROM gmi.source_turns WHERE request_id=:r"
            ),
            {"r": bound["request"]},
        ).one()
    assert 50 < remaining < 60 and service == 24
    # Admission was sixty seconds ago, but the actual provider turn is fresh.
    token, result = discovery(bound)
    assert result["outcome"] == "permitted"
    permits.append((token, 8192))
    observe(bound, token)
    passed.append("parent_age_caps_queue_without_consuming_fresh_service")

    denied(lambda: discovery(bound, key="games", cap=524288, turn=False))
    denied(lambda: discovery(dict(bound, request=uuid4()), key="games", cap=524288))
    denied(
        lambda: discovery(
            bound, key="games", cap=524288, proof=replace(proofs[0], session=uuid4())
        )
    )
    denied(lambda: discovery(dict(bound, owner=owners[1]), key="games", cap=524288))
    denied(lambda: queue(dict(bound, operation=uuid4()), "claim"))
    passed.append("permit_requires_exact_turn_owner_operation_and_session")

    # A turn nearing its end admits only the already-authorized token cleanup.
    # This is a shifted-clock boundary case, not measured supplier latency.
    shift(bound, 21)
    denied(lambda: discovery(bound, key="games", cap=524288))
    revoke, result = discovery(bound, key="revoke", cap=1024)
    assert result["outcome"] == "permitted"
    permits.append((revoke, 1024))
    observe(bound, revoke)
    assert queue(bound, "finish") == {"outcome": "closed"}
    denied(lambda: discovery(bound, key="games", cap=524288))
    assert queue(bound)["outcome"] == "source_queue_duplicate"
    passed.append("bounded_cleanup_does_not_restart_closed_business_turn")

    near = parent(age=100)
    assert queue(near) == {"outcome": "source_budget_insufficient"}
    assert queue(dict(near, remaining=24000)) == {
        "outcome": "source_budget_insufficient"
    }
    live = parent()
    assert queue(live)["outcome"] == "running"
    shift(live, 25)
    denied(lambda: discovery(live))
    replacement = parent()
    assert queue(replacement)["outcome"] == "running"
    assert queue(live, "claim") == {"outcome": "source_wait_expired"}
    assert queue(replacement, "cancel") == {"outcome": "closed"}
    passed.append("expired_executor_cannot_dispatch_after_capacity_reuse")

    closed = parent()
    assert queue(closed)["outcome"] == "running"
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trial_discovery_runs SET closed=true "
                "WHERE operation_id=:op"
            ),
            {"op": closed["operation"]},
        )
    denied(lambda: discovery(closed))
    assert queue(closed, "cancel") == {"outcome": "closed"}
    passed.append("closed_parent_blocks_dispatch_but_allows_exact_turn_cleanup")

    for sql in (
        "SELECT gmi.source_parent_deadline(NULL,NULL,'search')",
        "SELECT gmi.source_dispatch_guard(NULL,NULL,NULL,NULL,NULL,false)",
    ):
        denied(lambda sql=sql: execute(bound, text(sql), {}), code="42501")
    after = snapshot_data(admin)
    changing = {
        "source_schedule_control",
        "source_schedule_owners",
        "source_turns",
        "research_trial_discovery_runs",
        "research_trial_discovery",
        "research_trial_sources",
    }
    assert {k: v for k, v in after.items() if k not in changing} == {
        k: v for k, v in before.items() if k not in changing
    }
    for name in ("research_trial_discovery_runs", "research_trial_discovery"):
        assert all(row in after[name] for row in before[name])
    assert {
        str(row["operation_id"])
        for row in after["research_trial_discovery_runs"]
        if row not in before["research_trial_discovery_runs"]
    } == {str(operation) for operation in created}
    added = [
        row
        for row in after["research_trial_discovery"]
        if row not in before["research_trial_discovery"]
    ]
    assert {(str(row["permit_id"]), row["maximum_bytes"]) for row in added} == {
        (str(identity), cap) for identity, cap in permits
    }
    for prior in before["research_trial_sources"]:
        actual = next(
            row
            for row in after["research_trial_sources"]
            if (row["trial_id"], row["provider"])
            == (prior["trial_id"], prior["provider"])
        )
        expected = dict(prior)
        if str(prior["trial_id"]) == str(trial) and prior["provider"] == "igdb":
            expected["requests_occupied"] += len(permits)
            expected["bytes_occupied"] += sum(cap for _, cap in permits)
        assert actual == expected
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.source_turns "
                    "WHERE state IN ('waiting','running')"
                )
            )
            == 0
        )
    passed.append("helpers_private_old_unknowns_preserved_and_exact_quota_charged")
    return passed
