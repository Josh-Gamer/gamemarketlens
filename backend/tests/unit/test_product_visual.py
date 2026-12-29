"""Both image routes carry their real parent before using the one-time slot."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Awaitable, Callable
from datetime import timedelta
from functools import partial
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import httpx
import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_lookup_exchange as exchange
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_provider_visual import ImageRead
from game_market_intel.api.bff_provider_window import Discovery
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    check_deadline,
    execution_budget,
    protected_session,
)
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.publication.assets import _Candidate, select_candidates
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.publication.visual_configuration import VisualUse
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_durable_visual_cache import durable_config
    from test_joint_game_evidence import NOW, OWNER, manifest, scope
    from test_password_revalidation_capacity import CONFIG, URL
    from test_preparation_artwork import Claims, delivery
    from test_saved_visual_cache import prepare
else:
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_joint_game_evidence import NOW, OWNER, manifest, scope
    from tests.unit.test_password_revalidation_capacity import CONFIG, URL
    from tests.unit.test_preparation_artwork import Claims, delivery
    from tests.unit.test_saved_visual_cache import prepare


def _source(session: UUID, allow: bool) -> Mock:
    source = Mock(spec=Discovery)
    source.controller = Mock(trial=uuid4())
    source.active = Mock(return_value=True)
    source.checked = Mock()

    def read(
        query: GameRead,
        actual: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        consume: Callable[[], bool],
    ) -> tuple[_Candidate, ...]:
        assert actual == session and permitted(query)
        source.checked()
        if not allow:
            raise Unconfirmed()
        assert consume() and not consume() and permitted(query)
        artwork = {"id": 1, "image_id": "synthetic", "width": 1600, "height": 900}
        return select_candidates(
            [{"id": query.game, "artworks": [artwork]}],
            query.game,
            prefer_cover=query.prefer_cover,
            single_wide_hero=query.wide,
        )

    source.read.side_effect = read
    return source


@pytest.mark.parametrize("allow", [False, True])
def test_prepared_visual_binds_the_manifest_before_consumption(allow: bool) -> None:
    auth = BusinessSessionAuthorization(
        OWNER, uuid4(), bytes(32), NOW + timedelta(minutes=2)
    )
    source = _source(auth.session, allow)
    claims, scenario = Claims(), VisualScenario(game_id=1950)
    service = delivery(claims, scenario, [NOW])
    service.reviewed = partial(ImageRead, source)
    selected = manifest(scope())
    try:
        with authorization_scope(auth):
            result = service.prepare(OWNER, selected, threading.Event())
            source.read.assert_called_once()
            source.checked.assert_called_once()
            job = source.read.call_args.args[0]
            assert job.visual_permit == selected.manifest_id
            assert job.visual_channel == "prepared" and job.wide and job.images == 1
            assert job.visual_proof == selected.scope.sha256
            assert job.until == auth.deadline
            if allow:
                assert result and result.claim == job.parent
                assert claims.rows[selected.manifest_id][3] == job.parent
                assert service.prepare(OWNER, selected, threading.Event()) is result
                source.read.assert_called_once()
                assert scenario.calls == ["cdn"]
            else:
                assert result is None and not claims.rows and not scenario.calls
    finally:
        service.close()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("ready", "sent"),
        ("revoked", "SessionAuthorizationRequired"),
        ("expired", "Unconfirmed"),
        ("construction", "Unconfirmed"),
        ("caller", "CancelledError"),
        ("generation", "Unconfirmed"),
        ("shutdown", "Unconfirmed"),
        ("disconnect", "Unconfirmed"),
        ("cutoff", "Unconfirmed"),
    ],
)
def test_final_image_check_owns_the_original_session_until_exit(
    monkeypatch: pytest.MonkeyPatch, change: str, expected: str
) -> None:
    auth = BusinessSessionAuthorization(
        OWNER, uuid4(), bytes(32), NOW + timedelta(minutes=2)
    )
    selected = manifest(scope())
    now = [NOW]
    claims, scenario = Claims(), VisualScenario(game_id=1950)
    service = delivery(claims, scenario, now)
    source = _source(auth.session, True)
    service.reviewed = partial(ImageRead, source)
    gateway = PasswordRevalidationGateway(URL, CONFIG, Mock())
    cancelled = threading.Event()
    events: list[str] = []
    generation = True
    running = False
    sender = threading.current_thread()
    stop = Mock()

    def wire(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/oauth2/token"
        events.append("sent")
        return httpx.Response(200, json={})

    class LocalWire(HttpxIgdbIdentityTransport):
        def __init__(
            self, on_request: Callable[[httpx.Request], Awaitable[None]] | None = None
        ) -> None:
            super().__init__(on_request, transport=httpx.MockTransport(wire))

    if change == "construction":
        build = httpx.AsyncClient.build_request

        def delayed(
            client: httpx.AsyncClient, *args: object, **kwargs: object
        ) -> object:
            request = Mock(wraps=build)(client, *args, **kwargs)
            monkeypatch.setattr(exchange, "monotonic", lambda: deadline)
            events.append("built")
            return request

        monkeypatch.setattr(httpx.AsyncClient, "build_request", delayed)

    async def perform(
        key: str, phase: str, proof: str, send: Callable[[], Awaitable[None]]
    ) -> None:
        nonlocal running
        assert phase == "issuing" and not running
        loop, caller = asyncio.get_running_loop(), asyncio.current_task()
        assert caller is not None
        stop.side_effect = lambda: loop.call_soon_threadsafe(caller.cancel)
        running = True
        try:
            await send()
        except BaseException as error:
            events.append(type(error).__name__)
            raise
        finally:
            running = False

    async def verify(binding: tuple[object, ...], cutoff: float) -> dict[str, str]:
        nonlocal generation
        assert threading.current_thread() is not sender
        assert current_authorization() is auth and cutoff <= deadline
        assert binding[0] == OWNER and binding[3:] == (auth.session, bytes(32))
        events.append("checked")
        if change == "caller":
            stop()
        elif change == "generation":
            generation = False
        elif change == "shutdown":
            service.close()
        elif change == "disconnect":
            cancelled.set()
        elif change == "cutoff":
            now[0] = selected.expires_at
        return {"outcome": "invalid_session" if change == "revoked" else "fresh"}

    check = Mock(wraps=claims.check)

    def revalidate(*args: object, **kwargs: object) -> bool:
        if running:
            try:
                with protected_session(OWNER, auth.session, bytes(32)):
                    gateway.ensure(OWNER)
            finally:
                events.append("joined")
        return bool(check(*args, **kwargs))

    def read(
        job: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        consume: Callable[[], bool],
    ) -> tuple[_Candidate, ...]:
        assert session == auth.session and consume()
        register = Mock()
        spec = register.store.manifest
        spec.assignment.ticket.binding.feature = "image"
        spec.order.subject = job.game
        spec.order.request = job.request
        spec.order.clearance = "a" * 64
        spec.clearance.decision = Mock(
            purpose="image", feature="image", identity_proof=job.key
        )
        channel = exchange.Exchange(register, Mock(), "fixture", product=job)
        channel.send(
            "issuing", "fixture", active=lambda: permitted(job), receive=Mock()
        )
        return (_Candidate("artwork", 22, "synthetic-preview", 1600, 900),)

    monkeypatch.setattr(exchange, "HttpxIgdbIdentityTransport", LocalWire)
    monkeypatch.setattr(exchange.Exchange, "_turn", lambda _: Mock(perform=perform))
    monkeypatch.setattr(igdb_maintenance.issuance, "matches", lambda _: generation)
    monkeypatch.setattr(gateway, "_claim", verify)
    monkeypatch.setattr(claims, "check", revalidate)
    source.read.side_effect = read
    try:
        with (
            authorization_scope(auth),
            execution_budget(0 if change == "expired" else 2),
        ):
            deadline = check_deadline(20)
            item = service.prepare(OWNER, selected, cancelled)
        prefix = {"expired": [], "construction": ["built"]}.get(
            change, ["checked", "joined"]
        )
        assert events == [*prefix, expected]
        source.read.assert_called_once()
        assert len(claims.rows) == 1
        assert (item is not None) == (change == "ready")
        assert scenario.calls == (["cdn"] if change == "ready" else [])
    finally:
        service.close()
        gateway.close()


@pytest.mark.parametrize("allow", [False, True])
@pytest.mark.parametrize("use", ["web", "pdf"])
def test_saved_visual_binds_the_original_slot_before_consumption(
    use: VisualUse, allow: bool
) -> None:
    c = durable_config()
    auth = BusinessSessionAuthorization(c.owner_user_id, uuid4(), bytes(32), c.ends_at)
    source = _source(auth.session, allow)
    scenario = VisualScenario(game_id=c.game_id)
    checked: list[UUID] = []

    def check(config: object, kind: str, claim: UUID, *, consume: bool = False) -> bool:
        assert config == c and kind == use
        if consume:
            checked.append(claim)
        return checked == [claim]

    admission, credentials = Mock(), Mock()
    admission.check.side_effect = check
    admission.cache.side_effect = [None, b"\x01"]
    service = SavedVisualDelivery(
        c,
        admission,
        credentials,
        lambda: c.starts_at,
        lambda: httpx.MockTransport(scenario.wire),
        reviewed=partial(ImageRead, source),
    )
    try:
        with authorization_scope(auth):
            bundle, reused = prepare(service, use)
        assert not reused
        credentials.assert_not_called()
        source.read.assert_called_once()
        source.checked.assert_called_once()
        job = source.read.call_args.args[0]
        assert job.visual_permit == c.admission_id and job.visual_channel == use
        assert job.prefer_cover == (use == "web") and not job.wide
        assert job.visual_proof == c.canonical_sha256
        if allow:
            assert checked == [job.parent] and len(bundle.images) == 1
            assert scenario.calls == ["cdn"]
        else:
            assert not checked and not bundle.images and not scenario.calls
            assert admission.cache.call_count == 1
    finally:
        service.close()
