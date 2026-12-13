"""One explicit synchronous SQLAlchemy Session per persistence unit of work."""

from __future__ import annotations

from collections.abc import Callable
from types import TracebackType
from typing import Literal, Self
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.storage.auth import AuthPersistenceGateway
from game_market_intel.storage.authenticated_ports import (
    AuthenticatedAccountRepository,
    AuthenticatedApplicationSessionRepository,
    AuthenticatedExternalIdentityRepository,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceError,
    PersistenceUnitOfWorkStateError,
    PersistenceValidationError,
)
from game_market_intel.storage.ports import (
    AccountRepository,
    ApplicationSessionRepository,
    ExternalIdentityRepository,
)
from game_market_intel.storage.postgresql.account_repositories import (
    PostgresqlAccountRepository,
    PostgresqlApplicationSessionRepository,
    PostgresqlExternalIdentityRepository,
)
from game_market_intel.storage.postgresql.auth_gateway import (
    PostgresqlAuthPersistenceGateway,
)
from game_market_intel.storage.postgresql.authenticated_repositories import (
    PostgresqlAuthenticatedAccountRepository,
    PostgresqlAuthenticatedApplicationSessionRepository,
    PostgresqlAuthenticatedExternalIdentityRepository,
)
from game_market_intel.storage.postgresql.commercial_report import (
    PostgresqlCommercialReportRepository,
)
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.error_translation import (
    translate_postgresql_error,
)
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore
from game_market_intel.storage.postgresql.gamalytic_collection import (
    PostgresqlGamalyticCollectionRepository,
)
from game_market_intel.storage.postgresql.joint_sources import (
    PostgresqlJointSourceRepository,
)
from game_market_intel.storage.postgresql.market_versions import (
    PostgresqlMarketVersions,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)
from game_market_intel.storage.postgresql.model_queue import (
    PostgresqlModelQueueRepository,
)
from game_market_intel.storage.postgresql.news_collection import (
    PostgresqlNewsCollectionRepository,
)
from game_market_intel.storage.postgresql.news_cost_execution import (
    PostgresqlNewsModelCostRepository,
)
from game_market_intel.storage.postgresql.news_outcome import (
    PostgresqlNewsOutcomeRepository,
)
from game_market_intel.storage.postgresql.news_projection import (
    PostgresqlNewsProjectionRepository,
)
from game_market_intel.storage.postgresql.official_web_admission import (
    PostgresqlOfficialWebRegistrationRepository,
)
from game_market_intel.storage.postgresql.official_web_budget_repository import (
    PostgresqlOfficialWebBudgetRepository,
)
from game_market_intel.storage.postgresql.official_web_completion import (
    PostgresqlOfficialWebCompletionRepository,
    PostgresqlOfficialWebMoneyRepository,
)
from game_market_intel.storage.postgresql.official_web_credits import (
    PostgresqlOfficialWebCreditRepository,
)
from game_market_intel.storage.postgresql.official_web_owned import (
    PostgresqlOfficialWebCollectionRepository,
)
from game_market_intel.storage.postgresql.official_web_wait_repository import (
    PostgresqlOfficialWebWaitRepository,
)
from game_market_intel.storage.postgresql.paired_report_ledger import (
    FollowupLedger,
    PairedReportLedger,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.pre_auth_resolver import (
    PostgresqlPreAuthResolver,
)
from game_market_intel.storage.postgresql.price_refresh import PostgresqlPriceRefresh
from game_market_intel.storage.postgresql.product_job_repository import (
    PostgresqlProductJobRepository,
)
from game_market_intel.storage.postgresql.quality_study import PostgresqlQualityStudy
from game_market_intel.storage.postgresql.report_history_repositories import (
    PostgresqlAutomaticReportRepository,
)
from game_market_intel.storage.postgresql.report_translation import (
    PostgresqlReportTranslationRepository,
)
from game_market_intel.storage.postgresql.research_cost import (
    PostgresqlResearchCostRepository,
)
from game_market_intel.storage.postgresql.research_trial import (
    PostgresqlResearchTrialRepository,
)
from game_market_intel.storage.postgresql.saved_event_review import (
    PostgresqlSavedEventReviewRepository,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
    AuthPostgresqlSessionFactory,
    PreAuthPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.source_queue import (
    PostgresqlSourceQueueRepository,
)
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from game_market_intel.storage.pre_auth import PreAuthResolver

_State = Literal["new", "active", "closed"]
_TerminalOutcome = Literal["commit", "rollback"]


class PostgresqlPersistenceUnitOfWork:
    """Own one top-level transaction attempt and its three repositories."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._state: _State = "new"
        self._terminal_outcome: _TerminalOutcome | None = None
        self._session: Session | None = None
        self._users: PostgresqlAccountRepository | None = None
        self._external_identities: PostgresqlExternalIdentityRepository | None = None
        self._application_sessions: PostgresqlApplicationSessionRepository | None = None

    @property
    def users(self) -> AccountRepository:
        self._assert_repository_active()
        assert self._users is not None
        return self._users

    @property
    def external_identities(self) -> ExternalIdentityRepository:
        self._assert_repository_active()
        assert self._external_identities is not None
        return self._external_identities

    @property
    def application_sessions(self) -> ApplicationSessionRepository:
        self._assert_repository_active()
        assert self._application_sessions is not None
        return self._application_sessions

    def __enter__(self) -> Self:
        if self._state != "new":
            raise PersistenceUnitOfWorkStateError()
        session = self._session_factory()
        self._session = session
        self._terminal_outcome = None
        self._state = "active"
        self._users = PostgresqlAccountRepository(
            session,
            self._assert_repository_active,
        )
        self._external_identities = PostgresqlExternalIdentityRepository(
            session,
            self._assert_repository_active,
        )
        self._application_sessions = PostgresqlApplicationSessionRepository(
            session,
            self._assert_repository_active,
        )
        return self

    def _assert_repository_active(self) -> None:
        if self._state != "active" or self._terminal_outcome is not None:
            raise PersistenceUnitOfWorkStateError()

    def _terminal_session(self) -> Session:
        self._assert_repository_active()
        assert self._session is not None
        return self._session

    def commit(self) -> None:
        session = self._terminal_session()
        try:
            session.commit()
        except SQLAlchemyError as error:
            translated = translate_postgresql_error(error)
            self._terminal_outcome = "rollback"
            try:
                session.rollback()
            except SQLAlchemyError as rollback_error:
                translated = translate_postgresql_error(rollback_error)
            raise translated from None
        self._terminal_outcome = "commit"

    def rollback(self) -> None:
        session = self._terminal_session()
        self._terminal_outcome = "rollback"
        try:
            session.rollback()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if self._state != "active" or self._session is None:
            raise PersistenceUnitOfWorkStateError()
        session = self._session
        cleanup_error: PersistenceError | None = None
        try:
            if self._terminal_outcome is None:
                try:
                    session.rollback()
                except SQLAlchemyError as error:
                    cleanup_error = translate_postgresql_error(error)
        finally:
            try:
                session.close()
            except SQLAlchemyError as error:
                if cleanup_error is None:
                    cleanup_error = translate_postgresql_error(error)
            self._session = None
            self._users = None
            self._external_identities = None
            self._application_sessions = None
            self._state = "closed"
        if exc_type is None and cleanup_error is not None:
            raise cleanup_error from None
        return False


class PostgresqlAuthenticatedPersistenceUnitOfWork:
    """Own one owner-bound authenticated transaction and restricted facade set."""

    def __init__(
        self,
        session_factory: AuthenticatedPostgresqlSessionFactory,
        *,
        owner_user_id: UUID,
        revalidate: Callable[[UUID], None] | None = None,
    ) -> None:
        self._revalidate = revalidate
        if not isinstance(session_factory, AuthenticatedPostgresqlSessionFactory):
            raise PersistenceValidationError()
        if not isinstance(owner_user_id, UUID):
            raise PersistenceValidationError()
        self._session_factory = session_factory
        self._owner_user_id = owner_user_id
        self._state: _State = "new"
        self._terminal_outcome: _TerminalOutcome | None = None
        self._session: Session | None = None
        self._users: PostgresqlAuthenticatedAccountRepository | None = None
        self._external_identities: (
            PostgresqlAuthenticatedExternalIdentityRepository | None
        ) = None
        self._application_sessions: (
            PostgresqlAuthenticatedApplicationSessionRepository | None
        ) = None
        self._automatic_reports: PostgresqlAutomaticReportRepository | None = None

    def bound_saved_visual_queries(self) -> None:
        """Bound both the canonical read and the durable command in this scope."""
        self._assert_repository_active()
        assert self._session is not None
        self._session.execute(text("SET LOCAL statement_timeout = '1s'"))
        self._session.execute(text("SET LOCAL lock_timeout = '250ms'"))

    def private_visual_configuration(
        self, trial: UUID, report: str, digest: str, game: int
    ) -> dict[str, object] | None:
        self.bound_saved_visual_queries()
        assert self._session is not None
        result = self._session.execute(
            text("SELECT gmi.private_report_visual(:trial,:report,:digest,:game)"),
            {"trial": trial, "report": report, "digest": digest, "game": game},
        ).scalar_one()
        if result is not None and not isinstance(result, dict):
            raise ValueError("Private visual configuration unavailable.")
        return result

    def read_saved_image(
        self, trial: UUID, report: str, digest: str, game: int, use: str, check: bool
    ) -> tuple[object, object, object]:
        """The dedicated SQL interface cannot create grants or acquire bytes."""
        self.bound_saved_visual_queries()
        assert self._session is not None
        row = self._session.execute(
            text(
                "SELECT state,configuration,payload FROM gmi.read_saved_report_image("
                ":trial,:report,:digest,:game,:use,:check)"
            ),
            dict(
                trial=trial,
                report=report,
                digest=digest,
                game=game,
                use=use,
                check=check,
            ),
        ).one()
        return row[0], row[1], row[2]

    def read_artwork_status(
        self, trial: UUID, report: str, digest: str, game: int, use: str
    ) -> object:
        self.bound_saved_visual_queries()
        assert self._session is not None
        return self._session.execute(
            text(
                "SELECT gmi.read_saved_artwork_status("
                ":trial,:report,:digest,:game,:use)"
            ),
            dict(trial=trial, report=report, digest=digest, game=game, use=use),
        ).scalar_one()

    def record_artwork_outcome(
        self, document: str, use: str, claim: UUID, state: str
    ) -> bool:
        self.bound_saved_visual_queries()
        assert self._session is not None
        return (
            self._session.execute(
                text(
                    "SELECT gmi.record_saved_artwork_outcome("
                    "CAST(:document AS jsonb),:use,:claim,:state)"
                ),
                dict(document=document, use=use, claim=claim, state=state),
            ).scalar_one()
            is True
        )

    def prepared_visual_command(
        self,
        trial: UUID,
        manifest: UUID,
        digest: str,
        game: int,
        claim: UUID,
        *,
        consume: bool,
    ) -> bool:
        self.bound_saved_visual_queries()
        assert self._session is not None
        return (
            self._session.execute(
                text(
                    "SELECT gmi.prepared_identity_visual("
                    ":trial,:manifest,:digest,:game,:claim,:consume)"
                ),
                dict(
                    trial=trial,
                    manifest=manifest,
                    digest=digest,
                    game=game,
                    claim=claim,
                    consume=consume,
                ),
            ).scalar_one()
            is True
        )

    def saved_visual_command(
        self, document: str, use: str, claim: UUID, *, consume: bool
    ) -> bool:
        """A short transaction; commit consumption before credentials or HTTP."""
        self.bound_saved_visual_queries()
        assert self._session is not None
        return (
            self._session.execute(
                text(
                    "SELECT gmi.saved_report_visual_command("
                    "CAST(:document AS jsonb),:use,:claim,:consume)"
                ),
                {"document": document, "use": use, "claim": claim, "consume": consume},
            ).scalar_one()
            is True
        )

    def saved_visual_cache(
        self,
        document: str,
        use: str,
        action: str,
        claim: UUID | None = None,
        payload: bytes | None = None,
    ) -> bytes | None:
        self.bound_saved_visual_queries()
        assert self._session is not None
        result = self._session.execute(
            text(
                "SELECT gmi.saved_report_visual_cache("
                "CAST(:document AS jsonb),:use,:action,:claim,:payload)"
            ),
            dict(
                document=document, use=use, action=action, claim=claim, payload=payload
            ),
        ).scalar_one()
        if result is not None and not isinstance(result, bytes):
            raise ValueError("Private visual cache unavailable.")
        return result

    @property
    def joint_sources(self) -> PostgresqlJointSourceRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlJointSourceRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def research_trial(self) -> PostgresqlResearchTrialRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlResearchTrialRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def model_executions(self) -> PostgresqlModelExecutionRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlModelExecutionRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def daily_products(self) -> PostgresqlDailyProductRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlDailyProductRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def product_jobs(self) -> PostgresqlProductJobRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlProductJobRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def model_queue(self) -> PostgresqlModelQueueRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlModelQueueRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def source_queue(self) -> PostgresqlSourceQueueRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlSourceQueueRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def research_cost(self) -> PostgresqlResearchCostRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlResearchCostRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def gamalytic_collection(self) -> PostgresqlGamalyticCollectionRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlGamalyticCollectionRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def news_collection(self) -> PostgresqlNewsCollectionRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlNewsCollectionRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def news_projections(self) -> PostgresqlNewsProjectionRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlNewsProjectionRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def news_model_cost(self) -> PostgresqlNewsModelCostRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlNewsModelCostRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def saved_event_reviews(self) -> PostgresqlSavedEventReviewRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlSavedEventReviewRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def news_outcomes(self) -> PostgresqlNewsOutcomeRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlNewsOutcomeRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def commercial_reports(self) -> PostgresqlCommercialReportRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlCommercialReportRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def official_web_money(self) -> PostgresqlOfficialWebMoneyRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlOfficialWebMoneyRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def official_web_products(self) -> PostgresqlOfficialWebCompletionRepository:
        """Money completion only; this facade cannot start or dispatch sources."""
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlOfficialWebCompletionRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def official_web_credits(self) -> PostgresqlOfficialWebCreditRepository:
        """Credit completion only; USD and execution remain separately guarded."""
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlOfficialWebCreditRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def official_web_budget(self) -> PostgresqlOfficialWebBudgetRepository:
        """Matched-usage completion only; retains the original execution proof."""
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlOfficialWebBudgetRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def official_web_registration(self) -> PostgresqlOfficialWebRegistrationRepository:
        """Fresh registration only; outer commit precedes collection authority."""
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlOfficialWebRegistrationRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def official_web_collection(self) -> PostgresqlOfficialWebCollectionRepository:
        """Registered transitions only; distinct from money-only completion."""
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlOfficialWebCollectionRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def official_web_wait(self) -> PostgresqlOfficialWebWaitRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlOfficialWebWaitRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def report_translation(self) -> PostgresqlReportTranslationRepository:
        self._assert_repository_active()
        assert self._session is not None
        return PostgresqlReportTranslationRepository(
            self._session, self._owner_user_id, self._assert_repository_active
        )

    @property
    def paired_report(self) -> PairedReportLedger:
        return PairedReportLedger(
            self._terminal_session(),
            self._owner_user_id,
            self._assert_repository_active,
        )

    @property
    def paired_followup(self) -> FollowupLedger:
        return FollowupLedger(
            self._terminal_session(),
            self._owner_user_id,
            self._assert_repository_active,
        )

    @property
    def evaluation(self) -> EvaluationStore:
        """Current authorized study only. No operation on construction."""
        return EvaluationStore(
            self._terminal_session(),
            self._owner_user_id,
            self._assert_repository_active,
        )

    @property
    def quality_study(self) -> PostgresqlQualityStudy:
        """Original 17-case trial."""
        return PostgresqlQualityStudy(
            self._terminal_session(),
            self._owner_user_id,
            self._assert_repository_active,
        )

    @property
    def price_refresh(self) -> PostgresqlPriceRefresh:
        return PostgresqlPriceRefresh(
            self._terminal_session(),
            self._owner_user_id,
            self._assert_repository_active,
        )

    @property
    def market_versions(self) -> PostgresqlMarketVersions:
        return PostgresqlMarketVersions(
            self._terminal_session(),
            self._owner_user_id,
            self._assert_repository_active,
        )

    @property
    def strategy(self) -> PostgresqlStrategyRepository:
        return PostgresqlStrategyRepository(
            self._terminal_session(),
            self._owner_user_id,
            self._assert_repository_active,
        )

    @property
    def automatic_reports(self) -> PostgresqlAutomaticReportRepository:
        self._assert_repository_active()
        assert self._automatic_reports is not None
        return self._automatic_reports

    @property
    def owner_user_id(self) -> UUID:
        return self._owner_user_id

    @property
    def users(self) -> AuthenticatedAccountRepository:
        self._assert_repository_active()
        assert self._users is not None
        return self._users

    @property
    def external_identities(self) -> AuthenticatedExternalIdentityRepository:
        self._assert_repository_active()
        assert self._external_identities is not None
        return self._external_identities

    @property
    def application_sessions(self) -> AuthenticatedApplicationSessionRepository:
        self._assert_repository_active()
        assert self._application_sessions is not None
        return self._application_sessions

    def __enter__(self) -> Self:
        if self._state != "new":
            raise PersistenceUnitOfWorkStateError()
        from game_market_intel.authentication.business_session import (
            current_authorization,
        )
        from game_market_intel.authentication.password_revalidation_scope import (
            completing_only,
            protected_session,
        )

        if self._revalidate is not None and not completing_only():
            proof = current_authorization()
            if proof is None:
                self._revalidate(self._owner_user_id)
            else:
                with protected_session(
                    proof.owner, proof.session, proof.credential_digest
                ):
                    self._revalidate(self._owner_user_id)
        try:
            session = self._session_factory()
        except SQLAlchemyError as error:
            self._state = "closed"
            self._terminal_outcome = "rollback"
            raise translate_postgresql_error(error) from None
        self._session = session
        self._terminal_outcome = None
        try:
            session.begin()
            # Set the same local limits, owner and execution proof together.
            # Operation-specific repositories keep their explicit bounded limits.
            bind_transaction_authorization(session, self._owner_user_id)
        except (PersistenceError, SessionAuthorizationRequired) as error:
            self._close_after_entry_failure(session, error)
        except SQLAlchemyError as error:
            self._close_after_entry_failure(
                session,
                translate_postgresql_error(error),
            )

        broad_users = PostgresqlAccountRepository(
            session,
            self._assert_repository_active,
        )
        broad_external_identities = PostgresqlExternalIdentityRepository(
            session,
            self._assert_repository_active,
        )
        self._users = PostgresqlAuthenticatedAccountRepository(
            self._owner_user_id,
            broad_users,
        )
        self._external_identities = PostgresqlAuthenticatedExternalIdentityRepository(
            self._owner_user_id,
            broad_external_identities,
        )
        self._application_sessions = (
            PostgresqlAuthenticatedApplicationSessionRepository(
                self._owner_user_id,
                session,
                self._assert_repository_active,
            )
        )
        self._automatic_reports = PostgresqlAutomaticReportRepository(
            session,
            owner_user_id=self._owner_user_id,
            assert_active=self._assert_repository_active,
        )
        self._state = "active"
        return self

    def _close_after_entry_failure(
        self,
        session: Session,
        original_error: PersistenceError | SessionAuthorizationRequired,
    ) -> None:
        translated = original_error
        try:
            session.rollback()
        except SQLAlchemyError as rollback_error:
            translated = translate_postgresql_error(rollback_error)
        try:
            session.close()
        except SQLAlchemyError as close_error:
            translated = translate_postgresql_error(close_error)
        self._clear_references()
        self._terminal_outcome = "rollback"
        self._state = "closed"
        raise translated from None

    def _assert_repository_active(self) -> None:
        if self._state != "active" or self._terminal_outcome is not None:
            raise PersistenceUnitOfWorkStateError()

    def _terminal_session(self) -> Session:
        self._assert_repository_active()
        assert self._session is not None
        return self._session

    def commit(self) -> None:
        session = self._terminal_session()
        try:
            session.commit()
        except SQLAlchemyError as error:
            translated = translate_postgresql_error(error)
            self._terminal_outcome = "rollback"
            try:
                session.rollback()
            except SQLAlchemyError as rollback_error:
                translated = translate_postgresql_error(rollback_error)
            raise translated from None
        self._terminal_outcome = "commit"

    def rollback(self) -> None:
        session = self._terminal_session()
        self._terminal_outcome = "rollback"
        try:
            session.rollback()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _clear_references(self) -> None:
        self._session = None
        self._users = None
        self._external_identities = None
        self._application_sessions = None
        self._automatic_reports = None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if self._state != "active" or self._session is None:
            raise PersistenceUnitOfWorkStateError()
        session = self._session
        cleanup_error: PersistenceError | None = None
        try:
            if self._terminal_outcome is None:
                try:
                    session.rollback()
                except SQLAlchemyError as error:
                    cleanup_error = translate_postgresql_error(error)
        finally:
            try:
                session.close()
            except SQLAlchemyError as error:
                if cleanup_error is None:
                    cleanup_error = translate_postgresql_error(error)
            self._clear_references()
            self._state = "closed"
        if exc_type is None and cleanup_error is not None:
            raise cleanup_error from None
        return False


class PostgresqlAuthPersistenceUnitOfWork:
    """Own one function-only AuthDB-1 transaction and terminal gateway."""

    def __init__(
        self,
        session_factory: AuthPostgresqlSessionFactory,
        *,
        password_candidate: bool = False,
        research_session_policy: str = "r5-fresh-auth-300-v1",
        revalidate: Callable[[UUID], None] | None = None,
    ) -> None:
        self._revalidate = revalidate
        self._research_session_policy = research_session_policy
        if (
            not isinstance(session_factory, AuthPostgresqlSessionFactory)
            or type(password_candidate) is not bool
        ):
            raise PersistenceValidationError()
        self._session_factory = session_factory
        self._password_candidate = password_candidate
        self._state: _State = "new"
        self._terminal_outcome: _TerminalOutcome | None = None
        self._session: Session | None = None
        self._gateway: PostgresqlAuthPersistenceGateway | None = None

    def __repr__(self) -> str:
        return "PostgresqlAuthPersistenceUnitOfWork()"

    @property
    def gateway(self) -> AuthPersistenceGateway:
        self._assert_gateway_active()
        assert self._gateway is not None
        return self._gateway

    def __enter__(self) -> Self:
        if self._state != "new":
            raise PersistenceUnitOfWorkStateError()
        try:
            session = self._session_factory()
        except SQLAlchemyError as error:
            self._state = "closed"
            self._terminal_outcome = "rollback"
            raise translate_postgresql_error(error) from None
        self._session = session
        self._terminal_outcome = None
        try:
            session.begin()
            # Login/session mutations must not wait indefinitely on another owner.
            session.execute(text("SET LOCAL statement_timeout = '5s'"))
            session.execute(text("SET LOCAL lock_timeout = '1s'"))
        except SQLAlchemyError as error:
            self._close_after_entry_failure(
                session,
                translate_postgresql_error(error),
            )
        self._gateway = PostgresqlAuthPersistenceGateway(
            session,
            self._assert_gateway_active,
            password_candidate=self._password_candidate,
            research_session_policy=self._research_session_policy,
            revalidate=self._revalidate,
        )
        self._state = "active"
        return self

    def _close_after_entry_failure(
        self,
        session: Session,
        original_error: PersistenceError,
    ) -> None:
        selected_error = original_error
        try:
            session.rollback()
        except SQLAlchemyError as rollback_error:
            selected_error = translate_postgresql_error(rollback_error)
        try:
            session.close()
        except SQLAlchemyError:
            pass
        self._clear_references()
        self._terminal_outcome = "rollback"
        self._state = "closed"
        raise selected_error from None

    def _assert_gateway_active(self) -> None:
        if self._state != "active" or self._terminal_outcome is not None:
            raise PersistenceUnitOfWorkStateError()

    def _terminal_session(self) -> Session:
        self._assert_gateway_active()
        assert self._session is not None
        return self._session

    def commit(self) -> None:
        session = self._terminal_session()
        try:
            session.commit()
        except SQLAlchemyError as error:
            selected_error = translate_postgresql_error(error)
            self._terminal_outcome = "rollback"
            try:
                session.rollback()
            except SQLAlchemyError as rollback_error:
                selected_error = translate_postgresql_error(rollback_error)
            raise selected_error from None
        self._terminal_outcome = "commit"

    def rollback(self) -> None:
        session = self._terminal_session()
        self._terminal_outcome = "rollback"
        try:
            session.rollback()
        except SQLAlchemyError as error:
            raise translate_postgresql_error(error) from None

    def _clear_references(self) -> None:
        self._session = None
        self._gateway = None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if self._state != "active" or self._session is None:
            raise PersistenceUnitOfWorkStateError()
        session = self._session
        cleanup_error: PersistenceError | None = None
        try:
            if self._terminal_outcome is None:
                try:
                    session.rollback()
                except SQLAlchemyError as error:
                    cleanup_error = translate_postgresql_error(error)
        finally:
            try:
                session.close()
            except SQLAlchemyError as error:
                if cleanup_error is None:
                    cleanup_error = translate_postgresql_error(error)
            self._clear_references()
            self._state = "closed"
        if exc_type is None and cleanup_error is not None:
            raise cleanup_error from None
        return False


class PostgresqlPreAuthPersistenceUnitOfWork:
    """Own one lookup-only, read-only pre-auth transaction and resolver."""

    def __init__(self, session_factory: PreAuthPostgresqlSessionFactory) -> None:
        if not isinstance(session_factory, PreAuthPostgresqlSessionFactory):
            raise PersistenceValidationError()
        self._session_factory = session_factory
        self._state: _State = "new"
        self._session: Session | None = None
        self._resolver: PostgresqlPreAuthResolver | None = None

    @property
    def resolver(self) -> PreAuthResolver:
        self._assert_resolver_active()
        assert self._resolver is not None
        return self._resolver

    def __enter__(self) -> Self:
        if self._state != "new" or not isinstance(
            self._session_factory,
            PreAuthPostgresqlSessionFactory,
        ):
            raise PersistenceUnitOfWorkStateError()
        try:
            session = self._session_factory()
        except SQLAlchemyError as error:
            self._state = "closed"
            raise translate_postgresql_error(error) from None
        self._session = session
        try:
            session.begin()
            session.execute(text("SET TRANSACTION READ ONLY"))
            session.execute(text("SET LOCAL statement_timeout = '5s'"))
            session.execute(text("SET LOCAL lock_timeout = '1s'"))
        except SQLAlchemyError as error:
            self._close_after_entry_failure(
                session,
                translate_postgresql_error(error),
            )
        self._resolver = PostgresqlPreAuthResolver(
            session,
            self._assert_resolver_active,
        )
        self._state = "active"
        return self

    def _close_after_entry_failure(
        self,
        session: Session,
        original_error: PersistenceError,
    ) -> None:
        translated = original_error
        try:
            session.rollback()
        except SQLAlchemyError as rollback_error:
            translated = translate_postgresql_error(rollback_error)
        try:
            session.close()
        except SQLAlchemyError as close_error:
            translated = translate_postgresql_error(close_error)
        self._clear_references()
        self._state = "closed"
        raise translated from None

    def _assert_resolver_active(self) -> None:
        if self._state != "active":
            raise PersistenceUnitOfWorkStateError()

    def _clear_references(self) -> None:
        self._session = None
        self._resolver = None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if self._state != "active" or self._session is None:
            raise PersistenceUnitOfWorkStateError()
        session = self._session
        cleanup_error: PersistenceError | None = None
        try:
            try:
                session.rollback()
            except SQLAlchemyError as error:
                cleanup_error = translate_postgresql_error(error)
        finally:
            try:
                session.close()
            except SQLAlchemyError as error:
                if cleanup_error is None:
                    cleanup_error = translate_postgresql_error(error)
            self._clear_references()
            self._state = "closed"
        if exc_type is None and cleanup_error is not None:
            raise cleanup_error from None
        return False
