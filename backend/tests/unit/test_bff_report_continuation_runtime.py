"""Borrowed ownership, parent validation and shutdown without provider work."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_direct_research_runtime import (
    build_direct_research_runtime,
)
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
    build_report_continuation_runtime,
)
from game_market_intel.services.owned_report_continuations import (
    ContinuationUnavailable,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
    )
    from test_bff_report_history_api import (
        ReportMemory,
        fixture_detail,
    )
else:
    from tests.integration.test_bff_report_history_api import (
        ProtocolTransport,
        ReportMemory,
        fixture_detail,
    )
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "v1",
        "owner",
        "report_id",
        "scope",
        "operation",
        "family",
        "descriptor",
        "extra_descriptor",
    ],
)
def test_invalid_parent_cannot_mint_binding(mutation: str) -> None:
    async def run() -> None:
        memory, sources, model = ReportMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(
            rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
        )
        history = await memory.build(provider)
        direct = build_direct_research_runtime(
            history, **research_dependencies(sources, model)
        )
        runtime = build_report_continuation_runtime(
            direct,
            monotonic_clock=lambda: memory.monotonic,
            utc_clock=lambda: memory.now,
        )
        owner = UUID(int=7)
        parent = memory.add(owner, fixture_detail())
        identifier = parent.report.report_id
        context = history.reports.read_regeneration_context(owner, identifier)
        if mutation == "v1":
            memory.saved[(owner, identifier)] = replace(
                parent, metadata_version=1, regeneration_descriptor_json=None
            )
        elif mutation == "owner":
            context = replace(
                context, report=replace(context.report, owner_user_id=UUID(int=8))
            )
        elif mutation == "report_id":
            context = replace(
                context, report=replace(context.report, report_id="report-ffffffffffff")
            )
        elif mutation == "scope":
            context = replace(context, scope_sha256="0" * 64)
        elif mutation == "operation":
            context = replace(
                context, operation="research_report_wikidata_game_profile_run"
            )
        elif mutation == "family":
            context = replace(context, report_family="wikidata_game_profile")
        elif mutation == "descriptor":
            context = replace(context, regeneration_descriptor_json=b"{}")
        else:
            descriptor = json.loads(context.regeneration_descriptor_json)
            descriptor["owner"] = "injected"
            context = replace(
                context, regeneration_descriptor_json=json.dumps(descriptor).encode()
            )
        try:
            if mutation == "v1":
                with pytest.raises(ContinuationUnavailable):
                    runtime.read_parent(owner, identifier)
            else:
                with patch.object(
                    type(history.reports),
                    "read_regeneration_context",
                    return_value=context,
                ):
                    with pytest.raises(ContinuationUnavailable):
                        runtime.read_parent(owner, identifier)
            assert (
                not runtime.registry._records and not sources.calls and not model.calls
            )
        finally:
            await runtime.aclose()
            await direct.aclose()
            await history.aclose()

    asyncio.run(run())


def test_exact_borrowed_graph_builder_and_close_detaches_registry() -> None:
    async def run() -> None:
        memory, sources, model = ReportMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(
            rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
        )
        history = await memory.build(provider)
        direct = build_direct_research_runtime(
            history, **research_dependencies(sources, model)
        )
        with pytest.raises(ValueError):
            BffReportContinuationRuntime()
        runtime = build_report_continuation_runtime(
            direct,
            monotonic_clock=lambda: memory.monotonic,
            utc_clock=lambda: memory.now,
        )
        assert runtime.direct is direct and direct.history is history
        assert direct.continuations is runtime.registry
        assert repr(runtime) == "BffReportContinuationRuntime()"
        try:
            with pytest.raises(ValueError):
                build_report_continuation_runtime(
                    direct,
                    monotonic_clock=lambda: memory.monotonic,
                    utc_clock=lambda: memory.now,
                )
            await runtime.aclose()
            await runtime.aclose()
            assert direct.continuations is None
            direct.require_available()
            with pytest.raises(RuntimeError):
                runtime.require_available()
            assert not sources.calls and not model.calls
        finally:
            await direct.aclose()
            await history.aclose()

    asyncio.run(run())
