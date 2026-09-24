"""Observed authorization ordering for joint permits versus revoke/rotation."""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.joint_pg_admission import make_case, occupied
from tools.verification.password_report_boundaries import wait_blocked


def verify(admin: Any, runtime: Any, gates: list[str]) -> None:
    for index, (event, first) in enumerate(
        (event, first)
        for event in ("revoke", "rotation")
        for first in ("permit", "mutation")
    ):
        case = make_case(admin, runtime, 150 + index, 1, 262144)
        operation, run = case.start()
        permit = uuid4()
        values = {
            "run": run.run_id,
            "action": "permit",
            "manifest": run.manifest_id,
            "scope": run.scope_sha256,
            "grant": case.grant.grant_id,
            "permit": permit,
            "stream": "opencritic",
            "key": "detail",
            "bytes": 262144,
        }

        def mutate() -> None:
            with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
                change(unit)
                unit.commit()

        def change(unit: Any) -> None:
            if event == "revoke":
                result = unit.gateway.revoke_current_application_session(
                    pg._current_session_revocation_request(
                        user_id=case.owner,
                        session_id=case.proof.session,
                        token_hash=case.proof.credential_digest,
                        lock_key=810000 + index,
                        observed_at=datetime.now(UTC),
                    )
                )
                assert result.outcome == "revoked"
            else:
                result = unit.gateway.rotate_application_session(
                    pg._rotation_request(
                        user_id=case.owner,
                        session_id=case.proof.session,
                        old_digest=case.proof.credential_digest,
                        new_digest=hashlib.sha256(uuid4().bytes).digest(),
                        observed_at=datetime.now(UTC),
                        user_lock_key=810000 + index,
                        digest_lock_key=820000 + index,
                    )
                )
                assert result.outcome == "rotated"
                assert result.absolute_expires_at == case.proof.deadline

        def denied_permit() -> None:
            with authorization_scope(case.proof):
                with pytest.raises(SessionAuthorizationRequired):
                    JointSourceAdmission(case.factory).permit(
                        run,
                        case.grant.grant_id,
                        "opencritic",
                        "detail",
                        262144,
                    )

        try:
            with ThreadPoolExecutor(max_workers=1) as worker:
                if first == "permit":
                    with (
                        authorization_scope(case.proof),
                        case.factory(case.owner) as unit,
                    ):
                        result = unit.joint_sources.command(values)
                        assert result["outcome"] == "permitted"
                        blocker = unit._session.scalar(text("SELECT pg_backend_pid()"))
                        pending = worker.submit(mutate)
                        wait_blocked(admin, blocker)
                        assert not pending.done()
                        unit.commit()
                        pending.result(timeout=5)
                else:
                    with PostgresqlAuthPersistenceUnitOfWork(
                        runtime.factories.auth
                    ) as unit:
                        change(unit)
                        blocker = unit._session.scalar(text("SELECT pg_backend_pid()"))
                        pending = worker.submit(denied_permit)
                        wait_blocked(admin, blocker)
                        assert not pending.done()
                        unit.commit()
                        pending.result(timeout=5)
            denied_permit()
            count = 1 if first == "permit" else 0
            assert occupied(admin, case) == (count, count * 262144, count)
            if count:
                with authorization_scope(case.proof):
                    JointSourceAdmission(case.factory).command(
                        run,
                        "finish",
                        permit=permit,
                    )
        finally:
            case.close(operation, run)
        gates.append("joint_observed_" + event + "_" + first + "_first_no_replay")
        print(gates[-1] + ": PASS", flush=True)
