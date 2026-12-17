"""One newly acquired preview with an independently received Web result."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from threading import Event
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from game_market_intel.api import bff_provider_visual as visual_api
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_standing_audit import AuditUnconfirmed, audit
from game_market_intel.api.bff_standing_lanes import CompanionLease
from game_market_intel.api.bff_standing_preview import (
    Preview,
    PreviewReadback,
    admission_pin,
)
from game_market_intel.publication.assets import AssetBundle, _Candidate, safe_image
from game_market_intel.publication.preparation_visual import prepared_grant
from game_market_intel.publication.web_images import WebImage, WebPresentation
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.disposition_catalog import CONTRACT
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import visual

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, OWNER, manifest, scope
    from test_preparation_artwork import Claims, delivery
    from test_standing_audit import Snapshot
else:
    from tests.unit.test_joint_game_evidence import NOW, OWNER, manifest, scope
    from tests.unit.test_preparation_artwork import Claims, delivery
    from tests.unit.test_standing_audit import Snapshot


@pytest.fixture(scope="module")
def original() -> AssetBundle:
    s = Snapshot(True)
    item = safe_image(
        visual(),
        game_id=405,
        kind="artwork",
        asset_id=22,
        image_id="prepared-art",
        size="1080p",
        fetched_at=s.draw.claimed + timedelta(seconds=18),
        use_basis="private-preparation-visual-v1",
    )
    return AssetBundle(
        (item,),
        requests=tuple(
            dict(
                twitch_token=1, twitch_validate=1, metadata=1, cdn=1, twitch_revoke=1
            ).items()
        ),
        cleanup="confirmed",
        stopped_after="complete",
        last_http_status=200,
    )


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "first-encoding",
        "wrong-receiver",
        "wrong-picture",
        "size-change",
        "time-change",
        "wire-change",
        "other-claim",
        "other-owner",
        "other-manifest",
        "other-scope",
        "late",
        "early",
        "lane",
        "projection",
        "missing-claim",
        "wrong-grant",
        "too-large",
        "bool-bytes",
        "no-cleanup",
    ],
)
def test_preview_receipt_checks_the_actual_delivery(
    original: AssetBundle, fault: str
) -> None:
    s = Snapshot(True)
    permit = uuid4()
    t = s.target
    scope = digest("prepared")
    seen = s.draw.claimed
    end = seen + timedelta(minutes=15)
    grant = prepared_grant(t.owner, 405, scope, seen, end)
    t = replace(
        t,
        prepared=True,
        intent=admission_pin(grant),
        window=t.window.model_copy(update={"uses": ("name", "image")}),
    )
    query = GameRead(
        purpose="image",
        trial=t.trial,
        owner=t.owner,
        parent=t.parent,
        slot=0,
        game=405,
        target=405,
        rights=t.intent,
        until=end,
        visual_permit=permit,
        visual_proof=scope,
        visual_channel="prepared",
        images=1,
        wide=True,
    )
    candidate = _Candidate("artwork", 22, "prepared-art", 1600, 900)
    p = Preview.acquired(t.window.pin, query, candidate, original, grant)
    presentation = WebPresentation(grant, original, synthetic=True)
    delivered = presentation.select(405, scope, p.fetched, t.owner)
    presentation.close()
    assert delivered and delivered.data != original.images[0].data
    if fault == "first-encoding":
        delivered = WebImage(original.images[0].data, "artwork", True)
    if fault == "wrong-picture":
        delivered = replace(delivered, data=delivered.data + b"x")
    receipt = PreviewReadback.delivered(
        uuid4() if fault == "wrong-receiver" else t.parent,
        permit,
        scope,
        405,
        delivered,
        p.seal,
    )

    s.draw.operation = digest(["provider-draw-v1", t.window.pin, str(query.request)])
    s.draw.request = query.request
    s.draw.binding = query.key
    s.draw.valid_until = query.until
    s.draw.http = 5
    s.draw.bytes_reserved = 3687424
    s.facts[8].proof = p.projection
    for call in s.calls:
        call.request = call.operation_id = query.request
    summary = s.summary["history"]
    assert isinstance(summary, list)
    for h, data in zip(s.history, summary, strict=True):
        h.lane = data["lane"] = "prepared"
        if h.claimed:
            h.http = data["http"] = 5
            h.bytes_reserved = data["bytes"] = 3687424

    if fault == "size-change":
        p = replace(p, received=p.received + 1)
    elif fault == "time-change":
        p = replace(p, fetched=p.fetched + timedelta(seconds=1))
    elif fault == "wire-change":
        p = replace(p, wire_digest=digest("changed"))
    elif fault == "other-claim":
        p = replace(p, claim=t.owner)
    elif fault == "other-owner":
        t = replace(t, owner=uuid4())
    elif fault == "other-manifest":
        p = replace(p, permit=uuid4())
    elif fault == "other-scope":
        p = replace(p, scope=digest("other"))
    elif fault == "late":
        p = replace(p, fetched=s.draw.expires)
    elif fault == "early":
        p = replace(p, fetched=seen)
    elif fault == "lane":
        t = replace(t, prepared=False)
    elif fault == "projection":
        p = replace(p, projection=digest("wrong"))
    elif fault == "too-large":
        p = replace(p, received=3145729)
    elif fault == "bool-bytes":
        p = replace(p, received=True)
    elif fault == "no-cleanup":
        s.facts.pop(12)
    if fault == "wrong-grant":
        seen -= timedelta(seconds=1)

    draw, history, facts, calls, claim = (MagicMock() for _ in range(5))
    draw.one.return_value = s.draw
    history.all.return_value = s.history
    facts.all.return_value = s.facts
    calls.all.return_value = s.calls
    claim.one.return_value = SimpleNamespace(verified_at=seen, expires_at=end)
    if fault == "missing-claim":
        claim.one.side_effect = ValueError("not returned")
    s.c.execute.side_effect = [draw, history, facts, calls, claim]
    outcome = PreviewReadback(p, receipt)
    if fault != "ok":
        with pytest.raises(AuditUnconfirmed):
            audit(s.c, t, summary=s.summary, result=outcome)
        return
    record = audit(s.c, t, summary=s.summary, result=outcome)
    assert record.preview == p.seal and record.bound_result
    assert record.calls == record.charged_http == 5
    assert record.reserved == record.charged_bytes == 3687424
    assert record.received == 400 + p.received
    assert not replace(record, preview=None).bound_result
    assert not replace(record, calls=4).bound_result


def test_actual_preparation_and_release_do_not_charge_a_cache_hit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scenario = VisualScenario(game_id=1950)
    claims = Claims()
    service = delivery(claims, scenario, [NOW])
    selection = manifest(scope())
    login = SimpleNamespace(
        owner=OWNER, session=uuid4(), admission_deadline=selection.expires_at
    )
    monkeypatch.setattr(visual_api, "current_authorization", lambda: login)
    source = MagicMock()
    source.controller.contract = CONTRACT
    source.controller.trial = uuid4()
    source.window.pin = digest("fixture")
    captured: list[Preview] = []
    source.preview_result = captured.append

    def read(
        job: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        consume: Callable[[], bool],
        retain: Callable[[CompanionLease], None],
    ) -> tuple[_Candidate, ...]:
        assert session == login.session and permitted(job)
        lease = MagicMock(spec=CompanionLease)
        lease.session = session
        retain(lease)
        assert consume() and permitted(job)
        return (_Candidate("artwork", 22, "synthetic-preview", 1600, 900),)

    source.read.side_effect = read
    service.reviewed = lambda claim, permit, lane: visual_api.ImageRead(
        source, claim, permit, lane
    )
    try:
        item = service.prepare(OWNER, selection, Event())
        assert item is not None
        image = service.release(item, OWNER)
        assert image and image.synthetic
        (p,) = captured
        assert p.permit == selection.manifest_id and p.claim == item.claim
        assert p.published_digest == sha256(image.data).hexdigest()
        assert p.published_bytes == len(image.data)
        assert p.published_digest != p.safe_digest
        assert service.prepare(OWNER, selection, Event()) is item
        assert service.release(item, OWNER) == image
        assert service.release(item, uuid4()) is None
        claims.allowed = False
        assert service.release(item, OWNER) is None
        assert len(captured) == len(claims.rows) == source.read.call_count == 1
        assert scenario.calls == ["cdn"]
    finally:
        service.close()
