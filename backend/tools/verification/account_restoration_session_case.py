"""An anomalous live session is refused without resurrecting a revoked session."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text

from tools.verification.account_restoration_business import DISABLE, refused
from tools.verification.account_restoration_fixture import session_for
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, values, retained):
    admin, runtime, *_ = resources
    # Only synthetic setup changes the disabled bit. The fresh session must
    # still pass real sign-in and password guards; old revoked sessions stay so.
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.users SET status='active' WHERE user_id=:o"),
            dict(o=values["owner"]),
        )
    session, _, _, _ = session_for(resources, values["owner"], retained[0], 951)
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.users SET status='disabled' WHERE user_id=:o"),
            dict(o=values["owner"]),
        )
    before = snapshot_data(admin)
    refused(
        runtime.operator_engine,
        values,
        prefix="Account restoration requires separate entitlement review.",
    )
    assert snapshot_data(admin) == before
    now, repair = datetime.now(UTC), uuid4()
    with runtime.operator_engine.begin() as c:
        receipt = c.scalar(
            DISABLE,
            dict(
                request=repair,
                owner=values["owner"],
                starts=now,
                ends=now + timedelta(minutes=1),
            ),
        )
        assert receipt["outcome"] == "repaired" and receipt["revoked_count"] == 1
    with admin.connect() as c:
        updated = c.scalar(
            text("SELECT updated_at FROM gmi.users WHERE user_id=:o"),
            dict(o=values["owner"]),
        )
        assert (
            c.scalar(
                text(
                    "SELECT revoked_at FROM gmi.application_sessions "
                    "WHERE session_id=:s"
                ),
                dict(s=session),
            )
            is not None
        )
    return {**values, "disablement": repair, "updated": updated}
