"""Verify remembered login, management confirmation and revocation on synthetic data."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from secrets import token_hex
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.authentication.research_session_policy import V3, V4
from game_market_intel.authentication.session_security import (
    _derive_user_session_set_advisory_lock_key,
)
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.device_session_issuance import (
    DEADLINE_SIGNATURE,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import administration_grant_cases as grants
from tools.verification import administration_identity_cases as management
from tools.verification import device_session_http_cases
from tools.verification import postgresql_foundation as pg
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import (
    issue as issue_password_session,
)


def verify(resources):
    """Use a management owner and a separate ordinary owner in one database."""
    admin, runtime, url, _, _, _, owners = resources
    owner = owners[0]
    gateway = gateway_for(resources, NEW, absent_first=False)
    with admin.connect() as c:
        assert c.scalar(text("SELECT version FROM gmi.password_security_policy")) == V3
        identity = c.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:u"
            ),
            {"u": owner},
        )
        permitted = c.scalars(
            text(
                "SELECT rolname FROM pg_roles WHERE rolname LIKE 'gmi%runtime' "
                "AND has_function_privilege(oid,:sig,'EXECUTE')"
            ),
            {"sig": "gmi." + DEADLINE_SIGNATURE},
        ).all()
        assert not permitted

    def issue(destination, device_mode=None, before_consume=None, auth_age=2):
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            return issue_password_session(
                runtime,
                owner,
                identity,
                931,
                V3,
                revalidate=gateway.ensure,
                destination=destination,
                device_mode=device_mode,
                before_consume=before_consume,
                auth_age=auth_age,
            )

    def stored(session_id):
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT s.absolute_expires_at,s.idle_expires_at,e.deadline,"
                    "e.policy_version,e.authorization_attempt_id "
                    "FROM gmi.application_sessions s "
                    "JOIN gmi.password_session_evidence e USING(session_id) "
                    "WHERE s.user_id=:owner AND s.session_id=:session"
                ),
                {"owner": owner, "session": session_id},
            ).one()

    normal_request, normal = issue("research")
    assert normal.session_policy_version == V3
    assert normal.absolute_expires_at == datetime.fromtimestamp(
        normal_request.verified_auth_time, UTC
    ) + timedelta(hours=4)
    assert normal.idle_expires_at == normal.session_created_at + timedelta(hours=1)

    request, device = issue("research_device", "start", auth_age=30)
    end = datetime.fromtimestamp(request.verified_auth_time, UTC) + timedelta(days=7)
    assert device.session_policy_version == V4
    assert device.idle_expires_at == device.absolute_expires_at == end
    assert tuple(stored(device.session_id)) == (
        end,
        end,
        end,
        V4,
        request.authorization_attempt_id,
    )

    for active in (False, True, False):
        touch = pg._current_session_touch_request(
            user_id=owner,
            session_id=device.session_id,
            token_hash=request.session_token_hash,
            lock_key=_derive_user_session_set_advisory_lock_key(owner),
            observed_at=datetime.now(UTC),
        )
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
            research_session_policy=V3,
            revalidate=gateway.ensure,
        ) as unit:
            state = unit.gateway.touch_current_application_session(
                replace(touch, business_activity=active)
            )
            assert state.outcome == "available" and state.policy_version == V4
            assert state.idle_expires_at == end
            unit.commit()

    for destination in ("research", "administration_device"):
        with admin.connect() as c:
            count = c.scalar(text("SELECT count(*) FROM gmi.password_session_evidence"))
        try:
            issue(destination, "start" if destination == "research" else "continue")
        except PersistenceError:
            pass
        else:
            raise AssertionError(
                "Device issuance without a bound choice or prior challenge"
            )
        with admin.connect() as c:
            assert (
                c.scalar(text("SELECT count(*) FROM gmi.password_session_evidence"))
                == count
            )

    prior = BusinessSessionAuthorization(
        owner, device.session_id, request.session_token_hash, end, V4, end
    )
    grants.prepare_grants(resources, targets=(owner,))
    login, secret = "gmi_web_" + uuid4().hex[:12], token_hex(32)
    with admin.begin() as c:
        c.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN PASSWORD '{secret}' "
            "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        )
        c.exec_driver_sql(f"GRANT gmi_administration_runtime TO {login}")
    web = pg.create_postgresql_engine(url.set(username=login, password=secret))
    try:

        def begin(attempt):
            management.invoke(
                web,
                prior,
                management.BEGIN,
                dict(owner=owner, attempt=attempt, request=uuid4()),
            )

        fresh_request, fresh = issue(
            "administration_device", "continue", before_consume=begin, auth_age=0
        )
        assert fresh.session_id != device.session_id
        assert tuple(stored(fresh.session_id)) == (
            end,
            end,
            end,
            V4,
            fresh_request.authorization_attempt_id,
        )
        proof = BusinessSessionAuthorization(
            owner, fresh.session_id, fresh_request.session_token_hash, end, V4, end
        )
        assert (
            management.invoke(
                web,
                proof,
                management.COMPLETE,
                dict(
                    owner=owner,
                    attempt=fresh_request.authorization_attempt_id,
                    request=uuid4(),
                    auth_time=fresh_request.verified_auth_time,
                ),
            )
            is True
        )
        expected = datetime.fromtimestamp(
            fresh_request.verified_auth_time, UTC
        ) + timedelta(hours=24)
        for _ in range(2):
            access = management.invoke(
                web, proof, management.ACCESS, dict(owner=owner, request=uuid4())
            )
            assert (
                access["reauthenticated"] is True
                and access["confirmation_covers_reads"] is True
            )
            assert datetime.fromisoformat(access["sensitive_expires_at"]) == min(
                expected, end
            )

        account_list = text("SELECT gmi.read_administration_accounts(:o,:target,NULL)")
        lookup = dict(o=owner, target=str(owners[1]))
        found = management.invoke(web, proof, account_list, lookup)
        assert [row["user_id"] for row in found["items"]] == [str(owners[1])]
        # Age only the synthetic assurance. The device session still has days left.
        with admin.begin() as c:
            touched = c.execute(
                text(
                    "UPDATE gmi.administration_assurances SET "
                    "authenticated_at=clock_timestamp()-interval '24 hours' "
                    "WHERE owner_user_id=:owner AND session_id=:session"
                ),
                dict(owner=owner, session=fresh.session_id),
            )
            assert touched.rowcount == 1
        expired = management.invoke(
            web, proof, management.ACCESS, dict(owner=owner, request=uuid4())
        )
        assert expired["reauthenticated"] is False
        assert expired["sensitive_expires_at"] is None
        management.refused(web, proof, account_list, lookup)
    finally:
        gateway.close()
        web.dispose()

    asyncio.run(device_session_http_cases.verify(resources))
