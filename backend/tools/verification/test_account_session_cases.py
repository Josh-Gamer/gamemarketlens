"""Real restricted session reads of the synthetic designated-account policy."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_policy import (
    read_account_product_policy,
)
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import issue
from tools.verification.password_session_scenarios import rejected
from tools.verification.test_account_report_cases import verify as report_cases
from tools.verification.test_account_research_cases import verify as research_cases
from tools.verification.test_account_research_cases import verify_rules


def verify(resources, configure):
    admin, runtime, _, _, _, _, owners = resources
    gateway = gateway_for(resources, NEW, absent_first=False)
    proofs = []
    try:
        for index, owner in enumerate(owners):
            with admin.connect() as connection:
                identity = connection.scalar(
                    text(
                        "SELECT external_identity_id FROM gmi.external_identities "
                        "WHERE user_id=:owner"
                    ),
                    {"owner": owner},
                )
            with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
                request, signed = issue(
                    runtime,
                    owner,
                    identity,
                    931 + index,
                    V2,
                    revalidate=gateway.ensure,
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

        def read(proof, owner, *, target=None):
            with (
                authorization_scope(proof),
                runtime.factories.authenticated() as session,
            ):
                set_transaction_local_owner_context(session, owner)
                bind_transaction_authorization(session, owner)
                return read_account_product_policy(session, target or owner)

        for proof in proofs:
            policy = read(proof, proof.owner)
            assert policy.owner_user_id == proof.owner
            assert policy.designated_test_account is True
            verify_rules(policy, exempt=True)
        assert configure("revoke", 2, 1)["enabled"] is False
        revoked = read(proofs[1], owners[1])
        assert revoked.designated_test_account is False
        assert revoked.enrolled_test_account is True
        assert revoked.may_have_exempt_reports is True
        verify_rules(revoked, exempt=False)
        assert configure("grant", 2, 1)["enabled"] is True
        assert read(proofs[1], owners[1]).designated_test_account is True
        # A grant has no qualification expiry. Session expiry remains mandatory.
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.designated_test_accounts "
                    "SET granted_at='1980-01-01T00:00:00Z' WHERE slot=1"
                )
            )
        assert read(proofs[0], owners[0]).designated_test_account is True
        for proof, owner, target in (
            (proofs[0], owners[1], None),
            (proofs[0], owners[0], owners[1]),
            (
                replace(
                    proofs[0],
                    deadline=datetime.now(UTC) - timedelta(seconds=1),
                    idle_deadline=datetime.now(UTC) - timedelta(seconds=2),
                ),
                owners[0],
                None,
            ),
        ):
            rejected(
                lambda: read(proof, owner, target=target),
                (SessionAuthorizationRequired, SQLAlchemyError),
            )
        # Matching the application owner cannot forge the underlying credential.
        rejected(
            lambda: read(replace(proofs[0], credential_digest=b"Z" * 32), owners[0]),
            (SessionAuthorizationRequired, SQLAlchemyError),
        )
        print(
            "Authenticated member/nonmember reads, no qualification expiry, "
            "expired/forged-session and cross-owner denials passed.",
            flush=True,
        )
        research_cases(resources, proofs[0])
        report_cases(resources, proofs, configure)
    finally:
        gateway.close()
