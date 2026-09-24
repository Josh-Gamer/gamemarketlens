"""Observed owner-lock ordering for v2 activity, costs and private publication."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.storage.auth import OtherApplicationSessionRevocationRequest
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.opencritic_pg_flow import configure, ledger
from tools.verification.password_report_boundaries import wait_blocked
from tools.verification.password_session_scenarios import APPLY, CONFIG, rejected
from tools.verification.research_session_boundaries import source_authorized
from tools.verification.research_session_scenarios import issue


def verify(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    receiver: Engine,
    passed: Callable[[str], None],
) -> None:
    policy = current_cost_policy(synthetic=True)
    seed = 910
    for signal in ("cutoff", "direct"):
        for kind in ("activity", "source", "reserve", "dispatch", "publication"):
            for business_first in (True, False):
                seed += 1
                owner, identity = pg._seed_sign_in_identity(
                    admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
                )
                request, result = issue(
                    runtime, policy=V2, owner=owner, identity=identity, seed=seed
                )
                proof = BusinessSessionAuthorization(
                    owner,
                    request.session_id,
                    request.session_token_hash,
                    result.absolute_expires_at,
                    V2,
                    result.idle_expires_at,
                )
                fresh_request, _ = issue(
                    runtime,
                    policy=V2,
                    owner=owner,
                    identity=identity,
                    seed=seed + 1000,
                    owner_seed=seed,
                )
                intent = RevocationIntentCommand(
                    "create",
                    owner,
                    fresh_request.session_id,
                    fresh_request.session_token_hash,
                    uuid4(),
                    "revoke_other",
                    proof.session,
                )

                def auth_unit() -> PostgresqlAuthPersistenceUnitOfWork:
                    return PostgresqlAuthPersistenceUnitOfWork(
                        runtime.factories.auth,
                        password_candidate=True,
                        research_session_policy=V2,
                    )

                def user_unit(
                    selected_owner: Any = owner,
                ) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
                    return PostgresqlAuthenticatedPersistenceUnitOfWork(
                        runtime.factories.authenticated, owner_user_id=selected_owner
                    )

                with auth_unit() as unit:
                    assert unit.gateway.session_revocation_intent(intent).outcome == (
                        "pending"
                    )
                    unit.commit()
                configure(runtime, owner)
                costs = ResearchCostAdmission(user_unit)
                operation = None
                if kind == "dispatch":
                    with authorization_scope(proof):
                        operation = costs.reserve(owner, policy.model)
                reserved = uuid4()
                prepared = prepare_automatic_report_publication(
                    pg._publication_request(seed)
                )
                touch = replace(
                    pg._current_session_touch_request(
                        user_id=owner,
                        session_id=proof.session,
                        token_hash=proof.credential_digest,
                        lock_key=intent.lock_key,
                        observed_at=datetime.now(UTC),
                    ),
                    business_activity=True,
                )
                revoke = OtherApplicationSessionRevocationRequest(
                    owner,
                    intent.session_id,
                    intent.credential_digest,
                    proof.session,
                    intent.lock_key,
                    datetime.now(UTC),
                    uuid4(),
                    uuid4(),
                )

                def business(unit: Any) -> None:
                    if kind == "activity":
                        assert (
                            unit.gateway.touch_current_application_session(
                                touch
                            ).outcome
                            == "available"
                        )
                    elif kind == "source":
                        unit.research_cost.authorize_source()
                    elif kind == "publication":
                        unit.automatic_reports.stage_publication(
                            prepared, datetime.now(UTC)
                        )
                    else:
                        value = unit.research_cost.command(
                            operation.operation_id if operation else reserved,
                            "dispatch" if operation else "reserve",
                            policy=policy,
                            stage="extraction" if operation else None,
                        )
                        assert value["outcome"] == (
                            "authorized" if operation else "reserved"
                        )

                def signal_command(unit: Any) -> None:
                    if signal == "direct":
                        assert (
                            unit.gateway.session_revocation_intent(
                                replace(intent, action="consume")
                            ).outcome
                            == "consumed"
                        )
                        assert (
                            unit.gateway.revoke_one_other_own_application_session(
                                revoke
                            ).outcome
                            == "revoked"
                        )
                    else:
                        stamp = datetime.now(UTC)
                        second = int(stamp.timestamp())
                        result = unit.execute(
                            APPLY,
                            dict(
                                delivery=uuid4(),
                                digest=hashlib.sha256(uuid4().bytes).digest(),
                                issuer=CONFIG.issuer,
                                tenant=CONFIG.tenant,
                                connection=CONFIG.connection_id,
                                target=CONFIG.target_origin,
                                subject=f"synthetic-existing-subject-{seed}",
                                reset=stamp.isoformat().replace("+00:00", "Z"),
                                value=Decimal(str(stamp.timestamp())),
                                cutoff=second + 1,
                                sent=stamp,
                                received=stamp,
                            ),
                        ).scalar_one()
                        assert result["outcome"] == "applied"

                def run_signal() -> None:
                    with (
                        auth_unit() if signal == "direct" else receiver.connect()
                    ) as unit:
                        signal_command(unit)
                        unit.commit()

                def run_business_denied() -> None:
                    with (
                        authorization_scope(proof),
                        auth_unit() if kind == "activity" else user_unit() as unit,
                    ):
                        if kind == "activity":
                            assert (
                                unit.gateway.touch_current_application_session(
                                    touch
                                ).outcome
                                == "unavailable"
                            )
                        else:
                            rejected(
                                lambda: business(unit), (SessionAuthorizationRequired,)
                            )
                        unit.rollback()

                before = ledger(admin)
                if business_first:
                    with (
                        authorization_scope(proof),
                        auth_unit() if kind == "activity" else user_unit() as unit,
                    ):
                        business(unit)
                        assert unit._session is not None
                        pid = unit._session.scalar(text("SELECT pg_backend_pid()"))
                        with ThreadPoolExecutor(max_workers=1) as workers:
                            pending = workers.submit(run_signal)
                            wait_blocked(admin, pid)
                            assert not pending.done()
                            unit.commit()
                            pending.result(timeout=5)
                else:
                    with (
                        auth_unit() if signal == "direct" else receiver.connect()
                    ) as unit:
                        signal_command(unit)
                        connection = unit._session if signal == "direct" else unit
                        pid = connection.scalar(text("SELECT pg_backend_pid()"))
                        with ThreadPoolExecutor(max_workers=1) as workers:
                            pending = workers.submit(run_business_denied)
                            wait_blocked(admin, pid)
                            assert not pending.done()
                            unit.commit()
                            pending.result(timeout=5)
                assert not source_authorized(runtime, proof)
                if operation is not None:
                    if business_first:
                        costs.settle(operation, "extraction", 442)
                    costs.close(operation)
                if kind == "reserve" and business_first:
                    costs.close(ResearchCostOperation(reserved, owner, policy))
                after = ledger(admin)
                assert after[1:3] == (0, 0)
                assert after[0] - before[0] == (
                    442 if kind == "dispatch" and business_first else 0
                )
                with admin.connect() as connection:
                    count = connection.scalar(
                        text(
                            "SELECT count(*) FROM gmi.automatic_reports "
                            "WHERE owner_user_id=:owner"
                        ),
                        {"owner": owner},
                    )
                    assert count == int(kind == "publication" and business_first)
                passed(
                    "v2_"
                    + kind
                    + ("_before_" if business_first else "_after_")
                    + signal
                    + "_observed_lock_and_cost_closure"
                )

    # A dispatched request with no trusted response keeps its cost occupation.
    owner, identity = pg._seed_sign_in_identity(
        admin, seed=950, now=datetime.now(UTC) - timedelta(hours=1)
    )
    request, result = issue(
        runtime, policy=V2, owner=owner, identity=identity, seed=950
    )
    proof = BusinessSessionAuthorization(
        owner,
        request.session_id,
        request.session_token_hash,
        result.absolute_expires_at,
        V2,
        result.idle_expires_at,
    )
    configure(runtime, owner)
    costs = ResearchCostAdmission(
        lambda selected: PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=selected
        )
    )
    with authorization_scope(proof):
        operation = costs.reserve(owner, policy.model)
    costs.dispatch(operation, "extraction")
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp(),"
                "revocation_reason='logout' WHERE session_id=:session"
            ),
            {"session": proof.session},
        )
    costs.close(operation)
    assert not source_authorized(runtime, proof)
    with admin.connect() as connection:
        row = connection.execute(
            text(
                "SELECT extraction_state,closed,slot_released "
                "FROM gmi.research_cost_operations WHERE operation_id=:operation"
            ),
            {"operation": operation.operation_id},
        ).one()
        assert row == ("dispatched", True, False)
    assert ledger(admin)[1] > 0
    passed("v2_unknown_dispatch_retains_occupation_after_revocation_and_close")
