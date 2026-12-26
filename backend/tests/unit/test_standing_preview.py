"""One newly acquired preview with an independently received Web result."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from functools import partial
from hashlib import sha256
from threading import Event, get_ident
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from starlette.responses import Response

from game_market_intel.api import bff_preparation_presentation as presentation_api
from game_market_intel.api import bff_provider_visual as visual_api
from game_market_intel.api import bff_research_http_common as research
from game_market_intel.api import bff_standing_lanes as lanes
from game_market_intel.api import bff_standing_name as names
from game_market_intel.api import bff_standing_wait as waiting
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_standing_audit import AuditUnconfirmed, audit
from game_market_intel.api.bff_standing_exchange import Job, Submitted
from game_market_intel.api.bff_standing_lanes import CompanionLease
from game_market_intel.api.bff_standing_preview import (
    Preview,
    PreviewReadback,
    admission_pin,
)
from game_market_intel.api.bff_standing_wait import Handoff
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.publication.assets import (
    AssetBundle,
    AssetUnavailable,
    _Candidate,
    safe_image,
)
from game_market_intel.publication.preparation_visual import (
    PreparedArtwork,
    prepared_grant,
)
from game_market_intel.publication.web_images import WebImage, WebPresentation
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.disposition_catalog import CONTRACT
from game_market_intel.storage.postgresql.intake_catalog import INTAKE_PROFILES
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


def test_preview_challenge_binds_only_the_first_private_release(
    original: AssetBundle,
) -> None:
    from game_market_intel.api.bff_standing_delivery import preview_expected
    from game_market_intel.research_reports.joint_contract import STREAMS
    from game_market_intel.research_reports.joint_selection import (
        SelectedNeutralResearchRequest,
        selection_for_scope,
    )

    t = Snapshot(True).target
    window = t.window.model_copy(
        update={
            "uses": ("name", "identity", "image"),
            "starts": NOW - timedelta(minutes=2),
            "ends": NOW + timedelta(hours=1),
        }
    )
    base = scope(STREAMS)
    rights = tuple(
        u.model_copy(update={"retention_until": None}) for u in base.use_versions
    )
    saved = manifest(base.model_copy(update={"use_versions": rights}))
    selection = selection_for_scope(saved.scope)
    key = saved.scope.sha256
    grant = prepared_grant(OWNER, 1950, key, saved.verified_at, saved.expires_at)
    query = GameRead(
        purpose="image",
        trial=t.trial,
        owner=OWNER,
        parent=t.parent,
        slot=0,
        game=1950,
        target=1950,
        rights=admission_pin(grant),
        until=NOW + timedelta(seconds=30),
        visual_permit=saved.manifest_id,
        visual_proof=key,
        visual_channel="prepared",
        images=1,
        wide=True,
    )
    # Generated locally. Use the actual first and second encodings and mark
    # only the negative control as a synthetic-mode Web response.
    safe = safe_image(
        visual(),
        game_id=query.game,
        kind="artwork",
        asset_id=22,
        image_id="prepared-art",
        size="1080p",
        fetched_at=NOW,
        use_basis=grant.use_basis,
    )
    bundle = replace(original, images=(safe,))
    candidate = _Candidate("artwork", 22, "prepared-art", 1600, 900)
    preview = Preview.acquired(window.pin, query, candidate, bundle, grant)
    view = WebPresentation(grant, bundle)
    event = Event()
    item = PreparedArtwork(
        OWNER, saved, query.game, query.parent, grant.ends_at, view, event
    )
    image = view.select(query.game, key, NOW, OWNER)
    assert image and image.data != safe.data
    received = PreviewReadback.delivered(
        item.claim, saved.manifest_id, key, query.game, image, preview.seal
    )
    result = PreviewReadback(preview, received)
    build = partial(
        preview_expected,
        scope=window.permission,
        ordinal=2,
        parent=item.claim,
        observation=t.observation,
        projection=preview.projection,
        selection=selection,
        image=image,
        result=result,
        query=query,
        item=item,
        owner=OWNER,
        trial=t.trial,
        window=window,
        now=NOW,
    )
    plan = build()
    pin = digest(
        [
            "gml-client-challenge-v1",
            window.permission,
            2,
            str(item.claim),
            t.observation,
            preview.projection,
            preview.seal,
            None,
        ]
    )
    assert plan.challenge == "3" + pin[1:]
    assert plan.original == preview.seal and plan.review is None
    assert plan.receipt == digest(
        [
            "gml-client-preview-v1",
            plan.challenge,
            {
                "igdb_id": 1950,
                "selected_title": "Clockwork Orchard",
                "research_object_revision": 1,
            },
            "artwork",
            len(image.data),
            sha256(image.data).hexdigest(),
        ]
    )
    assert not event.is_set() and build() == plan
    assert build(ordinal=3).receipt != plan.receipt
    assert build(observation=digest("another")).receipt != plan.receipt
    altered_bytes = bytearray(image.data)
    altered_bytes[-3] ^= 1
    for wrong in (
        replace(image, synthetic=True),
        replace(image, kind="cover"),
        replace(image, data=safe.data),
        replace(image, data=bytes(altered_bytes)),
    ):
        with pytest.raises(Unconfirmed):
            build(image=wrong)
    for altered in (
        replace(preview, claim=uuid4()),
        replace(preview, permit=uuid4()),
        replace(preview, scope=digest("wrong")),
        replace(preview, query=digest("other")),
        replace(preview, wire_digest=digest("changed")),
        replace(preview, safe_bytes=0),
        replace(preview, published_bytes=True),
        replace(preview, fetched=NOW + timedelta(seconds=1)),
    ):
        with pytest.raises(Unconfirmed):
            build(result=replace(result, download=altered))
    with pytest.raises(Unconfirmed):
        build(result=replace(result, receipt=digest("other")))
    with pytest.raises(Unconfirmed):
        build(item=replace(item, published=None))
    with pytest.raises(Unconfirmed):
        build(item=replace(item, manifest=saved.model_copy(update={"revoked": True})))
    with pytest.raises(Unconfirmed):
        build(selection=selection.model_copy(update={"research_object_revision": 2}))
    with pytest.raises(Unconfirmed):
        build(
            selection=SelectedNeutralResearchRequest(
                canonical_source="Steam",
                canonical_source_id="1950",
                selected_title="Clockwork Orchard",
                research_object_revision=1,
            )
        )
    with pytest.raises(Unconfirmed):
        build(projection=digest("another"))
    with pytest.raises(Unconfirmed):
        build(ordinal=window.turns + 1)
    with pytest.raises(Unconfirmed):
        build(scope=digest("another"))
    with pytest.raises(Unconfirmed):
        build(owner=uuid4())
    with pytest.raises(Unconfirmed):
        build(trial=uuid4())
    with pytest.raises(Unconfirmed):
        build(parent=uuid4())
    with pytest.raises(Unconfirmed):
        build(query=query.model_copy(update={"rights": digest("wrong")}))
    with pytest.raises(Unconfirmed):
        build(now=query.until)
    with pytest.raises(Unconfirmed):
        build(now=grant.ends_at)
    event.set()
    with pytest.raises(Unconfirmed):
        build()
    view.close()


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


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "no-fence",
        "no-receiver",
        "late-wake",
        "late-claim",
        "order-utc",
        "order-clock",
        "cache-deadline",
        "cache-expiry",
        "late-release",
        "session",
        "revoked",
        "expired",
        "changed-image",
        "withdrawn",
        "lost-save",
        "lost-ack",
    ],
)
def test_prepared_intake_acknowledges_only_the_released_image(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    origin = get_ident()
    elapsed = [5.0]  # Already spent before admission.
    monkeypatch.setattr(presentation_api, "monotonic", lambda: elapsed[0])
    now = [NOW]
    cutoff = [0.0]
    monkeypatch.setattr(lanes, "monotonic", lambda: cutoff[0])
    short = fault in {"order-clock", "order-utc"}
    claims, scenario = Claims(), VisualScenario(game_id=1950)
    selected = manifest(scope())
    context = SafeAuthenticatedSessionContext(
        OWNER,
        "user",
        uuid4(),
        NOW,
        NOW,
        NOW + timedelta(seconds=44 if fault == "expired" else 90),
        selected.expires_at,
        bytes(32),
    )
    runtime, source, clock, witness = (MagicMock() for _ in range(4))
    clock.now.side_effect = lambda *_: now[0]
    monkeypatch.setattr(lanes, "datetime", clock)
    monkeypatch.setattr(names, "_now", lambda: now[0])
    monkeypatch.setattr(names.Observation, "model_validate_json", lambda _: witness)
    monkeypatch.setattr(presentation_api, "_authorization", lambda *_: context)

    def refreshed(*args: object) -> SafeAuthenticatedSessionContext:
        if fault == "expired":
            now[0] = context.idle_expires_at
        if fault == "revoked":
            claims.allowed = False
        if fault == "withdrawn":
            source.companion_current.return_value = False
        return replace(
            context,
            session_id=uuid4() if fault == "session" else context.session_id,
            idle_expires_at=context.absolute_expires_at,
        )

    monkeypatch.setattr(research, "_authorization", refreshed)
    service = delivery(claims, scenario, now)
    trial = runtime._trial
    trial.artwork = service
    trial.clock = service.clock
    trial.configuration.version = "private-research-v2"
    trial.admission.manifest_selection.return_value = selected
    source.controller.trial = uuid4()
    source.controller.contract = INTAKE_PROFILES[0]
    source.companion_intake = True
    source.active.return_value = True
    source.companion_current.return_value = True
    if fault == "no-fence":
        source.companion_current = None
    source.window.pin = digest("synthetic")
    source.window.uses = ("image",)
    source.window.starts, source.window.ends = NOW, selected.expires_at
    service.reviewed = partial(visual_api.ImageRead, source)
    events: list[str] = []
    saved: list[PreviewReadback] = []
    captured: list[Preview] = []
    source.preview_result = captured.append

    def offer(job: Job, remaining: Callable[[], float]) -> Handoff:
        assert get_ident() != origin and not claims.rows and not scenario.calls
        assert job.current() and job.deadline == min(
            context.idle_expires_at, NOW + timedelta(seconds=55)
        )
        assert isinstance(job.request, GameRead) and 24 < remaining() <= 55
        witness.window, witness.ordinal = source.window, 1
        witness.lane, witness.intent = "prepared", job.request.rights
        witness.evidence.manifest.order.deadline = (
            NOW + timedelta(seconds=26) if short else job.deadline
        )
        events.append("offer")
        if fault == "late-wake":
            elapsed[0] = 36.0
            assert remaining() <= 24
        return Handoff(Submitted(job, 1))

    def read(
        job: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        consume: Callable[[], bool],
        retain: Callable[[CompanionLease], None],
        companion_task: Handoff,
    ) -> tuple[_Candidate, ...]:
        assert get_ident() != origin and permitted(job)
        companion_task.claim(source, job, session)
        companion_task.capture(job, "synthetic")
        lease = CompanionLease.bind(
            job, session, witness.evidence.manifest.order.deadline
        )
        retain(lease)
        if fault == "late-claim" or short:
            if fault == "order-clock":
                cutoff[0] = 2.0
            elif fault == "order-utc":
                now[0] += timedelta(seconds=5)
            else:
                elapsed[0] = 36.1
            assert lease.live()
            if not consume():
                events.append("claim-denied")
            raise Unconfirmed()
        assert consume() and not consume() and permitted(job)
        companion_task.reconciled(lease)
        events.append("read")
        return (_Candidate("artwork", 22, "synthetic-preview", 1600, 900),)

    source.read.side_effect = read
    release = service.release

    def actual(item: PreparedArtwork, owner: UUID) -> WebImage | None:
        image = release(item, owner)
        if image:
            events.append("release")
            if fault == "late-release":
                elapsed[0] = 60.0
            if events.count("release") == 2:
                if fault == "cache-deadline":
                    elapsed[0] = 60.0
                if fault == "cache-expiry":
                    now[0] = item.ends_at
            elif fault == "changed-image":
                return replace(image, data=image.data + b"x")
        return image

    def save(result: PreviewReadback) -> None:
        assert get_ident() != origin and captured == [result.download]
        assert service.prepare(OWNER, selected, Event()) is None
        events.append("save")
        if fault == "lost-save":
            raise TimeoutError()
        saved.append(result)

    def receive(
        task: Submitted,
        observation: str,
        result: PreviewReadback,
        *,
        authorized: Callable[[], bool],
    ) -> None:
        assert get_ident() != origin and authorized()
        assert observation == sha256(b"synthetic").hexdigest()
        assert saved == [result] and task._digest(result) == result.download.projection
        events.append("receive")
        if fault == "lost-ack":
            raise Unconfirmed()

    source.preview_delivery = None if fault == "no-receiver" else save
    monkeypatch.setattr(waiting, "await_offer", offer)
    monkeypatch.setattr(service, "release", actual)
    monkeypatch.setattr(Submitted, "receive", receive)

    def request() -> Response:
        return asyncio.run(
            presentation_api._operation(
                runtime,
                MagicMock(),
                MagicMock(),
                Event(),
                presentation_api._IMAGE_EXCHANGE_SECONDS,
            )
        )

    try:
        if fault == "late-wake":
            with pytest.raises(Unconfirmed):
                request()
            source.read.assert_not_called()
            assert events == ["offer"] and not claims.rows and not scenario.calls
            return
        if fault == "late-claim" or short:
            assert request().status_code == 404
            assert events == ["offer", "claim-denied"]
            assert not claims.rows and not scenario.calls
            return
        if fault in {"no-fence", "no-receiver"}:
            with pytest.raises(Unconfirmed):
                request()
            assert not events and not claims.rows and not scenario.calls
            return
        if fault in {"ok", "cache-deadline", "cache-expiry"}:
            response = request()
            assert response.status_code == 200
            assert events == ["offer", "read", "release", "save", "receive"]
            (proof,) = saved
            assert sha256(response.body).hexdigest() == proof.download.published_digest
            cached = request()
            if fault == "ok":
                assert cached.body == response.body
            else:
                assert cached.status_code == 404
            assert events[-2:] == ["receive", "release"]
        else:
            if fault in {"session", "revoked"}:
                assert request().status_code == (401 if fault == "session" else 404)
            else:
                with pytest.raises((AssetUnavailable, Unconfirmed, TimeoutError)):
                    request()
            assert request().status_code in (401, 404)
            assert events.count("receive") == int(fault == "lost-ack")
            assert events.count("save") == int(fault in {"lost-save", "lost-ack"})
        assert len(captured) == len(claims.rows) == source.read.call_count == 1
        assert scenario.calls == ["cdn"]
    finally:
        service.close()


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
