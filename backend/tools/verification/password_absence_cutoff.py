"""First reset invalidates real work started under the signed absent-state session."""

from datetime import UTC, datetime
from types import SimpleNamespace

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from tools.verification.password_absence_flows import age
from tools.verification.password_revalidation_business import verify


def exercise(admin, runtime, gateway, owner, variants, calls, passed):
    # Read the actual signed-handoff session; do not mint a substitute credential.
    with admin.connect() as connection:
        row = connection.execute(
            text(
                "SELECT s.session_id,s.session_token_hash,s.absolute_expires_at,"
                "e.policy_version,s.idle_expires_at "
                "FROM gmi.application_sessions s JOIN gmi.password_session_evidence e "
                "ON e.session_id=s.session_id WHERE s.user_id=:o "
                "ORDER BY s.created_at DESC LIMIT 1"
            ),
            dict(o=owner),
        ).one()
    session = SimpleNamespace(
        session_id=row[0],
        absolute_expires_at=row[2],
        session_policy_version=row[3],
        idle_expires_at=row[4],
    )
    request = SimpleNamespace(session_token_hash=bytes(row[1]))
    reset = []

    class FirstReset(dict):
        def __setitem__(self, key, value):
            super().__setitem__(key, value)
            if key == "status" and value == 429:
                # Reuse the established work lifecycle, but its expiry boundary
                # now receives HTTP200 with the first timestamp, not an outage.
                stamp = datetime.now(UTC)
                reset.append(stamp)
                variants["auth0|new-1501"] = stamp.isoformat().replace("+00:00", "Z")

    labels = {
        "expired_429_blocks_source_model_and_publication_without_retry": (
            "first_B_to_A_cutoff_blocks_old_source_model_publication"
        ),
        "old_resource_graph_cannot_bypass_persisted_freshness_gate": (
            "old_resource_graph_cannot_bypass_first_reset_cutoff"
        ),
        "provider_outage_preserves_observation_actual_cost_settle_and_joint_close": (
            "first_reset_preserves_dispatched_usage_settlement_and_joint_close"
        ),
    }
    verify(
        admin,
        runtime,
        gateway,
        owner,
        lambda: (request, session),
        lambda: age(admin, owner),
        FirstReset(status=200),
        calls,
        lambda name: passed(labels[name]),
        source_errors=(SessionAuthorizationRequired,),
        unbound_errors=(SessionAuthorizationRequired,),
        account_reference="synthetic-first-reset-account",
    )
    assert len(reset) == 1
    return reset[0]
