"""Closed IGDB purposes share a meter, never the parent business permission."""

from __future__ import annotations

import asyncio
import gzip
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from time import monotonic
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4, uuid5

import httpx
import pytest

from game_market_intel.api.bff_provider_query import GameRead, Purpose, Selected
from game_market_intel.api.bff_provider_search import AuthorizedSearch
from game_market_intel.api.bff_provider_window import Discovery
from game_market_intel.api.bff_selected_product_identity import (
    SelectedProductIdentityAdapter,
)
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.transport import (
    HttpxIgdbIdentityTransport,
    IdentityHttpResponse,
    IdentityTransportResponseInvalidError,
)
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialWindow,
    TrialSelection,
)
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.source_scheduling import (
    SOURCE_TURN,
    SourceDispatch,
    SourceWaitRejected,
    SourceWork,
)
from game_market_intel.storage.postgresql.research_trial import TrialPermissions
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)

if TYPE_CHECKING:
    import test_joint_game_evidence as joint
    import test_provider_window as windows
else:
    from tests.unit import test_joint_game_evidence as joint
    from tests.unit import test_provider_window as windows

USES: tuple[Purpose, ...] = (
    "identity",
    "profile",
    "image",
    "discovery",
    "reference",
    "ordinary",
)


def draw(use: Purpose) -> GameRead:
    now = datetime.now(UTC)
    return GameRead(
        purpose=use,
        owner=uuid4(),
        trial=uuid4(),
        parent=uuid4(),
        slot=0 if use == "image" else 1,
        visual_permit=uuid4() if use == "image" else None,
        visual_channel="pdf" if use == "image" else None,
        visual_proof="a" * 64 if use == "image" else None,
        rights="d" * 64,
        until=now + timedelta(minutes=9),
        game=1950,
        target=1951 if use == "reference" else 1950,
        scope=joint.scope(at=now) if use == "ordinary" else None,
    )


@pytest.mark.parametrize("use", USES)
def test_parent_and_standing_grant_both_required(use: Purpose) -> None:
    item = draw(use)
    name = windows.scope()
    w = name.model_copy(update={"purpose": "product", "uses": (use,)})
    assert w.permission != name.permission
    assert w.scope_code == f"product:{use}"
    event = Mock(side_effect=AssertionError("Must not enroll."))
    for window, parent, active, until in (
        (name, True, True, item.until),
        (w, False, True, item.until),
        (w, True, False, item.until),
        (w, True, True, datetime.now(UTC)),
    ):
        source = Discovery(window, Mock(), event, Mock(return_value=active))
        with pytest.raises(Unconfirmed):
            source.read(
                item.model_copy(update={"until": until}),
                uuid4(),
                Mock(return_value=parent),
            )
    event.assert_not_called()
    more = item.model_copy(update={"rights": "a" * 64})
    assert more.request == item.request and more.key != item.key
    assert item.model_copy(update={"slot": 2}).request != item.request
    assert GameRead.model_validate_json(item.model_dump_json()) == item


@pytest.mark.parametrize(
    "update",
    [
        {"wide": True},
        {"wide": True, "images": 1, "prefer_cover": True},
        {"visual_permit": None},
        {"visual_permit": "00000000-0000-0000-0000-000000000000"},
        {"visual_proof": None},
        {"visual_proof": "0" * 64},
        {"visual_channel": None},
        {"visual_channel": "prepared"},
        {"visual_channel": "web"},
        {"slot": 1},
        {"target": 1951},
        {"sites": True},
        {"version": "news"},
        {"selected_product": True},
        {"parent": str(uuid4()), "rights": "0" * 64},
    ],
)
def test_image_cannot_change_subject_or_query(update: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        GameRead.model_validate(draw("image").model_dump() | update)


def test_visual_permission_cannot_replace_the_claim_or_move_to_other_reads() -> None:
    item = draw("image")
    with pytest.raises(ValueError):
        GameRead.model_validate(item.model_dump() | {"visual_permit": item.parent})
    other = draw("identity")
    for field in ("visual_permit", "visual_channel", "visual_proof"):
        assert field not in other.model_dump()
        with pytest.raises(ValueError):
            GameRead.model_validate(other.model_dump() | {field: getattr(item, field)})
    for update in (
        {"visual_permit": uuid4()},
        {"visual_proof": "b" * 64},
        {"visual_channel": "web", "prefer_cover": True},
    ):
        changed = GameRead.model_validate(item.model_dump() | update)
        assert changed.request == item.request and changed.key != item.key


@pytest.mark.parametrize("purpose", ["ordinary", "discovery", "reference"])
def test_report_draw_is_bound_to_the_original_live_scheduler_turn(
    purpose: Purpose,
) -> None:
    item = draw(purpose)
    joint_read = purpose == "ordinary"
    step = "igdb" if joint_read else f"competition-igdb-{item.game}"
    name = "igdb" if joint_read else f"competition:igdb-{item.game}"
    expected = uuid5(item.parent, name)
    work = SourceWork(
        item.owner, expected, "igdb", "report", monotonic() + 90, 24, item.parent, step
    )
    with pytest.raises(Unconfirmed):
        item.report_turn()
    dispatch = SourceDispatch(work, Mock(), monotonic() + 24)
    token = SOURCE_TURN.set(dispatch)
    try:
        if joint_read:
            with pytest.raises(Unconfirmed):
                item.report_turn()
            item = item.model_copy(update={"grant": uuid4()})
        assert item.report_turn() == expected
        for change in (
            {"owner": uuid4()},
            {"parent": uuid4()},
            {"grant": None} if joint_read else {"game": item.game + 1},
        ):
            with pytest.raises(Unconfirmed):
                item.model_copy(update=change).report_turn()
        for changed in (
            replace(work, provider="itad"),
            replace(work, step="primary"),
            replace(work, purpose="prepare"),
            replace(work, operation=uuid4()),
            replace(work, request=uuid4()),
        ):
            other = SOURCE_TURN.set(SourceDispatch(changed, Mock(), dispatch.deadline))
            try:
                with pytest.raises(Unconfirmed):
                    item.report_turn()
            finally:
                SOURCE_TURN.reset(other)
        dispatch.active = False
        with pytest.raises(SourceWaitRejected):
            item.report_turn()
    finally:
        SOURCE_TURN.reset(token)


def test_joint_use_cannot_outlive_or_cross_the_admitted_scope() -> None:
    item = draw("ordinary")
    scope = item.scope
    assert scope
    for correction in (
        {"storage": False},
        {"display": False},
        {"export": False},
        {"retention_until": item.until - timedelta(seconds=1)},
    ):
        bad = scope.use_versions[0].model_copy(update=correction)
        altered = scope.model_copy(update={"use_versions": (bad,)})
        with pytest.raises(ValueError):
            GameRead.model_validate(item.model_dump() | {"scope": altered})
    with pytest.raises(ValueError):
        GameRead.model_validate(item.model_dump() | {"game": 1, "target": 1})


def response(game: int) -> IdentityHttpResponse:
    data = {
        "id": game,
        "name": "Clockwork Orchard",
        "platforms": [{"name": "PC (Microsoft Windows)"}],
        "game_type": {"type": "Main Game"},
    }
    body = json.dumps([data]).encode()
    return IdentityHttpResponse(200, "application/json", str(len(body)), body)


def test_selected_identity_cannot_inherit_search_or_expired_permission() -> None:
    item = draw("identity")
    source = Mock(spec=Discovery)
    source.controller = Mock(trial=item.trial)
    source.window = windows.scope()
    auth = BusinessSessionAuthorization(item.owner, uuid4(), bytes(32), item.until)
    start = datetime.now(UTC)
    window = ResearchTrialWindow(
        trial_id=item.trial,
        owner_user_id=item.owner,
        version="private-research-v2",
        starts_at=start,
        ends_at=start + timedelta(days=1),
        retention_until=None,
    )
    selection = TrialSelection(
        igdb_id=item.game, language="en", selected_title="Clockwork Orchard"
    )
    use = TrialSourceUse.model_validate(
        joint.scope(at=start).use_versions[0].model_dump(exclude={"retention_until"})
    )
    rights = TrialPermissions(
        outcome="available",
        providers=("igdb",),
        retention_until=None,
        use_versions=(use,),
    )
    adapter = SelectedProductIdentityAdapter()

    async def exercise() -> None:
        search = AuthorizedSearch(
            source,
            item.owner,
            item.parent,
            item.trial,
            asyncio.get_running_loop().time() + 5,
        )
        with pytest.raises(IdentityServiceError):
            await search.select(selection, window, rights, adapter)
        source.window = source.window.model_copy(
            update={"purpose": "product", "uses": ("identity",)}
        )
        for denied in (
            window.model_copy(update={"closed": True}),
            window.model_copy(update={"ends_at": start}),
            window.model_copy(update={"owner_user_id": uuid4()}),
        ):
            with pytest.raises(IdentityServiceError):
                await search.select(selection, denied, rights, adapter)
        source.read.assert_not_called()
        value = item.project(response(item.game), start)
        assert isinstance(value, Selected)
        source.read.return_value = value
        found = await search.select(selection, window, rights, adapter)
        assert found.data.candidates == (value.candidate,)
        source.read.assert_called_once()
        query, session, permitted = source.read.call_args.args
        assert query.purpose == "identity" and query.selected_product
        assert query.parent == item.parent and query.game == item.game
        assert query.until == item.until and session == auth.session
        assert permitted(query) and not permitted(item)

    with authorization_scope(auth):
        asyncio.run(exercise())


def test_managed_metadata_rejects_compression_before_decoding() -> None:
    calls: list[str] = []

    def serve(req: httpx.Request) -> httpx.Response:
        calls.append(req.headers["accept-encoding"])
        return httpx.Response(
            200, headers={"Content-Encoding": "gzip"}, content=gzip.compress(b"[]")
        )

    class Strict(HttpxIgdbIdentityTransport):
        _identity_encoding = True

    transport = Strict(transport=httpx.MockTransport(serve))
    with pytest.raises(IdentityTransportResponseInvalidError):
        asyncio.run(
            transport.query_games("test", "test", "fields id;", timeout_seconds=1)
        )
    assert calls == ["identity"]
