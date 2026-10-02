"""Exact recovery, shared quarantine and least privilege on synthetic PostgreSQL."""

from __future__ import annotations

import json
from datetime import UTC, timedelta
from functools import partial
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.identity.discovery_recovery import (
    confirm_discovery_recovery,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.discovery_recovery import (
    pending_discovery_recoveries,
    recover_discovery_operation,
    review_discovery_operation,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialArmDocument,
    arm_research_trial,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import issue

RECOVER = text("SELECT gmi.recover_discovery_operation(CAST(:d AS jsonb),:c)")
INSPECT = text("SELECT gmi.inspect_discovery_recovery(:operation)")
PENDING = text("SELECT gmi.pending_discovery_recovery(:trial)")


def denied(engine, statement, parameters, *, expected, role=None):
    with engine.begin() as c:
        c.exec_driver_sql("SET LOCAL lock_timeout='2s'")
        c.exec_driver_sql("SET LOCAL statement_timeout='5s'")
        if role is not None:
            assert role == "gmi_schema_owner"
            c.exec_driver_sql("SET LOCAL ROLE " + role)
            assert c.scalar(text("SELECT current_user")) == role
        try:
            c.execute(statement, parameters)
        except DBAPIError as error:
            assert error.orig.sqlstate == expected, type(error.orig).__name__
            c.rollback()
        else:
            raise AssertionError("Forbidden recovery was admitted.")


def verify(resources, migration):
    admin, runtime, _, _, receiver, checker, owners = resources

    def clock():
        with admin.connect() as c:
            return c.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)

    def now_us():
        with admin.connect() as c:
            return c.scalar(
                text(
                    "SELECT floor(extract(epoch FROM clock_timestamp())"
                    "*1000000)::bigint"
                )
            )

    document = TrialArmDocument.model_validate(
        {
            "trial_id": uuid4(),
            "owner_user_id": owners[0],
            "use_versions": (
                {
                    "stream": "igdb",
                    "version": "synthetic:recovery",
                    "storage": True,
                    "model_text": True,
                    "model_metrics": True,
                    "display": True,
                    "export": True,
                },
            ),
            "sources": (
                {
                    "provider": "igdb",
                    "account_reference": "synthetic:igdb",
                    "permission_snapshot": {
                        "entitlement": "free_allowance",
                        "plan": "synthetic:free",
                        "approval_reference": "synthetic:recovery",
                        "incremental_spend_ceiling": 0,
                        "overage_exposure": False,
                        "use_versions": {"igdb": "synthetic:recovery"},
                    },
                    "request_limit": 1000,
                    "byte_limit": 10000000,
                },
            ),
        }
    )
    with Session(runtime.operator_engine) as s:
        policy = current_cost_policy(synthetic=True)
        configure_synthetic_cost(s, policy, limit=1000, concurrent=1, enabled=False)
        for owner in owners:
            configure_synthetic_cost(
                s,
                policy,
                limit=1000,
                concurrent=1,
                enabled=False,
                owner=owner,
                owner_limit=1000,
                owner_concurrent=1,
                eligible=False,
            )
        arm_research_trial(s, document)
        s.commit()
    end = clock() - timedelta(seconds=1)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trials SET starts_at=:s,ends_at=:e,"
                "retention_until=:r WHERE trial_id=:t"
            ),
            dict(
                s=end - timedelta(days=1),
                e=end,
                r=end + timedelta(days=7),
                t=document.trial_id,
            ),
        )
    with runtime.operator_engine.begin() as c:
        for owner in owners:
            assert (
                c.scalar(
                    text("SELECT gmi.configure_private_research('grant',:t,:u)"),
                    dict(t=document.trial_id, u=owner),
                )["outcome"]
                == "authorized"
            )

    gateway = gateway_for(resources, NEW, absent_first=False)
    proofs = []
    for owner, seed in zip(owners, (931, 932), strict=True):
        with admin.begin() as c:
            identity = c.scalar(
                text(
                    "UPDATE gmi.external_identities SET subject=:s WHERE user_id=:u "
                    "RETURNING external_identity_id"
                ),
                dict(s="auth0|independent-" + str(seed), u=owner),
            )
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            request, signed = issue(
                runtime, owner, identity, seed, V2, revalidate=gateway.ensure
            )
        proofs.append(
            BusinessSessionAuthorization(
                owner,
                signed.session_id,
                request.session_token_hash,
                signed.absolute_expires_at,
                V2,
                signed.idle_expires_at,
            )
        )
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )
    trial = ResearchTrialAdmission(
        lambda owner: factory(owner_user_id=owner), document.trial_id, clock=clock
    )
    operation, permit, diagnostic = uuid4(), uuid4(), uuid4()
    with authorization_scope(proofs[0]):
        assert trial.discovery(owners[0], operation, "begin") == {"outcome": "admitted"}
        assert (
            trial.discovery(
                owners[0],
                operation,
                "permit",
                permit=permit,
                key="token",
                maximum_bytes=8192,
            )["outcome"]
            == "permitted"
        )
        assert trial.discovery(owners[0], operation, "finish", permit=permit) == {
            "outcome": "completed"
        }
        assert trial.discovery(owners[0], operation, "close", failed=True) == {
            "outcome": "completed"
        }
    # Advance this synthetic fixture only. No runtime expiry frees quarantine.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trial_discovery_runs "
                "SET admitted_at=admitted_at-interval '30 seconds' "
                "WHERE operation_id=:o"
            ),
            {"o": operation},
        )
        c.execute(
            text(
                "UPDATE gmi.research_trial_discovery "
                "SET dispatched_at=dispatched_at-interval '30 seconds' "
                "WHERE operation_id=:o"
            ),
            {"o": operation},
        )
    for owner, proof in zip(owners, proofs, strict=True):
        with authorization_scope(proof):
            try:
                trial.discovery(owner, uuid4(), "begin")
            except JointStop as error:
                assert error.reason == "dispatch_unknown"
            else:
                raise AssertionError("Shared uncertain dispatch was not quarantined.")
    with migration.begin() as c:
        assert pending_discovery_recoveries(c, document.trial_id) == (operation,)
        review = review_discovery_operation(c, operation)
    snapshot = review.snapshot
    raw = snapshot.model_dump(mode="json")
    decision = confirm_discovery_recovery(
        review,
        snapshot,
        diagnostic_id=diagnostic,
        accepted_residual="token_cleanup_unproven",
        confirmed_at_us=now_us(),
        ingress_quiesced=True,
        active_operations=0,
    )
    parameters = {"d": decision.model_dump_json(), "c": snapshot.canonical_json}
    assert review.residual == "token_cleanup_unproven"
    before = snapshot_data(admin)
    for engine, role in (
        (runtime.authenticated_engine, None),
        (runtime.auth_engine, None),
        (runtime.pre_auth_engine, None),
        (runtime.operator_engine, None),
        (receiver, None),
        (checker, None),
    ):
        with engine.begin() as c:
            try:
                pending_discovery_recoveries(c, document.trial_id)
            except ValueError as error:
                assert "migration principal" in str(error)
            else:
                raise AssertionError("Runtime reached operator recovery.")
        denied(engine, INSPECT, {"operation": operation}, expected="42501", role=role)
        denied(
            engine, PENDING, {"trial": document.trial_id}, expected="42501", role=role
        )
        denied(engine, RECOVER, parameters, expected="42501", role=role)
        denied(
            engine,
            text("SELECT * FROM gmi.discovery_recovery_receipts"),
            {},
            expected="42501",
            role=role,
        )
    denied(migration, RECOVER, parameters, expected="P0001", role="gmi_schema_owner")
    denied(
        migration,
        PENDING,
        {"trial": uuid4()},
        expected="P0001",
        role="gmi_schema_owner",
    )
    with migration.begin() as c:
        try:
            recover_discovery_operation(c, decision, service_quiesced=False)
        except ValueError as error:
            assert "quiescence" in str(error)
        else:
            raise AssertionError("Recovery without service quiescence was admitted.")
    assert snapshot_data(admin) == before

    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    before = snapshot_data(admin)
    for altered in (
        {
            **decision.model_dump(mode="json"),
            "accepted_residual": "no_token_dispatched",
        },
        {**decision.model_dump(mode="json"), "extra": True},
        {
            **decision.model_dump(mode="json"),
            "review": {
                **decision.review.model_dump(mode="json"),
                "snapshot_sha256": "0" * 64,
            },
        },
        {
            **decision.model_dump(mode="json"),
            "review": {
                **decision.review.model_dump(mode="json"),
                "snapshot": {**raw, "owner_user_id": str(owners[1])},
            },
        },
        {
            **decision.model_dump(mode="json"),
            "review": {
                **decision.review.model_dump(mode="json"),
                "reviewed_at_us": now_us() - 300000001,
            },
        },
    ):
        denied(
            migration,
            RECOVER,
            {**parameters, "d": json.dumps(altered)},
            expected="P0001",
            role="gmi_schema_owner",
        )
    assert snapshot_data(admin) == before
    with migration.begin() as c:
        assert (
            recover_discovery_operation(c, decision, service_quiesced=True)
            == "recorded"
        )
        assert pending_discovery_recoveries(c, document.trial_id) == ()
    after = snapshot_data(admin)
    receipts = after.pop("discovery_recovery_receipts")
    assert before.pop("discovery_recovery_receipts") == []
    assert before == after and len(receipts) == 1
    assert receipts[0]["residual"] == "token_cleanup_unproven"
    recorded = snapshot_data(admin)
    with migration.begin() as c:
        assert (
            recover_discovery_operation(c, decision, service_quiesced=True)
            == "already_recorded"
        )
    denied(
        migration,
        RECOVER,
        {
            **parameters,
            "d": json.dumps(
                {
                    **decision.model_dump(mode="json"),
                    "diagnostic_id": str(uuid4()),
                }
            ),
        },
        expected="P0001",
        role="gmi_schema_owner",
    )
    assert snapshot_data(admin) == recorded
    # A future explicit membership action and both accounts now work; usage is retained.
    with runtime.operator_engine.begin() as c:
        assert (
            c.scalar(
                text("SELECT gmi.configure_private_research('grant',:t,:u)"),
                dict(t=document.trial_id, u=owners[0]),
            )["outcome"]
            == "authorized"
        )
    for owner, proof in zip(owners, proofs, strict=True):
        fresh = uuid4()
        with authorization_scope(proof):
            assert trial.discovery(owner, fresh, "begin") == {"outcome": "admitted"}
            assert trial.discovery(owner, fresh, "close", failed=False) == {
                "outcome": "completed"
            }
    with admin.connect() as c:
        assert tuple(
            c.execute(
                text(
                    "SELECT requests_occupied,bytes_occupied "
                    "FROM gmi.research_trial_sources "
                    "WHERE trial_id=:t AND provider='igdb'"
                ),
                {"t": document.trial_id},
            ).one()
        ) == (1, 8192)
    # A later unfinished operation cannot be released by replaying the old decision.
    with authorization_scope(proofs[1]):
        assert trial.discovery(owners[1], uuid4(), "begin") == {"outcome": "admitted"}
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    denied(migration, RECOVER, parameters, expected="P0001", role="gmi_schema_owner")
    print(
        "Discovery recovery PG: shared quarantine; restricted recovery; malformed, "
        "changed, expired, active and replay denials; history and occupied quota "
        "unchanged; both owners resume; runtime/receiver/checker denied PASS",
        flush=True,
    )
