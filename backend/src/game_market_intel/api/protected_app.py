"""Uvicorn factory for the explicitly configured, protected report application."""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import FastAPI

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import (
    BffApplicationFactories,
    BffApplicationResources,
)
from game_market_intel.api.bff_password_change_http import build_password_change_router
from game_market_intel.api.bff_report_app import create_report_bff_app


def create_protected_app(
    inputs: Mapping[str, str] | None = None,
    *,
    factories: BffApplicationFactories | None = None,
    controlled_account_activation: bool = False,
) -> FastAPI:
    """No resources at import or factory time; enabled acquisition uses lifespan."""
    configuration = load_bff_application_configuration(
        inputs, controlled_account_activation=controlled_account_activation
    )
    if configuration is None:
        return create_report_bff_app()
    resources = BffApplicationResources(
        configuration, factories if factories is not None else BffApplicationFactories()
    )
    closed = (
        configuration.controlled_research is not None
        and configuration.controlled_research.mode == "closed"
    )
    app = create_report_bff_app(
        configuration.http,
        runtime_factory=resources.history,
        research_runtime_factory=None if closed else resources.research,
        continuation_runtime_factory=None if closed else resources.continuation,
        product_worker_factory=(
            resources.product_worker
            if configuration.product_queue_enabled and not closed
            else None
        ),
        password_policy_from_database=configuration.password_recovery is not None,
    )
    if configuration.password_recovery is not None:
        app.include_router(
            build_password_change_router(
                configuration.password_recovery.notification,
                resources.password_receiver,
            )
        )
    return app
