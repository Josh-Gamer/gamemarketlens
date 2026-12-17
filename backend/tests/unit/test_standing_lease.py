"""Synthetic standing orders. Never send to a provider or a real CDN."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import TypeAdapter

from game_market_intel.api import bff_product_channel as channel
from game_market_intel.api import bff_provider_window as windows
from game_market_intel.api import bff_standing_lanes as lanes
from game_market_intel.api.bff_lookup_host import Host, Packet
from game_market_intel.api.bff_provider_query import Projection
from game_market_intel.api.bff_provider_visual import ImageRead
from game_market_intel.api.bff_standing_preview import Preview
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.publication.assets import (
    IgdbPresentationAssets,
    ReviewedImages,
    VisualAdmission,
    VisualChannel,
    _Candidate,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.disposition_catalog import CONTRACT
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_standing_bound import _discovery
    from test_standing_name_adapter import Harness
    from test_standing_preparation import _standing, _work
else:
    from tests.unit.test_standing_bound import _discovery
    from tests.unit.test_standing_name_adapter import Harness
    from tests.unit.test_standing_preparation import _standing, _work


@pytest.mark.parametrize("clock", ["wall", "elapsed", "changed-session", "detached"])
def test_companion_rechecks_short_order_after_reserving(
    clock: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = _standing()
    tick = Mock(return_value=20.0)
    monkeypatch.setattr(lanes, "monotonic", tick)
    now = Mock()
    now.now.return_value = h.at
    monkeypatch.setattr(lanes, "datetime", now)
    assert h.login

    async def scenario() -> None:
        assert h.login
        work = _work(h)
        operation = work.operation(h.owner, "itad")
        args = (h.owner, operation, "itad", "itad:lookup", 65536)
        work.check(*args, sending=False)
        assert h.at + timedelta(seconds=10) < h.login.admission_deadline
        if clock == "wall":
            now.now.return_value = h.at + timedelta(seconds=10)
        elif clock == "elapsed":
            tick.return_value = 30.0
        elif clock == "detached":
            h.channel.active.return_value = False
        proof = (
            replace(h.login, session=uuid4()) if clock == "changed-session" else h.login
        )
        with authorization_scope(proof), pytest.raises(JointStop):
            work.check(*args, sending=True)
        now.now.return_value = h.at
        tick.return_value = 21.0
        h.channel.active.return_value = True
        with pytest.raises(JointStop):
            work.check(*args, sending=True)

    with authorization_scope(h.login):
        asyncio.run(scenario())


@pytest.mark.parametrize("lane", ["prepared", "web", "pdf"])
@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "withdraw",
        "lost",
        "after-one",
        "after-cleanup",
        "deadline",
        "unsettled",
        "elapsed-before-claim",
        "withdraw-on-return",
        "elapsed-on-return",
        "error-after-read",
    ],
)
def test_only_the_original_claim_may_download(
    monkeypatch: pytest.MonkeyPatch, lane: VisualChannel, fault: str
) -> None:
    h = Harness(monkeypatch, image=True)
    now, tick = Mock(), Mock(return_value=100.0)
    monkeypatch.setattr(lanes, "monotonic", tick)
    now.now.side_effect = lambda *_: h.now
    monkeypatch.setattr(lanes, "datetime", now)
    monkeypatch.setattr(windows, "datetime", now)
    check = Mock(return_value=True)
    captured: list[Preview] = []
    source = replace(
        _discovery(h, CONTRACT), companion_current=check, preview_result=captured.append
    )
    c = VisualAdmission(
        701,
        digest("artwork"),
        h.now,
        h.proof.admission_deadline,
        "synthetic",
        True,
        True,
        True,
        h.proof.owner,
        "pdf" if lane == "pdf" else "web",
    )
    observed = json.loads(h.raw)
    observed.update(
        lane=lane,
        purpose="image",
        intent=digest(TypeAdapter(object).dump_python(asdict(c), mode="json")),
    )
    db = MagicMock()
    db.__enter__.return_value = db
    db.scalar.return_value = json.dumps(observed)
    if fault == "lost":
        db.begin.return_value.__exit__.side_effect = TimeoutError("synthetic")
    monkeypatch.setattr(channel, "Session", Mock(return_value=db))
    monkeypatch.setattr(channel, "bind_transaction_authorization", h.bind)
    if fault == "withdraw":
        check.return_value = False
    admission = Mock(return_value=True)
    claim = Mock(return_value=True)
    if fault == "error-after-read":
        read = Mock(wraps=source.read)

        def cut_after_read(*args: object, **kwargs: object) -> Projection:
            value: Projection = read(*args, **kwargs)
            admission.side_effect = TimeoutError("Parent check unavailable")
            return value

        monkeypatch.setattr(windows.Discovery, "read", Mock(side_effect=cut_after_read))

    at_claim: list[bool] = []
    orders: list[Packet] = []

    def run(
        host: Host,
        packet: Packet,
        owner: UUID,
        session: UUID,
        active: Callable[[], bool],
        *,
        output: list[Projection],
        consume: Callable[[], bool],
    ) -> None:
        orders.append(packet)
        assert owner == h.proof.owner and session == h.proof.session and active()
        assert packet.product and packet.product.visual_channel == lane
        if fault == "elapsed-before-claim":
            tick.return_value = 1100.0
            at_claim.extend((active(), consume()))
            raise TimeoutError("No claim")
        assert consume()
        assert not consume()
        if fault == "unsettled":
            raise TimeoutError("Synthetic missing close receipt")
        output.append(
            tuple(
                _Candidate("artwork", i, f"synthetic-{i}", 1600, 900)
                for i in range(1, packet.product.images + 1)
            )
        )
        if fault == "elapsed-on-return":
            tick.return_value = 1100.0
        elif fault == "withdraw-on-return":
            check.return_value = False

    cdn = VisualScenario(game_id=c.game_id)
    monkeypatch.setattr(Host, "run", run)

    def wire(request: httpx.Request) -> httpx.Response:
        reply = cdn.wire(request)
        if fault == "after-one":
            check.return_value = False
        return reply

    class CutAfterCleanup(ImageRead):
        def acquire(
            self,
            admission: VisualAdmission,
            current: Callable[[], bool],
            consume: Callable[[], bool],
            active: Callable[[], bool],
            limit: int,
            prefer_cover: bool,
            wide: bool,
        ) -> ReviewedImages:
            approved = super().acquire(
                admission, current, consume, active, limit, prefer_cover, wide
            )
            if fault == "after-cleanup":
                check.return_value = False
            if fault == "deadline":
                h.now = orders[0].manifest.order.deadline
            return approved

    credentials = Mock(side_effect=AssertionError("no fallback credentials"))
    adapter = IgdbPresentationAssets(
        c,
        credentials,
        transport=httpx.MockTransport(wire),
        clock=lambda: h.now,
        dispatch_permitted=admission,
        reviewed=CutAfterCleanup(source, h.parent, uuid4(), lane),
        consume=claim,
        image_limit=1 if lane == "prepared" else 3,
        prefer_cover=lane == "web",
        single_wide_hero=lane == "prepared",
    )
    with authorization_scope(h.proof):
        result = adapter.prepare(
            c.game_id, c.canonical_sha256, Event(), owner_user_id=c.owner_user_id
        )
    credentials.assert_not_called()
    if lane == "prepared" and fault in ("ok", "after-one"):
        (preview,) = captured
        (image,) = result.images
        assert preview.claim == h.parent and preview.game == c.game_id
        assert preview.scope == c.canonical_sha256
        assert preview.safe_digest == image.provenance.safe_sha256
        assert preview.wire_digest == image.provenance.received_sha256
        assert preview.received == image.provenance.received_bytes
        assert preview.safe_bytes == len(image.data)
        assert preview.fetched == h.now
    else:
        assert not captured
    if fault in ("lost", "withdraw"):
        assert not orders and not cdn.calls and not result.images
        assert db.scalar.call_count == int(fault == "lost")
        claim.assert_not_called()
        return
    assert len(orders) == 1 and db.scalar.call_count == 1
    assert orders[0].manifest.order.deadline < c.ends_at
    if fault == "elapsed-before-claim":
        assert at_claim == [False, False]
        claim.assert_not_called()
        assert not result.requests and not cdn.calls and not result.images
        return
    claim.assert_called_once()
    if fault == "unsettled":
        assert not result.images and not cdn.calls
        assert result.cleanup == "unknown" and not result.requests
        return
    expected = adapter.image_limit if fault == "ok" else int(fault == "after-one")
    assert cdn.calls == ["cdn"] * expected
    assert dict(result.requests) == {
        "twitch_token": 1,
        "twitch_validate": 1,
        "metadata": 1,
        "cdn": expected,
        "twitch_revoke": 1,
    }
    assert result.cleanup == "confirmed"
    if expected == adapter.image_limit:
        assert len(result.images) == expected
    else:
        assert not result.images
