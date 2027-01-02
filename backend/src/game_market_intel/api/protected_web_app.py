"""Same-origin protected Web factory over the unchanged configured BFF app."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

from game_market_intel.api.bff_application_config import BFF_CONFIGURATION_KEYS
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.bff_configuration_snapshot import BffInputSnapshot
from game_market_intel.api.bff_standing_instance import INSTANCE_ID, SERVICE_ID
from game_market_intel.api.bff_study_config import RELEASE
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.api.web_bundle import (
    WEB_BUNDLE_ROOT,
    WebBundleResources,
    bundle_root,
    load_protected_bundle,
)
from game_market_intel.api.web_cache import (
    ProtectedWebCachePolicy,
    private_server_error,
)


def startup_fields(factories: BffApplicationFactories | None) -> tuple[str, ...]:
    """Carry platform identity through both snapshots only for a waiting receiver."""
    standing = factories.standing_controller if factories is not None else None
    if standing is not None and standing.intake and standing.receiver is not None:
        if standing.receiver.wait is not None:
            return (*BFF_CONFIGURATION_KEYS, SERVICE_ID, INSTANCE_ID)
    return BFF_CONFIGURATION_KEYS


def create_protected_web_app(
    inputs: Mapping[str, str] | None = None,
    *,
    factories: BffApplicationFactories | None = None,
    controlled_account_activation: bool = False,
) -> FastAPI:
    """Snapshot inputs; the caller alone selects controlled-account navigation."""
    source = os.environ if inputs is None else inputs
    mode = source.get("GMI_BFF_MODE", "disabled")
    if mode == "disabled":
        return create_protected_app({"GMI_BFF_MODE": mode}, factories=factories)
    snapshot = BffInputSnapshot(source, startup_fields(factories))
    root_value = source.get(WEB_BUNDLE_ROOT)
    app = create_protected_app(
        snapshot,
        factories=factories,
        controlled_account_activation=controlled_account_activation,
    )
    root = bundle_root(root_value)
    static = WebBundleResources(snapshot["GMI_BFF_EXPECTED_ORIGIN"])
    original_lifespan = app.router.lifespan_context
    app.state.gmi_web_ready = False

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[Any]:
        admitted = load_protected_bundle(root)
        try:
            async with original_lifespan(application) as state:
                static.files = admitted
                application.state.gmi_web_ready = True
                try:
                    yield state
                finally:
                    application.state.gmi_web_ready = False
        finally:
            static.files = None

    app.router.lifespan_context = lifespan
    static.attach(app)
    app.add_middleware(ProtectedWebCachePolicy)
    app.add_middleware(RequestDiagnostics, release=snapshot.get(RELEASE))
    app.add_exception_handler(Exception, private_server_error)
    return app
