"""Preparation artwork uses verified bindings and one durable, finite attempt."""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal, cast
from uuid import UUID, uuid4

import httpx
import pytest

from game_market_intel.publication.assets import (
    ReviewedImages,
    VisualAdmission,
    _Candidate,
)
from game_market_intel.publication.preparation_visual import (
    PreparedArtwork,
    PreparedVisualDelivery,
    prepared_game_id,
)
from game_market_intel.research_reports.joint_contract import JointIdentityManifest
from game_market_intel.storage.postgresql.preparation_visual_admission import (
    PreparedVisualAdmission,
)
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, OWNER, manifest, scope
    from test_joint_neutral_identity import neutral_scope
else:
    from tests.unit.test_joint_game_evidence import NOW, OWNER, manifest, scope
    from tests.unit.test_joint_neutral_identity import neutral_scope


class Claims(PreparedVisualAdmission):
    def __init__(self) -> None:
        self.rows: dict[UUID, tuple[UUID, str, int, UUID, str]] = {}
        self.session = "synthetic-session-a"
        self.allowed = True

    def check(
        self,
        owner: UUID,
        manifest: JointIdentityManifest,
        game: int,
        claim: UUID,
        *,
        consume: bool = False,
    ) -> bool:
        if not self.allowed or owner != OWNER or manifest.revoked:
            return False
        proof = (owner, manifest.scope.sha256, game, claim, self.session)
        if consume:
            if manifest.manifest_id in self.rows:
                return False
            self.rows[manifest.manifest_id] = proof
        return self.rows.get(manifest.manifest_id) == proof


_CHALLENGE = "3" + "a" * 63


class _Metadata:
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
        assert current() and consume() and active()
        candidate = _Candidate("artwork", 22, "synthetic-preview", 1600, 900)
        return ReviewedImages((candidate,), lambda _: active())


def _staged(service: PreparedVisualDelivery) -> PreparedArtwork:
    service.reviewed = lambda claim, permit, lane: _Metadata()
    selected = manifest(scope()).model_copy(update={"manifest_id": uuid4()})
    item = service.prepare(
        OWNER,
        selected,
        threading.Event(),
        stage=lambda reader, grant, remaining: reader,
    )
    assert item is not None and item.published is not None
    assert not item.published.is_set()
    assert service.release(item, OWNER) is not None
    return item


def delivery(
    claims: Claims, scenario: VisualScenario, now: list[datetime]
) -> PreparedVisualDelivery:
    def credentials() -> tuple[str, str]:
        assert claims.rows
        return "synthetic-client", "synthetic-secret"

    return PreparedVisualDelivery(
        claims,
        credentials,
        lambda: now[0],
        lambda: httpx.MockTransport(scenario.wire),
        synthetic=True,
    )


def test_one_image_cache_release_and_finite_expiry() -> None:
    claims, scenario, now = Claims(), VisualScenario(game_id=1950), [NOW]
    service = delivery(claims, scenario, now)
    selected = manifest(scope())
    try:
        item = service.prepare(OWNER, selected, threading.Event())
        assert item is not None
        assert not service.await_confirmation(item, _CHALLENGE)
        image = service.release(item, OWNER)
        assert image is not None and image.synthetic
        assert image.data.startswith(b"\xff\xd8") and image.data.endswith(b"\xff\xd9")
        assert scenario.calls == ["token", "validate", "metadata", "cdn", "revoke"]
        assert service.prepare(OWNER, selected, threading.Event()) is item
        assert service.release(item, uuid4()) is None
        claims.session = "synthetic-session-b"
        assert service.release(item, OWNER) is None
        claims.session = "synthetic-session-a"
        now[0] = selected.verified_at + timedelta(minutes=15)
        assert service.release(item, OWNER) is None
        assert service.prepare(OWNER, selected, threading.Event()) is None
        assert len(scenario.calls) == 5
    finally:
        service.close()


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
@pytest.mark.parametrize("associated", [False, True])
def test_native_binding_never_uses_native_id_as_igdb(
    source: Literal["Wikidata", "Steam"],
    associated: bool,
) -> None:
    selected = manifest(neutral_scope(source, auxiliary_igdb=associated))
    claims, scenario = Claims(), VisualScenario(game_id=1950)
    service = delivery(claims, scenario, [NOW])
    try:
        assert prepared_game_id(selected) == (1950 if associated else None)
        item = service.prepare(OWNER, selected, threading.Event())
        assert (item is not None) == associated
        assert len(scenario.calls) == (5 if associated else 0)
    finally:
        service.close()


@pytest.mark.parametrize("failure", ["404", "timeout", "redirect", "html", "oversize"])
def test_failed_attempt_and_cache_loss_never_refill(failure: str) -> None:
    claims, scenario = Claims(), VisualScenario(failure, game_id=1950)
    selected = manifest(scope())
    service = delivery(claims, scenario, [NOW])
    try:
        assert service.prepare(OWNER, selected, threading.Event()) is None
        count = len(scenario.calls)
        assert scenario.calls[-1] == "revoke"
        assert service.prepare(OWNER, selected, threading.Event()) is None
        assert len(scenario.calls) == count
    finally:
        service.close()
    replacement = delivery(claims, scenario, [NOW])
    try:
        assert replacement.prepare(OWNER, selected, threading.Event()) is None
        assert len(scenario.calls) == count
    finally:
        replacement.close()


def test_denial_and_cancellation_precede_credentials() -> None:
    claims, scenario = Claims(), VisualScenario(game_id=1950)
    service = delivery(claims, scenario, [NOW])
    try:
        cancel = threading.Event()
        cancel.set()
        assert service.prepare(OWNER, manifest(scope()), cancel) is None
        claims.allowed = False
        assert service.prepare(OWNER, manifest(scope()), threading.Event()) is None
        assert claims.rows == {} and scenario.calls == []
    finally:
        service.close()


def test_unknown_token_cleanup_disables_further_preparation() -> None:
    claims, scenario = Claims(), VisualScenario(game_id=1950)

    def wire(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/revoke":
            scenario.calls.append("revoke")
            return httpx.Response(503)
        return scenario.wire(request)

    service = PreparedVisualDelivery(
        claims,
        lambda: ("synthetic-client", "synthetic-secret"),
        lambda: NOW,
        lambda: httpx.MockTransport(wire),
    )
    try:
        selected = manifest(scope())
        assert service.prepare(OWNER, selected, threading.Event()) is None
        count = len(scenario.calls)
        new = selected.model_copy(update={"manifest_id": uuid4()})
        assert service.prepare(OWNER, new, threading.Event()) is None
        assert len(scenario.calls) == count and len(claims.rows) == 1
    finally:
        service.close()


def test_cache_limit_closes_evicted_images_and_keeps_claim_consumed() -> None:
    claims, scenario = Claims(), VisualScenario(game_id=1950)
    service = delivery(claims, scenario, [NOW])
    selected = manifest(scope())
    try:
        first = service.prepare(OWNER, selected, threading.Event())
        assert first is not None
        for _ in range(8):
            current = selected.model_copy(update={"manifest_id": uuid4()})
            assert service.prepare(OWNER, current, threading.Event()) is not None
        assert service.release(first, OWNER) is None
        count = len(scenario.calls)
        assert service.prepare(OWNER, selected, threading.Event()) is None
        assert len(scenario.calls) == count
        assert len(claims.rows) == 9
    finally:
        service.close()


def _confirm(
    service: PreparedVisualDelivery, owner: UUID = OWNER, challenge: str = _CHALLENGE
) -> bool:
    return service.confirm_cached(
        owner, challenge, current=lambda: True, expires=NOW + timedelta(minutes=1)
    )


def test_preview_requires_the_original_item_and_one_matching_confirmation() -> None:
    claims, scenario = Claims(), VisualScenario(game_id=1950)
    service = delivery(claims, scenario, [NOW])
    other = "3" + "b" * 63
    try:
        assert service.synthetic is True
        item = _staged(service)
        assert not _confirm(service)
        assert not service.await_confirmation(replace(item), _CHALLENGE)
        for bad in ("2" + "a" * 63, _CHALLENGE[:-1], _CHALLENGE.upper()):
            assert not service.await_confirmation(item, bad)
        assert service.await_confirmation(item, _CHALLENGE)
        assert not service.await_confirmation(item, other)
        second = _staged(service)
        assert not service.await_confirmation(second, _CHALLENGE)
        assert not _confirm(service, owner=uuid4())
        assert not _confirm(service, challenge=other)
        assert item.published is not None and not item.published.is_set()
        assert service.prepare(OWNER, item.manifest, threading.Event()) is None
        assert service.release(item, OWNER) is None
        assert _confirm(service)
        assert not _confirm(service)
        assert not service.await_confirmation(item, other)
        assert item.published.is_set()
        assert second.published is not None and not second.published.is_set()
        assert service.prepare(OWNER, item.manifest, threading.Event()) is item
        assert service.release(item, OWNER) is not None
        claims.allowed = False
        assert service.release(item, OWNER) is None
        assert scenario.calls == ["cdn", "cdn"] and len(claims.rows) == 2
    finally:
        service.close()


@pytest.mark.parametrize("loss", ["revoked", "session", "expired", "closed", "evicted"])
def test_lost_preview_cannot_reopen_after_confirmation(loss: str) -> None:
    claims, scenario, now = Claims(), VisualScenario(game_id=1950), [NOW]
    service = delivery(claims, scenario, now)
    try:
        item = _staged(service)
        assert service.await_confirmation(item, _CHALLENGE)
        if loss == "revoked":
            claims.allowed = False
        elif loss == "session":
            claims.session = "synthetic-session-b"
        elif loss == "expired":
            now[0] = item.ends_at
        elif loss == "closed":
            service.close()
        else:
            for _ in range(8):
                _staged(service)
        count = len(scenario.calls)
        assert not _confirm(service)
        claims.allowed = True
        claims.session = "synthetic-session-a"
        assert not _confirm(service)
        assert item.published is not None and not item.published.is_set()
        assert service.release(item, OWNER) is None
        assert len(scenario.calls) == count
    finally:
        service.close()


@pytest.mark.parametrize(
    "outcome",
    [
        "success",
        "deadline",
        "shutdown",
        "error",
        "revoked",
        "current-error",
        "truthy",
        "expires",
        "late",
    ],
)
def test_pending_confirmation_does_not_block_cache_or_win_after_loss(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    claims, scenario, now = Claims(), VisualScenario(game_id=1950), [NOW]
    service = delivery(claims, scenario, now)
    entered, resume = threading.Event(), threading.Event()
    expires = NOW + timedelta(seconds=30)
    tick = timedelta(microseconds=1)

    def checking(*args: object) -> bool:
        entered.set()
        if not resume.wait(5) or outcome == "error":
            raise RuntimeError("synthetic admission failure")
        return True

    def current() -> bool:
        if outcome == "revoked":
            return not resume.is_set()
        if outcome == "current-error":
            raise RuntimeError("synthetic authorization failure")
        if outcome == "truthy":
            return cast(bool, 1)
        if outcome == "success":
            now[0] = expires - tick
        elif outcome == "expires":
            now[0] = expires
        elif outcome == "late":
            now[0] = expires + tick
        return True

    try:
        item = _staged(service)
        assert service.await_confirmation(item, _CHALLENGE)
        monkeypatch.setattr(claims, "check", checking)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(
                service.confirm_cached,
                OWNER,
                _CHALLENGE,
                current=current,
                expires=item.ends_at + tick if outcome == "deadline" else expires,
            )
            try:
                assert entered.wait(5)
                assert not _confirm(service)
                assert service.prepare(OWNER, item.manifest, threading.Event()) is None
                if outcome == "deadline":
                    now[0] = item.ends_at
                elif outcome == "shutdown":
                    service.close()
            finally:
                resume.set()
            assert pending.result() is (outcome == "success")
        assert item.published is not None
        assert item.published.is_set() is (outcome == "success")
        assert not _confirm(service)
        assert scenario.calls == ["cdn"] and len(claims.rows) == 1
    finally:
        service.close()
