"""Late verified settlement preserves provision history and all money guards."""

from __future__ import annotations

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_recovery import reviewed_usage
from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
    admit_automatic_recovery,
)


def verify(resources, store, admission, proofs, operation, lookup, remaining):
    admin, runtime, *_, owners = resources

    def counters():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).one()

    before = counters()
    with admin.begin() as c:
        prior_limit = c.scalar(
            text("SELECT limit_units FROM gmi.research_cost_control")
        )
        c.execute(
            text(
                "UPDATE gmi.research_cost_control "
                "SET limit_units=spent_units+held_units"
            )
        )
    try:
        with authorization_scope(proofs[0]):
            admission.reserve(owners[0], "synthetic-model")
    except ResearchCostUnavailable:
        pass
    else:
        raise AssertionError("Provision bypassed the approved platform budget.")
    assert counters() == before
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.research_cost_control SET enabled=false,limit_units=:v"),
            {"v": prior_limit},
        )
        provision = (
            c.execute(
                text("SELECT * FROM gmi.model_recovery_jobs WHERE operation_id=:o"),
                {"o": operation.operation_id},
            )
            .mappings()
            .one()
        )
    evidence = reviewed_usage(
        operation.policy,
        "extraction",
        lookup.value,
        request_sha256="a" * 64,
        binding_review_sha256="c" * 64,
    )
    statement = text(
        "SELECT gmi.reconcile_model_cost('research',:o,'extraction',:h,"
        "CAST(:e AS jsonb))"
    )
    with runtime.operator_engine.begin() as c:
        review = c.scalar(
            text("SELECT gmi.inspect_model_cost_recovery('research',:o)"),
            {"o": operation.operation_id},
        )
        parameters = {
            "o": operation.operation_id,
            "h": review["sha256"],
            "e": evidence.model_dump_json(),
        }
        receipt = c.scalar(statement, parameters)
        assert c.scalar(statement, parameters) == receipt
    settled = counters()
    assert settled.active_count == before.active_count == 0
    assert settled.spent_units == before.spent_units + evidence.amount_usd_nano
    assert settled.held_units == before.held_units - provision["held_units"]
    assert lookup.calls == 0  # The verifier supplied fixture evidence, no transport.
    assert store.claim() is None
    assert store.next_delay() == 21600  # Old rows cannot create an idle query loop.
    with admin.connect() as c:
        after = (
            c.execute(
                text("SELECT * FROM gmi.model_recovery_jobs WHERE operation_id=:o"),
                {"o": operation.operation_id},
            )
            .mappings()
            .one()
        )
        assert after["state"] == "settled" and after["settled_at"] is not None
        assert after["provisioned_at"] == provision["provisioned_at"]
        assert after["provisioned_units"] == provision["held_units"]
        assert after["attempts"] == provision["attempts"] == 4
        assert (
            c.scalar(
                text("SELECT state FROM gmi.model_recovery_jobs WHERE operation_id=:o"),
                {"o": remaining.operation_id},
            )
            == "provisioned"
        )
        admit_automatic_recovery(c)
        for fault in (
            "GRANT SELECT ON gmi.model_recovery_jobs TO PUBLIC",
            "GRANT EXECUTE ON FUNCTION gmi.finish_model_recovery(uuid,jsonb) TO PUBLIC",
            "ALTER TABLE gmi.model_recovery_checks DISABLE ROW LEVEL SECURITY",
        ):
            transaction = c.begin_nested()
            c.execute(text(fault))
            try:
                admit_automatic_recovery(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Altered recovery security was admitted.")
            transaction.rollback()
        admit_automatic_recovery(c)
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
    assert store.claim() is None
    assert counters() == settled
    # Three distinct unresolved events trigger the ordinary three-hour limit;
    # one verified resolution restores admission early without rewriting time.
    with admin.connect() as c:
        transaction = c.begin()
        assert not c.scalar(
            text("SELECT gmi.designated_test_account(:o)"), {"o": owners[1]}
        )
        selected = c.execute(
            text(
                "SELECT kind,operation_id FROM gmi.model_risk_isolations "
                "ORDER BY kind,operation_id LIMIT 3"
            )
        ).all()
        assert len(selected) == 3
        c.execute(
            text("UPDATE gmi.model_risk_isolations SET resolved_at=clock_timestamp()")
        )
        for kind, identifier in selected:
            c.execute(
                text(
                    "UPDATE gmi.model_risk_isolations SET owner_user_id=:o,"
                    "isolated_at=statement_timestamp()-interval '90 seconds',"
                    "resolved_at=NULL WHERE kind=:k AND operation_id=:i"
                ),
                {"o": owners[1], "k": kind, "i": identifier},
            )
        availability = text("SELECT gmi.model_risk_availability(:o,0)")
        assert c.scalar(availability, {"o": owners[1]}) == "owner_risk_rate_limit"
        times_query = text(
            "SELECT isolated_at FROM gmi.model_risk_isolations "
            "ORDER BY kind,operation_id"
        )
        times = c.execute(times_query).all()
        c.execute(
            text(
                "UPDATE gmi.model_risk_isolations SET resolved_at=clock_timestamp() "
                "WHERE kind=:k AND operation_id=:i"
            ),
            {"k": selected[0].kind, "i": selected[0].operation_id},
        )
        assert c.scalar(availability, {"o": owners[1]}) == "available"
        assert c.execute(times_query).all() == times
        transaction.rollback()
    assert counters() == settled
    print(
        "SC20 late settlement, preserved provision, platform budget, idle sleep, "
        "early cooldown recovery and tamper rejection PASS",
        flush=True,
    )
