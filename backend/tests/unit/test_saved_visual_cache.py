"""Safe Web reuse never mints preparation permits or inherits the PDF budget."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import httpx
import pytest

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.publication.visual_configuration import VisualUse
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_saved_visual_configuration import NOW, visual_config
else:
    from tests.unit.test_saved_visual_configuration import NOW, visual_config


Delivery = tuple[
    SavedVisualDelivery, VisualScenario, MagicMock, list[datetime], list[bool]
]


@pytest.fixture
def delivery() -> Iterator[Delivery]:
    config = visual_config()
    scenario = VisualScenario()
    secrets = MagicMock(return_value=("synthetic-client", "synthetic-secret"))
    clock = [NOW]
    permitted = [True]
    claims: dict[str, UUID] = {}

    def check(
        configuration: object, use: str, claim: UUID, *, consume: bool = False
    ) -> bool:
        assert configuration == config
        if not permitted[0]:
            return False
        if consume:
            if use in claims:
                return False
            claims[use] = claim
        return claims.get(use) == claim

    admission = MagicMock()
    admission.check.side_effect = check
    owner = SavedVisualDelivery(
        config,
        admission,
        secrets,
        lambda: clock[0],
        lambda: httpx.MockTransport(scenario.wire),
    )
    try:
        yield owner, scenario, secrets, clock, permitted
    finally:
        owner.close()


def prepare(
    owner: SavedVisualDelivery, use: VisualUse = "web"
) -> tuple[AssetBundle, bool]:
    config = owner.config
    with owner.lease(
        use,
        config.report_id,
        config.canonical_sha256,
        config.game_id,
        config.owner_user_id,
        threading.Event(),
    ) as work:
        bundle = work.prepare()
        return bundle, work.cache_reused


def test_web_cache_and_pdf_have_independent_durable_claims(delivery: Delivery) -> None:
    owner, scenario, secrets, _, _ = delivery
    first, cached = prepare(owner)
    assert len(first.images) == 3 and not cached
    assert [image.provenance.kind for image in first.images] == [
        "cover",
        "artwork",
        "screenshot",
    ]
    calls = tuple(scenario.calls)
    second, cached = prepare(owner)
    assert cached and second.images == first.images and second.requests == ()
    assert tuple(scenario.calls) == calls
    pdf, cached = prepare(owner, "pdf")
    assert len(pdf.images) == 3 and not cached
    assert scenario.calls.count("metadata") == 2
    assert scenario.calls.count("cdn") == 6
    assert secrets.call_count == 2
    assert not prepare(owner, "pdf")[0].images


def test_rebuilt_delivery_does_not_refill_consumed_claim(delivery: Delivery) -> None:
    owner, scenario, secrets, clock, _ = delivery
    assert prepare(owner)[0].images
    owner.close()
    rebuilt = SavedVisualDelivery(
        owner.config,
        owner.admission,
        secrets,
        lambda: clock[0],
        lambda: httpx.MockTransport(scenario.wire),
    )
    try:
        assert not prepare(rebuilt)[0].images
        assert scenario.calls.count("metadata") == 1 and secrets.call_count == 1
    finally:
        rebuilt.close()


@pytest.mark.parametrize("failure", ["404", "timeout", "html"])
def test_failed_preparation_cannot_automatically_or_manually_refill(
    delivery: Delivery, failure: str
) -> None:
    owner, scenario, secrets, _, _ = delivery
    scenario.failure = failure
    assert not prepare(owner)[0].images
    calls = tuple(scenario.calls)
    scenario.failure = ""
    assert not prepare(owner)[0].images
    assert tuple(scenario.calls) == calls and secrets.call_count == 1


@pytest.mark.parametrize("reason", ["cutoff", "revoked", "closed"])
def test_retained_bytes_are_not_released_after_authority_ends(
    delivery: Delivery, reason: str
) -> None:
    owner, scenario, secrets, clock, permitted = delivery
    assert prepare(owner)[0].images
    calls = tuple(scenario.calls)
    if reason == "cutoff":
        clock[0] += timedelta(hours=1)
    elif reason == "revoked":
        permitted[0] = False
    else:
        owner.close()
    assert not prepare(owner)[0].images
    assert tuple(scenario.calls) == calls and secrets.call_count == 1


def test_wrong_report_and_owner_never_reach_cache_or_credentials(
    delivery: Delivery,
) -> None:
    owner, scenario, secrets, _, _ = delivery
    config = owner.config
    for report, user, digest, game in (
        ("report-ffffffffffff", config.owner_user_id, config.canonical_sha256, 14593),
        (config.report_id, UUID(int=999), config.canonical_sha256, 14593),
        (config.report_id, config.owner_user_id, "b" * 64, 14593),
        (config.report_id, config.owner_user_id, config.canonical_sha256, 1),
    ):
        with owner.lease("web", report, digest, game, user, threading.Event()) as work:
            assert not work.prepare().images
    assert not scenario.calls and not secrets.called
