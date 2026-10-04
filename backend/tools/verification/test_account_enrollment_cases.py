"""Exact eight-identity batch: role denial, all-or-nothing grants, preserved use."""

from dataclasses import replace

from sqlalchemy import text

from game_market_intel.storage.postgresql.test_account_enrollment import (
    TestAccountBinding,
    enroll_test_accounts,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_session_scenarios import rejected


def verify(resources, bindings):
    admin, runtime, *_ = resources
    reviewed = tuple(
        TestAccountBinding(slot=index + 1, **binding)
        for index, binding in enumerate(bindings[:8])
    )
    with admin.connect() as c:
        trial = c.scalar(text("SELECT trial_id FROM gmi.research_trials"))
    before = snapshot_data(admin)

    def enroll(engine, members=reviewed, quiesced=True):
        with engine.begin() as c:
            # Deliberately catch inside an outer transaction that then commits.
            rejected(
                lambda: enroll_test_accounts(
                    c, trial, members, service_quiesced=quiesced
                ),
                (ValueError,),
            )
        assert snapshot_data(admin) == before

    for engine in (
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
    ):
        enroll(engine)
    for members, quiesced in (
        (reviewed, False),
        (reviewed[:7], True),
        ((*reviewed[:7], reviewed[0]), True),
        (
            (*reviewed[:7], replace(reviewed[7], subject="incorrect-final-binding")),
            True,
        ),
    ):
        enroll(runtime.operator_engine, members, quiesced)
    with runtime.operator_engine.begin() as c:
        enroll_test_accounts(c, trial, reviewed, service_quiesced=True)

    after = snapshot_data(admin)
    mutable = {
        "designated_test_accounts",
        "test_account_events",
        "private_research_members",
        "research_cost_owners",
    }
    assert {k: v for k, v in after.items() if k not in mutable} == {
        k: v for k, v in before.items() if k not in mutable
    }
    assert len(after["designated_test_accounts"]) == 8
    assert len(after["test_account_events"]) == 8
    for binding in reviewed:
        accounts = [
            row
            for row in after["research_cost_owners"]
            if row["owner_user_id"] == str(binding.owner)
        ]
        assert len(accounts) == 1
        assert accounts[0]["eligible"] and accounts[0]["limit_units"] is None
        assert accounts[0]["max_active"] == 1
        assert any(
            row["owner_user_id"] == str(binding.owner) and row["enabled"]
            for row in after["private_research_members"]
        )
    old_owners = {row["owner_user_id"]: row for row in before["research_cost_owners"]}
    for row in after["research_cost_owners"]:
        previous = old_owners.get(row["owner_user_id"])
        if previous is not None:
            assert all(
                row[field] == previous[field]
                for field in ("spent_units", "held_units", "active_count")
            )
    print(
        "Atomic eight-account enrollment, failed eighth-binding rollback, "
        "runtime-role denial, indefinite research and unchanged old usage passed.",
        flush=True,
    )
