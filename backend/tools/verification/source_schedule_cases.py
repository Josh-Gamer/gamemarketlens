"""Restricted SQL queue races with synthetic owners; no provider HTTP."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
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

COMMAND = text(
    "SELECT gmi.source_turn_command(:owner,:request,:operation,"
    ":provider,:purpose,:step,:action,:remaining)"
)


def verify(resources, proofs):
    admin, runtime, *_, owners = resources
    passed = []

    def item(index, provider="igdb", purpose="search", step="primary", **extra):
        return dict(
            owner=owners[index],
            request=uuid4(),
            operation=uuid4(),
            provider=provider,
            purpose=purpose,
            step=step,
            remaining=300000 if purpose == "prepare" else 120000,
            **extra,
        )

    def call(value, action="enter", *, proof=None):
        index = owners.index(value["owner"])
        with authorization_scope(proof or proofs[index]):
            with runtime.factories.authenticated() as session:
                session.execute(text("SET LOCAL lock_timeout='1s'"))
                session.execute(text("SET LOCAL statement_timeout='3s'"))
                set_transaction_local_owner_context(session, value["owner"])
                bind_transaction_authorization(session, value["owner"])
                result = session.scalar(COMMAND, dict(value, action=action))
                session.commit()
                return result

    def outcome(value, action="enter"):
        return call(value, action)["outcome"]

    def counts():
        with admin.connect() as c:
            return dict(
                c.execute(
                    text("SELECT state,count(*) FROM gmi.source_turns GROUP BY state")
                ).all()
            )

    def close(*values):
        for value in values:
            assert outcome(value, "cancel") == "closed"

    # Distinct connections race for one provider; none hold a DB transaction
    # while simulating a provider response. A grant alone dispatches no HTTP.
    values = [item(index) for index in range(3)]
    barrier = Barrier(3)

    def simultaneous(value):
        barrier.wait(timeout=5)
        return outcome(value)

    with ThreadPoolExecutor(max_workers=3) as pool:
        states = list(pool.map(simultaneous, values))
    assert sorted(states) == ["running", "waiting", "waiting"]
    assert counts().get("running") == 1
    wiki = item(0, "wikidata")
    assert outcome(wiki) == "running"
    third = item(2, "steam", "prepare")
    assert outcome(third) == "waiting"
    assert counts().get("running") == 2
    close(*values, wiki, third)
    passed.append("cross_connection_total_two_provider_one")

    # The active owner cannot take the next grant ahead of a waiting idle owner.
    a = item(0, "steam", "report", "steam_reviews")
    a2 = item(0)
    b = item(1, "wikidata")
    assert outcome(a) == outcome(a2) == "running"
    assert outcome(b) == "waiting"
    assert outcome(a2, "finish") == "closed"
    c = item(2, "opencritic", "prepare")
    assert outcome(c) == "waiting"
    assert outcome(b, "claim") == "running"
    assert outcome(a, "finish") == "closed"
    a3 = item(0, "itad", "prepare")
    assert outcome(a3) == "waiting"
    assert outcome(c, "claim") == "running"
    close(a3, b, c)
    passed.append("owner_rotation_and_arrivals_do_not_overtake")

    active = [item(0), item(1, "wikidata")]
    assert all(outcome(value) == "running" for value in active)
    waiting = [item(index) for index in (0,) * 5 + (1,) * 5 + (2,) * 2]
    assert all(outcome(value) == "waiting" for value in waiting)
    assert outcome(item(0)) == "source_owner_queue_full"
    assert outcome(item(2)) == "source_queue_full"
    assert counts().get("waiting") == 12 and counts().get("running") == 2
    close(*active, *waiting)
    passed.append("bounded_twelve_waiting_six_per_owner")

    original = item(0)
    assert outcome(original) == "running"
    before = counts()
    assert outcome(original) == "source_queue_duplicate"
    assert outcome(dict(original, request=uuid4())) == "source_queue_duplicate"
    assert counts() == before
    assert call(
        original,
        "claim",
        proof=replace(proofs[0], session=uuid4()),
    ) == {"outcome": "authentication_required"}
    assert call(dict(original, owner=owners[1]), "claim") == {
        "outcome": "authentication_required"
    }
    close(original)
    close(original)
    assert outcome(original, "claim") == "source_wait_expired"
    short = item(0)
    short["remaining"] = 23999
    assert outcome(short) == "source_budget_insufficient"
    passed.append("no_replay_rebinding_or_insufficient_budget_admission")

    old = item(0)
    assert outcome(old) == "running"
    # Explicit boundary simulation: move all timestamps equally, preserving
    # constraints. This is not a real 120-second provider-latency observation.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.source_turns SET "
                "arrived_at=arrived_at-interval '121 seconds',"
                "parent_deadline=parent_deadline-interval '121 seconds',"
                "wait_until=wait_until-interval '121 seconds',"
                "granted_at=granted_at-interval '121 seconds',"
                "lease_until=lease_until-interval '121 seconds' WHERE request_id=:r"
            ),
            {"r": old["request"]},
        )
    # Recovery of another owner's expired turn must not acquire that owner.
    with admin.begin() as held:
        held.execute(
            text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
            {"o": owners[0]},
        )
        next_value = item(1)
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert pool.submit(outcome, next_value).result(timeout=5) == "running"
    assert outcome(old, "claim") == "source_wait_expired"
    with admin.connect() as c:
        assert (
            c.scalar(
                text("SELECT state FROM gmi.source_turns WHERE request_id=:r"),
                {"r": old["request"]},
            )
            == "expired"
        )
    close(old, next_value)
    passed.append("expired_execution_released_without_foreign_owner_lock")

    for command in (
        "SELECT * FROM gmi.source_turns",
        "UPDATE gmi.source_schedule_control SET next_position=0",
        "DELETE FROM gmi.source_turns",
    ):
        try:
            with runtime.authenticated_engine.begin() as c:
                c.execute(text(command))
        except DBAPIError as error:
            assert error.orig.sqlstate == "42501"
        else:
            raise AssertionError("Raw authenticated queue access was admitted.")
    assert counts().get("running", 0) == counts().get("waiting", 0) == 0
    passed.append("no_raw_runtime_table_access_and_no_remaining_occupations")
    return passed
