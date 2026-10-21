"""Explicit shared authentication and owner-bound report service composition."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

import httpx

from game_market_intel.administration_recovery_execution import (
    ManualRecoveryLookupFactory,
)
from game_market_intel.api.bff_auth_runtime import (
    BffAuthenticationHttpConfig,
    BffAuthenticationRuntime,
    build_bff_authentication_runtime,
)
from game_market_intel.api.bff_product_runtime import BffProductRuntime
from game_market_intel.api.bff_report_translation_runtime import (
    BffReportTranslationRuntime,
)
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.csrf import CsrfHmacKeyring
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_provider import OidcTokenClientCredential
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.publication import private_saved_visual
from game_market_intel.publication import saved_visual as visual_module
from game_market_intel.publication.assets import IgdbPresentationAssets
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.research_reports.report_history_validation import (
    require_utc,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.allowance_notifications import (
    PostgresqlAllowanceNotifications,
)
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork
from game_market_intel.storage.report_history_ports import (
    AutomaticReportUnitOfWorkFactory,
)

_ERROR = "BFF report history runtime is unavailable."


@dataclass(frozen=True, slots=True, init=False, repr=False)
class BffReportHistoryRuntime:
    config: BffAuthenticationHttpConfig
    authentication: BffAuthenticationRuntime
    reports: OwnedAutomaticReportHistoryService
    translation: BffReportTranslationRuntime | None
    strategy: BffStrategyRuntime | None
    products: BffProductRuntime | None
    pdf: PdfEngine
    web_presentation: WebPresentation | None
    saved_visual: (
        visual_module.SavedVisualDelivery
        | private_saved_visual.PrivateSavedVisualDelivery
        | None
    )
    pdf_clock: Callable[[], datetime]
    _loop: asyncio.AbstractEventLoop
    _closed: bool

    def __init__(self) -> None:
        raise ValueError("Use the explicit report history runtime builder.")

    def __repr__(self) -> str:
        return "BffReportHistoryRuntime()"

    def require_available(self) -> None:
        if (
            self._closed
            or asyncio.get_running_loop() is not self._loop
            or type(self.authentication) is not BffAuthenticationRuntime
            or type(self.reports) is not OwnedAutomaticReportHistoryService
            or (
                self.strategy is not None
                and type(self.strategy) is not BffStrategyRuntime
            )
            or (
                self.products is not None
                and type(self.products) is not BffProductRuntime
            )
            or (
                self.web_presentation is not None
                and type(self.web_presentation) is not WebPresentation
            )
            or self.authentication.config != self.config
        ):
            raise RuntimeError(_ERROR)
        self.authentication.require_available()

    async def aclose(self) -> None:
        if self._closed:
            return
        self.require_available()
        object.__setattr__(self, "_closed", True)
        self.pdf.close()
        if self.saved_visual is not None:
            self.saved_visual.close()
        if self.web_presentation is not None:
            self.web_presentation.close()
        await self.authentication.aclose()


async def build_report_history_bff_runtime(
    config: BffAuthenticationHttpConfig,
    *,
    token_codec: ApplicationSessionTokenCodec,
    csrf_keyring: CsrfHmacKeyring,
    transaction_hmac_keyring: OidcTransactionHmacKeyring,
    pkce_sealing_keyring: OidcPkceSealingKeyring,
    auth_mutation_hmac_keyring: AuthMutationHmacKeyring,
    pre_auth_uow_factory: Callable[[], PreAuthPersistenceUnitOfWork],
    auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
    authenticated_uow_factory: AutomaticReportUnitOfWorkFactory,
    clock: Callable[[], datetime],
    monotonic_clock: Callable[[], float],
    uuid_factory: Callable[[], UUID],
    entropy_source: Callable[[int], bytes],
    endpoint_origin_policy: OidcEndpointOriginPolicy,
    token_client_credential: OidcTokenClientCredential,
    transport: httpx.AsyncBaseTransport | None = None,
    presentation_assets: IgdbPresentationAssets | None = None,
    pdf_render_seconds: int = 12,
    web_presentation: WebPresentation | None = None,
    translation: BffReportTranslationRuntime | None = None,
    strategy: BffStrategyRuntime | None = None,
    products: BffProductRuntime | None = None,
    administration_store: PostgresqlAdministration | None = None,
    administration_recovery_lookup: ManualRecoveryLookupFactory | None = None,
    allowance_notice_store: PostgresqlAllowanceNotifications | None = None,
    saved_visual: (
        visual_module.SavedVisualDelivery
        | private_saved_visual.PrivateSavedVisualDelivery
        | None
    ) = None,
) -> BffReportHistoryRuntime:
    if (
        type(config) is not BffAuthenticationHttpConfig
        or not all(callable(value) for value in (authenticated_uow_factory, clock))
        or (
            web_presentation is not None
            and type(web_presentation) is not WebPresentation
        )
    ):
        raise ValueError(_ERROR)
    selected = replace(config)
    selected.require_enabled()
    try:
        require_utc(clock())
    except Exception:
        raise ValueError(_ERROR) from None
    authentication = await build_bff_authentication_runtime(
        selected,
        token_codec=token_codec,
        csrf_keyring=csrf_keyring,
        transaction_hmac_keyring=transaction_hmac_keyring,
        pkce_sealing_keyring=pkce_sealing_keyring,
        auth_mutation_hmac_keyring=auth_mutation_hmac_keyring,
        pre_auth_uow_factory=pre_auth_uow_factory,
        auth_uow_factory=auth_uow_factory,
        authenticated_uow_factory=authenticated_uow_factory,
        clock=clock,
        monotonic_clock=monotonic_clock,
        uuid_factory=uuid_factory,
        entropy_source=entropy_source,
        endpoint_origin_policy=endpoint_origin_policy,
        token_client_credential=token_client_credential,
        transport=transport,
        administration_store=administration_store,
        administration_recovery_lookup=administration_recovery_lookup,
        allowance_notice_store=allowance_notice_store,
    )
    try:
        runtime = object.__new__(BffReportHistoryRuntime)
        for name, value in (
            ("config", selected),
            ("authentication", authentication),
            (
                "reports",
                OwnedAutomaticReportHistoryService(
                    authenticated_uow_factory, clock=clock
                ),
            ),
            ("pdf", PdfEngine(presentation_assets, render_seconds=pdf_render_seconds)),
            ("translation", translation),
            ("strategy", strategy),
            ("products", products),
            ("web_presentation", web_presentation),
            ("saved_visual", saved_visual),
            ("pdf_clock", clock),
            ("_loop", asyncio.get_running_loop()),
            ("_closed", False),
        ):
            object.__setattr__(runtime, name, value)
        runtime.require_available()
        return runtime
    except BaseException:
        await authentication.aclose()
        raise
