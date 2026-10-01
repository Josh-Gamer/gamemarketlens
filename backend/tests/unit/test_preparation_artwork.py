"""Preparation artwork uses verified bindings and one durable, finite attempt."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID, uuid4

import httpx
import pytest

from game_market_intel.publication.preparation_visual import (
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
        assert len(scenario.calls) == count and len(claims.rows) == 9
    finally:
        service.close()
