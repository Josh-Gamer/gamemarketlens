"""Real report transactions with frozen session proofs in the task database."""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg


def wait_blocked(admin: Engine, blocker: int) -> None:
    limit = time.monotonic() + 5
    while time.monotonic() < limit:
        with admin.connect() as connection:
            if connection.scalar(
                text(
                    "SELECT EXISTS(SELECT 1 FROM pg_stat_activity "
                    "WHERE :pid=ANY(pg_blocking_pids(pid)))"
                ),
                {"pid": blocker},
            ):
                return
    raise AssertionError("Expected database lock wait was not observed.")


def verify(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    receiver: Engine,
    issue: Callable[..., Any],
    notify: Callable[..., dict[str, Any]],
    passed: Callable[[str], None],
) -> None:
    from tools.verification.password_session_scenarios import APPLY, CONFIG, rejected

    factory = runtime.factories.authenticated
    service = OwnedAutomaticReportHistoryService(
        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory,
            owner_user_id=owner,
        ),
        clock=lambda: datetime.now(UTC),
    )

    def identity(seed: int) -> tuple[UUID, BusinessSessionAuthorization]:
        owner, identity_id = pg._seed_sign_in_identity(
            admin,
            seed=seed,
            now=datetime.now(UTC) - timedelta(hours=1),
        )
        request, result = issue(
            target_owner=owner,
            target_identity=identity_id,
            target_seed=seed,
        )
        return owner, BusinessSessionAuthorization(
            owner,
            request.session_id,
            request.session_token_hash,
            result.absolute_expires_at,
        )

    def snapshot(owner: UUID) -> tuple[Any, ...]:
        with admin.connect() as connection:
            return tuple(
                tuple(
                    connection.execute(
                        text(
                            "SELECT * FROM gmi."
                            + table
                            + " WHERE owner_user_id=:owner ORDER BY report_id"
                            + (",artifact_kind" if table.endswith("artifacts") else "")
                        ),
                        {"owner": owner},
                    ).all()
                )
                for table in ("automatic_reports", "automatic_report_artifacts")
            )

    owner, proof = identity(3)
    other, other_proof = identity(4)
    root = pg._publication_request(31)
    child = pg._publication_request(32, parent=root.run_metadata.report_id)
    other_root = pg._publication_request(41)
    with authorization_scope(proof):
        service.publish(owner, root)
        service.publish(owner, child)
        assert len(service.list(owner)) == 2
        detail = service.read(owner, child.run_metadata.report_id)
        assert detail.report.generation_number == 1
        assert detail.report.parent_report_id == root.run_metadata.report_id
        assert detail.report_json_bytes and detail.report_markdown_bytes
        assert (
            service.read_regeneration_context(
                owner,
                root.run_metadata.report_id,
            ).refinement_kind
            == "initial"
        )
    with authorization_scope(other_proof):
        service.publish(other, other_root)
        rejected(
            lambda: service.read(other, root.run_metadata.report_id),
            (PersistenceNotFoundError,),
        )
        rejected(lambda: service.list(owner), (SessionAuthorizationRequired,))
    retained, other_retained = snapshot(owner), snapshot(other)

    # A real read holds the user serialization lock through its transaction.
    # The notification cannot revoke that already-authorized read retrospectively.
    with (
        authorization_scope(proof),
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory,
            owner_user_id=owner,
        ) as unit,
        ThreadPoolExecutor(max_workers=1) as workers,
    ):
        original = unit.automatic_reports.read_active(root.run_metadata.report_id)
        assert original.report_json_bytes
        assert unit._session is not None
        blocker = unit._session.scalar(text("SELECT pg_backend_pid()"))
        second = int(datetime.now(UTC).timestamp())
        stamp = datetime.fromtimestamp(second, UTC).isoformat().replace("+00:00", "Z")
        pending = workers.submit(notify, 3, stamp, Decimal(second))
        wait_blocked(admin, blocker)
        assert not pending.done()
        unit.rollback()
        assert pending.result(timeout=5)["outcome"] == "applied"
    with authorization_scope(proof):
        for operation in (
            lambda: service.list(owner),
            lambda: service.read(owner, root.run_metadata.report_id),
            lambda: service.read_regeneration_context(
                owner, root.run_metadata.report_id
            ),
            lambda: service.delete(owner, root.run_metadata.report_id),
            lambda: service.publish(owner, pg._publication_request(33)),
            lambda: service.publish(
                owner,
                pg._publication_request(34, parent=root.run_metadata.report_id),
            ),
        ):
            rejected(operation, (SessionAuthorizationRequired,))
    assert snapshot(owner) == retained and snapshot(other) == other_retained
    with authorization_scope(other_proof):
        assert service.read(other, other_root.run_metadata.report_id).report_json_bytes
    passed(
        "report_read_before_notification_then_all_private_paths_reject_A_B_preserved"
    )

    # Reverse serialization: receipt/cutoff owns the user lock first.
    # A completed synthetic model's prepared publication waits, then rejects.
    from uuid import uuid4

    next_owner, next_proof = identity(5)
    prepared = prepare_automatic_report_publication(pg._publication_request(51))

    def publish_after_model() -> None:
        with (
            authorization_scope(next_proof),
            PostgresqlAuthenticatedPersistenceUnitOfWork(
                factory,
                owner_user_id=next_owner,
            ) as unit,
        ):
            unit.automatic_reports.stage_publication(prepared, datetime.now(UTC))
            unit.commit()

    with receiver.connect() as notification:
        second = int(datetime.now(UTC).timestamp())
        stamp = datetime.fromtimestamp(second, UTC)
        result = notification.scalar(
            APPLY,
            dict(
                delivery=uuid4(),
                digest=b"Z" * 32,
                issuer=CONFIG.issuer,
                tenant=CONFIG.tenant,
                connection=CONFIG.connection_id,
                target=CONFIG.target_origin,
                subject="synthetic-existing-subject-5",
                reset=stamp.isoformat().replace("+00:00", "Z"),
                value=Decimal(second),
                cutoff=second,
                sent=stamp,
                received=stamp,
            ),
        )
        assert result["outcome"] == "applied"
        blocker = notification.scalar(text("SELECT pg_backend_pid()"))
        with ThreadPoolExecutor(max_workers=1) as workers:
            pending = workers.submit(
                rejected,
                publish_after_model,
                (SessionAuthorizationRequired,),
            )
            wait_blocked(admin, blocker)
            assert not pending.done()
            notification.commit()
            pending.result(timeout=5)
    assert snapshot(next_owner) == ((), ())
    assert snapshot(owner) == retained and snapshot(other) == other_retained
    passed(
        "notification_before_completed_model_publication_wait_rejects_no_private_save"
    )

    # Explicit deletion remains available to the unaffected owner.
    with authorization_scope(other_proof):
        assert (
            service.delete(other, other_root.run_metadata.report_id).outcome
            == "deleted"
        )
    assert snapshot(owner) == retained
    passed("valid_owner_delete_remains_explicit_and_preserves_other_owner_lineage")
