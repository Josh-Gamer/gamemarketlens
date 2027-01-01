"""Cross-language recipient commitments and the separate acknowledgement cut."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.api import bff_client_confirmation as client
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api import bff_standing_exchange as port
from game_market_intel.api.bff_delivery_models import ConfirmDelivery
from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_http_common import RejectedRequest
from game_market_intel.api.bff_profile_models import ProfileRequest, ProfileReview
from game_market_intel.api.bff_profile_projection import project
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_standing_audit import AuditUnconfirmed, audit
from game_market_intel.api.bff_standing_client_audit import ClientResult
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.platform_release import ReleaseAssessment, adjudicate
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.storage.postgresql import standing_delivery as sql
from game_market_intel.storage.postgresql.intake_catalog import INTAKE_PROFILES
from game_market_intel.storage.postgresql.operator_recovery_catalog import (
    CONTRACT as OPERATOR_RECOVERY,
)
from game_market_intel.storage.postgresql.registered_recovery_catalog import CONTRACT
from game_market_intel.storage.postgresql.seal_recovery_catalog import (
    CONTRACT as SEAL_RECOVERY,
)
from game_market_intel.storage.postgresql.standing_delivery_upgrade import (
    CONTRACT as FIRST_DELIVERY,
)
from game_market_intel.storage.postgresql.standing_extension_catalog import (
    CONTRACT as EXTENDED,
)

if TYPE_CHECKING:
    from test_standing_audit import Snapshot
    from test_standing_exchange import fixture
    from test_standing_result import _response, _rows
else:
    from tests.unit.test_standing_audit import Snapshot
    from tests.unit.test_standing_exchange import fixture
    from tests.unit.test_standing_result import _response, _rows

CHALLENGE = "a" * 64
# Keep the historical controls and always exercise the latest intake contract.
DELIVERY_CATALOGS = (
    CONTRACT,
    EXTENDED,
    OPERATOR_RECOVERY,
    SEAL_RECOVERY,
    "gml-security-v173-panel-assessment",
    "gml-security-v174-standing-followon",
    "gml-security-v175-review-preparation",
    INTAKE_PROFILES[-1],
)


def test_delivery_support_tracks_intake_after_client_confirmation() -> None:
    start = INTAKE_PROFILES.index(FIRST_DELIVERY)
    assert delivery.CLIENT_PROFILES == INTAKE_PROFILES[start:]
    assert set(DELIVERY_CATALOGS) <= set(delivery.CLIENT_PROFILES)
    since_followon = INTAKE_PROFILES.index("gml-security-v174-standing-followon")
    assert INTAKE_PROFILES[since_followon:] == (
        "gml-security-v174-standing-followon",
        "gml-security-v175-review-preparation",
        "gml-security-v176-observation-validity",
        "gml-security-v177-standing-final",
        "gml-security-v178-standing-continuation",
        "gml-security-v179-standing-successor",
        "gml-security-v180-standing-resume",
        "gml-security-v181-standing-reentry",
        "gml-security-v182-standing-return",
        "gml-security-v183-position-zero",
        "gml-security-v184-standing-tenth",
        "gml-security-v185-standing-eleventh",
        "gml-security-v186-standing-twelfth",
        "gml-security-v187-standing-successions",
        "gml-security-v188-standing-expired",
        "gml-security-v189-standing-replacement",
    )
    for contract in INTAKE_PROFILES[since_followon:]:
        assert delivery.requires_client(contract, "name")
        assert delivery.requires_client(contract, "profile")
        assert not delivery.requires_client(contract, "identity")
        assert not delivery.requires_client(contract, "prepared")


def _profile(*, missing: bool = False) -> ProfileReview:
    return ProfileReview(
        igdb_id=101,
        title="灯塔 🎮",
        game_type="Main Game",
        game_status=None,
        windows_dates=(1609459200, 1609545600),
        has_parent_or_version=False,
        has_past_windows_full_release_row=not missing,
        truncated=False,
        release_assessment=ReleaseAssessment(
            verdict="insufficient" if missing else "supported",
            source="none" if missing else "igdb",
            overall=None,
            kind="Main Game",
            checked=2,
            retained=2,
            coverage="complete",
            windows_full=0 if missing else 1,
            conflicts=0,
        ),
    )


def test_same_browser_vectors() -> None:
    # Independent of the projection serializer, including UTF-16 surrogate pairs.
    row = _profile()
    wire = (
        '["gml-client-profile-v1","' + CHALLENGE + '",'
        '{"action":"review_profile","game_status":null,"game_type":"Main Game",'
        '"has_parent_or_version":false,"has_past_windows_full_release_row":true,'
        '"igdb_id":101,"release_assessment":{"checked":2,"conflicts":0,'
        '"coverage":"complete","kind":"Main Game","overall":null,"retained":2,'
        '"source":"igdb","verdict":"supported","version":"windows-release-v1",'
        '"windows_full":1},"requests":4,"title":"\\u706f\\u5854 \\ud83c\\udfae",'
        '"truncated":false,"windows_dates":[1609459200,1609545600]}]'
    )
    assert delivery.profile_receipt(CHALLENGE, row) == sha256(wire.encode()).hexdigest()
    empty = NameResult(_response())
    for value, pairs in (
        (empty, "[]"),
        (
            NameResult(_response(*_rows())),
            '[[103,"idc-000000000067"],[9,"idc-000000000009"]]',
        ),
    ):
        body = f'["gml-client-name-v1","{CHALLENGE}",{pairs}]'
        assert value.client_receipt(CHALLENGE) == sha256(body.encode()).hexdigest()


def test_only_an_independent_release_can_change_the_display() -> None:
    before = _profile(missing=True)
    original = before.release_assessment
    assert original is not None
    shown = before.model_copy(
        update={"release_assessment": adjudicate(original, official=True)}
    )
    parent = uuid4()

    def build(item: delivery.Display, projection: str = "b" * 64) -> delivery.Expected:
        return delivery.expected(
            "c" * 64, 1, parent, "d" * 64, projection, "profile", item
        )

    valid = delivery.Display(before, shown, CHALLENGE)
    assert build(valid).review == CHALLENGE
    simple = build(delivery.Display(before, before, None))
    other = build(delivery.Display(before, shown, "d" * 64))
    assert build(valid).original == simple.original
    assert build(valid).receipt != build(valid, "e" * 64).receipt
    assert build(valid).receipt != other.receipt
    for item in (
        delivery.Display(before, before, CHALLENGE),
        delivery.Display(before, shown, None),
        delivery.Display(before, shown.model_copy(update={"igdb_id": 8}), CHALLENGE),
        delivery.Display(before, _profile(), CHALLENGE),
    ):
        with pytest.raises(Unconfirmed):
            build(item)


@pytest.mark.parametrize("failure", ["none", "commit", "unbound"])
@pytest.mark.parametrize("catalog", DELIVERY_CATALOGS)
def test_server_does_not_confirm_its_own_projection(
    monkeypatch: pytest.MonkeyPatch, failure: str, catalog: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = catalog
    with authorization_scope(s.db.proof):
        if failure == "unbound":
            with pytest.raises(Unconfirmed):
                job.submit()
            db.scalar.assert_not_called()
            return
        with delivery.receiving() as reply:
            db.scalar.side_effect = (1, job.deadline)
            task = job.submit()
            result = NameResult(_response(*_rows()))
            if failure == "commit":
                db.begin.return_value.__exit__.side_effect = TimeoutError()
                with pytest.raises(Unconfirmed):
                    task.receive("b" * 64, result)
                assert reply.challenge is None
            else:
                task.receive("b" * 64, result)
                assert reply.challenge is not None
                call = db.scalar.call_args
                assert call.args[0] is port._PRESENT
                assert call.args[1]["expected"] == result.client_receipt(
                    reply.challenge
                )
                assert call.args[1]["receipt"] != call.args[1]["expected"]
                assert reply.header() == reply.challenge
                s.db.now = job.deadline
                with pytest.raises(Unconfirmed):
                    reply.header()
            with pytest.raises(Unconfirmed):
                task.receive("b" * 64, result)
            assert db.scalar.call_count == 2
    with pytest.raises(Unconfirmed):
        delivery.recipient()


@pytest.mark.parametrize(
    "mode",
    ["direct", "linked", "expired", "rotation", "slow", "operator", "lost", "login"],
)
@pytest.mark.parametrize("catalog", DELIVERY_CATALOGS)
def test_only_used_release_is_checked_before_commit(
    monkeypatch: pytest.MonkeyPatch, mode: str, catalog: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = catalog
    session = MagicMock()
    session.return_value.__enter__.return_value = db
    monkeypatch.setattr(client, "Session", session)
    monkeypatch.setattr(client, "bind_transaction_authorization", MagicMock())
    runtime = MagicMock()
    runtime.reviewed_search = None
    runtime.serial_search = replace(s.service, intake=True)
    runtime.configuration.trial_id = s.host.trial
    auth = s.db.proof
    saved = runtime.saved_release
    saved.review.key = "4" * 64
    scope = saved.review.scope
    scope.owner = auth.owner
    scope.study = s.host.trial
    scope.purpose = "profile"
    scope.closes = job.deadline
    challenge = "1" * 64
    cutoff = s.db.now + timedelta(seconds=4)

    def active() -> str | None:
        if mode == "direct":
            raise AssertionError("Unrelated release")
        if mode == "rotation" and saved.current.call_count > 1:
            return None
        if mode == "slow" and saved.current.call_count > 1:
            s.db.now = cutoff
        return str(saved.review.key)

    saved.current.side_effect = active
    if mode == "direct":
        challenge = "0" + "a" * 63
    if mode == "login":
        auth = replace(auth, owner=uuid4())
    if mode == "expired":
        scope.closes = s.db.now
    if mode == "lost":
        db.begin.return_value.__exit__.side_effect = TimeoutError()
    db.scalar.side_effect = (None if mode == "operator" else cutoff,)
    body = ConfirmDelivery(
        action="confirm_delivery", challenge=challenge, receipt="b" * 64
    )
    with authorization_scope(auth):
        if mode in {"direct", "linked"}:
            value = client.confirm(runtime, auth.owner, body)
            assert value.challenge == challenge
            assert saved.current.call_count == (0 if mode == "direct" else 2)
        else:
            error = TimeoutError if mode == "lost" else JointStop
            with pytest.raises(error):
                client.confirm(runtime, auth.owner, body)
        assert db.scalar.call_count == (0 if mode in {"expired", "login"} else 1)
        if mode == "slow":
            assert db.begin.return_value.__exit__.call_args.args[0] is JointStop


@pytest.mark.parametrize("prefix", ["2", "3"])
@pytest.mark.parametrize("mode", ["old", "valid", "missing", "lost", "stopped"])
def test_companion_confirmation_does_not_publish_before_commit(
    monkeypatch: pytest.MonkeyPatch, prefix: str, mode: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = delivery.CLIENT_PROFILES[-1]
    session = MagicMock()
    session.return_value.__enter__.return_value = db
    monkeypatch.setattr(client, "Session", session)
    monkeypatch.setattr(client, "bind_transaction_authorization", MagicMock())
    if mode != "old":
        monkeypatch.setattr(delivery, "COMPANION_PROFILES", (s.host.contract,))
    runtime = MagicMock()
    runtime.reviewed_search = None
    runtime.serial_search = replace(s.service, intake=True)
    runtime.configuration.trial_id = s.host.trial
    auth = s.db.proof
    challenge = prefix + "c" * 63
    value = ConfirmDelivery(
        action="confirm_delivery", challenge=challenge, receipt="d" * 64
    )
    publish = runtime.artwork.confirm_cached
    publish.return_value = mode != "missing"
    db.scalar.side_effect = (job.deadline,)

    def exit_transaction(*args: object) -> bool:
        publish.assert_not_called()
        if mode == "lost":
            raise TimeoutError()
        if mode == "stopped":
            s.db.now = job.deadline
        return False

    db.begin.return_value.__exit__.side_effect = exit_transaction
    with authorization_scope(auth):
        if mode in {"old", "lost", "stopped"}:
            with pytest.raises(TimeoutError if mode == "lost" else JointStop):
                client.confirm(runtime, auth.owner, value)
        else:
            result = client.confirm(runtime, auth.owner, value)
            assert result.challenge == challenge
    if mode in {"valid", "missing"} and prefix == "3":
        publish.assert_called_once()
        assert publish.call_args.args == (auth.owner, challenge)
        assert publish.call_args.kwargs["expires"] == min(
            job.deadline, s.service.controller.window.ends, auth.admission_deadline
        )
    else:
        publish.assert_not_called()
    assert db.scalar.call_count == int(mode != "old")
    runtime.saved_release.current.assert_not_called()


@pytest.mark.parametrize("profile", [True, False])
@pytest.mark.parametrize("change", ["none", "projection", "challenge", "original"])
def test_restart_audit_needs_actual_client_record(profile: bool, change: str) -> None:
    sample = Snapshot(profile)
    target = sample.target
    source = sample.proof
    outcome = ClientResult(
        "e" * 64 if change == "projection" else source,
        sample.draw.expires - timedelta(seconds=3),
    )
    original = "b" * 64 if profile else None
    key = delivery.challenge_pin(
        target.window.permission,
        target.ordinal,
        target.parent,
        target.observation,
        source,
        original,
        None,
    )
    draw, history, facts, ack, calls = (MagicMock() for _ in range(5))
    draw.one.return_value = sample.draw
    history.all.return_value = sample.history
    facts.all.return_value = sample.facts
    ack.one.return_value = SimpleNamespace(
        received="4" * 64,
        original="c" * 64 if change == "original" else original,
        review=None,
        challenge="f" * 64 if change == "challenge" else key,
    )
    calls.all.return_value = sample.calls
    sample.c.execute.side_effect = [draw, history, facts, ack, calls]
    if change != "none":
        with pytest.raises(AuditUnconfirmed):
            audit(sample.c, target, summary=sample.summary, result=outcome)
        return
    verified = audit(sample.c, target, summary=sample.summary, result=outcome)
    assert verified.proof == source and verified.client_receipt
    assert verified.bound_result and verified.calls == (4 if profile else 5)
    assert not replace(verified, client_receipt="0" * 64).bound_result


@pytest.mark.parametrize("change", ["none", "version", "revoked"])
@pytest.mark.parametrize("catalog", DELIVERY_CATALOGS)
def test_profile_rebuilt_from_projection_before_presenting(
    monkeypatch: pytest.MonkeyPatch, change: str, catalog: str
) -> None:
    sample = Snapshot(True)
    profile = sample.result
    assert isinstance(profile, ProjectedIgdbGameProfile)
    actual = project(
        ProfileRequest(
            action="review_profile",
            igdb_id=profile.source_game_id,
            selected_title=profile.title,
        ),
        profile,
    )
    if change == "version":
        actual = actual.model_copy(update={"has_parent_or_version": True})
    display = delivery.Display(actual, actual, None)
    s, job, db = fixture(monkeypatch)
    s.host.contract = catalog
    target = profile.source_game_id
    item = GameRead(
        purpose="profile",
        owner=s.db.proof.owner,
        trial=s.host.trial,
        parent=s.db.parent,
        slot=0,
        rights="c" * 64,
        until=job.deadline,
        target=target,
        game=target,
    )
    prepared = port.Submitted(replace(job, request=item), 1)
    db.scalar.side_effect = (job.deadline,)
    monkeypatch.setattr(
        port.Job, "_bindings", lambda _: ("profile", {"parent": s.db.parent})
    )
    with authorization_scope(s.db.proof), delivery.receiving() as reply:
        active = True

        def current() -> bool:
            return active

        if change == "version":
            with pytest.raises(Unconfirmed):
                prepared.receive("a" * 64, profile, display=display, authorized=current)
            db.scalar.assert_not_called()
            assert reply.challenge is None
            return
        prepared.receive("a" * 64, profile, display=display, authorized=current)
        active = change != "revoked"
        if active:
            assert reply.header() == reply.challenge
        else:
            with pytest.raises(Unconfirmed):
                reply.header()


@pytest.mark.parametrize("late", [False, True])
def test_identity_return_rechecks_time_after_worker(
    monkeypatch: pytest.MonkeyPatch, late: bool
) -> None:
    import asyncio

    from starlette.responses import Response

    from game_market_intel.api import bff_direct_research_http as http
    from game_market_intel.research_reports.trial_policy import TrialSelection

    runtime = MagicMock()
    runtime.history.products = None
    monkeypatch.setattr(http, "_authorization", MagicMock())
    monkeypatch.setattr(http, "bind_session", MagicMock())
    current = True
    challenge = "2" + "a" * 63

    async def operation(*args: object) -> Response:
        reply = delivery.recipient()
        reply.timely = lambda: current
        reply.bind(challenge, lambda: True)
        return Response(b"synthetic")

    original = delivery.Reply.header

    def finish_worker(reply: delivery.Reply) -> str:
        nonlocal current
        value = original(reply)
        current = not late
        return value

    monkeypatch.setattr(http, "_authorized_operation", operation)
    monkeypatch.setattr(delivery.Reply, "header", finish_worker)
    response = asyncio.run(
        http._submission_operation(
            runtime,
            MagicMock(),
            "prepare_trial",
            TrialSelection(
                igdb_id=1950, selected_title="Clockwork Orchard", language="en"
            ),
            control=True,
        )
    )
    if late:
        assert response.status_code == 503
        assert delivery.HEADER not in response.headers
        assert b"synthetic" not in bytes(response.body)
    else:
        assert response.status_code == 200
        assert response.headers[delivery.HEADER] == challenge
        assert response.body == b"synthetic"


@pytest.mark.parametrize("deny", ["none", "before", "after", "capacity"])
def test_confirmation_uses_control_slots_and_both_session_checks(
    monkeypatch: pytest.MonkeyPatch, deny: str
) -> None:
    import asyncio
    from unittest.mock import AsyncMock

    from starlette.responses import Response

    from game_market_intel.api import bff_direct_research_http as http
    from game_market_intel.api.bff_delivery_models import DeliveryConfirmed
    from game_market_intel.api.bff_research_admission import (
        BffResearchAdmission,
        ResearchAdmissionRejected,
    )

    runtime = MagicMock()
    admission = BffResearchAdmission(lambda: 1.0, source_scheduled=True)
    runtime.admission = admission
    value = MagicMock()
    context = MagicMock(user_id=uuid4())
    forbidden = Response(status_code=403)
    login = AsyncMock(
        side_effect=[
            forbidden if deny == "before" else context,
            forbidden if deny == "after" else context,
        ]
    )
    check = MagicMock(
        return_value=DeliveryConfirmed(action="confirm_delivery", challenge=CHALLENGE)
    )
    monkeypatch.setattr(http, "completion_authorization", login)
    monkeypatch.setattr(http, "bind_session", MagicMock())
    monkeypatch.setattr(client, "confirm", check)
    receipt = ConfirmDelivery(
        action="confirm_delivery", challenge=CHALLENGE, receipt="f" * 64
    )

    async def exercise() -> None:
        for _ in range(29):
            async with admission.admit_request("search", context.user_id):
                pass
        async with admission.admit_request("search", context.user_id):
            if deny == "capacity":
                for _ in range(60):
                    async with admission.admit_request("control", context.user_id):
                        pass
                with pytest.raises(ResearchAdmissionRejected):
                    await http._authorized_operation(
                        runtime, value, "prepare_trial", receipt, context
                    )
                login.assert_not_called()
                check.assert_not_called()
                return
            response = await http._authorized_operation(
                runtime, value, "prepare_trial", receipt, context
            )
            assert response.status_code == (200 if deny == "none" else 403)
            assert login.await_count == (1 if deny == "before" else 2)
            assert check.call_count == (0 if deny == "before" else 1)
            runtime.prepare_trial.assert_not_called()
            runtime.search.assert_not_called()

    asyncio.run(exercise())


def test_minimal_acknowledgement_only() -> None:
    data = dict(action="confirm_delivery", challenge=CHALLENGE, receipt="f" * 64)

    def wire(**kwargs: str) -> bytes:
        return json.dumps({**data, **kwargs}).encode()

    parsed = validate_json_body(wire(), "prepare_trial")
    assert type(parsed) is ConfirmDelivery and CHALLENGE not in repr(parsed)
    for body in (
        wire(owner=str(uuid4())),
        wire(challenge="0" * 64),
        wire(receipt="0" * 64),
        wire(receipt="z" * 64),
    ):
        with pytest.raises(RejectedRequest):
            validate_json_body(body, "prepare_trial")
    with pytest.raises(RejectedRequest):
        validate_json_body(wire(), "search")


def test_receipt_predicates_are_shared_and_old_shortcut_closed() -> None:
    assert "t.lane NOT IN ('name','profile')" in sql.receive()
    assert sql.receive(restore=True).replace("OR REPLACE ", "") == sql.previous()
    assert "INSERT INTO gmi.provider_deliveries" not in sql.present()
    assert "INSERT INTO gmi.provider_confirmations" in sql.confirm()
    assert "b.expected=p_client" in sql.confirm()
    for body in (sql.present(), sql.confirm(), sql.receive()):
        assert "password_business_guard(p_owner)" in body
        assert "r.credential_digest=" in body
        assert "t.session_pin=" in body
        assert "result.proof=p_receipt" in body
        assert "least(t.deadline,o.expires,d.valid_until)" in body
        assert "provider_decision_stops" in body
        assert "cell.envelope IS NULL" in body
