"""Offline SC160 execution repair. All packet and journal data are synthetic."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import pytest
import test_experiment_third_review as prior
from test_experiment_progress import Storage

from game_market_intel.api import bff_study_host as host
from game_market_intel.api.bff_study_config import (
    MANIFEST,
    PIN,
    REGISTRATION,
    RELEASE,
    REPAIR,
    Deployment,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_deployment import Manifest
from game_market_intel.services.experiment_repair import ThirdRepair
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Snapshot

pair = prior.pair
candidates = prior.candidates
case = prior.case
probe = prior.probe
review = prior.review


def _repair(review: prior.Review) -> tuple[ThirdRepair, Storage]:
    packet = review[0]
    third = packet.third
    assert third is not None
    store = Storage(packet.order, 2, digest("new ticket"), registration=packet)
    store.ticket = store.ticket.model_copy(
        update={"deadline": min(packet.order.closes, store.now + timedelta(minutes=9))}
    )
    store.append("collection", 0, third.root.encode(), third.root)
    proof = third.strategy_proof
    store.append("strategy", 2, proof.encode(), proof)
    journal = store.recover()
    assert journal.position == 3 and not journal.steps
    repair = ThirdRepair(
        version="settled-third-repair-v1",
        schema_revision="r6th0191",
        issuer=packet.deployment,
        execution=digest("execution")[:40],
        manifest=sha256(b"corrected").hexdigest(),
        original_manifest=sha256(b"original").hexdigest(),
        replaced_run=uuid4(),
        replaced_manifest=uuid4(),
        seal=packet.seal,
        identity=digest("paid identity"),
        request=third.request,
        ticket=store.ticket.ticket,
        anchor=journal.head,
        authorization=digest("authorization"),
        security=digest("security"),
        compatibility=digest("compatibility"),
        readback=digest("readback"),
        observed=store.now,
        until=packet.order.closes,
    )
    return repair, store


def test_repair_requires_both_builds_exact_window_and_independent_pin(
    review: prior.Review,
) -> None:
    packet = review[0]
    repair, _ = _repair(review)
    settings = {
        PIN: repair.key,
        MANIFEST: "corrected",
        REGISTRATION: packet.pack().decode(),
        RELEASE: repair.execution,
        REPAIR: repair.model_dump_json(),
    }
    loaded = Deployment.load(settings)
    assert loaded and loaded.repair == repair
    assert host._repair_profile(repair) == host.THIRD_RECOVERY_PROFILE
    assert host._timing_supported(packet, {host.THIRD_RECOVERY_PROFILE})
    for change in (
        {PIN: repair.manifest},
        {MANIFEST: "original"},
        {RELEASE: repair.issuer},
        {REPAIR: settings[REPAIR].replace(repair.identity, repair.request)},
    ):
        assert Deployment.load(settings | change) is None
    assert repair.current(packet, repair.execution, repair.observed) == repair.issuer
    for at in (repair.observed - timedelta(microseconds=1), repair.until):
        with pytest.raises(PermissionError):
            repair.current(packet, repair.execution, at)
    assert packet.third
    for update in (
        {"issuer": repair.execution},
        {"seal": digest("other")},
        {"request": digest("fourth")},
        {"ticket": packet.third.ticket},
        {"identity": "0" * 64},
        {"replaced_run": UUID(int=0)},
        {"original_manifest": repair.manifest},
        {"security": repair.compatibility},
        {"until": repair.until + timedelta(seconds=1)},
    ):
        with pytest.raises(PermissionError):
            changed = repair.model_copy(update=update)
            changed.current(packet, repair.execution, repair.observed)


def test_original_head_survives_new_inventory_fourth_step_and_panel(
    review: prior.Review,
) -> None:
    packet = review[0]
    repair, store = _repair(review)
    first = Mock()
    second = Slice(store.ticket, tuple(store.entries), (), store.tip, ())
    snapshot = Snapshot((first, second), (), {})
    repair.verify(packet, snapshot)
    for changed in (
        replace(second, entries=second.entries[:1]),
        replace(second, ticket=second.ticket.model_copy(update={"ticket": uuid4()})),
        replace(second, records=(Mock(),)),
    ):
        with pytest.raises(PermissionError):
            repair.verify(packet, replace(snapshot, slices=(first, changed)))
    with pytest.raises(PermissionError):
        repair.model_copy(update={"anchor": digest("other")}).verify(packet, snapshot)

    store.append("inventory", 3, b"independent", digest("inventory"))
    mark = store.entries[2].model_copy(update={"generation": 3, "worker": uuid4()})
    mark = mark.model_copy(update={"head": mark.computed_head()})
    row = Mock(
        slot=4,
        issued=store.now + timedelta(seconds=1),
        operation=uuid5(repair.ticket, "control-v1/4"),
        sample=packet.targets[1].sample,
    )
    approved = replace(second, entries=(*second.entries, mark), head=mark.head)
    repair.verify(packet, replace(snapshot, slices=(first, approved)))
    started = replace(approved, records=(row,))
    later = replace(snapshot, slices=(first, started, Mock()))
    repair.verify(packet, later)
    for change in (
        {"observed": mark.recorded},
        {"ticket": uuid4()},
    ):
        with pytest.raises(PermissionError):
            repair.model_copy(update=change).verify(packet, later)
    row.issued = repair.observed
    with pytest.raises(PermissionError):
        repair.verify(packet, later)


def test_host_stops_changed_identity_before_resources(
    review: prior.Review, monkeypatch: pytest.MonkeyPatch
) -> None:
    packet = review[0]
    repair, _ = _repair(review)
    config = Deployment(
        repair.key, b"corrected", packet.pack(), repair.execution, repair
    )
    manifest = Mock()
    manifest.mandate.seal = packet.seal
    manifest.mandate.owner = packet.order.owner
    manifest.mandate.scope = packet.scope
    manifest.verify_third_repair.side_effect = PermissionError
    read = Mock(return_value=manifest)
    monkeypatch.setattr(Manifest, "read", read)
    keys = Mock()
    result = host.configured_host(
        config,
        profiles={host.THIRD_RECOVERY_PROFILE},
        trial=packet.trial,
        factory=Mock(),
        clock=lambda: repair.observed,
        keys=keys,
        client=Mock(),
        continuation=None,
    )
    assert result is None
    read.assert_called_once_with(
        config.manifest, expected=repair.manifest, repair=repair
    )
    manifest.verify_third_repair.assert_called_once_with(packet, repair)
    keys.configured.assert_not_called()
