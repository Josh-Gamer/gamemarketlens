"""A server-owned source route is separate from a historical grant."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from test_experiment_custody import Consent, terms
from test_experiment_linked_supervisor import setup_host
from test_experiment_prefix_decision import _case, _sources

from game_market_intel.api.bff_study_config import Deployment
from game_market_intel.api.bff_study_host import (
    ACQUISITION_PROFILE,
    CITED_PROFILE,
    CONTINUATION_PROFILE,
    DRAFT_PROFILE,
    REVIEWED_PROFILE,
    TRANSFER_PROFILE,
    Channels,
    Continuation,
    Host,
    configured_host,
    host_if_adopted,
    study_resources,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_risk import Check
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_deployment import (
    Enrollment,
    Identity,
    Manifest,
    Runtime,
)
from game_market_intel.services.experiment_enrollment import Mandate
from game_market_intel.services.experiment_native import REQUIRED
from game_market_intel.services.experiment_snapshot import Frame
from game_market_intel.services.joint_game_evidence import JointCollectorResources


@pytest.mark.parametrize("through_host", [False, True])
@pytest.mark.parametrize(
    "adopted",
    [
        CITED_PROFILE,
        REVIEWED_PROFILE,
        TRANSFER_PROFILE,
        ACQUISITION_PROFILE,
        DRAFT_PROFILE,
    ],
)
def test_preclaim_enrollment_binds_independent_plan_and_first_ticket(
    monkeypatch: pytest.MonkeyPatch, through_host: bool, adopted: str
) -> None:
    event, _, current = _case(monkeypatch)
    packet = current.suffix.target
    collected = _sources(event, current, packet.targets)
    # Enrollment cannot predict the second target's future collection time.
    with pytest.raises(PermissionError, match="Different independent"):
        Enrollment.freeze(packet, collected)
    first_snapshot, later_snapshot = collected.live
    review = replace(
        collected, live=(first_snapshot, replace(later_snapshot, generated=None))
    )
    licenses = []
    for target, item in zip(packet.targets, packet.order.selections, strict=True):
        consent = Consent()
        consent.trial = packet.trial
        consent(target, packet.order)
        licenses.append(consent.rights.model_copy(update={"unseen": item.unseen}))
    selections = tuple(
        item.model_copy(update={"evidence_rights": license.key})
        for item, license in zip(packet.order.selections, licenses, strict=True)
    )
    order = packet.order.model_copy(update={"selections": selections})
    residual = packet.budget.model_copy(update={"scope": order.key})
    reg = packet.model_copy(
        update={"order": order, "scope": order.key, "budget": residual}
    )
    day = reg.budget.daily
    mandate = Mandate(
        version="controlled-enrollment-v1",
        owner=order.owner,
        trial=reg.trial,
        deployment=reg.deployment,
        rules=order.rules,
        seal=reg.seal,
        scope=order.key,
        decision=order.approval,
        budget=reg.budget.key,
        day=day.receipt if day else None,
        reviewers=("1" * 64, "2" * 64, "3" * 64),
    )
    manifest = Manifest(
        version="controlled-deployment-v1", mandate=mandate, licenses=tuple(licenses)
    )
    raw = manifest.model_dump_json().encode()
    assert b'"enrollment"' not in raw
    enrollment = Enrollment.freeze(reg, review)
    sealed = manifest.model_copy(update={"enrollment": enrollment})
    data_bytes = sealed.model_dump_json().encode()
    seal = sha256(data_bytes).hexdigest()
    config = Deployment(seal, data_bytes, reg.pack(), reg.deployment)
    keys = Mock()
    keys.configured.return_value = True
    model = Mock(side_effect=AssertionError)
    factory_for_startup = Mock(side_effect=AssertionError)

    def configured(value: Deployment, profile: str = adopted) -> Host | None:
        active_host = configured_host(
            value,
            profiles={profile},
            trial=reg.trial,
            factory=factory_for_startup,
            clock=lambda: current.prior.now,
            keys=keys,
            client=model,
            continuation=None,
        )
        assert active_host is None or isinstance(active_host, Host)
        return active_host

    for invalid in (
        replace(config, pin="0" * 64),
        replace(config, registration=config.registration + b" "),
        replace(config, release="e" * 40),
        replace(config, manifest=raw, pin=sha256(raw).hexdigest()),
    ):
        assert configured(invalid) is None
    assert configured(config, CONTINUATION_PROFILE) is None
    intent = reg.continuation
    assert intent is not None
    timed = reg.model_copy(
        update={"continuation": intent.model_copy(update={"acquisition_seconds": 180})}
    )
    amended = sealed.model_copy(
        update={"mandate": mandate.model_copy(update={"seal": timed.seal})}
    )
    changed_bytes = amended.model_dump_json().encode()
    extended = Deployment(
        sha256(changed_bytes).hexdigest(), changed_bytes, timed.pack(), reg.deployment
    )
    for previous in (CITED_PROFILE, REVIEWED_PROFILE, TRANSFER_PROFILE):
        assert configured(extended, previous) is None
    keys.configured.assert_not_called()
    alternate = configured(extended, ACQUISITION_PROFILE)
    assert alternate is not None
    assert configured(extended, DRAFT_PROFILE) is not None
    for mixed in ({TRANSFER_PROFILE}, {TRANSFER_PROFILE, ACQUISITION_PROFILE}):
        assert (
            host_if_adopted(
                extended,
                profiles=mixed,
                trial=reg.trial,
                factory=factory_for_startup,
                clock=lambda: current.prior.now,
                resources=alternate.resources,
                client=model,
                continuation=enrollment,
            )
            is None
        )
    keys.igdb.assert_not_called()
    model.assert_not_called()
    keys.reset_mock()
    changed = enrollment.model_copy(update={"ledger": "0" * 64})
    with pytest.raises(PermissionError):
        changed.review(reg)
    altered = sealed.model_copy(update={"enrollment": changed})
    blob = altered.model_dump_json().encode()
    invalid_ledger = replace(config, manifest=blob, pin=sha256(blob).hexdigest())
    assert configured(invalid_ledger) is None
    keys.configured.assert_not_called()
    host = configured(config)
    assert host and isinstance(host.continuation, Enrollment)
    assert host.continuation.review(reg) == review
    assert [c.args[0] for c in keys.configured.call_args_list] == list(REQUIRED)
    assert host.resources.igdb_credentials is None
    keys.igdb.assert_not_called()
    model.assert_not_called()
    factory_for_startup.assert_not_called()
    caller = Identity(order.owner, uuid4(), reg.trial, config.release)
    data = terms(order)
    factory = MagicMock()
    evaluation = factory.return_value.__enter__.return_value.evaluation
    runtime = Runtime(
        lambda: caller,
        lambda: sha256(raw).hexdigest(),
        lambda: data,
        factory,
        current.prior.policy,
        lambda: current.prior.now,
        True,
    )
    with pytest.raises(PermissionError, match="Independent continuation"):
        runtime.bind(raw, reg.pack())
    restricted = replace(runtime, approved=lambda: seal)
    enrolled = restricted.bind(data_bytes, reg.pack(), review=host.continuation.review)
    assert enrolled.bridge.registration == reg
    scope = Mock(return_value=review)
    study = runtime.bind(raw, config.registration, review=scope)
    assert study.bridge.registration == enrolled.bridge.registration

    def publish(*rows: Frame) -> None:
        frames: tuple[Frame, ...] = (
            (
                "packet",
                -1,
                0,
                dict(
                    scope=reg.scope,
                    seal=reg.seal,
                    day=mandate.day,
                    tickets=int(bool(rows)),
                    positions=0,
                    contacts=0,
                ),
                reg.pack(),
            ),
            *rows,
        )
        evaluation.frames.return_value = frames
        evaluation.receipts.return_value = tuple(
            (tag, lane, pos, meta, sha256(body).hexdigest() if body else None)
            for tag, lane, pos, meta, body in frames
        )

    publish()
    control = Control()
    entry = evaluation.apply
    opened = current.prior.now
    entry.return_value = opened + timedelta(minutes=10)
    read = Command(
        experiment="controlled-pair-v1", registration=reg.seal, action="read"
    )
    position = control.enroll(study, read)
    assert isinstance(position, View) and position.phase == "enter"
    grant = reg.continuation
    assert grant and position.planned == grant.ticket
    cmd = Command(
        experiment="controlled-pair-v1",
        registration=reg.seal,
        action="enter",
        lane="1",
        ticket=grant.ticket,
        permission=uuid4(),
        expected=position.cursor,
    )
    for field, bad in (("ticket", uuid4()), ("lane", "2"), ("expected", "f" * 64)):
        with pytest.raises(PermissionError):
            control.enroll(study, cmd.model_copy(update={field: bad}))
    entry.assert_not_called()
    authorized = Mock()
    with monkeypatch.context() as context:
        context.setattr(Runtime, "bind", Mock(return_value=enrolled))

        def invoke(command: Command) -> dict[str, object]:
            assert host
            return host.handle(
                command, caller.owner, caller.session, authorized, lambda: False
            )

        assert invoke(read)["cursor"] == position.cursor
        for action in ("advance", "inventory"):
            with pytest.raises(PermissionError):
                invoke(
                    Command(
                        experiment="controlled-pair-v1",
                        registration=reg.seal,
                        action=action,
                        ticket=grant.ticket,
                        expected=position.cursor,
                    )
                )
        entry.assert_not_called()
        if through_host:
            assert invoke(cmd) == {"status": "recorded"}
            assert 2 == authorized.call_count
        else:
            assert control.enroll(study, cmd) == "recorded"
            authorized.assert_called_once()
        model.assert_not_called()
    entry.assert_called_once()
    _, method, args = entry.call_args.args
    assert method == "enter" and args[2:] == (cmd.permission, opened)
    ticket = Ticket(
        ticket=args[0],
        binding=args[1],
        opens=opened,
        lane=1,
        deadline=entry.return_value,
        stopped=None,
    )
    assert day and ticket.ticket == grant.ticket
    check = Check(
        ticket=ticket.ticket,
        operation=None,
        reason="admit",
        checked=opened,
        policy_id="synthetic",
        ordinary=1,
        day_receipt=day.receipt,
        effective=day.nano,
        owner_limit=None,
        site_limit=None,
        exposure=min(residual.total, residual.research + residual.review),
        balances=((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0)),
    )

    def opened_rows(bound: Ticket) -> None:
        publish(
            (
                "ticket",
                1,
                0,
                dict(
                    ticket=bound.model_dump(mode="json"), head=bound.binding, entries=0
                ),
                None,
            ),
            ("check", 1, 0, check.model_dump(mode="json"), None),
        )

    entry.return_value = True
    opened_rows(ticket)
    observed = control.enroll(study, read)
    assert isinstance(observed, View) and observed.phase == "blocked"
    assert (observed.ticket, observed.head) == (grant.ticket, ticket.binding)
    with pytest.raises(PermissionError):
        control.enroll(study, cmd)
    entry.return_value = False
    with pytest.raises(PermissionError):
        control.enroll(study, read)
    entry.return_value = True
    opened_rows(ticket.model_copy(update={"binding": "f" * 64}))
    with pytest.raises(PermissionError):
        control.enroll(study, read)
    opened_rows(ticket)
    evaluation.receipts.return_value = evaluation.receipts.return_value[:-1]
    with pytest.raises(ValueError):
        control.enroll(study, read)
    opened_rows(ticket)
    scope.return_value = replace(review, ledger="0" * 64)
    with pytest.raises(PermissionError):
        control.enroll(study, read)
    assert [call.args[1] for call in entry.call_args_list] == [
        "enter",
        "authorized",
        "authorized",
    ]


def test_host_routes_first_citation_without_online_identity_or_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    reg = lane.study.bridge.registration
    config = Deployment("1" * 64, b"fixture", reg.pack(), reg.deployment)
    channels = Mock(return_value=Channels(lane.gate, custody, lane.inventory))
    link = Continuation(Mock(), channels)
    key = Mock(side_effect=AssertionError)
    model = Mock(side_effect=AssertionError)
    sources = JointCollectorResources(REQUIRED, itad_key=key)

    def create(profile: str, resources: JointCollectorResources) -> Host | None:
        return host_if_adopted(
            config,
            profiles={profile},
            trial=reg.trial,
            factory=Mock(side_effect=AssertionError),
            clock=lane.study.bridge.clock,
            resources=resources,
            client=model,
            continuation=link,
        )

    keys = Mock()
    keys.configured.return_value = True
    keys.itad = key
    assert study_resources(keys, link) == sources
    assert [q.args[0] for q in keys.configured.call_args_list] == list(REQUIRED)
    keys.igdb.assert_not_called()
    assert create(CONTINUATION_PROFILE, sources) is None
    assert create(CITED_PROFILE, study_resources(keys, None)) is None
    for changed in (
        replace(sources, igdb_credentials=Mock()),
        replace(sources, critic_key=Mock()),
        replace(sources, reviewed_igdb=Mock()),
        replace(sources, configured_streams=("igdb", *REQUIRED)),
        replace(sources, itad_key=None),
        replace(sources, synthetic=True),
    ):
        assert create(CITED_PROFILE, changed) is None
        assert create(REVIEWED_PROFILE, changed) is None
        assert create(TRANSFER_PROFILE, changed) is None
        assert create(ACQUISITION_PROFILE, changed) is None
        assert create(DRAFT_PROFILE, changed) is None
    assert create(REVIEWED_PROFILE, sources)
    assert create(ACQUISITION_PROFILE, sources)
    assert create(DRAFT_PROFILE, sources)
    assert create(TRANSFER_PROFILE, sources)
    host = create(CITED_PROFILE, sources)
    assert host
    bind = Mock(return_value=lane.study)
    monkeypatch.setattr(Runtime, "bind", bind)
    user = reg.order.owner
    session = uuid4()
    auth = Mock()
    read = Command(
        experiment="controlled-pair-v1", registration=reg.seal, action="read"
    )

    def call(command: Command) -> dict[str, object]:
        return host.handle(command, user, session, auth, lambda: False)

    with pytest.raises(PermissionError):
        host.handle(read, user, session, auth, lambda: True)
    channels.assert_not_called()
    view = call(read)
    assert view["status"] == "advance" and view["ticket"] == str(store.ticket.ticket)
    assert bind.call_args.kwargs["review"] is link.review
    cmd = Command(
        experiment="controlled-pair-v1",
        registration=reg.seal,
        action="advance",
        ticket=store.ticket.ticket,
        expected=str(view["cursor"]),
    )
    assert call(cmd) == {"status": "recorded"}
    with pytest.raises(PermissionError, match="Stale"):
        call(cmd)
    channels.side_effect = PermissionError("Withdrawn")
    with pytest.raises(PermissionError, match="Withdrawn"):
        call(read)
    assert len(store.entries) == 1 and not store.rows
    key.assert_not_called()
    model.assert_not_called()
    custody.plan.assert_not_called()
