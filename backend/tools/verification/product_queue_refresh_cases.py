"""Actual isolated PostgreSQL expiry, same-session refresh and stale-response checks."""

from dataclasses import replace
from datetime import datetime
from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.authentication.password_revalidation_scope import (
    protected_session,
)
from game_market_intel.product_jobs import ProductJobAccepted
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.product_job_claim import (
    ProductJobClaim,
    ProductJobVerification,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tools.verification.issuer_cutover_pg import NEW
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import MANAGEMENT
from tools.verification.product_queue_password_transport import password_transport

CLAIM = text("SELECT gmi.claim_product_job(:worker)")
RESUME = text("SELECT gmi.resume_verified_product_job(:owner,:request,:revision)")


def expire(connection, owner):
    # Fault injection in this labelled synthetic database only. Keep the exact
    # 600-second relationship; never change a production policy or TTL.
    connection.execute(
        text(
            "UPDATE gmi.password_revalidation_requests SET "
            "started_at=statement_timestamp()-interval '601 seconds',"
            "deadline=statement_timestamp()-interval '591 seconds',"
            "valid_until=statement_timestamp()-interval '1 second' "
            "WHERE owner_user_id=:owner"
        ),
        dict(owner=owner),
    )
    connection.execute(
        text(
            "UPDATE gmi.password_revalidation_observations o "
            "SET valid_until=r.valid_until "
            "FROM gmi.password_revalidation_requests r "
            "WHERE o.request_id=r.request_id AND r.owner_user_id=:owner"
        ),
        dict(owner=owner),
    )


def bind(connection, proof):
    connection.execute(
        text(
            "SELECT set_config('app.current_user_id',:owner,true),"
            "set_config('app.password_session_id',:session,true),"
            "set_config('app.password_credential_digest',:digest,true),"
            "set_config('app.password_policy_version',:policy,true),"
            "set_config('app.password_deadline',:deadline,true)"
        ),
        dict(
            owner=str(proof.owner),
            session=str(proof.session),
            digest=proof.credential_digest.hex(),
            policy=proof.policy_version,
            deadline=proof.deadline.isoformat(),
        ),
    )


def verify(resources, proofs, stored, service, worker_store):
    admin, runtime, _, _, _, checker, _ = resources
    first, other = proofs[2], proofs[1]
    contexts = []
    for proof in (first, other):
        context = ProductExecutionContext(proof.owner, uuid4(), stored.sha256)
        with authorization_scope(proof):
            accepted = service.accept_report(context, stored)
            assert isinstance(accepted, ProductJobAccepted)
        contexts.append(context)
    before = snapshot_data(admin)

    # Rollback-only faults prove actual SQL behavior without changing the
    # observations used by the following independent, committed refresh.
    for scenario in ("expired", "revoked", "stale_revision", "cancelled", "resumed"):
        with admin.connect() as c:
            point = c.begin_nested()
            if scenario == "revoked":
                c.execute(
                    text(
                        "UPDATE gmi.application_sessions "
                        "SET revoked_at=clock_timestamp() "
                        "WHERE session_id=:session"
                    ),
                    dict(session=first.session),
                )
            else:
                expire(c, first.owner)
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            candidate = c.scalar(CLAIM, dict(worker=uuid4()))
            if scenario == "revoked":
                assert candidate["request_id"] == str(contexts[1].attempt_id)
                assert "verification_required" not in candidate
            else:
                parsed = ProductJobVerification.decode(
                    candidate, now=c.scalar(text("SELECT clock_timestamp()"))
                )
                assert parsed.request_id == contexts[0].attempt_id
                assert parsed.authorization == first
                assert not hasattr(parsed, "lease")
                # A paused head does not prevent the next owner's claim.
                following = c.scalar(CLAIM, dict(worker=uuid4()))
                assert following["request_id"] == str(contexts[1].attempt_id)
            c.exec_driver_sql("RESET ROLE")
            paused = c.execute(
                text(
                    "SELECT state,fence,execution_started_at,reservation_pending "
                    "FROM gmi.product_jobs WHERE request_id=:request"
                ),
                dict(request=contexts[0].attempt_id),
            ).one()
            assert paused == ("awaiting_auth", 0, None, True)

            if scenario in {"stale_revision", "cancelled", "resumed"}:
                # Remove only the rollback-only time fault to test the guarded
                # resume against the original valid observation, not new authority.
                for row in before["password_revalidation_requests"]:
                    if row["owner_user_id"] == str(first.owner):
                        c.execute(
                            text(
                                "UPDATE gmi.password_revalidation_requests SET "
                                "started_at=CAST(:started AS timestamptz),"
                                "deadline=CAST(:deadline AS timestamptz),"
                                "valid_until=CAST(:valid AS timestamptz) "
                                "WHERE request_id=CAST(:request AS uuid)"
                            ),
                            dict(
                                started=row["started_at"],
                                deadline=row["deadline"],
                                valid=row["valid_until"],
                                request=row["request_id"],
                            ),
                        )
                c.execute(
                    text(
                        "UPDATE gmi.password_revalidation_observations o "
                        "SET valid_until=r.valid_until "
                        "FROM gmi.password_revalidation_requests r "
                        "WHERE o.request_id=r.request_id AND r.owner_user_id=:owner"
                    ),
                    dict(owner=first.owner),
                )
                c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                bind(c, first)
                if scenario == "cancelled":
                    cancelled = c.scalar(
                        text("SELECT gmi.cancel_product_job(:owner,:request)"),
                        dict(owner=first.owner, request=parsed.request_id),
                    )
                    assert cancelled["state"] == "cancelled"
                result = c.scalar(
                    RESUME,
                    dict(
                        owner=first.owner,
                        request=parsed.request_id,
                        revision=parsed.revision + int(scenario == "stale_revision"),
                    ),
                )
                if scenario == "resumed":
                    assert result["state"] == "queued"
                    assert datetime.fromisoformat(
                        result["wait_deadline"]
                    ) == candidate_deadline(before, parsed.request_id)
                else:
                    assert result is None
            point.rollback()
            c.rollback()
        assert snapshot_data(admin) == before, scenario

    # Now expire one observation durably, refresh through the existing bounded
    # gateway/real restricted login, and independently read the resulting rows.
    with admin.connect() as c:
        profiles = [
            list(row)
            for row in c.execute(
                text(
                    "SELECT i.subject,o.observation_kind,s.reset_text "
                    "FROM gmi.external_identities i "
                    "JOIN gmi.password_revalidation_observations o "
                    "ON o.external_identity_id=i.external_identity_id "
                    "LEFT JOIN gmi.owner_password_security s "
                    "ON s.owner_user_id=i.user_id "
                    "WHERE i.issuer=:issuer ORDER BY i.subject LIMIT 101"
                ),
                dict(issuer=NEW),
            )
        ]
    cfg = replace(MANAGEMENT, issuer=NEW, tenant_issuer=MANAGEMENT.issuer)
    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        cfg,
        ManagementPasswordClient(cfg, transport=password_transport(profiles, cfg)),
        shared_probe=True,
    )
    try:
        with admin.begin() as c:
            expire(c, first.owner)
        candidate = worker_store.claim(uuid4())
        assert isinstance(candidate, ProductJobVerification)
        assert candidate.request_id == contexts[0].attempt_id
        paused_rows = snapshot_data(admin)
        assert paused_rows["daily_product_attempts"] == before["daily_product_attempts"]
        assert paused_rows["daily_product_days"] == before["daily_product_days"]
        with (
            authorization_scope(first),
            protected_session(first.owner, first.session, first.credential_digest),
        ):
            gateway.ensure(first.owner)
        resumed = worker_store.resume_verified(candidate)
        assert resumed is not None and resumed.state == "queued"
        assert worker_store.resume_verified(candidate) is None
        after = snapshot_data(admin)
        assert after["application_sessions"] == before["application_sessions"]
        assert after["daily_product_attempts"] == before["daily_product_attempts"]
        assert after["daily_product_days"] == before["daily_product_days"]
        assert after["research_cost_control"] == before["research_cost_control"]
        originals = {row["request_id"]: row for row in before["product_jobs"]}
        for row in after["product_jobs"]:
            if row["request_id"] in {str(context.attempt_id) for context in contexts}:
                original = originals[row["request_id"]]
                ignored = {"revision", "state"}
                assert {k: v for k, v in row.items() if k not in ignored} == {
                    k: v for k, v in original.items() if k not in ignored
                }
        for proof, context in zip((first, other), contexts):
            claim = worker_store.claim(uuid4())
            assert isinstance(claim, ProductJobClaim) and claim.context == context
            with authorization_scope(proof):
                closed = service.cancel(proof.owner, context.attempt_id)
                assert closed is not None and closed.state == "cancelled"
        final = snapshot_data(admin)
        assert final["daily_product_attempts"] == before["daily_product_attempts"]
        assert final["daily_product_days"] == before["daily_product_days"]
        assert final["research_cost_control"] == before["research_cost_control"]

        # Reproduce the handoff edge without a ten-minute wait: the current
        # synthetic observation is still valid, but expires before the next
        # business read. The new check must request refresh, not reuse it.
        with admin.begin() as c:
            old_request, old_expiry = c.execute(
                text(
                    "UPDATE gmi.password_revalidation_requests r SET "
                    "started_at=statement_timestamp()-interval '595 seconds',"
                    "deadline=statement_timestamp()-interval '585 seconds',"
                    "valid_until=statement_timestamp()+interval '5 seconds' "
                    "FROM gmi.password_revalidation_observations o "
                    "WHERE r.request_id=o.request_id AND r.owner_user_id=:owner "
                    "RETURNING r.request_id,r.valid_until"
                ),
                dict(owner=first.owner),
            ).one()
            c.execute(
                text(
                    "UPDATE gmi.password_revalidation_observations SET "
                    "valid_until=:expiry WHERE request_id=:request"
                ),
                dict(expiry=old_expiry, request=old_request),
            )
            client = c.scalar(
                text("SELECT client_id FROM gmi.password_revalidation_policy")
            )
        with checker.connect() as c:
            assert c.scalar(
                text(
                    "SELECT gmi.check_password_revalidation(:owner,:request,:client,"
                    ":session,:digest)"
                ),
                dict(
                    owner=first.owner,
                    request=uuid4(),
                    client=client,
                    session=first.session,
                    digest=first.credential_digest,
                ),
            ) == {"outcome": "claim_required"}
        with runtime.authenticated_engine.connect() as c:
            bind(c, first)
            assert (
                c.scalar(
                    text("SELECT gmi.password_business_guard(:owner)"),
                    dict(owner=first.owner),
                )
                is True
            )
        with (
            authorization_scope(first),
            protected_session(first.owner, first.session, first.credential_digest),
        ):
            gateway.ensure(first.owner)
        with admin.connect() as c:
            refreshed = c.execute(
                text(
                    "SELECT r.request_id,r.valid_until-r.started_at,"
                    "r.confirmed_at IS NOT NULL "
                    "FROM gmi.password_revalidation_requests r "
                    "JOIN gmi.password_revalidation_observations o USING(request_id) "
                    "WHERE r.owner_user_id=:owner"
                ),
                dict(owner=first.owner),
            ).one()
            assert refreshed[0] != old_request
            assert refreshed[1].total_seconds() == 600 and refreshed[2] is True
            assert (
                c.scalar(
                    text(
                        "SELECT valid_until FROM gmi.password_revalidation_requests "
                        "WHERE request_id=:request"
                    ),
                    dict(request=old_request),
                )
                == old_expiry
            )
            # Wait only for this known <=5s fixture boundary, outside business I/O.
            c.scalar(
                text(
                    "SELECT pg_sleep(GREATEST(0,extract(epoch FROM "
                    "CAST(:expiry AS timestamptz)-clock_timestamp()))+0.05)"
                ),
                dict(expiry=old_expiry),
            )
        with runtime.authenticated_engine.connect() as c:
            bind(c, first)
            assert c.scalar(text("SELECT clock_timestamp()")) > old_expiry
            assert (
                c.scalar(
                    text("SELECT gmi.password_business_guard(:owner)"),
                    dict(owner=first.owner),
                )
                is True
            )
        refreshed_rows = snapshot_data(admin)
        for name in (
            "application_sessions",
            "daily_product_attempts",
            "daily_product_days",
            "research_cost_control",
            "product_jobs",
            "product_job_events",
        ):
            assert refreshed_rows[name] == final[name], name
    finally:
        gateway.close()
    return [
        "expired observation pauses only its head; next owner remains claimable",
        "real revoked session is paused without a background refresh receipt",
        "late refresh cannot overwrite cancellation or a newer paused revision",
        "same-session refresh uses bounded gateway and independent confirmation",
        "refresh preserves session/task/plan/wait clocks and paid counters",
        "repeat refresh cannot requeue or claim a newer task revision",
        "near-expiry observation refreshes before business handoff, "
        "without extending it",
        "business read past old expiry uses new confirmed evidence, "
        "with unchanged fees",
    ]


def candidate_deadline(snapshot, request):
    return datetime.fromisoformat(
        next(
            row["wait_deadline"]
            for row in snapshot["product_jobs"]
            if row["request_id"] == str(request)
        )
    )
