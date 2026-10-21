"""Restricted reauthentication tests with synthetic normal sign-in, no providers."""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.authentication.research_session_policy import V3
from tools.verification.automatic_plan_pg import transaction
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import issue
from tools.verification.product_job_claim_cases import ADMIT, CANCEL, CLAIM
from tools.verification.product_job_endpoint_cases import CONFIGURE, CONTROL
from tools.verification.product_job_schema_cases import rejected, seed

REAUTHORIZE = "SELECT gmi.reauthorize_product_job(:owner,:request)"
HOLDS = "SELECT gmi.read_product_job_holds(:owner)"


def verify(resources, proofs, parameters):
    admin, runtime, *_ = resources
    old = proofs[2]
    with runtime.operator_engine.begin() as c:
        control = c.scalar(text(CONTROL), dict(request=uuid4()))
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=control["revision"],
                value=json.dumps(
                    dict(
                        control,
                        revision=control["revision"] + 1,
                        accepting=True,
                        claiming=True,
                    )
                ),
            ),
        )
    p, quote = parameters(old)
    with transaction(runtime, old) as s:
        accepted = s.scalar(text(ADMIT), p)["job"]
    with admin.connect() as c:
        identity = c.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:owner"
            ),
            dict(owner=old.owner),
        )
    gateway = gateway_for(resources, NEW, absent_first=False)
    with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
        request, signed = issue(
            runtime, old.owner, identity, 933, V3, revalidate=gateway.ensure
        )
    fresh = BusinessSessionAuthorization(
        old.owner,
        signed.session_id,
        request.session_token_hash,
        signed.absolute_expires_at,
        V3,
        signed.idle_expires_at,
    )
    assert fresh.session != old.session
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                "WHERE session_id=:session"
            ),
            dict(session=old.session),
        )
    baseline = snapshot_data(admin)
    with runtime.authenticated_engine.begin() as c:
        assert c.scalar(text(CLAIM), dict(worker=uuid4())) is None
        rejected(c, REAUTHORIZE, p, "P0001")
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, REAUTHORIZE, p, "42501")
    with transaction(runtime, proofs[3]) as s:
        rejected(s, REAUTHORIZE, p, "P0001")
        assert s.scalar(text(REAUTHORIZE), p | dict(owner=proofs[3].owner)) is None
    with transaction(runtime, fresh) as s:
        resumed = s.scalar(text(REAUTHORIZE), p)
        assert resumed["state"] == "queued"
        for field in (
            "request_id",
            "accepted_at",
            "wait_deadline",
            "execution_started_at",
            "execution_deadline",
        ):
            assert resumed[field] == accepted[field]
        assert s.scalar(text(REAUTHORIZE), p) == resumed
        holds = s.scalar(text(HOLDS), p)
        assert len(holds) == 1 and holds[0]["risk_units"] == quote.risk_units
    after = snapshot_data(admin)
    assert all(
        after[k] == v
        for k, v in baseline.items()
        if k not in {"product_jobs", "product_job_events"}
    )
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE request_id=:request AND action='reauthorized'"
                ),
                p,
            )
            == 1
        )
    with runtime.authenticated_engine.begin() as c:
        claimed = c.scalar(text(CLAIM), dict(worker=uuid4()))
        assert claimed["request_id"] == str(p["request"])
        assert claimed["session_id"] == str(fresh.session)
    with transaction(runtime, fresh) as s:
        assert s.scalar(text(REAUTHORIZE), p)["state"] == "processing"
        assert s.scalar(text(CANCEL), p)["state"] == "cancelled"
        assert s.scalar(text(REAUTHORIZE), p)["state"] == "cancelled"

    # Aged schema fixture only: exercise expiry without altering an immutable
    # accepted clock or waiting 30 minutes. It was never an executable command.
    with admin.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        expired = seed(
            c, fresh.owner, accepted=datetime.now(UTC) - timedelta(minutes=31)
        )
        c.execute(
            text(
                "UPDATE gmi.product_jobs SET state='awaiting_auth',revision=revision+1 "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            dict(owner=fresh.owner, request=expired),
        )
    with transaction(runtime, fresh) as s:
        closed = s.scalar(text(REAUTHORIZE), dict(owner=fresh.owner, request=expired))
        assert closed["state"] == "expired" and closed["execution_started_at"] is None
        assert s.scalar(text(HOLDS), dict(owner=fresh.owner)) == []
    with admin.connect() as c:
        row = c.execute(
            text(
                "SELECT command_content,quote_content,credential_digest "
                "FROM gmi.product_jobs WHERE request_id=:request"
            ),
            dict(request=expired),
        ).one()
        assert row == (None, None, None)
    with runtime.operator_engine.begin() as c:
        control = c.scalar(text(CONTROL), dict(request=uuid4()))
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=control["revision"],
                value=json.dumps(
                    dict(
                        control,
                        revision=control["revision"] + 1,
                        accepting=False,
                        claiming=False,
                    )
                ),
            ),
        )
    return [
        "fresh same-owner sign-in resumes the original task and hold once",
        "missing or foreign proof and other runtime roles cannot reauthorize a task",
        "reauthorization keeps wait/fees/sessions and never replaces a live claim",
        "expired unused wait closes and purges input instead of restarting the clock",
    ]
