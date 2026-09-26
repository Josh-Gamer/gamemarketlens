"""Durable shared limits on the additive schema, in an owned synthetic cluster."""

from datetime import datetime
from time import sleep
from uuid import uuid4

from sqlalchemy import text

from tools.verification.password_revalidation_cases import MANAGEMENT


def verify(admin, checker, age, passed):
    with admin.connect() as c:
        owners = c.scalars(
            text(
                "SELECT DISTINCT i.user_id FROM gmi.external_identities i "
                "JOIN gmi.users u ON u.user_id=i.user_id WHERE u.status='active' "
                "AND i.issuer=:issuer ORDER BY i.user_id"
            ),
            dict(issuer=MANAGEMENT.issuer),
        ).all()
    assert len(owners) >= 10
    for owner in owners:
        age(owner)

    def command(sql, **values):
        with checker.begin() as c:
            return c.scalar(text(sql), values)

    def state():
        return command("SELECT gmi.password_revalidation_state()")

    initial = state()["usage"]
    claimed = []
    busy = 0
    for owner in owners:
        request = uuid4()
        result = command(
            "SELECT gmi.claim_password_revalidation(:o,:r,:c,NULL,NULL)",
            o=owner,
            r=request,
            c=MANAGEMENT.client_id,
        )
        if result["outcome"] == "claimed":
            start = datetime.fromisoformat(result["started_at"])
            assert (
                datetime.fromisoformat(result["deadline"]) - start
            ).total_seconds() == 10
            assert (
                datetime.fromisoformat(result["valid_until"]) - start
            ).total_seconds() == 600
            claimed.append(request)
        else:
            assert result == {"outcome": "busy"}
            busy += 1
    assert len(claimed) == 8 and busy == len(owners) - 8
    assert state()["inflight"] == 8
    assert state()["usage"]["user_count"] == initial["user_count"]
    passed("new_schema_eight_inflight_exact_10_second_and_600_second_spans")

    def permit(request, kind):
        return command(
            "SELECT gmi.permit_password_revalidation(:r,:k)", r=request, k=kind
        )

    assert permit(claimed[0], "user")["outcome"] == "allowed"
    assert permit(claimed[0], "token")["outcome"] == "allowed"
    for kind in ("user", "token"):
        waiting = permit(claimed[1], kind)
        assert waiting["outcome"] == "wait" and 0 < waiting["seconds"] <= 1
    assert state()["usage"]["user_count"] == initial["user_count"] + 1
    assert state()["usage"]["token_count"] == initial["token_count"] + 1
    passed("global_one_second_GET_and_token_permits_never_double_charge")

    # Raise only this fixture's counters; preserve history and all constraints.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.password_revalidation_budget SET user_count=2999,"
                "token_count=23,user_alert_70=true,user_alert_90=true,"
                "token_alert_70=true,token_alert_90=true,"
                "next_user_at=clock_timestamp(),next_token_at=clock_timestamp() "
                "WHERE day=(clock_timestamp() AT TIME ZONE 'UTC')::date"
            )
        )

    assert permit(claimed[2], "user")["used"] == 3000
    assert permit(claimed[2], "token")["used"] == 24
    user_wait = permit(claimed[1], "user")
    token_wait = permit(claimed[1], "token")
    # Exhaustion may reject before rate pacing; neither result spends again.
    for result in (user_wait, token_wait):
        assert result["outcome"] in {"wait", "unavailable"}
        if result["outcome"] == "wait":
            assert 0 < result["seconds"] <= 1
    assert permit(claimed[0], "user") == {"outcome": "unavailable"}
    checker.dispose()
    sleep(1.05)
    assert permit(claimed[1], "user") == {"outcome": "unavailable"}
    assert permit(claimed[1], "token") == {"outcome": "unavailable"}
    after = state()
    assert after["usage"]["user_count"] == 3000
    assert after["usage"]["token_count"] == 24
    assert after["inflight"] == 8
    passed("shared_3000_GET_24_token_caps_no_refund_survive_connection_restart")
