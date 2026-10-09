"""Replay precedes transient authority; description never consumes or extends it."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from starlette.responses import Response

from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_report_continuations import (
    ContinuationPurpose,
    ContinuationUnavailable,
)
from game_market_intel.services.report_regeneration_intents import (
    RegenerationIntentBinding,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_bff_product_runtime import runtime
    from test_owned_report_continuations import (
        OWNER,
        SESSION,
        binding,
        initial,
        registry,
    )
else:
    from tests.unit.test_bff_product_runtime import runtime
    from tests.unit.test_owned_report_continuations import (
        OWNER,
        SESSION,
        binding,
        initial,
        registry,
    )


@pytest.mark.parametrize("conflict", [False, True])
def test_consumed_authority_is_not_inspected_for_durable_replay(conflict: bool) -> None:
    async def run() -> None:
        product, requests, start = runtime()
        requests.read.return_value = start.attempt
        context = (
            replace(start.context, request_sha256="f" * 64)
            if conflict
            else start.context
        )

        async def forbidden_prepare() -> tuple[ReportLanguage | None, bool]:
            raise AssertionError("Replay inspected consumed transient authority.")

        async def forbidden_operation(_: ProductStart) -> Response:
            raise AssertionError("Replay dispatched new work.")

        if conflict:
            with pytest.raises(PersistenceConflictError):
                await product.execute(
                    context,
                    language=None,
                    strategy_enabled=False,
                    prepare=forbidden_prepare,
                    operation=forbidden_operation,
                )
        else:
            response = await product.execute(
                context,
                language=None,
                strategy_enabled=False,
                prepare=forbidden_prepare,
                operation=forbidden_operation,
            )
            assert response.status_code == 202
        requests.begin.assert_not_called()
        requests.close_unfinished.assert_not_called()

    asyncio.run(run())


def test_new_request_uses_frozen_continuation_plan_before_execution() -> None:
    async def run() -> None:
        product, requests, start = runtime()
        requests.read.return_value = None
        events: list[str] = []

        async def prepare() -> tuple[ReportLanguage | None, bool]:
            events.append("prepare")
            return "zh-TW", True

        async def execute(_: ProductStart) -> Response:
            assert events == ["prepare"]
            events.append("execute")
            return Response("{}")

        await product.execute(
            start.context,
            language=None,
            strategy_enabled=False,
            prepare=prepare,
            operation=execute,
        )
        requests.begin.assert_called_once_with(
            start.context, language="zh-TW", strategy_enabled=True
        )
        assert events == ["prepare", "execute"]

    asyncio.run(run())


@pytest.mark.parametrize("probe", ["owner", "session", "expired", "claimed"])
def test_direct_description_preserves_one_use_and_rejects_foreign_or_stale(
    probe: str,
) -> None:
    records, clock = registry()
    frozen = binding()
    issued = records.create_intent(OWNER, SESSION, frozen)
    expiry = records._records[0].expires
    assert (
        records.describe_direct_intent(OWNER, SESSION, issued.regeneration_intent_id)
        == frozen
    )
    assert records._records[0].state == "intent"
    assert records._records[0].expires == expiry
    owner = UUID(int=9) if probe == "owner" else OWNER
    session = UUID(int=9) if probe == "session" else SESSION
    if probe == "expired":
        clock.value = expiry
    if probe == "claimed":
        records.claim_intent(OWNER, SESSION, issued.regeneration_intent_id, "direct")
    with pytest.raises(ContinuationUnavailable):
        records.describe_direct_intent(owner, session, issued.regeneration_intent_id)
    if probe in ("owner", "session"):
        claimed = records.claim_intent(
            OWNER, SESSION, issued.regeneration_intent_id, "direct"
        )
        assert claimed.binding == frozen


@pytest.mark.parametrize("regenerated", [False, True])
def test_browser_description_does_not_consume_token_or_change_expiry(
    regenerated: bool,
) -> None:
    records, _ = registry()
    frozen: RegenerationIntentBinding | None
    purpose: ContinuationPurpose
    if regenerated:
        frozen = binding(browser=True)
        issued = records.create_intent(OWNER, SESSION, frozen)
        flow = records.claim_intent(
            OWNER,
            SESSION,
            issued.regeneration_intent_id,
            "browser_assisted",
            "steam_store_profile",
        )
        # Reuse an actual synthetic pairing's public composite, not a new grant.
        specimen, _ = registry()
        original = initial(specimen)
        pairing = records.begin_regeneration(flow, original.composite)
        submission = replace(
            original,
            pairing_id=pairing.pairing_id,
            pairing_token=pairing.pairing_token,
            bridge_nonce=pairing.bridge_nonce,
        )
        purpose = "regeneration"
    else:
        frozen = None
        submission = initial(records)
        purpose = "initial"
    expiry = records._records[-1].expires
    assert (
        records.describe_browser_submission(
            OWNER, SESSION, purpose, "steam_store_profile", submission
        )
        == frozen
    )
    assert records._records[-1].expires == expiry
    assert records._records[-1].state == "pairing"
    with pytest.raises(ContinuationUnavailable):
        records.describe_browser_submission(
            UUID(int=9), SESSION, purpose, "steam_store_profile", submission
        )
    flow = records.claim_submission(
        OWNER, SESSION, purpose, "steam_store_profile", submission
    )
    assert flow.handoff is not None
    flow.handoff.consume_submission(submission)
    with pytest.raises(ContinuationUnavailable):
        records.describe_browser_submission(
            OWNER, SESSION, purpose, "steam_store_profile", submission
        )
