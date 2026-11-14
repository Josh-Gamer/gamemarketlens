"""Real restricted reader overlap and authorization fences; synthetic data only."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from threading import Barrier
from time import monotonic
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.owned_commercial import OwnedCommercialService
from game_market_intel.services.owned_news import OwnedNewsService
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.private_visual_admission import (
    PrivateVisualAdmission,
)
from game_market_intel.storage.postgresql.saved_read_authorization import (
    require_saved_read_authorization,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_fixtures import request_for


def verify(resources, fixture):
    admin, runtime, *_ = resources
    proofs, originals, *_ = fixture
    proof = proofs[0]
    report = request_for(originals, datetime.now(UTC)).selections[0].report_id
    original = originals[0]
    digest = sha256(original).hexdigest()
    game = bound_visual_game_id(JointReportExport.model_validate_json(original))
    assert game is not None
    with admin.connect() as connection:
        trial = connection.scalar(
            text("SELECT trial_id FROM gmi.research_trials WHERE owner_user_id=:owner"),
            dict(owner=proof.owner),
        )
    assert trial is not None

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )

    history = OwnedAutomaticReportHistoryService(
        factory, clock=lambda: datetime.now(UTC)
    )
    strategy = OwnedStrategyService(factory)
    news = OwnedNewsService(factory)
    commercial = OwnedCommercialService(factory)
    translations = OwnedReportTranslationService(factory)
    visual = PrivateVisualAdmission(factory, trial)

    @contextmanager
    def transaction(selected=proof):
        with (
            authorization_scope(selected),
            Session(runtime.authenticated_engine) as session,
        ):
            bind_transaction_authorization(session, selected.owner)
            session.execute(text("SET LOCAL lock_timeout='250ms'"))
            session.execute(text("SET LOCAL statement_timeout='2s'"))
            try:
                yield session
            finally:
                session.rollback()

    def nested_read():
        with factory(proof.owner) as uow:
            assert uow.daily_products.read_saved(uuid4()) is None
            assert (
                uow.strategy.read_collection_bytes(report, uuid4(), shared_read=True)
                is None
            )
            assert uow.strategy.read_product_snapshot(report, shared_read=True) is None
            uow.rollback()

    def artwork():
        status = visual.artwork_status(proof.owner, report, digest, game, "web")
        assert status.state in {"not_started", "unavailable"}
        reader, clear = visual.saved_reader(proof.owner, report, digest, game, "web")
        try:
            assert reader(False).state in {"not_saved", "denied"}
        finally:
            clear()

    readers = {
        "report": lambda: history.read(proof.owner, report),
        "strategy": lambda: strategy.read(proof.owner, report),
        "news": lambda: news.read(proof.owner, report),
        "commercial": lambda: commercial.read(
            proof.owner, report, channel="web", check=lambda: None
        ),
        "translation": lambda: translations.read(proof.owner, report),
        "translation_version": lambda: translations.read_language(
            proof.owner, report, "zh-CN"
        ),
        "artwork_status_and_saved_image": artwork,
        "nested_product_and_collection": nested_read,
    }
    before = snapshot_data(admin)
    barrier = Barrier(len(readers))

    def run(name, action):
        with authorization_scope(proof):
            barrier.wait(timeout=5)
            started = monotonic()
            action()
            return dict(reader=name, elapsed_ms=round((monotonic() - started) * 1000))

    # Keep both the owner/session authorization and original row fences held.
    # Any overlooked exclusive nested read fails at its unchanged lock timeout.
    with transaction() as holder:
        require_saved_read_authorization(holder, proof.owner)
        # The translation inspect entry takes a shared original-row lock under
        # its existing definer role. Runtime SELECT FOR SHARE also requires
        # UPDATE RLS and must retain the original exclusive mutation guard.
        holder.execute(
            text(
                "SELECT gmi.report_translation_command("
                ":owner,:report,NULL,'inspect',NULL,NULL,NULL,NULL,NULL)"
            ),
            dict(owner=proof.owner, report=report),
        ).scalar_one()
        with ThreadPoolExecutor(max_workers=len(readers)) as pool:
            futures = [
                pool.submit(run, name, action) for name, action in readers.items()
            ]
            observed = [future.result(timeout=20) for future in futures]
        for role, statement, params in (
            (
                "runtime",
                "SELECT gmi.password_business_guard(:owner)",
                dict(owner=proof.owner),
            ),
            (
                "runtime",
                "DELETE FROM gmi.automatic_reports "
                "WHERE owner_user_id=:owner AND report_id=:report RETURNING report_id",
                dict(owner=proof.owner, report=report),
            ),
            (
                "observer",
                "SELECT session_id FROM gmi.application_sessions "
                "WHERE session_id=:session FOR UPDATE NOWAIT",
                dict(session=proof.session),
            ),
            (
                "observer",
                "SELECT report_id FROM gmi.automatic_reports "
                "WHERE owner_user_id=:owner AND report_id=:report FOR UPDATE NOWAIT",
                dict(owner=proof.owner, report=report),
            ),
        ):
            context = transaction() if role == "runtime" else admin.connect()
            with context as writer:
                try:
                    writer.execute(text(statement), params).all()
                except DBAPIError as error:
                    assert getattr(error.orig, "sqlstate", None) == "55P03"
                else:
                    raise AssertionError("Mutation bypassed saved-reader fence.")
    assert snapshot_data(admin) == before

    guard = text("SELECT gmi.password_saved_read_guard(:owner)")
    for invalid in (
        replace(proof, credential_digest=b"x" * 32),
        replace(proof, session=uuid4()),
    ):
        with transaction(invalid) as session:
            assert session.scalar(guard, dict(owner=proof.owner)) is False
    with transaction(proofs[1]) as foreign:
        assert foreign.scalar(guard, dict(owner=proof.owner)) is False
        assert (
            foreign.scalar(
                text(
                    "SELECT count(*) FROM gmi.automatic_reports WHERE report_id=:report"
                ),
                dict(report=report),
            )
            == 0
        )
    with admin.begin() as writer:
        writer.execute(
            text(
                "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
                "WHERE session_id=:session"
            ),
            dict(session=proof.session),
        )
        with transaction() as reader:
            try:
                reader.execute(guard, dict(owner=proof.owner)).all()
            except DBAPIError as error:
                assert getattr(error.orig, "sqlstate", None) == "55P03"
            else:
                raise AssertionError("Uncommitted session revocation was bypassed.")
    with transaction() as reader:
        assert reader.scalar(guard, dict(owner=proof.owner)) is False
    # The fixture's committed revocation is deliberately retained as evidence.
    return dict(
        concurrent_readers=observed,
        held_shared_authorization=True,
        held_original_share_lock=True,
        independent_fee_and_saved_rows_unchanged=True,
        exclusive_mutation_guard_preserved=True,
        owner_session_report_writer_fences=True,
        invalid_credentials_and_foreign_owner_refused=True,
        in_flight_and_committed_revocation_refused=True,
        synthetic_saved_originals=True,
        populated_c_payload="covered separately by reader snapshot regressions",
        production_calls=0,
        provider_calls=0,
        model_calls=0,
    )
