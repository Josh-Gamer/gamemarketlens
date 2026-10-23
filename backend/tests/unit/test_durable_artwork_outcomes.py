"""Saved outcome truth, duplicate/no-redispatch and ambiguous persistence."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock
from uuid import UUID

import httpx
import pytest

from game_market_intel.publication.artwork_status import ArtworkStatus
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_durable_visual_cache import durable_config
    from test_saved_visual_cache import prepare
    from test_saved_visual_configuration import NOW
else:
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_saved_visual_cache import prepare
    from tests.unit.test_saved_visual_configuration import NOW


@pytest.mark.parametrize(
    "state",
    [
        "preparing",
        "ready",
        "no_suitable_image",
        "fetch_failed",
        "save_failed",
        "expired",
        "revoked",
        "unknown",
        "unavailable",
    ],
)
def test_used_or_uncertain_states_never_offer_reacquisition(state: str) -> None:
    actual = ArtworkStatus.model_validate(dict(state=state, can_prepare=False))
    assert not actual.can_prepare
    with pytest.raises(ValueError):
        ArtworkStatus.model_validate(dict(state=state, can_prepare=True))


@pytest.mark.parametrize(
    "document",
    [
        {},
        {"state": "not_started"},
        {"state": "not_started", "can_prepare": "true"},
        {"state": "not_started", "can_prepare": True, "claim": "private"},
        {"state": "invented", "can_prepare": False},
    ],
)
def test_incomplete_or_private_status_is_not_silently_defaulted(
    document: object,
) -> None:
    with pytest.raises(ValueError):
        ArtworkStatus.model_validate(document)


@pytest.mark.parametrize(
    "failure", ["", "empty", "404", "store", "store_unknown", "receipt_unknown"]
)
def test_terminal_receipts_never_replenish_consumed_web_or_pdf(failure: str) -> None:
    config = replace(
        durable_config(), version="saved-report-visual-v3", display_ends_at=None
    )
    scenario = VisualScenario(
        failure="404" if failure in {"404", "receipt_unknown"} else ""
    )
    claims: dict[str, UUID] = {}
    payloads: dict[str, bytes] = {}
    outcomes: dict[str, str] = {}

    def wire(request: httpx.Request) -> httpx.Response:
        response = scenario.wire(request)
        if failure == "empty" and request.url.host == "api.igdb.com":
            return httpx.Response(200, json=[{"id": config.game_id}])
        return response

    def check(c: object, use: str, claim: UUID, *, consume: bool = False) -> bool:
        assert c == config
        if consume:
            if use in claims:
                return False
            claims[use] = claim
        return claims.get(use) == claim

    def cache(
        c: object,
        use: str,
        action: str,
        claim: UUID | None = None,
        payload: bytes | None = None,
    ) -> bytes | None:
        assert c == config
        if action == "store":
            assert claim == claims[use] and payload is not None and use not in payloads
            if failure == "store":
                raise ValueError("Synthetic rolled-back store")
            payloads[use] = payload
            outcomes[use] = "ready"  # The actual schema commits both atomically.
            if failure == "store_unknown":
                raise ValueError("Synthetic lost commit response")
            return b"\x01"
        if action == "check":
            return b"\x01" if use in payloads else None
        assert action == "load"
        return payloads.get(use)

    def record(c: object, use: str, claim: UUID, state: str) -> bool:
        assert c == config and claim == claims[use]
        if use in payloads:
            return False  # Never replace independently saved bytes with failure.
        if failure == "receipt_unknown":
            raise ValueError("Synthetic lost receipt")
        outcomes[use] = state
        return True

    admission = MagicMock()
    admission.check.side_effect = check
    admission.cache.side_effect = cache
    admission.record_outcome.side_effect = record
    credentials = MagicMock(return_value=("synthetic-client", "synthetic-secret"))

    def delivery() -> SavedVisualDelivery:
        return SavedVisualDelivery(
            config,
            admission,
            credentials,
            lambda: NOW,
            lambda: httpx.MockTransport(wire),
            record_outcomes=True,
        )

    uses: tuple[Literal["web", "pdf"], ...] = ("web", "pdf")
    first = delivery()
    try:
        for use in uses:
            if failure in {"store", "store_unknown", "receipt_unknown"}:
                with pytest.raises(ValueError):
                    prepare(first, use)
            else:
                bundle, _ = prepare(first, use)
                assert bool(bundle.images) == (failure == "")
    finally:
        first.close()
    expected = {
        "": "ready",
        "empty": "no_suitable_image",
        "404": "fetch_failed",
        "store": "save_failed",
        "store_unknown": "ready",
        "receipt_unknown": None,
    }[failure]
    assert outcomes == ({} if expected is None else dict(web=expected, pdf=expected))
    calls = tuple(scenario.calls)
    assert credentials.call_count == 2 and len(claims) == 2
    reopened = delivery()
    try:
        for use in uses:
            bundle, reused = prepare(reopened, use)
            assert bool(bundle.images) == (expected == "ready")
            assert reused == (expected == "ready")
        assert tuple(scenario.calls) == calls and credentials.call_count == 2
    finally:
        reopened.close()
