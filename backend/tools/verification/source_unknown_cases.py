"""Seeded legacy/new uncertainty cases on restricted source command paths."""

import json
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
from tools.verification.source_binding_cases import DISCOVERY
from tools.verification.source_schedule_cases import COMMAND


def close_prior_fixture(admin):
    # The database permits one open trial. Close only this verifier's explicitly
    # named finite fixtures between independent scenarios; retain every permit.
    with admin.begin() as c:
        rows = c.execute(
            text(
                "SELECT t.trial_id,s.account_reference FROM gmi.research_trials t "
                "JOIN gmi.research_trial_sources s USING(trial_id) "
                "WHERE NOT t.closed AND s.provider='igdb'"
            )
        ).all()
        assert len(rows) <= 1
        for trial, reference in rows:
            assert reference in {"synthetic:source-fence", "synthetic:unknown"}
            c.execute(
                text("UPDATE gmi.research_trials SET closed=true WHERE trial_id=:t"),
                dict(t=trial),
            )


class Case:
    """One independent finite trial; all retained evidence remains in the database."""

    def __init__(self, resources, proofs):
        self.admin, self.runtime, *_, owners = resources
        self.owner, self.proof = owners[0], proofs[0]
        close_prior_fixture(self.admin)
        self.trial = uuid4()
        with self.admin.begin() as c:
            uses = [
                dict(
                    stream=stream,
                    version="synthetic:unknown",
                    storage=True,
                    model_text=True,
                    model_metrics=True,
                    display=True,
                    export=True,
                )
                for stream in ("igdb", "wikidata", "steam_store")
            ]
            c.execute(
                text(
                    "INSERT INTO gmi.research_trials(trial_id,owner_user_id,starts_at,"
                    "ends_at,retention_until,prior_global_limit,prior_owner_limit,"
                    "use_versions) VALUES(:t,:o,statement_timestamp(),"
                    "statement_timestamp()+interval '24 hours',"
                    "statement_timestamp()+interval '8 days',0,0,"
                    "CAST(:uses AS jsonb))"
                ),
                dict(t=self.trial, o=self.owner, uses=json.dumps(uses)),
            )
            for provider, stream in (
                ("igdb", "igdb"),
                ("wikidata", "wikidata"),
                ("steam", "steam_store"),
            ):
                permission = dict(
                    entitlement=(
                        "free_allowance" if provider == "igdb" else "public_no_account"
                    ),
                    plan="synthetic:free" if provider == "igdb" else "not_applicable",
                    approval_reference="synthetic:unknown",
                    incremental_spend_ceiling=0,
                    overage_exposure=False,
                    use_versions={stream: "synthetic:unknown"},
                )
                c.execute(
                    text(
                        "INSERT INTO gmi.research_trial_sources(trial_id,provider,"
                        "account_reference,permission_snapshot,request_limit,byte_limit)"
                        " VALUES(:t,:p,:account,CAST(:permission AS jsonb),"
                        "1000,100000000)"
                    ),
                    dict(
                        t=self.trial,
                        p=provider,
                        account=(
                            "synthetic:unknown"
                            if provider == "igdb"
                            else "not_applicable"
                        ),
                        permission=json.dumps(permission),
                    ),
                )

    def execute(self, sql, parameters, request=None):
        with authorization_scope(self.proof):
            with self.runtime.factories.authenticated() as session:
                session.execute(text("SET LOCAL lock_timeout='1s'"))
                session.execute(text("SET LOCAL statement_timeout='3s'"))
                set_transaction_local_owner_context(session, self.owner)
                bind_transaction_authorization(session, self.owner)
                if request is not None:
                    session.execute(
                        text("SELECT set_config('app.source_turn_id',:turn,true)"),
                        dict(turn=str(request)),
                    )
                result = session.scalar(sql, parameters)
                session.commit()
                return result

    def command(
        self,
        operation,
        action,
        *,
        request=None,
        key=None,
        cap=None,
        permit=None,
        failed=None,
    ):
        return self.execute(
            DISCOVERY,
            dict(
                owner=self.owner,
                trial=self.trial,
                operation=operation,
                action=action,
                permit=permit,
                key=key,
                bytes=cap,
                failed=failed,
            ),
            request,
        )

    def begin(self):
        operation = uuid4()
        assert self.command(operation, "begin") == {"outcome": "admitted"}
        return operation

    def turn(self, operation, provider):
        value = dict(
            owner=self.owner,
            request=uuid4(),
            operation=operation,
            provider=provider,
            purpose="prepare",
            step="primary",
            remaining=300000,
        )
        assert self.queue(value, "enter")["outcome"] == "running"
        return value

    def queue(self, value, action):
        return self.execute(COMMAND, dict(value, action=action), value["request"])

    def permit(self, value, key, cap, *, expected="permitted", observe=True):
        identity = uuid4()
        result = self.command(
            value["operation"],
            "permit",
            request=value["request"],
            key=key,
            cap=cap,
            permit=identity,
        )
        assert result["outcome"] == expected, result
        if expected == "permitted" and observe:
            assert self.command(
                value["operation"], "observe", permit=identity, cap=0
            ) == {"outcome": "completed"}
        return identity

    def finish(self, value):
        assert self.queue(value, "finish") == {"outcome": "closed"}

    def unknown(self, provider, operation):
        with self.admin.connect() as c:
            return c.scalar(
                text("SELECT gmi.source_provider_unknown(:t,:p,:op)"),
                dict(t=self.trial, p=provider, op=operation),
            )

    def legacy(self, *, permit=True, completed=True):
        operation, identity = uuid4(), uuid4()
        with self.admin.begin() as c:
            c.execute(
                text(
                    "INSERT INTO gmi.research_trial_discovery_runs(operation_id,"
                    "trial_id,owner_user_id,session_id,credential_digest,closed,failed,"
                    "admitted_at) VALUES(:op,:t,:o,:s,:d,true,true,"
                    "clock_timestamp()-interval '10 minutes')"
                ),
                dict(
                    op=operation,
                    t=self.trial,
                    o=self.owner,
                    s=self.proof.session,
                    d=self.proof.credential_digest,
                ),
            )
            if permit:
                c.execute(
                    text(
                        "INSERT INTO gmi.research_trial_discovery(permit_id,"
                        "operation_id,trial_id,provider,request_key,maximum_bytes,"
                        "completed,response_observed) "
                        "VALUES(:id,:op,:t,'igdb','token',8192,:done,false)"
                    ),
                    dict(id=identity, op=operation, t=self.trial, done=completed),
                )
                c.execute(
                    text(
                        "UPDATE gmi.research_trial_sources SET requests_occupied=1,"
                        "bytes_occupied=8192 WHERE trial_id=:t AND provider='igdb'"
                    ),
                    dict(t=self.trial),
                )
        return operation

    def assert_occupations(self):
        with self.admin.connect() as c:
            rows = c.execute(
                text(
                    "SELECT s.requests_occupied,s.bytes_occupied,count(d.permit_id),"
                    "COALESCE(sum(d.maximum_bytes),0) "
                    "FROM gmi.research_trial_sources s "
                    "LEFT JOIN gmi.research_trial_discovery d "
                    "ON d.trial_id=s.trial_id AND d.provider=s.provider "
                    "WHERE s.trial_id=:t GROUP BY s.provider,s.requests_occupied,"
                    "s.bytes_occupied"
                ),
                dict(t=self.trial),
            ).all()
        assert all(
            requests == count and size == total for requests, size, count, total in rows
        )


def verify(resources, proofs):
    admin = resources[0]
    close_prior_fixture(admin)
    before = snapshot_data(admin)
    passed, fixtures = [], []

    def case():
        fixture = Case(resources, proofs)
        fixtures.append(fixture)
        return fixture

    empty = case()
    empty.legacy(permit=False)
    op = empty.begin()
    igdb = empty.turn(op, "igdb")
    empty.permit(igdb, "token", 8192)
    empty.permit(igdb, "revoke", 1024)
    empty.finish(igdb)
    assert empty.command(op, "close", failed=False) == {"outcome": "completed"}
    passed.append("failed_no_dispatch_parent_does_not_invent_remote_uncertainty")

    for completed in (False, True):
        old = case()
        legacy = old.legacy(completed=completed)
        op = old.begin()
        igdb = old.turn(op, "igdb")
        old.permit(igdb, "token", 8192, expected="dispatch_unknown")
        old.finish(igdb)
        wiki = old.turn(op, "wikidata")
        old.permit(wiki, "wikidata:search", 131072)
        old.finish(wiki)
        assert old.command(op, "close", failed=False) == {"outcome": "completed"}
        assert old.unknown("igdb", op) is True
        assert old.unknown("wikidata", op) is False
        if completed:
            # Seed an already accepted exact receipt. Recovery decision-making
            # remains the existing operator contract, not this helper's authority.
            with admin.begin() as c:
                c.execute(
                    text(
                        "INSERT INTO gmi.discovery_recovery_receipts(operation_id,"
                        "diagnostic_id,snapshot_sha256,snapshot,residual) "
                        "VALUES(:op,:id,:digest,CAST(:snapshot AS jsonb),"
                        "'token_cleanup_unproven')"
                    ),
                    dict(
                        op=legacy,
                        id=uuid4(),
                        digest="a" * 64,
                        snapshot=json.dumps({"fixture": "accepted exact receipt"}),
                    ),
                )
            assert old.unknown("igdb", op) is False
        passed.append(
            f"legacy_completed_{completed}_isolates_provider_and_preserves_usage"
        )

    partial = case()
    op = partial.begin()
    igdb, wiki = partial.turn(op, "igdb"), partial.turn(op, "wikidata")
    token = partial.permit(igdb, "token", 8192, observe=False)
    # Two providers in one parent: an unobserved in-flight IGDB token does not
    # reject the independent Wikidata permit, while its quota remains occupied.
    partial.permit(wiki, "wikidata:search", 131072)
    assert partial.command(op, "observe", permit=token, cap=0)["outcome"] == "completed"
    partial.permit(igdb, "revoke", 1024)
    partial.finish(igdb)
    unknown = partial.permit(wiki, "wikidata:match_enrichment", 1572864, observe=False)
    assert partial.command(op, "finish", permit=unknown)["outcome"] == "completed"
    partial.finish(wiki)
    assert partial.command(op, "close", failed=True)["outcome"] == "completed"
    next_op = partial.begin()
    assert partial.unknown("igdb", next_op) is False
    assert partial.unknown("wikidata", next_op) is True
    next_igdb = partial.turn(next_op, "igdb")
    partial.permit(next_igdb, "token", 8192)
    partial.permit(next_igdb, "revoke", 1024)
    partial.finish(next_igdb)
    next_wiki = partial.turn(next_op, "wikidata")
    partial.permit(next_wiki, "wikidata:search", 131072, expected="dispatch_unknown")
    partial.finish(next_wiki)
    assert partial.command(next_op, "close", failed=False)["outcome"] == "completed"
    passed.append("same_parent_independent_permits_and_partial_failure_isolation")

    expired = case()
    op = expired.begin()
    turn = expired.turn(op, "igdb")
    expired.permit(turn, "token", 8192, observe=False)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.source_turns SET "
                "arrived_at=arrived_at-interval '25 seconds',"
                "parent_deadline=parent_deadline-interval '25 seconds',"
                "wait_until=wait_until-interval '25 seconds',"
                "granted_at=granted_at-interval '25 seconds',"
                "lease_until=lease_until-interval '25 seconds' WHERE request_id=:r"
            ),
            dict(r=turn["request"]),
        )
    next_op = expired.begin()
    replacement = expired.turn(next_op, "igdb")
    expired.permit(replacement, "token", 8192, expected="dispatch_unknown")
    expired.finish(replacement)
    wiki = expired.turn(next_op, "wikidata")
    expired.permit(wiki, "wikidata:search", 131072)
    expired.finish(wiki)
    assert expired.command(next_op, "close", failed=False)["outcome"] == "completed"
    assert expired.queue(turn, "claim") == {"outcome": "source_wait_expired"}
    passed.append(
        "expired_execution_releases_capacity_without_clearing_unknown_request"
    )

    try:
        expired.execute(
            text("SELECT gmi.source_provider_unknown(:t,'igdb',:op)"),
            dict(t=expired.trial, op=op),
        )
    except DBAPIError as error:
        assert error.orig.sqlstate == "42501"
    else:
        raise AssertionError("Unknown-state helper exposed to runtime.")
    for fixture in fixtures:
        fixture.assert_occupations()
    after = snapshot_data(admin)
    for table, rows in before.items():
        if table not in {"source_schedule_control", "source_schedule_owners"}:
            assert all(row in after[table] for row in rows), table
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
    passed.append(
        "helper_private_all_old_rows_preserved_exact_occupations_zero_capacity"
    )
    return passed
