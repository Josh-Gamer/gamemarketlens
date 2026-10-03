"""Real SQL account revocation during a synthetic translation response."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import insert, select, text

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationExecutionFailed,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.report_translation_execution_cases import Wire


def verify_lifecycle(resources, proof, originals):
    admin, runtime, _, _, _, _, owners = resources
    owner = proof.owner
    assert owner == owners[1] and owner != owners[0]
    bindings = [TranslationBinding.for_original(owner, raw) for raw in originals]
    # Two synthetic roots are copied only inside this labelled, fresh task database.
    with admin.begin() as c:
        for table in (
            AutomaticReportRow.__table__,
            AutomaticReportArtifactRow.__table__,
        ):
            rows = (
                c.execute(
                    select(table).where(
                        table.c.owner_user_id == owners[0],
                        table.c.report_id.in_(
                            [binding.report_id for binding in bindings]
                        ),
                    )
                )
                .mappings()
                .all()
            )
            assert len(rows) == (2 if table.name == "automatic_reports" else 4)
            for row in rows:
                c.execute(insert(table).values(**dict(row, owner_user_id=owner)))

    service = OwnedReportTranslationService(
        lambda target: PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )
    )

    def totals():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT spent_units,held_units,active_count "
                    "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
                ),
                {"o": owner},
            ).one()

    before = totals()
    with authorization_scope(proof):
        first_wire = Wire(admin)
        completed = service.execute(owner, bindings[0].report_id, client=first_wire)
    assert completed.saved is not None and completed.attempt is not None
    assert len(first_wire.requests) == 1
    first_cost = completed.attempt.settled_usd_nano
    assert first_cost is not None and first_cost > 0
    assert totals() == (before[0] + first_cost, before[1], before[2])

    class DisablingWire(Wire):
        def create(self, **request):
            response = super().create(**request)
            now = datetime.now(UTC)
            # The real operator function commits while no model IO lock is held.
            with runtime.operator_engine.begin() as c:
                c.exec_driver_sql("SET LOCAL lock_timeout='1s'")
                c.scalar(
                    text(
                        "SELECT gmi.disable_account(:request,:owner,"
                        "'disable_preserve_data','author_verified_request',:start,:end)"
                    ),
                    {
                        "request": uuid4(),
                        "owner": owner,
                        "start": now - timedelta(minutes=1),
                        "end": now + timedelta(minutes=10),
                    },
                )
            return response

    wire = DisablingWire(admin)
    with authorization_scope(proof):
        try:
            service.execute(owner, bindings[1].report_id, client=wire)
        except TranslationExecutionFailed as error:
            attempt = error.attempt
        else:
            raise AssertionError(
                "A disabled account published its in-flight translation."
            )
    assert len(wire.requests) == 1
    assert attempt is not None and attempt.progress == "failed_after_settlement"
    assert attempt.settled_usd_nano == first_cost
    assert totals() == (before[0] + 2 * first_cost, before[1], before[2])
    stable = totals()
    with authorization_scope(proof):
        for binding in bindings:
            try:
                service.read(owner, binding.report_id)
            except SessionAuthorizationRequired:
                pass
            else:
                raise AssertionError(
                    "A revoked session read original or translated bytes."
                )
        try:
            service.execute(
                owner,
                bindings[1].report_id,
                client=wire,
                prior_attempt=attempt.attempt_id,
            )
        except SessionAuthorizationRequired:
            pass
        else:
            raise AssertionError("A revoked account reserved another model call.")
    assert len(wire.requests) == 1 and totals() == stable

    def original_bytes():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT report_id,artifact_kind,content,sha256 "
                    "FROM gmi.automatic_report_artifacts WHERE owner_user_id=:o "
                    "AND report_id IN (:first,:second) ORDER BY report_id,artifact_kind"
                ),
                {
                    "o": owner,
                    "first": bindings[0].report_id,
                    "second": bindings[1].report_id,
                },
            ).all()

    retained = original_bytes()
    assert len(retained) == 4
    for binding, raw in zip(bindings, originals, strict=True):
        assert (
            next(
                bytes(row[2])
                for row in retained
                if row[0] == binding.report_id and row[1] == "json"
            )
            == raw
        )
    with admin.connect() as c:
        assert (
            c.scalar(
                text("SELECT status FROM gmi.users WHERE user_id=:o"), {"o": owner}
            )
            == "disabled"
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.report_translation_artifacts "
                    "WHERE owner_user_id=:o"
                ),
                {"o": owner},
            )
            == 1
        )
        assert (
            c.scalar(
                text(
                    "SELECT eligible FROM gmi.research_cost_owners "
                    "WHERE owner_user_id=:o"
                ),
                {"o": owner},
            )
            is False
        )
    # Exercise only the additive deletion trigger, not a full account-erasure workflow.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.users SET status='deleted',deleted_at=clock_timestamp() "
                "WHERE user_id=:o"
            ),
            {"o": owner},
        )
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.report_translation_artifacts "
                    "WHERE owner_user_id=:o"
                ),
                {"o": owner},
            )
            == 0
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.report_translation_attempts "
                    "WHERE owner_user_id=:o AND settled_usd_nano=:billed"
                ),
                {"o": owner, "billed": first_cost},
            )
            == 2
        )
    assert original_bytes() == retained and totals() == stable
    print(
        "Translation lifecycle PG: committed account disablement during model IO "
        "prevents publication/retry/read; known usage settled once; original bytes "
        "preserved; deletion trigger purges derived prose but retains receipts PASS",
        flush=True,
    )
