"""Uvicorn factory for the explicitly configured, protected report application."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from fastapi import FastAPI

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import (
    BffApplicationFactories,
    BffApplicationResources,
)
from game_market_intel.api.bff_report_app import create_report_bff_app


def create_protected_app(
    inputs: Mapping[str, str] | None = None,
    *,
    factories: BffApplicationFactories | None = None,
    controlled_account_activation: bool = False,
) -> FastAPI:
    """No resources at import or factory time; enabled acquisition uses lifespan."""
    configuration = load_bff_application_configuration(inputs)
    if configuration is None:
        return create_report_bff_app()
    configuration = replace(
        configuration,
        http=replace(
            configuration.http,
            controlled_account_activation=controlled_account_activation,
        ),
    )
    resources = BffApplicationResources(
        configuration, factories if factories is not None else BffApplicationFactories()
    )
    return create_report_bff_app(
        configuration.http,
        runtime_factory=resources.history,
        research_runtime_factory=resources.research,
        continuation_runtime_factory=resources.continuation,
    )
