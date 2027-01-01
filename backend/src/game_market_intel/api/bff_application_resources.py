"""Application-owned resources composed through the existing report BFF lifespan."""

from __future__ import annotations

import asyncio
import logging
import os
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractContextManager, asynccontextmanager
from contextvars import Context
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from time import monotonic
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import httpx
from openai import DefaultHttpxClient, OpenAI
from openai import __version__ as SDK_VERSION
from sqlalchemy.engine import URL, Engine

from game_market_intel import igdb_maintenance
from game_market_intel.administration_recovery_execution import (
    ManualRecoveryLookupFactory,
)
from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.api.bff_application_config import BffApplicationConfiguration
from game_market_intel.api.bff_application_database import (
    ApplicationLogin,
    admit_application_database,
)
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    build_direct_research_runtime,
)
from game_market_intel.api.bff_http_common import await_owned, await_worker
from game_market_intel.api.bff_joint_resources import build_joint_direct_runtime
from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.api.bff_provider_report import ReviewedJoint
from game_market_intel.api.bff_provider_visual import ImageRead
from game_market_intel.api.bff_provider_window import Controller, Discovery
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
    build_report_continuation_runtime,
)
from game_market_intel.api.bff_report_history_runtime import (
    BffReportHistoryRuntime,
    build_report_history_bff_runtime,
)
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_search_admission import Gate
from game_market_intel.api.bff_search_channel import serial_boot
from game_market_intel.api.bff_standing_connection import (
    StandingConnection,
    standing_boot,
)
from game_market_intel.api.bff_trial_resources import build_trial_direct_runtime
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.config import AppSettings
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
)
from game_market_intel.identity.transport import (
    HttpxIgdbIdentityTransport,
    IdentityTransport,
)
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataIdentityClient,
)
from game_market_intel.publication.assets import IgdbPresentationAssets
from game_market_intel.publication.preparation_visual import PreparedVisualDelivery
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.publication.saved_visual import (
    SavedVisualDelivery,
)
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.automatic_model_recovery import ResponseLookup
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.research_reports.joint_contract import STREAMS, Stream
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelExecutionFactory,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
)
from game_market_intel.services.official_web_accounting_handoff import (
    OfficialWebReceiptReader,
)
from game_market_intel.services.owned_official_site import SiteObserver
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceService
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import (
    HttpxSteamStoreTransport,
    SteamStoreTransport,
)
from game_market_intel.sources.steam_user_reviews import (
    HttpxSteamUserReviewsTransport,
    SteamUserReviewsService,
    SteamUserReviewsTransport,
)
from game_market_intel.sources.wikidata_game_profile import (
    HttpxWikidataGameProfileClient,
    WikidataGameProfileClient,
    WikidataGameProfileSourceService,
)
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.allowance_notifications import (
    PostgresqlAllowanceNotifications,
)
from game_market_intel.storage.postgresql.automatic_recovery import (
    AutomaticModelRecovery,
    PostgresqlRecoveryStore,
)
from game_market_intel.storage.postgresql.configuration import (
    parse_postgresql_url,
)
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_followup_store import (
    PostgresqlFollowupStore,
)
from game_market_intel.storage.postgresql.official_web_wait_store import (
    PostgresqlOfficialWebWaitStore,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
    require_policy_configuration,
)
from game_market_intel.storage.postgresql.password_recovery_gateway import (
    PasswordRecoveryGateway,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
    require_revalidation_configuration,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from game_market_intel.storage.postgresql.preparation_visual_admission import (
    PreparedVisualAdmission,
)
from game_market_intel.storage.postgresql.preparation_visual_catalog import (
    has_preparation_visual_schema,
)
from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
    AuthPostgresqlSessionFactory,
    OperatorPostgresqlSessionFactory,
    PreAuthPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from game_market_intel.api.bff_study_host import Continuation

_LOG = logging.getLogger(__name__)


def _resource_error(message: str, *values: str) -> None:
    try:
        _LOG.error(message, *values)
    except Exception:
        # A faulty log handler must not replace a failure or interrupt disposal.
        pass


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _no_oidc_transport() -> httpx.AsyncBaseTransport | None:
    return None


def _create_model_client(
    settings: AppSettings,
    on_request: Callable[[httpx.Request], None] | None = None,
) -> OpenAIClient:
    # Presence only. Never read the values of SDK-owned ambient configuration.
    # The installed SDK has no explicit opt-out for OPENAI_CUSTOM_HEADERS.
    if any(name in os.environ for name in ("OPENAI_CUSTOM_HEADERS", "OPENAI_LOG")):
        raise ValueError("BFF SDK ambient configuration is unsupported.")
    assert settings.openai_api_key is not None
    http = DefaultHttpxClient(
        trust_env=False,
        follow_redirects=False,
        event_hooks={"request": [on_request]} if on_request else None,
    )
    try:
        return cast(
            OpenAIClient,
            OpenAI(
                api_key=settings.openai_api_key.get_secret_value(),
                admin_api_key="",
                organization="",
                project="",
                webhook_secret="",
                base_url="https://api.openai.com/v1",
                timeout=30.0,
                max_retries=0,
                http_client=http,
            ),
        )
    except BaseException:
        try:
            http.close()
        except BaseException:
            _resource_error("BFF model transport cleanup failed.")
        raise


def _create_recovery_lookup(
    settings: AppSettings,
) -> tuple[ResponseLookup, Callable[[], None]]:
    client = cast(OpenAI, _create_model_client(settings))
    try:
        return OpenAIResponseLookup(client), client.close
    except BaseException:
        client.close()
        raise


@dataclass(frozen=True, slots=True, repr=False)
class BffApplicationFactories:
    """Explicit Python injection at resource seams; never selected by configuration."""

    engine: Callable[[URL], Engine] = create_postgresql_engine
    oidc_transport: Callable[[], httpx.AsyncBaseTransport | None] = _no_oidc_transport
    management_transport: Callable[[], httpx.AsyncBaseTransport | None] = (
        _no_oidc_transport
    )
    igdb_transport: Callable[[], IdentityTransport] = HttpxIgdbIdentityTransport
    wikidata_identity: Callable[[], WikidataIdentityClient] = (
        HttpxWikidataIdentityClient
    )
    wikidata_profile: Callable[[], WikidataGameProfileClient] = (
        HttpxWikidataGameProfileClient
    )
    steam_transport: Callable[[], SteamStoreTransport] = HttpxSteamStoreTransport
    reviews_transport: Callable[[], SteamUserReviewsTransport] = (
        HttpxSteamUserReviewsTransport
    )
    model_client: Callable[[AppSettings], OpenAIClient] = _create_model_client
    recovery_lookup: Callable[
        [AppSettings], tuple[ResponseLookup, Callable[[], None]]
    ] = _create_recovery_lookup
    joint_transport: Callable[[Stream], httpx.AsyncBaseTransport] | None = None
    joint_synthetic: bool = False
    news_transport: Callable[[], httpx.AsyncBaseTransport] | None = None
    gamalytic_transport: Callable[[], httpx.AsyncBaseTransport] | None = None
    official_web_transport: Callable[[], httpx.AsyncBaseTransport] | None = None
    official_site_observer: SiteObserver | None = None
    official_web_receipts: OfficialWebReceiptReader | None = None
    private_visual_transport: Callable[[], httpx.BaseTransport | None] = lambda: None
    presentation_assets: IgdbPresentationAssets | None = None
    web_presentation: WebPresentation | None = None
    utc_clock: Callable[[], datetime] = _utc_now
    monotonic_clock: Callable[[], float] = monotonic
    discovery_controller: Controller | None = None
    standing_controller: Controller | None = None
    study_continuation: Continuation | None = None

    def __repr__(self) -> str:
        return "BffApplicationFactories()"


class _OwnedOidcTransport(httpx.AsyncBaseTransport):
    """Single close of an injected transport, including pre-adapter failures."""

    def __init__(self, transport: httpx.AsyncBaseTransport) -> None:
        self._transport = transport
        self._closed = False

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return await self._transport.handle_async_request(request)

    async def aclose(self) -> None:
        if not self._closed:
            self._closed = True
            await self._transport.aclose()


class _OwnedClosers:
    """Release successfully acquired resources in reverse order."""

    def __init__(self) -> None:
        self.callbacks: list[Callable[[], Awaitable[None]]] = []

    def own(self, callback: Callable[[], Awaitable[None]]) -> None:
        self.callbacks.append(callback)

    def own_client(self, client: object, *, required: bool = False) -> None:
        asynchronous = getattr(client, "aclose", None)
        synchronous = getattr(client, "close", None)
        if callable(asynchronous):

            async def close() -> None:
                await asynchronous()

            self.own(close)
        elif callable(synchronous):

            async def close_sync() -> None:
                await await_worker(synchronous)

            self.own(close_sync)
        elif required:
            raise ValueError("BFF client close contract is unavailable.")
        # Existing source transports own their HTTP clients per call. They keep
        # no open client here; injected retained clients must expose close/aclose.

    async def close(self) -> None:
        failed = False
        while self.callbacks:
            callback = self.callbacks.pop()
            try:
                await await_owned(callback, check_cancelled=False)
            except BaseException:
                failed = True
                _resource_error("BFF application resource cleanup failed.")
        if failed:
            raise RuntimeError("BFF application resource cleanup failed.")


class BffApplicationResources:
    """One owner per app; all acquisition stays inside the existing lifespan."""

    def __init__(
        self, config: BffApplicationConfiguration, factories: BffApplicationFactories
    ) -> None:
        self._config = config
        self._factories = factories
        self._controlled = (
            ControlledResearchAdmission(config.controlled_research, factories.utc_clock)
            if config.controlled_research is not None
            else None
        )
        self._observation = (
            BffResearchObservation() if self._controlled is not None else None
        )
        if type(config.product_queue_enabled) is not bool:
            raise ValueError("Product queue configuration is invalid.")
        pdf_seconds = config.pdf_render_seconds
        if type(pdf_seconds) is not int or pdf_seconds not in (12, 16):
            raise ValueError("PDF render configuration is invalid.")
        self._entered = False
        self._queue_store: PostgresqlProductJobWorkerStore | None = None
        self._web_wait_store: PostgresqlOfficialWebWaitStore | None = None
        self._queue_worker: BffProductJobWorker | None = None
        self._queue_revalidate: Callable[[UUID], None] | None = None
        self._continuation: BffReportContinuationRuntime | None = None
        self._history: BffReportHistoryRuntime | None = None
        self._direct: BffDirectResearchRuntime | None = None
        self._cost_admission: ResearchCostAdmission | None = None
        self._joint_sources: JointSourceAdmission | None = None
        self._trial: ResearchTrialAdmission | None = None
        self._reviewed_search: Discovery | None = None
        self._serial_search: Gate | StandingConnection | None = None
        self._prepared_visual: PreparedVisualDelivery | None = None
        self._trial_schema = False
        self._discovery_alias_schema = False
        self._translation_schema = False
        self._language_versions_schema = False
        self._strategy_schema = self._model_recovery_schema = False
        self._competition_product_schema = self._automatic_research_schema = False
        self._model_queue_schema = self._model_execution_schema = False
        self._automatic_recovery_schema = False
        self._model_followup_schema = False
        self._daily_product_schema = False
        self._product_queue_schema = self._durable_artwork_schema = False
        self._news_product_schema = self._commercial_product_schema = False
        self._saved_event_review_schema = False
        self._official_web_product_schema = self._source_schedule_schema = False
        self._source_gate = SourceAcquisitionGate()
        self._joint_schema = False
        self._password_gateway: PasswordRecoveryGateway | None = None

    def password_receiver(self) -> PasswordRecoveryGateway:
        if self._history is None or self._password_gateway is None:
            raise RuntimeError("Password receiver is unavailable.")
        self._history.require_available()
        return self._password_gateway

    def __repr__(self) -> str:
        return "BffApplicationResources()"

    @asynccontextmanager
    async def history(self) -> AsyncIterator[BffReportHistoryRuntime]:
        if self._entered:
            raise RuntimeError("BFF application ownership is unavailable.")
        self._entered = True
        owned = _OwnedClosers()
        failed = False
        stage = "database acquisition"
        automatic_recovery: AutomaticModelRecovery | None = None
        closed_fee_engine: Engine | None = None
        application_loop = asyncio.get_running_loop()

        def recovery_changed() -> None:
            if automatic_recovery is not None:
                automatic_recovery.changed()

        def product_changed() -> None:
            def wake() -> None:
                if self._queue_worker is not None:
                    self._queue_worker.changed()
                recovery_changed()

            application_loop.call_soon_threadsafe(wake)

        try:
            engines: list[Engine] = []
            profiles: set[str] = set()
            categories: tuple[ApplicationLogin, ...] = (
                "authenticated",
                "pre_auth",
                "auth",
            )
            config = self._config
            password_active = False
            for category, value in zip(
                categories,
                (
                    config.databases.authenticated,
                    config.databases.pre_auth,
                    config.databases.auth,
                ),
            ):
                engine = self._factories.engine(parse_postgresql_url(value))
                if any(engine is previous for previous in engines):
                    raise RuntimeError("BFF application engine ownership is invalid.")
                engines.append(engine)

                async def dispose(owned_engine: Engine = engine) -> None:
                    await await_worker(owned_engine.dispose)

                owned.own(dispose)
                stage = "database admission"
                admitted_profile = await await_worker(
                    lambda: admit_application_database(engine, category)
                )
                profiles.add(admitted_profile)
                capabilities = application_capabilities(admitted_profile)
                if (
                    config.http.device_login_enabled
                    and "device_sessions" not in capabilities
                ):
                    raise RuntimeError("Device login is unavailable on this database.")
                if category == "authenticated":
                    if "closed_web_fees" in capabilities:
                        closed_fee_engine = engine
                    self._product_queue_schema = "product_queue" in capabilities
                    self._durable_artwork_schema = "durable_artwork" in capabilities
                    self._saved_event_review_schema = (
                        "saved_event_review" in capabilities
                    )
                    self._news_product_schema = bool("news_product" in capabilities)
                    self._commercial_product_schema = (
                        "commercial_product" in capabilities
                    )
                    self._official_web_product_schema = (
                        "official_web_product" in capabilities
                    )
                    if self._official_web_product_schema and not (
                        self._news_product_schema and self._commercial_product_schema
                    ):
                        raise RuntimeError("Official-web predecessors are unavailable.")
                    if (
                        "official_web_accounting_wait" in capabilities
                        and config.product_queue_enabled
                        and config.official_web_log_account_sha256 is not None
                    ):
                        if not self._official_web_product_schema:
                            raise RuntimeError(
                                "Web accounting predecessor unavailable."
                            )
                        self._web_wait_store = PostgresqlOfficialWebWaitStore(
                            engine,
                            clock=self._factories.utc_clock,
                            on_change=product_changed,
                        )
                    if config.product_queue_enabled:
                        if "product_queue" not in capabilities:
                            raise RuntimeError("Product queue migration is required.")
                        self._queue_store = PostgresqlProductJobWorkerStore(
                            engine,
                            clock=self._factories.utc_clock,
                            on_change=recovery_changed,
                        )
                    self._trial_schema = "trial" in capabilities
                    self._discovery_alias_schema = "discovery_alias" in capabilities
                    self._translation_schema = "translation" in capabilities
                    self._language_versions_schema = "language_versions" in capabilities
                    self._strategy_schema = "strategy" in capabilities
                    self._competition_product_schema = (
                        "competition_product" in capabilities
                    )
                    self._automatic_research_schema = (
                        "automatic_research" in capabilities
                    )
                    self._model_recovery_schema = "model_recovery" in capabilities
                    self._model_execution_schema = "model_execution" in capabilities
                    self._model_queue_schema = "model_queue" in capabilities
                    self._automatic_recovery_schema = (
                        "automatic_recovery" in capabilities
                    )
                    self._daily_product_schema = "daily_product" in capabilities
                    self._model_followup_schema = "model_followup" in capabilities
                    self._source_schedule_schema = "source_schedule" in capabilities
                    self._joint_schema = "joint" in capabilities
                if "password_policy" in capabilities:
                    password_active = await await_worker(
                        lambda: require_policy_configuration(
                            engine,
                            config.password_recovery.notification
                            if config.password_recovery is not None
                            else None,
                            issuance_policy=config.http.research_session_policy,
                        )
                    )
                elif (
                    config.password_recovery is not None
                    or config.http.research_session_policy != "r5-fresh-auth-300-v1"
                ):
                    raise RuntimeError("Password security schema is unavailable.")
                if "password_revalidation" in capabilities:
                    await await_worker(
                        lambda: require_revalidation_configuration(
                            engine,
                            config.password_revalidation.management
                            if config.password_revalidation is not None
                            else None,
                        )
                    )
                elif config.password_revalidation is not None:
                    raise RuntimeError("Independent password schema unavailable.")
                stage = "database acquisition"
            # All three successful SC125 admissions include the negative
            # registry check. No application factory supplies an experiment
            # dispatcher or any independent control credential.
            if profiles == {"gml-security-v125-coverage-editions"}:
                if self._observation is not None:
                    self._observation.fixed_input_closed()
            if config.password_recovery is not None:
                stage = "password database admission"
                recovery = config.password_recovery
                receiver_engine = self._factories.engine(
                    parse_postgresql_url(recovery.database_url)
                )
                if any(receiver_engine is previous for previous in engines):
                    raise RuntimeError("Password database ownership is invalid.")

                async def dispose_receiver() -> None:
                    await await_worker(receiver_engine.dispose)

                owned.own(dispose_receiver)
                await await_worker(lambda: admit_password_receiver(receiver_engine))
                self._password_gateway = PasswordRecoveryGateway(
                    recovery.database_url, recovery.notification
                )
                owned.own(self._password_gateway.aclose)
                engines.append(receiver_engine)
            # Neither catalog may consume a leftover study configuration.
            preparation_only = not profiles.isdisjoint(
                {
                    "gml-security-v175-review-preparation",
                    "gml-security-v176-observation-validity",
                    "gml-security-v177-standing-final",
                    "gml-security-v178-standing-continuation",
                    "gml-security-v179-standing-successor",
                    "gml-security-v180-standing-resume",
                    "gml-security-v181-standing-reentry",
                    "gml-security-v182-standing-return",
                    "gml-security-v183-position-zero",
                    "gml-security-v184-standing-tenth",
                    "gml-security-v185-standing-eleventh",
                    "gml-security-v186-standing-twelfth",
                    "gml-security-v187-standing-successions",
                    "gml-security-v188-standing-expired",
                    "gml-security-v189-standing-replacement",
                }
            )
            revalidate: Callable[[UUID], None] | None = None
            if config.password_revalidation is not None:
                stage = "independent password database admission"
                independent = config.password_revalidation
                check_engine = self._factories.engine(
                    parse_postgresql_url(independent.database_url)
                )
                if any(check_engine is previous for previous in engines):
                    raise RuntimeError("Independent database ownership invalid.")

                async def dispose_check() -> None:
                    await await_worker(check_engine.dispose)

                owned.own(dispose_check)
                engines.append(check_engine)
                shared_probe = await await_worker(
                    lambda: admit_revalidation_principal(check_engine)
                )
                client = ManagementPasswordClient(
                    independent.management,
                    transport=self._factories.management_transport(),
                )
                check = PasswordRevalidationGateway(
                    independent.database_url,
                    independent.management,
                    client,
                    shared_probe=shared_probe,
                )
                owned.own_client(check)
                revalidate = check.ensure
                if not preparation_only and config.study_deployment is not None:
                    from game_market_intel.api.bff_study_host import study_revalidation

                    revalidate = study_revalidation(revalidate)
            self._queue_revalidate = revalidate
            authenticated = AuthenticatedPostgresqlSessionFactory(
                create_postgresql_session_factory(engines[0])
            )

            price_expiry = None
            if len(profiles) == 1 and "price_refresh" in capabilities:
                from game_market_intel.storage.postgresql.private_visual_expiry import (
                    PriceRefreshExpiry,
                )

                price_expiry = PriceRefreshExpiry(engines[0])
                owned.own_client(price_expiry)

            administration = None
            manual_lookup: ManualRecoveryLookupFactory | None = None
            administration_schema = (
                len(profiles) == 1 and "administration" in capabilities
            )
            if config.administration is not None:
                if not administration_schema:
                    raise RuntimeError("Administration migration is required.")
                stage = "administration database acquisition"
                administration_engine = self._factories.engine(
                    parse_postgresql_url(config.administration.database_url)
                )
                if any(administration_engine is previous for previous in engines):
                    raise RuntimeError("Administration database ownership is invalid.")

                async def dispose_administration() -> None:
                    await await_worker(administration_engine.dispose)

                owned.own(dispose_administration)
                engines.append(administration_engine)
                stage = "administration database admission"
                administration_profile = await await_worker(
                    lambda: admit_administration_database(administration_engine)
                )
                if profiles != {administration_profile}:
                    raise RuntimeError("Administration database revision differs.")
                administration = PostgresqlAdministration(
                    OperatorPostgresqlSessionFactory(
                        create_postgresql_session_factory(administration_engine)
                    ),
                    notifications="notifications" in capabilities,
                    web_accounting="official_web_product" in capabilities,
                    risk_inventory="model_followup" in capabilities,
                    provider_health="provider_turns" in capabilities,
                    provider_disposition="provider_disposition" in capabilities,
                )

                def manual_response_lookup() -> tuple[
                    ResponseLookup, Callable[[], None]
                ]:
                    return self._factories.recovery_lookup(config.research)

                manual_lookup = manual_response_lookup
            allowance_notices = (
                PostgresqlAllowanceNotifications(authenticated)
                if administration_schema
                else None
            )
            if self._source_schedule_schema:
                from game_market_intel.api.bff_http_common import BffWorkerExecutor
                from game_market_intel.services.durable_source_scheduler import (
                    DurableSourceScheduler,
                )
                from game_market_intel.storage.postgresql.source_queue import (
                    PostgresqlSourceQueue,
                )

                source_queue = PostgresqlSourceQueue(
                    lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated, owner_user_id=owner, revalidate=revalidate
                    ),
                )
                self._source_gate = SourceAcquisitionGate(
                    scheduler=DurableSourceScheduler(
                        source_queue.command, BffWorkerExecutor()
                    )
                )

            def execution_factory(kind: ExecutionKind) -> ModelExecutionFactory | None:
                if not self._model_execution_schema:
                    return None
                return lambda operation, owner, authorization: BoundModelExecution(
                    lambda task_owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated, owner_user_id=task_owner, revalidate=revalidate
                    ),
                    kind,
                    operation,
                    owner,
                    authorization,
                    on_change=recovery_changed,
                )

            trial_config = (
                None if self._controlled is None else self._controlled.config.trial
            )
            if trial_config is not None:
                if not self._trial_schema:
                    raise RuntimeError("Trial security migration is required.")
                self._trial = ResearchTrialAdmission(
                    lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated, owner_user_id=owner, revalidate=revalidate
                    ),
                    trial_config.trial_id,
                    clock=self._factories.utc_clock,
                )
            from game_market_intel.storage.postgresql.model_queue import (
                PostgresqlModelQueue,
            )

            model_queue = (
                PostgresqlModelQueue(
                    lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated, owner_user_id=owner, revalidate=revalidate
                    ),
                    on_change=recovery_changed,
                )
                if self._model_queue_schema
                else None
            )
            self._cost_admission = ResearchCostAdmission(
                lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                    authenticated, owner_user_id=owner, revalidate=revalidate
                ),
                controlled=self._controlled,
                availability=self._model_recovery_schema,
                execution_factory=execution_factory("research"),
                queue=model_queue,
            )
            if self._joint_schema:
                self._joint_sources = JointSourceAdmission(
                    lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated,
                        owner_user_id=owner,
                        revalidate=revalidate,
                    ),
                )
            pre_auth = PreAuthPostgresqlSessionFactory(
                create_postgresql_session_factory(engines[1])
            )
            auth = AuthPostgresqlSessionFactory(
                create_postgresql_session_factory(engines[2])
            )
            stage = "authentication acquisition"
            acquired_transport = self._factories.oidc_transport()
            transport = (
                _OwnedOidcTransport(acquired_transport)
                if acquired_transport is not None
                else None
            )
            if transport is not None:
                owned.own(transport.aclose)
            visual: SavedVisualDelivery | PrivateSavedVisualDelivery | None = None
            if (
                trial_config is not None
                and trial_config.version == "private-research-v2"
            ):
                from game_market_intel.storage.postgresql import (
                    private_visual_admission,
                )
                from game_market_intel.storage.postgresql.visual_catalog import (
                    require_visual_schema,
                )

                private_keys = config.joint_key_source
                if (
                    private_keys is None
                    or self._factories.presentation_assets is not None
                    or self._factories.web_presentation is not None
                ):
                    raise ValueError("Private visual resources are invalid.")
                await await_worker(
                    lambda: require_visual_schema(engines[0], durable=True)
                )

                def private_visual_credentials() -> tuple[str, str]:
                    credential = private_keys.igdb()
                    return credential.client_id, credential.client_secret

                visual = PrivateSavedVisualDelivery(
                    private_visual_admission.PrivateVisualAdmission(
                        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                            authenticated, owner_user_id=owner, revalidate=revalidate
                        ),
                        trial_config.trial_id,
                    ),
                    private_visual_credentials,
                    self._factories.utc_clock,
                    engines[0],
                    self._factories.private_visual_transport,
                    durable_artwork=self._durable_artwork_schema,
                )
                owned.own_client(visual)
                if await await_worker(
                    lambda: has_preparation_visual_schema(engines[0])
                ):
                    self._prepared_visual = PreparedVisualDelivery(
                        PreparedVisualAdmission(
                            lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                                authenticated,
                                owner_user_id=owner,
                                revalidate=revalidate,
                            ),
                            trial_config.trial_id,
                        ),
                        private_visual_credentials,
                        self._factories.utc_clock,
                        self._factories.private_visual_transport,
                        synthetic=self._factories.joint_synthetic,
                    )
                    owned.own_client(self._prepared_visual)
            elif config.saved_visual is not None:
                from game_market_intel.storage.postgresql.visual_admission import (
                    SavedVisualAdmission,
                )
                from game_market_intel.storage.postgresql.visual_catalog import (
                    require_visual_schema,
                )

                if (
                    config.visual_keys is None
                    or self._factories.presentation_assets is not None
                    or self._factories.web_presentation is not None
                ):
                    raise ValueError("Production visual resources are invalid.")
                durable_visual = config.saved_visual.durable
                await await_worker(
                    lambda: require_visual_schema(engines[0], durable=durable_visual)
                )
                if durable_visual:
                    from game_market_intel.storage.postgresql import visual_cache_expiry

                    owned.own_client(
                        visual_cache_expiry.SavedVisualExpiry(
                            engines[0],
                            config.saved_visual,
                            self._factories.utc_clock,
                        )
                    )
                keys = config.visual_keys

                def visual_credentials() -> tuple[str, str]:
                    credential = keys.igdb()
                    return credential.client_id, credential.client_secret

                visual = SavedVisualDelivery(
                    config.saved_visual,
                    SavedVisualAdmission(
                        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                            authenticated,
                            owner_user_id=owner,
                            revalidate=revalidate,
                        )
                    ),
                    visual_credentials,
                    self._factories.utc_clock,
                )
                owned.own_client(visual)
            translation = None
            if self._translation_schema:
                from game_market_intel.api.bff_report_translation_runtime import (
                    BffReportTranslationRuntime,
                )
                from game_market_intel.services.owned_report_translation import (
                    OwnedReportTranslationService,
                )

                def translation_client() -> OpenAIClient:
                    if (
                        self._controlled is None
                        or self._controlled.config.mode != "joint_trial"
                        or config.research.openai_api_key is None
                    ):
                        raise RuntimeError("Translation execution is unavailable.")
                    observation = self._observation
                    return (
                        _create_model_client(config.research, observation.model_request)
                        if observation is not None
                        and self._factories.model_client is _create_model_client
                        else self._factories.model_client(config.research)
                    )

                translation = BffReportTranslationRuntime(
                    OwnedReportTranslationService(
                        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                            authenticated, owner_user_id=owner, revalidate=revalidate
                        ),
                        clock=self._factories.utc_clock,
                        execution_factory=execution_factory("translation"),
                        queue=model_queue,
                    ),
                    translation_client,
                    language_versions=self._language_versions_schema,
                )
            strategy = None
            if self._strategy_schema:
                from game_market_intel.api.bff_strategy_runtime import (
                    BffStrategyRuntime,
                )
                from game_market_intel.services.owned_strategy import (
                    OwnedStrategyService,
                )

                def strategy_client() -> OpenAIClient:
                    if (
                        self._controlled is None
                        or self._controlled.config.mode != "joint_trial"
                        or config.research.openai_api_key is None
                    ):
                        raise RuntimeError("Strategic execution is unavailable.")
                    observation = self._observation
                    return (
                        _create_model_client(config.research, observation.model_request)
                        if observation is not None
                        and self._factories.model_client is _create_model_client
                        else self._factories.model_client(config.research)
                    )

                def strategy_uow(
                    owner: UUID,
                ) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
                    return PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated, owner_user_id=owner, revalidate=revalidate
                    )

                strategy_execution = execution_factory("strategy")
                competition = None
                if self._competition_product_schema:
                    from game_market_intel.api.bff_competition_runtime import (
                        build_competition_product,
                    )
                    from game_market_intel.api.bff_provider_competition import (
                        ReviewedCompetition,
                    )

                    competition = build_competition_product(
                        config,
                        self._factories,
                        strategy_uow,
                        strategy_execution,
                        model_queue,
                        self._source_gate,
                        reviewed=ReviewedCompetition(lambda: self._reviewed_search)
                        if self._factories.discovery_controller is not None
                        else None,
                    )
                news = None
                if self._news_product_schema:
                    from game_market_intel.services.owned_news import OwnedNewsService
                    from game_market_intel.services.saved_event_review import (
                        OwnedSavedEventReview,
                    )

                    supplement = (
                        OwnedSavedEventReview(
                            strategy_uow, strategy_client, self._factories.utc_clock
                        )
                        if self._saved_event_review_schema
                        else None
                    )
                    news = OwnedNewsService(
                        strategy_uow,
                        clock=self._factories.utc_clock,
                        supplement=supplement,
                    )
                commercial = None
                if self._commercial_product_schema:
                    from game_market_intel.services.owned_commercial import (
                        OwnedCommercialService,
                    )

                    commercial = OwnedCommercialService(
                        strategy_uow, clock=self._factories.utc_clock
                    )
                market_versions = None
                if len(profiles) == 1 and "market_versions" in capabilities:
                    from game_market_intel.services.owned_market_versions import (
                        OwnedMarketVersions,
                    )

                    market_versions = OwnedMarketVersions(strategy_uow)
                quality_study = None
                if len(profiles) == 1 and "quality_study" in capabilities:
                    from game_market_intel.services.quality_study import (
                        OwnedQualityStudy,
                    )

                    quality_study = OwnedQualityStudy(strategy_uow, strategy_client)
                paired_report = None
                if len(profiles) == 1 and "paired_report" in capabilities:
                    from game_market_intel.services.paired_report_study import (
                        PairedReportStudy,
                    )

                    paired_report = PairedReportStudy(strategy_uow, strategy_client)
                paired_followup = None
                if len(profiles) == 1 and "paired_followup" in capabilities:
                    from game_market_intel.services.paired_followup_study import (
                        PairedFollowupStudy,
                    )

                    paired_followup = PairedFollowupStudy(strategy_uow, strategy_client)
                    if "valley_pdf_delivery" in capabilities:
                        owned.own_client(paired_followup.valley_reader.pdf_delivery)
                strategy_service = OwnedStrategyService(
                    strategy_uow,
                    clock=self._factories.utc_clock,
                    execution_factory=strategy_execution,
                    queue=model_queue,
                )
                price_refresh = None
                if price_expiry is not None:
                    from game_market_intel.api.bff_price_refresh_runtime import (
                        build_price_refresh,
                    )

                    price_refresh = build_price_refresh(
                        config,
                        self._factories,
                        strategy_uow,
                        strategy_service,
                        self._source_gate,
                        price_expiry.changed,
                        library_enabled="eligible_price_refresh" in capabilities,
                    )
                    if price_refresh is not None:
                        owned.own(price_refresh.aclose)
                exact_lookup = None
                if (
                    trial_config is not None
                    and trial_config.version == "private-research-v2"
                    and config.product_queue_enabled
                    and self._product_queue_schema
                    and config.joint_key_source is not None
                    and not self._factories.joint_synthetic
                    and self._factories.joint_transport is None
                ):
                    from functools import partial

                    from game_market_intel.api.bff_lookup_host import for_boot

                    exact_lookup = await await_worker(
                        partial(
                            for_boot,
                            profiles,
                            trial_config.trial_id,
                            config.joint_key_source,
                            engines[0],
                            config.databases.authenticated,
                        )
                    )

                    controller = self._factories.discovery_controller
                    if controller is not None:
                        self._reviewed_search = await await_worker(
                            partial(
                                controller.connect,
                                profiles,
                                trial_config.trial_id,
                                config.joint_key_source,
                                engines[0],
                                config.databases.authenticated,
                            )
                        )

                    if igdb_maintenance.issuance.audience() is not None:
                        if controller is not None:
                            raise RuntimeError("Conflicting discovery controllers.")
                        standing = self._factories.standing_controller
                        args = (
                            profiles,
                            trial_config.trial_id,
                            config.joint_key_source,
                            engines[0],
                            config.databases.authenticated,
                        )
                        if standing is None:
                            self._serial_search = await await_worker(
                                partial(serial_boot, *args)
                            )
                        else:
                            self._serial_search = await await_worker(
                                partial(standing_boot, *args, standing)
                            )
                if self._factories.standing_controller is not None and not isinstance(
                    self._serial_search, StandingConnection
                ):
                    raise RuntimeError("Standing observation channel unavailable.")
                if igdb_maintenance.issuance.audience() is not None:
                    if self._serial_search is None:
                        raise RuntimeError("Serial name admission unavailable.")

                discovery = self._reviewed_search
                configured = self._factories.discovery_controller
                if (
                    configured is not None
                    and configured.require_product_claim
                    and discovery is None
                ):
                    raise RuntimeError("Product observation channel unavailable.")
                if isinstance(self._serial_search, StandingConnection):
                    if discovery is not None:
                        raise RuntimeError("Conflicting image routes.")
                    discovery = self._serial_search.accompanied("image")
                if discovery and "image" in discovery.window.uses:
                    if isinstance(visual, PrivateSavedVisualDelivery):
                        visual.reviewed = partial(ImageRead, discovery)
                    if self._prepared_visual is not None:
                        self._prepared_visual.reviewed = partial(ImageRead, discovery)

                controlled_study = None
                if (
                    trial_config is not None
                    and not preparation_only
                    and config.study_deployment is not None
                    and trial_config.version == "private-research-v2"
                    and config.product_queue_enabled
                    and self._product_queue_schema
                    and config.joint_key_source is not None
                    and self._factories.model_client is _create_model_client
                    and not self._factories.joint_synthetic
                    and self._factories.joint_transport is None
                ):
                    from game_market_intel.api.bff_study_host import configured_host
                    from game_market_intel.api.bff_study_panel import open_panel
                    from game_market_intel.services.experiment_transmission import (
                        Transport,
                    )

                    def review_client() -> AbstractContextManager[Transport]:
                        if (
                            self._controlled is None
                            or self._controlled.config.mode != "joint_trial"
                            or config.research.openai_api_key is None
                        ):
                            raise RuntimeError("No active review client.")
                        observe = self._observation
                        return open_panel(
                            config.research.openai_api_key.get_secret_value(),
                            observe.model_request if observe else None,
                        )

                    controlled_study = configured_host(
                        config.study_deployment,
                        profiles=profiles,
                        trial=trial_config.trial_id,
                        factory=strategy_uow,
                        clock=self._factories.utc_clock,
                        keys=config.joint_key_source,
                        client=strategy_client,
                        review_client=review_client,
                        continuation=self._factories.study_continuation,
                    )
                    if controlled_study is not None:
                        owned.own_client(controlled_study)
                strategy = BffStrategyRuntime(
                    strategy_service,
                    strategy_client,
                    competition,
                    news,
                    commercial,
                    market_versions,
                    quality_study,
                    paired_report,
                    paired_followup,
                    price_refresh=price_refresh,
                    saved_quality_study="saved_quality_study" in capabilities,
                    reader_quality_study="reader_quality_study" in capabilities,
                    reader_row_study="reader_row_study" in capabilities,
                    second_game_study="second_game_study" in capabilities,
                    corrected_game_study="corrected_game_study" in capabilities,
                    factorio_study="factorio_study" in capabilities,
                    hollow_knight_study="hollow_knight_study" in capabilities,
                    language_finals="language_finals" in capabilities,
                    final_repair="final_repair" in capabilities,
                    traditional_final="traditional_final" in capabilities,
                    simplified_repair="simplified_repair" in capabilities,
                    traditional_repair="traditional_repair" in capabilities,
                    reviewed_reading="reviewed_reading" in capabilities,
                    cohort_study="cohort_study" in capabilities,
                    valley_review="valley_review" in capabilities,
                    valley_redelivery="valley_redelivery" in capabilities,
                    valley_pdf_delivery="valley_pdf_delivery" in capabilities,
                    valley_quotes="valley_quotes" in capabilities,
                    returned_quotes="returned_quotes" in capabilities,
                    scoped_finals="scoped_finals" in capabilities,
                    scoped_reading="scoped_reading" in capabilities,
                    remaining_finals="remaining_finals" in capabilities,
                    first_editions="first_editions" in capabilities,
                    attribution_finals="attribution_finals" in capabilities,
                    save_feedback="save_feedback" in capabilities,
                    remaining_editions="remaining_editions" in capabilities,
                    valley_passage_repair="valley_passage_repair" in capabilities,
                    factorio_synthesis="factorio_synthesis" in capabilities,
                    factorio_comparison="factorio_comparison" in capabilities,
                    qualified_feedback="qualified_feedback" in capabilities,
                    literal_feedback="literal_feedback" in capabilities,
                    blind_editions="blind_editions" in capabilities,
                    after_final="after_final" in capabilities,
                    edition_scope="edition_scope" in capabilities,
                    prepublication="prepublication" in capabilities,
                    saved_reading_amendment="saved_reading_amendment" in capabilities,
                    reading_continuation="reading_continuation" in capabilities,
                    verified_reading="verified_reading" in capabilities,
                    reading_recovery="reading_recovery" in capabilities,
                    coverage_editions="coverage_editions" in capabilities,
                    controlled_study=controlled_study,
                    exact_lookup=exact_lookup,
                )
            if profiles in (
                {"gml-security-v126-controlled-pairs"},
                {"gml-security-v127-source-checkpoints"},
                {"gml-security-v128-application-lookup"},
                {"gml-security-v129-provider-turns"},
                {"gml-security-v130-search-observation"},
                {"gml-security-v131-product-observation"},
                {"gml-security-v132-provider-intervals"},
                {"gml-security-v133-provider-disposition"},
                {"gml-security-v134-provider-intake"},
                {"gml-security-v135-study-continuation"},
                {"gml-security-v136-cited-custody"},
                {"gml-security-v137-source-review"},
                {"gml-security-v138-study-transfer"},
                {"gml-security-v139-acquisition-lease"},
                {"gml-security-v140-retained-draft"},
                {"gml-security-v141-draft-recheck"},
                {"gml-security-v142-review-resume"},
                {"gml-security-v143-review-revisit"},
                {"gml-security-v144-inventory-transfer"},
                {"gml-security-v145-review-transfer"},
                {"gml-security-v146-key-order"},
                {"gml-security-v147-scoped-review"},
                {"gml-security-v148-client-delivery"},
                {"gml-security-v149-sealed-pair"},
                {"gml-security-v150-lookup-retry"},
                {"gml-security-v151-source-lease"},
                {"gml-security-v152-observer-retry"},
                {"gml-security-v153-comparison-resume"},
                {"gml-security-v154-citation-recovery"},
                {"gml-security-v155-dispatch-recovery"},
                {"gml-security-v156-registered-recovery"},
                {"gml-security-v157-standing-extension"},
                {"gml-security-v158-operator-recovery"},
                {"gml-security-v159-seal-recovery"},
                {"gml-security-v160-third-recovery"},
                {"gml-security-v161-frozen-segments"},
                {"gml-security-v162-independent-panel"},
                {"gml-security-v163-combined-panel"},
                {"gml-security-v164-ordered-panel"},
                {"gml-security-v165-citation-panel"},
                {"gml-security-v166-replacement-panel"},
                {"gml-security-v167-choice-panel"},
                {"gml-security-v168-panel-execution"},
                {"gml-security-v169-panel-recovery"},
                {"gml-security-v170-panel-inline"},
                {"gml-security-v171-panel-blocks"},
                {"gml-security-v172-panel-renewal"},
                {"gml-security-v173-panel-assessment"},
                {"gml-security-v174-standing-followon"},
                {"gml-security-v175-review-preparation"},
                {"gml-security-v176-observation-validity"},
                {"gml-security-v177-standing-final"},
                {"gml-security-v178-standing-continuation"},
                {"gml-security-v179-standing-successor"},
                {"gml-security-v180-standing-resume"},
                {"gml-security-v181-standing-reentry"},
                {"gml-security-v182-standing-return"},
                {"gml-security-v183-position-zero"},
                {"gml-security-v184-standing-tenth"},
                {"gml-security-v185-standing-eleventh"},
                {"gml-security-v186-standing-twelfth"},
                {"gml-security-v187-standing-successions"},
                {"gml-security-v188-standing-expired"},
                {"gml-security-v189-standing-replacement"},
            ):
                if self._observation is not None:
                    self._observation.comparison_adapter(
                        catalog=next(iter(profiles)),
                        configured=strategy is not None
                        and strategy.controlled_study is not None,
                    )
            products = None
            if self._daily_product_schema:
                from game_market_intel.api.bff_product_runtime import BffProductRuntime
                from game_market_intel.services.owned_product_completion import (
                    OwnedProductCompletionService,
                )
                from game_market_intel.services.owned_product_request import (
                    OwnedProductRequestService,
                )

                def product_uow(
                    owner: UUID,
                ) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
                    return PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated, owner_user_id=owner, revalidate=revalidate
                    )

                retained_jobs = (
                    OwnedProductJobService(
                        product_uow,
                        on_change=recovery_changed,
                        clock=self._factories.utc_clock,
                        competition_enabled=(
                            self._competition_product_schema
                            and strategy is not None
                            and strategy.competition is not None
                        ),
                    )
                    if self._product_queue_schema
                    else None
                )
                completion = OwnedProductCompletionService(product_uow)
                report_phases = None
                if self._news_product_schema:
                    from game_market_intel.api.bff_news_runtime import (
                        build_news_report_phases,
                    )

                    report_phases = build_news_report_phases(
                        config,
                        self._factories,
                        product_uow,
                        retained_jobs,
                        completion,
                        strategy.competition if strategy is not None else None,
                        model_queue,
                        self._source_gate,
                        commercial_enabled=self._commercial_product_schema,
                        official_web_enabled=self._official_web_product_schema,
                        accounting_wait_enabled=self._web_wait_store is not None,
                        request_site_refresh=(
                            len(profiles) == 1
                            and "request_site_refresh" in capabilities
                        ),
                        interrupted_event_review=(
                            len(profiles) == 1
                            and "interrupted_event_review" in capabilities
                        ),
                        on_change=recovery_changed,
                    )
                products = BffProductRuntime(
                    OwnedProductRequestService(
                        product_uow,
                        clock=self._factories.utc_clock,
                        competition_enabled=(
                            self._competition_product_schema
                            and strategy is not None
                            and strategy.competition is not None
                        ),
                        automatic_enabled=(
                            self._automatic_research_schema
                            and strategy is not None
                            and strategy.competition is not None
                        ),
                    ),
                    completion,
                    jobs=(retained_jobs if self._queue_store is not None else None),
                    retained_jobs=retained_jobs,
                    report_phases=report_phases,
                )
            runtime = await build_report_history_bff_runtime(
                replace(config.http, password_candidate=password_active),
                token_codec=ApplicationSessionTokenCodec(config.session_keys),
                csrf_keyring=config.csrf_keys,
                transaction_hmac_keyring=config.transaction_keys,
                pkce_sealing_keyring=config.pkce_keys,
                auth_mutation_hmac_keyring=config.mutation_keys,
                pre_auth_uow_factory=lambda: PostgresqlPreAuthPersistenceUnitOfWork(
                    pre_auth
                ),
                auth_uow_factory=lambda: PostgresqlAuthPersistenceUnitOfWork(
                    auth,
                    password_candidate=password_active,
                    research_session_policy=config.http.research_session_policy,
                    revalidate=revalidate,
                ),
                authenticated_uow_factory=lambda owner: (
                    PostgresqlAuthenticatedPersistenceUnitOfWork(
                        authenticated, owner_user_id=owner, revalidate=revalidate
                    )
                ),
                clock=self._factories.utc_clock,
                monotonic_clock=self._factories.monotonic_clock,
                uuid_factory=uuid4,
                entropy_source=secrets.token_bytes,
                endpoint_origin_policy=config.endpoint_policy,
                token_client_credential=config.login_credential,
                presentation_assets=self._factories.presentation_assets,
                pdf_render_seconds=config.pdf_render_seconds,
                web_presentation=self._factories.web_presentation,
                saved_visual=visual,
                translation=translation,
                strategy=strategy,
                products=products,
                administration_store=administration,
                administration_recovery_lookup=manual_lookup,
                allowance_notice_store=allowance_notices,
                transport=transport,
            )
            owned.own(runtime.aclose)
            self._history = runtime
            controlled = config.controlled_research
            if controlled is not None and controlled.mode == "closed":
                assert self._observation is not None
                self._observation.startup(
                    controlled.mode,
                    controlled.policy_version,
                    controlled.ends_at,
                    SDK_VERSION,
                )
            if self._automatic_recovery_schema:
                automatic_recovery = AutomaticModelRecovery(
                    PostgresqlRecoveryStore(engines[0]),
                    lambda: self._factories.recovery_lookup(config.research),
                    clock=self._factories.utc_clock,
                    followups=(
                        PostgresqlFollowupStore(engines[0])
                        if self._model_followup_schema
                        else None
                    ),
                )
                owned.own_client(automatic_recovery, required=True)
            stage = "application lifespan"
            if closed_fee_engine is not None and config.official_web_log_account_sha256:
                from game_market_intel.api.bff_web_accounting_runtime import (
                    build_closed_fee_background,
                )

                closed_fees = build_closed_fee_background(
                    config, self._factories, closed_fee_engine
                )
                runner = asyncio.create_task(closed_fees.run(), context=Context())

                async def stop_closed_fees() -> None:
                    runner.cancel()
                    try:
                        await runner
                    except asyncio.CancelledError:
                        if not runner.cancelled():
                            raise

                owned.own(stop_closed_fees)
            if len(profiles) == 1 and "provider_disposition" in capabilities:
                from game_market_intel.storage.postgresql.disposition_schedule import (
                    DispositionSchedule,
                )

                owned.own_client(DispositionSchedule(engines[0]))
            if strategy is not None and strategy.controlled_study is not None:
                from game_market_intel.api.bff_study_host import Host

                if isinstance(strategy.controlled_study, Host):
                    strategy.controlled_study.activate(engines[0], revalidate)
            yield runtime
        except BaseException:
            failed = True
            _resource_error("BFF application failure during %s.", stage)
            raise
        finally:
            self._history = None
            self._queue_store = None
            self._web_wait_store = None
            self._prepared_visual = None
            self._reviewed_search = None
            self._serial_search = None
            self._cost_admission = None
            self._joint_sources = None
            self._joint_schema = False
            self._translation_schema = False
            self._language_versions_schema = False
            self._strategy_schema = self._model_recovery_schema = False
            self._competition_product_schema = self._automatic_research_schema = False
            self._model_queue_schema = self._model_execution_schema = False
            self._automatic_recovery_schema = False
            self._model_followup_schema = False
            self._daily_product_schema = False
            self._product_queue_schema = self._durable_artwork_schema = False
            self._news_product_schema = self._commercial_product_schema = False
            self._saved_event_review_schema = False
            self._official_web_product_schema = self._source_schedule_schema = False
            self._source_gate = SourceAcquisitionGate()
            self._password_gateway = None
            try:
                await owned.close()
            except BaseException:
                if not failed:
                    raise
            finally:
                self._entered = False

    @asynccontextmanager
    async def research(
        self, history: BffReportHistoryRuntime
    ) -> AsyncIterator[BffDirectResearchRuntime]:
        if history is not self._history or self._direct is not None:
            raise RuntimeError("BFF application ownership is unavailable.")
        owned = _OwnedClosers()
        failed = False
        factories, config = self._factories, self._config
        try:
            observation = self._observation
            if (
                self._controlled is not None
                and self._controlled.config.mode == "joint_trial"
            ):
                trial_config = self._controlled.config.trial
                keys = config.joint_key_source
                if (
                    trial_config is None
                    or keys is None
                    or self._trial is None
                    or self._joint_sources is None
                    or self._cost_admission is None
                    or factories.joint_synthetic
                    != (factories.joint_transport is not None)
                ):
                    raise RuntimeError("Trial application resources are unavailable.")
                model = (
                    _create_model_client(config.research, observation.model_request)
                    if observation is not None
                    and factories.model_client is _create_model_client
                    else factories.model_client(config.research)
                )
                owned.own_client(model, required=True)
                identity_transport = (
                    HttpxIgdbIdentityTransport(observation.source_request)
                    if observation is not None
                    and factories.igdb_transport is HttpxIgdbIdentityTransport
                    else factories.igdb_transport()
                )
                owned.own_client(identity_transport)
                direct = build_trial_direct_runtime(
                    BffTrialResearch(
                        trial_config,
                        self._trial,
                        history,
                        config.research,
                        self._cost_admission,
                        self._joint_sources,
                        JointCollectorResources(
                            tuple(
                                stream for stream in STREAMS if keys.configured(stream)
                            ),
                            igdb_credentials=keys.igdb,
                            critic_key=keys.critic,
                            itad_key=keys.itad,
                            synthetic=factories.joint_synthetic,
                            transport_factory=factories.joint_transport,
                            reviewed_igdb=ReviewedJoint(self._reviewed_search)
                            if self._reviewed_search is not None
                            else None,
                        ),
                        keys,
                        identity_transport,
                        (
                            HttpxWikidataIdentityClient(
                                title_search=True,
                                interactive=True,
                            )
                            if factories.wikidata_identity
                            is HttpxWikidataIdentityClient
                            else factories.wikidata_identity()
                        ),
                        model,
                        factories.utc_clock,
                        factories.monotonic_clock,
                        observation,
                        JointSteamSupplementRegistry(
                            factories.utc_clock, factories.monotonic_clock
                        ),
                        artwork=self._prepared_visual,
                        discovery_alias_enabled=self._discovery_alias_schema,
                        reviewed_search=self._reviewed_search,
                        serial_search=self._serial_search,
                        source_gate=self._source_gate,
                    ),
                    self._controlled,
                )
                owned.own(direct.aclose)
                if observation is not None:
                    observation.startup(
                        "joint_trial",
                        self._controlled.config.policy_version,
                        None,
                        SDK_VERSION,
                    )
                self._direct = direct
                yield direct
                return
            if self._controlled is not None and (
                self._controlled.config.mode == "joint_selected"
            ):
                joint = self._controlled.config.joint
                keys = config.joint_key_source
                if (
                    not self._joint_schema
                    or self._joint_sources is None
                    or self._cost_admission is None
                    or joint is None
                    or keys is None
                    or factories.joint_synthetic
                    != (factories.joint_transport is not None)
                ):
                    raise RuntimeError("Joint application resources are unavailable.")
                model = (
                    _create_model_client(config.research, observation.model_request)
                    if observation is not None
                    and factories.model_client is _create_model_client
                    else factories.model_client(config.research)
                )
                owned.own_client(model, required=True)
                direct = build_joint_direct_runtime(
                    history,
                    settings=config.research,
                    controlled=self._controlled,
                    cost=self._cost_admission,
                    sources=self._joint_sources,
                    resources=JointCollectorResources(
                        tuple(
                            stream
                            for stream in joint.configured_streams
                            if keys.configured(stream)
                        ),
                        igdb_credentials=keys.igdb,
                        critic_key=keys.critic,
                        itad_key=keys.itad,
                        synthetic=factories.joint_synthetic,
                        transport_factory=factories.joint_transport,
                    ),
                    client=model,
                    utc_clock=factories.utc_clock,
                    monotonic_clock=factories.monotonic_clock,
                    observation=observation,
                    source_gate=self._source_gate,
                )
                owned.own(direct.aclose)
                if observation is not None:
                    observation.startup(
                        self._controlled.config.mode,
                        self._controlled.config.policy_version,
                        self._controlled.config.ends_at,
                        SDK_VERSION,
                    )
                self._direct = direct
                yield direct
                return
            igdb_transport = (
                HttpxIgdbIdentityTransport(observation.source_request)
                if observation is not None
                and factories.igdb_transport is HttpxIgdbIdentityTransport
                else factories.igdb_transport()
            )
            owned.own_client(igdb_transport)
            wikidata_identity = (
                HttpxWikidataIdentityClient(
                    observation.source_request if observation is not None else None,
                    title_search=True,
                    interactive=True,
                )
                if factories.wikidata_identity is HttpxWikidataIdentityClient
                else factories.wikidata_identity()
            )
            owned.own_client(wikidata_identity)
            wikidata_profile = (
                HttpxWikidataGameProfileClient(
                    observation.wikidata_profile_entity_request,
                    observation.wikidata_profile_labels_request,
                )
                if observation is not None
                and factories.wikidata_profile is HttpxWikidataGameProfileClient
                else factories.wikidata_profile()
            )
            owned.own_client(wikidata_profile)
            steam_transport = (
                HttpxSteamStoreTransport(request_hook=observation.steam_store_request)
                if observation is not None
                and factories.steam_transport is HttpxSteamStoreTransport
                else factories.steam_transport()
            )
            owned.own_client(steam_transport)
            reviews_transport = (
                HttpxSteamUserReviewsTransport(
                    request_hook=(
                        observation.steam_reviews_request
                        if observation is not None
                        else None
                    ),
                    protocol="web_api_v1",
                )
                if factories.reviews_transport is HttpxSteamUserReviewsTransport
                else factories.reviews_transport()
            )
            owned.own_client(reviews_transport)
            model = (
                _create_model_client(config.research, observation.model_request)
                if observation is not None
                and factories.model_client is _create_model_client
                else factories.model_client(config.research)
            )
            owned.own_client(model, required=True)
            assert config.research.igdb_client_id is not None
            assert config.research.igdb_client_secret is not None
            credentials = IdentityCredentials(
                config.research.igdb_client_id,
                config.research.igdb_client_secret.get_secret_value(),
            )
            direct = build_direct_research_runtime(
                history,
                settings=config.research,
                identity_service=GameIdentityMatchService(
                    IdentityResolverService(
                        igdb_transport,
                        credentials,
                        projection_error_observer=(
                            observation.identity_projection_rejected
                            if observation is not None
                            else None
                        ),
                    ),
                    WikidataIdentityService(wikidata_identity),
                ),
                igdb_source_service=IgdbGameProfileSourceService(
                    igdb_transport, credentials, utc_clock=factories.utc_clock
                ),
                wikidata_source_service=WikidataGameProfileSourceService(
                    wikidata_profile, clock=factories.utc_clock
                ),
                steam_source_service=SteamStoreProductPageService(
                    steam_transport, utc_clock=factories.utc_clock
                ),
                review_source_service=SteamUserReviewsService(
                    reviews_transport, utc_clock=factories.utc_clock
                ),
                openai_client=model,
                cost_admission=self._cost_admission,
                controlled_research=self._controlled,
                observation=observation,
                monotonic_clock=factories.monotonic_clock,
            )
            owned.own(direct.aclose)
            if observation is not None:
                controlled = config.controlled_research
                assert controlled is not None
                # Closed history already emitted its startup without sources.
                if controlled.mode != "closed":
                    observation.startup(
                        controlled.mode,
                        controlled.policy_version,
                        controlled.ends_at,
                        SDK_VERSION,
                    )
            self._direct = direct
            yield direct
        except BaseException:
            failed = True
            _resource_error("BFF application research resource failure.")
            raise
        finally:
            self._direct = None
            try:
                await owned.close()
            except BaseException:
                if not failed:
                    raise

    @asynccontextmanager
    async def product_worker(
        self, direct: BffDirectResearchRuntime
    ) -> AsyncIterator[BffProductJobWorker]:
        products = direct.history.products
        if (
            not self._config.product_queue_enabled
            or direct is not self._direct
            or direct.history is not self._history
            or direct._trial is None
            or self._queue_store is None
            or self._queue_worker is not None
            or self._continuation is None
            or products is None
            or products.jobs is None
        ):
            raise RuntimeError("Product worker ownership is unavailable.")
        worker = BffProductJobWorker(
            self._queue_store,
            products.jobs,
            products.requests,
            BffProductJobOperation(
                direct,
                self._continuation,
                report_phases=products.report_phases,
                response_lookup=lambda: self._factories.recovery_lookup(
                    self._config.research
                ),
            ),
            clock=self._factories.utc_clock,
            revalidate=self._queue_revalidate,
        )
        web_wait = None
        if self._web_wait_store is not None and products.report_phases is not None:
            from game_market_intel.api.bff_web_accounting_runtime import (
                build_web_accounting_background,
            )

            web_wait = build_web_accounting_background(
                self._config, self._factories, self._web_wait_store
            )
        self._queue_worker = worker
        try:
            worker.start()
            if web_wait is not None:
                web_wait.start()
            if self._observation is not None:
                self._observation.product_queue_started()
            yield worker
        finally:
            try:
                try:
                    if web_wait is not None:
                        try:
                            await await_owned(worker.quiesce, check_cancelled=False)
                        finally:
                            await await_owned(web_wait.aclose, check_cancelled=False)
                finally:
                    await await_owned(worker.aclose, check_cancelled=False)
            finally:
                self._queue_worker = None

    @asynccontextmanager
    async def continuation(
        self, direct: BffDirectResearchRuntime
    ) -> AsyncIterator[BffReportContinuationRuntime]:
        if direct is not self._direct or self._continuation is not None:
            raise RuntimeError("BFF application ownership is unavailable.")
        runtime = build_report_continuation_runtime(
            direct,
            monotonic_clock=self._factories.monotonic_clock,
            utc_clock=self._factories.utc_clock,
        )
        self._continuation = runtime
        try:
            yield runtime
        finally:
            try:
                await await_owned(runtime.aclose, check_cancelled=False)
            finally:
                self._continuation = None
