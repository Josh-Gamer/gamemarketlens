"""Actual protected Generate and R5 paths on the task-owned synthetic PG."""

from __future__ import annotations

import base64
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.authentication.research_session_policy import (
    V1,
    issuance_deadlines,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.opencritic_fixtures import (
    KEY,
)
from tools.verification.password_session_scenarios import CONFIG
from tools.verification.research_cost_runtime import inputs_for

GENERATE = "/api/v1/research-reports/available-sources"
RUN = "/api/v1/research-reports/regeneration-intents/run"


def issue(
    runtime: Any,
    owner: UUID,
    identity: UUID,
    seed: int,
    digest: bytes,
    age: int = 1,
    identity_seed: int | None = None,
    *,
    session_policy: str = V1,
) -> tuple[Any, Any]:
    """Use the existing restricted auth gateway with trusted synthetic claims."""
    now = datetime.now(UTC)
    attempt = pg._auth_attempt_parameters(
        seed, now - timedelta(seconds=age + 1), "sign_in"
    )
    for consume in (False, True):
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
            research_session_policy=session_policy,
        ) as unit:
            if consume:
                result = unit.gateway.consume_oidc_authorization_attempt(
                    handle_digest=attempt["handle_digest"],
                    state_digest=attempt["state_digest"],
                    observed_at=now,
                    audit_event_id=uuid4(),
                    correlation_id=uuid4(),
                )
                assert result.outcome == "consumed"
            else:
                unit.gateway.create_oidc_authorization_attempt(**attempt)
            unit.commit()
    request = replace(
        pg._sign_in_request(
            attempt,
            seed=identity_seed or seed,
            observed_at=now,
            user_id=owner,
            identity_id=identity,
            session_token_hash=digest,
        ),
        verified_auth_time=int(now.timestamp()) - age,
        verified_issued_at=int(now.timestamp()),
    )
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth,
        password_candidate=True,
        research_session_policy=session_policy,
    ) as unit:
        result = unit.gateway.sign_in_existing_binding_and_issue_application_session(
            request
        )
        unit.commit()
    assert result.outcome == "issued" and result.password_policy_applied
    assert result.session_policy_version == session_policy
    assert (result.idle_expires_at, result.absolute_expires_at) == issuance_deadlines(
        session_policy, result.session_created_at, request.verified_auth_time
    )
    return request, result


def values_for(url: URL, roles: Any, receiver: URL, mode: str) -> dict[str, str]:
    values = inputs_for(url, roles)
    values.update(
        {
            "GMI_BFF_RESEARCH_MODE": mode,
            "GMI_BFF_REPORT_MODEL": LUNA_MODEL,
            "GMI_BFF_OPENCRITIC_API_KEY": KEY,
            "GMI_BFF_ISSUER": CONFIG.issuer,
            "GMI_BFF_EXPECTED_ORIGIN": CONFIG.target_origin,
            "GMI_BFF_CALLBACK_URI": CONFIG.target_origin + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": CONFIG.target_origin
            + "/claims/auth0-session-attestation",
            "GMI_BFF_OIDC_ORIGINS": json.dumps([CONFIG.issuer.rstrip("/")]),
            "GMI_BFF_CONNECTION_ID": CONFIG.connection_id,
            "GMI_BFF_PASSWORD_RECOVERY_MODE": "candidate",
            "GMI_BFF_PASSWORD_TENANT": CONFIG.tenant,
            "GMI_BFF_PASSWORD_KEY_ID": CONFIG.key_id,
            "GMI_BFF_PASSWORD_HMAC_KEY": base64.urlsafe_b64encode(CONFIG.key)
            .rstrip(b"=")
            .decode(),
            "GMI_BFF_PASSWORD_DATABASE_URL": receiver.update_query_dict(
                {"sslmode": "disable", "connect_timeout": "5"}
            ).render_as_string(hide_password=False),
        }
    )
    return values


def ledger(admin: Any) -> tuple[int, int, int, int]:
    with admin.connect() as c:
        row = c.execute(
            text(
                "SELECT spent_units,held_units,active_count "
                "FROM gmi.research_cost_control"
            )
        ).one()
        count = c.scalar(text("SELECT count(*) FROM gmi.research_cost_operations"))
    return (*map(int, row), int(count))


def configure(runtime: Any, owner: UUID | None) -> None:
    with Session(runtime.operator_engine) as session:
        if owner is None:
            configure_synthetic_cost(
                session,
                current_cost_policy(synthetic=True),
                limit=100_000_000_000,
                concurrent=4,
                enabled=True,
            )
        else:
            session.execute(
                text(
                    "SELECT gmi.configure_research_cost("
                    "NULL,0,1,false,:owner,100000000000,4,true)"
                ),
                {"owner": owner},
            )
        session.commit()
