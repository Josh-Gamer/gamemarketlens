"""Real-PG inverse migration and durable token pacing boundaries; fixtures only."""

from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.storage.postgresql.password_recovery_catalog import (
    password_catalog_snapshot,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    CAPACITY_CATALOG_SHA256,
    TOKEN_PACING_CATALOG_SHA256,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.password_revalidation_cases import MANAGEMENT


def verify_boundaries(admin, url, roles, checker, owners):
    def scalar(engine, sql, **parameters):
        with engine.begin() as connection:
            return connection.scalar(text(sql), parameters)

    def snapshot():
        return (
            scalar(
                admin, "SELECT row_to_json(p) FROM gmi.password_revalidation_policy p"
            ),
            scalar(
                admin,
                "SELECT json_agg(b ORDER BY day) "
                "FROM gmi.password_revalidation_budget b",
            ),
        )

    before = snapshot()
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        for action, revision, digest in (
            ("downgrade", "r5pc0023", CAPACITY_CATALOG_SHA256),
            ("upgrade", "r5pt0024", TOKEN_PACING_CATALOG_SHA256),
        ):
            with migration.connect() as connection:
                pg._run_alembic(connection, action, revision)
            with admin.connect() as connection:
                assert (
                    catalog_fingerprint(
                        password_catalog_snapshot(connection, revision=revision)
                    )
                    == digest
                )
            assert snapshot() == before
    finally:
        migration.dispose()
    print("PASS: exact_inverse_and_readoption_preserve_policy_usage_complete_catalog")

    def reset(tokens):
        with admin.begin() as connection:
            connection.execute(
                text("DELETE FROM gmi.password_revalidation_observations")
            )
            connection.execute(text("DELETE FROM gmi.password_revalidation_requests"))
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_budget SET token_count=:tokens,"
                    "next_token_at=clock_timestamp(),token_alert_70=false,"
                    "token_alert_90=false WHERE day="
                    "(clock_timestamp() AT TIME ZONE 'UTC')::date"
                ),
                {"tokens": tokens},
            )

    def claim(owner):
        request = uuid4()
        result = scalar(
            checker,
            "SELECT gmi.claim_password_revalidation(:owner,:request,:client,NULL,NULL)",
            owner=owner,
            request=request,
            client=MANAGEMENT.client_id,
        )
        assert result["outcome"] == "claimed"
        return request

    def permit(request):
        return scalar(
            checker,
            "SELECT gmi.permit_password_revalidation(:request,'token')",
            request=request,
        )

    reset(0)
    first, second = claim(owners[0]), claim(owners[1])
    start = monotonic()
    assert permit(first)["used"] == 1
    waiting = permit(second)
    assert waiting["outcome"] == "wait" and 0 < waiting["seconds"] <= 1
    assert permit(first) == {"outcome": "unavailable"}
    checker.dispose()
    assert (
        scalar(checker, "SELECT gmi.password_revalidation_state()")["usage"][
            "token_count"
        ]
        == 1
    )
    sleep(waiting["seconds"] + 0.02)
    assert permit(second)["used"] == 2
    assert 0.9 <= monotonic() - start < 5
    for count, alerts in ((16, [70]), (21, [70, 90]), (23, [70, 90])):
        reset(count)
        result = permit(claim(owners[0]))
        assert result["used"] == count + 1 and result["alerts"] == alerts
    reset(24)
    assert permit(claim(owners[0])) == {"outcome": "unavailable"}
    checker.dispose()
    state = scalar(checker, "SELECT gmi.password_revalidation_state()")
    assert state["usage"]["token_count"] == 24
    assert state["required"] and state["daily_tokens"] == 24
    assert state["daily_users"] == 3000 and state["max_inflight"] == 8
    assert state["usage"]["user_count"] == before[1][-1]["user_count"]
    print("PASS: one_second_token_wait_no_refund_reuse_alerts_and_daily_24_cap")
