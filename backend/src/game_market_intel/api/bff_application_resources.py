"""Application-owned resources composed through the existing report BFF lifespan."""

from __future__ import annotations

import logging
import os
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from time import monotonic
from typing import cast
from uuid import UUID, uuid4

import httpx
from openai import DefaultHttpxClient, OpenAI
from openai import __version__ as SDK_VERSION
from sqlalchemy.engine import URL, Engine

from game_market_intel.administration_recovery_execution import (
    ManualRecoveryLookupFactory,
)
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
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
    build_report_continuation_runtime,
)
from game_market_intel.api.bff_report_history_runtime import (
    BffReportHistoryRuntime,
    build_report_history_bff_runtime,
)
from game_market_intel.api.bff_research_observation import BffResearchObservation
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
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.igdb_critic_identity import IgdbCriticGameProfileAdapter
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceService,
    IgdbItadGameProfileAdapter,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from game_market_intel.sources.opencritic_critic import OpenCriticCriticSource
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
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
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

_LOG = logging.getLogger(__name__)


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
            _LOG.error("BFF model transport cleanup failed.")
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
    itad_transport: Callable[[], httpx.AsyncBaseTransport | None] = _no_oidc_transport
    management_transport: Callable[[], httpx.AsyncBaseTransport | None] = (
        _no_oidc_transport
    )
    opencritic_transport: Callable[[], httpx.AsyncBaseTransport | None] = (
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
    private_visual_transport: Callable[[], httpx.BaseTransport | None] = lambda: None
    presentation_assets: IgdbPresentationAssets | None = None
    web_presentation: WebPresentation | None = None
    utc_clock: Callable[[], datetime] = _utc_now
    monotonic_clock: Callable[[], float] = monotonic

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
                _LOG.error("BFF application resource cleanup failed.")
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
        self._entered = False
        self._history: BffReportHistoryRuntime | None = None
        self._direct: BffDirectResearchRuntime | None = None
        self._cost_admission: ResearchCostAdmission | None = None
        self._joint_sources: JointSourceAdmission | None = None
        self._trial: ResearchTrialAdmission | None = None
        self._prepared_visual: PreparedVisualDelivery | None = None
        self._trial_schema = False
        self._discovery_alias_schema = False
        self._translation_schema = False
        self._language_versions_schema = False
        self._strategy_schema = self._model_recovery_schema = False
        self._model_queue_schema = self._model_execution_schema = False
        self._automatic_recovery_schema = False
        self._daily_product_schema = False
        self._source_schedule_schema = False
        self._source_gate = SourceAcquisitionGate()
        self._joint_schema = False
        self._itad_schema = False
        self._opencritic_schema = False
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
                # These exact catalogs retain SC14 source/account capabilities.
                # Their completion recorders use the admitted SQL successor.
                if admitted_profile in {
                    "gml-security-v15-model-execution",
                    "gml-security-v16-model-risk",
                    "gml-security-v17-model-queue",
                    "gml-security-v18-finite-risk",
                    "gml-security-v19-cost-input",
                    "gml-security-v20-auto-recovery",
                    "gml-security-v21-daily-product",
                    "gml-security-v22-queue-budget",
                    "gml-security-v23-source-schedule",
                    "gml-security-v24-session-intent",
                    "gml-security-v25-session-idle60",
                    "gml-security-v26-administration",
                    "gml-security-v27-controlled-policy",
                    "gml-security-v28-account-restoration",
                    "gml-security-v29-administration-notifications",
                }:
                    if category == "authenticated":
                        self._model_queue_schema = admitted_profile in {
                            "gml-security-v17-model-queue",
                            "gml-security-v18-finite-risk",
                            "gml-security-v19-cost-input",
                            "gml-security-v20-auto-recovery",
                            "gml-security-v21-daily-product",
                            "gml-security-v22-queue-budget",
                            "gml-security-v23-source-schedule",
                            "gml-security-v24-session-intent",
                            "gml-security-v25-session-idle60",
                            "gml-security-v26-administration",
                            "gml-security-v27-controlled-policy",
                            "gml-security-v28-account-restoration",
                            "gml-security-v29-administration-notifications",
                        }
                        self._automatic_recovery_schema = admitted_profile in {
                            "gml-security-v20-auto-recovery",
                            "gml-security-v21-daily-product",
                            "gml-security-v22-queue-budget",
                            "gml-security-v23-source-schedule",
                            "gml-security-v24-session-intent",
                            "gml-security-v25-session-idle60",
                            "gml-security-v26-administration",
                            "gml-security-v27-controlled-policy",
                            "gml-security-v28-account-restoration",
                            "gml-security-v29-administration-notifications",
                        }
                        self._daily_product_schema = admitted_profile in {
                            "gml-security-v21-daily-product",
                            "gml-security-v22-queue-budget",
                            "gml-security-v23-source-schedule",
                            "gml-security-v24-session-intent",
                            "gml-security-v25-session-idle60",
                            "gml-security-v26-administration",
                            "gml-security-v27-controlled-policy",
                            "gml-security-v28-account-restoration",
                            "gml-security-v29-administration-notifications",
                        }
                        self._source_schedule_schema = admitted_profile in {
                            "gml-security-v23-source-schedule",
                            "gml-security-v24-session-intent",
                            "gml-security-v25-session-idle60",
                            "gml-security-v26-administration",
                            "gml-security-v27-controlled-policy",
                            "gml-security-v28-account-restoration",
                            "gml-security-v29-administration-notifications",
                        }
                    if category == "authenticated":
                        self._model_execution_schema = True
                    admitted_profile = "gml-security-v14-model-recovery"
                # Capability profiles are distinct from Alembic observations.
                admitted_revision = (
                    "r5na0027"
                    if admitted_profile
                    in {
                        "gml-security-v14-model-recovery",
                        "gml-security-v1",
                        "gml-security-v2-trial",
                        "gml-security-v3-private",
                        "gml-security-v4-native",
                        "gml-security-v5-wikidata",
                        "gml-security-v6-native-visual",
                        "gml-security-v7-discovery-recovery",
                        "gml-security-v8-discovery-alias",
                        "gml-security-v9-report-translation",
                        "gml-security-v10-joint-recovery",
                        "gml-security-v11-language-versions",
                        "gml-security-v12-visual-read",
                        "gml-security-v13-strategic-research",
                    }
                    else admitted_profile
                )
                if category == "authenticated":
                    self._trial_schema = admitted_profile in {
                        "gml-security-v14-model-recovery",
                        "gml-security-v2-trial",
                        "gml-security-v3-private",
                        "gml-security-v4-native",
                        "gml-security-v5-wikidata",
                        "gml-security-v6-native-visual",
                        "gml-security-v7-discovery-recovery",
                        "gml-security-v8-discovery-alias",
                        "gml-security-v9-report-translation",
                        "gml-security-v10-joint-recovery",
                        "gml-security-v11-language-versions",
                        "gml-security-v12-visual-read",
                        "gml-security-v13-strategic-research",
                    }
                    self._discovery_alias_schema = admitted_profile in {
                        "gml-security-v14-model-recovery",
                        "gml-security-v8-discovery-alias",
                        "gml-security-v9-report-translation",
                        "gml-security-v10-joint-recovery",
                        "gml-security-v11-language-versions",
                        "gml-security-v12-visual-read",
                        "gml-security-v13-strategic-research",
                    }
                    self._translation_schema = admitted_profile in {
                        "gml-security-v14-model-recovery",
                        "gml-security-v9-report-translation",
                        "gml-security-v10-joint-recovery",
                        "gml-security-v11-language-versions",
                        "gml-security-v12-visual-read",
                        "gml-security-v13-strategic-research",
                    }
                    self._language_versions_schema = admitted_profile in {
                        "gml-security-v14-model-recovery",
                        "gml-security-v11-language-versions",
                        "gml-security-v12-visual-read",
                        "gml-security-v13-strategic-research",
                    }
                    self._strategy_schema = admitted_profile in {
                        "gml-security-v13-strategic-research",
                        "gml-security-v14-model-recovery",
                    }
                    self._model_recovery_schema = (
                        admitted_profile == "gml-security-v14-model-recovery"
                    )
                    self._itad_schema = admitted_revision in {
                        "r4it0016",
                        "r5ps0017",
                        "r1lm0018",
                        "r4oc0019",
                        "r4jg0020",
                        "r5su0021",
                        "r5ir0022",
                        "r5pc0023",
                        "r5pt0024",
                        "r5ae0025",
                        "r5ri0026",
                        "r5na0027",
                    }
                    self._opencritic_schema = admitted_revision in {
                        "r4oc0019",
                        "r4jg0020",
                        "r5su0021",
                        "r5ir0022",
                        "r5pc0023",
                        "r5pt0024",
                        "r5ae0025",
                        "r5ri0026",
                        "r5na0027",
                    }
                    self._joint_schema = admitted_revision in {
                        "r4jg0020",
                        "r5su0021",
                        "r5ir0022",
                        "r5pc0023",
                        "r5pt0024",
                        "r5ae0025",
                        "r5ri0026",
                        "r5na0027",
                    }
                if admitted_revision in {
                    "r5ps0017",
                    "r1lm0018",
                    "r4oc0019",
                    "r4jg0020",
                    "r5su0021",
                    "r5ir0022",
                    "r5pc0023",
                    "r5pt0024",
                    "r5ae0025",
                    "r5ri0026",
                    "r5na0027",
                }:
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
                if admitted_revision in {
                    "r5ir0022",
                    "r5pc0023",
                    "r5pt0024",
                    "r5ae0025",
                    "r5ri0026",
                    "r5na0027",
                }:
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
            revalidate = None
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
                await await_worker(lambda: admit_revalidation_principal(check_engine))
                client = ManagementPasswordClient(
                    independent.management,
                    transport=self._factories.management_transport(),
                )
                check = PasswordRevalidationGateway(
                    independent.database_url, independent.management, client
                )
                owned.own_client(check)
                revalidate = check.ensure
            authenticated = AuthenticatedPostgresqlSessionFactory(
                create_postgresql_session_factory(engines[0])
            )

            administration = None
            manual_lookup: ManualRecoveryLookupFactory | None = None
            administration_schema = len(profiles) == 1 and profiles <= {
                "gml-security-v26-administration",
                "gml-security-v27-controlled-policy",
                "gml-security-v28-account-restoration",
                "gml-security-v29-administration-notifications",
            }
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
                    notifications=(
                        administration_profile
                        == "gml-security-v29-administration-notifications"
                    ),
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
            automatic_recovery: AutomaticModelRecovery | None = None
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

            def recovery_changed() -> None:
                if automatic_recovery is not None:
                    automatic_recovery.changed()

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

                strategy = BffStrategyRuntime(
                    OwnedStrategyService(
                        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                            authenticated, owner_user_id=owner, revalidate=revalidate
                        ),
                        clock=self._factories.utc_clock,
                        execution_factory=execution_factory("strategy"),
                        queue=model_queue,
                    ),
                    strategy_client,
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

                products = BffProductRuntime(
                    OwnedProductRequestService(
                        product_uow, clock=self._factories.utc_clock
                    ),
                    OwnedProductCompletionService(product_uow),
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
                )
                owned.own_client(automatic_recovery, required=True)
            stage = "application lifespan"
            yield runtime
        except BaseException:
            failed = True
            _LOG.error("BFF application failure during %s.", stage)
            raise
        finally:
            self._history = None
            self._prepared_visual = None
            self._cost_admission = None
            self._joint_sources = None
            self._joint_schema = False
            self._translation_schema = False
            self._language_versions_schema = False
            self._strategy_schema = self._model_recovery_schema = False
            self._model_queue_schema = self._model_execution_schema = False
            self._automatic_recovery_schema = False
            self._daily_product_schema = False
            self._source_schedule_schema = False
            self._source_gate = SourceAcquisitionGate()
            self._password_gateway = None
            self._itad_schema = False
            self._opencritic_schema = False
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
                        ),
                        keys,
                        identity_transport,
                        (
                            HttpxWikidataIdentityClient(
                                title_search=True,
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
                    request_hook=observation.steam_reviews_request
                )
                if observation is not None
                and factories.reviews_transport is HttpxSteamUserReviewsTransport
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
            itad = None
            itad_igdb = None
            if (
                self._itad_schema
                and config.itad_key is not None
                and self._controlled is not None
                and self._controlled.config.mode == "itad_price_selected"
            ):
                assert observation is not None
                itad = ItadPriceSource(
                    config.itad_key,
                    transport=factories.itad_transport(),
                    on_request=observation.itad_request,
                    on_response=observation.itad_response,
                    on_projection=observation.itad_projection,
                    utc_clock=factories.utc_clock,
                    clock=factories.monotonic_clock,
                )
                itad_igdb = IgdbGameProfileSourceService(
                    igdb_transport,
                    credentials,
                    adapter=IgdbItadGameProfileAdapter(),
                    utc_clock=factories.utc_clock,
                )
            opencritic = None
            opencritic_igdb = None
            if (
                self._opencritic_schema
                and config.opencritic_key_source is not None
                and self._controlled is not None
                and self._controlled.config.mode == "opencritic_selected"
            ):
                key = config.opencritic_key_source.read()
                if key is not None:
                    assert observation is not None
                    opencritic = OpenCriticCriticSource(
                        key,
                        transport=factories.opencritic_transport(),
                        on_request=observation.opencritic_request,
                        on_rejection=observation.opencritic_rejected,
                        utc_clock=factories.utc_clock,
                        clock=factories.monotonic_clock,
                    )
                    opencritic_igdb = IgdbGameProfileSourceService(
                        igdb_transport,
                        credentials,
                        adapter=IgdbCriticGameProfileAdapter(),
                        utc_clock=factories.utc_clock,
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
                    igdb_only=(
                        self._controlled is not None
                        and self._controlled.config.mode == "opencritic_selected"
                    ),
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
                itad_source_service=itad,
                itad_igdb_source_service=itad_igdb,
                opencritic_source_service=opencritic,
                opencritic_igdb_source_service=opencritic_igdb,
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
            _LOG.error("BFF application research resource failure.")
            raise
        finally:
            self._direct = None
            try:
                await owned.close()
            except BaseException:
                if not failed:
                    raise

    @asynccontextmanager
    async def continuation(
        self, direct: BffDirectResearchRuntime
    ) -> AsyncIterator[BffReportContinuationRuntime]:
        if direct is not self._direct:
            raise RuntimeError("BFF application ownership is unavailable.")
        runtime = build_report_continuation_runtime(
            direct,
            monotonic_clock=self._factories.monotonic_clock,
            utc_clock=self._factories.utc_clock,
        )
        try:
            yield runtime
        finally:
            await await_owned(runtime.aclose, check_cancelled=False)
