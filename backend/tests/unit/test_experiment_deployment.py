"""A deployment pin and an operator decision are distinct controls."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.services.experiment_deployment import (
    EnrollmentMismatch,
    Identity,
    Manifest,
    Runtime,
)
from game_market_intel.services.experiment_enrollment import Mandate
from game_market_intel.services.experiment_fresh_plan import HistoryRights
from game_market_intel.services.experiment_permissions import License

if TYPE_CHECKING:
    from test_experiment_bridge import service
    from test_experiment_custody import Consent, terms
else:
    from tests.unit.test_experiment_bridge import service
    from tests.unit.test_experiment_custody import Consent, terms


def setup() -> tuple[Runtime, Manifest, Registration, list[Mock]]:
    bridge, queries, _ = service()
    packet = bridge.registration
    licenses: list[License] = []
    for target, item in zip(packet.targets, packet.order.selections, strict=True):
        consent = Consent()
        consent.trial = packet.trial
        consent(target, packet.order)
        licenses.append(consent.rights.model_copy(update={"unseen": item.unseen}))
    selected = tuple(
        item.model_copy(update={"evidence_rights": license.key})
        for item, license in zip(packet.order.selections, licenses, strict=True)
    )
    order = packet.order.model_copy(update={"selections": selected})
    daily = packet.budget.daily
    assert daily
    budget = Budget.quoted(order, daily=daily)
    value = packet.model_copy(
        update={"order": order, "scope": order.key, "budget": budget}
    )
    mandate = Mandate(
        version="controlled-enrollment-v1",
        owner=order.owner,
        trial=packet.trial,
        deployment=packet.deployment,
        rules=order.rules,
        seal=value.seal,
        scope=order.key,
        decision=order.approval,
        budget=budget.key,
        day=daily.receipt,
        reviewers=bridge.approval.reviewers,
    )
    manifest = Manifest(
        version="controlled-deployment-v1", mandate=mandate, licenses=tuple(licenses)
    )
    trust = sha256(manifest.model_dump_json().encode()).hexdigest()
    caller = Identity(order.owner, uuid4(), packet.trial, packet.deployment)
    current = terms(order)
    runtime = Runtime(
        lambda: caller,
        lambda: trust,
        lambda: current,
        bridge.factory,
        bridge.policy,
        bridge.clock,
        True,
    )
    return runtime, manifest, value, queries


def test_comparison_requires_exact_new_window_rights() -> None:
    runtime, manifest, reg, _ = setup()
    study = runtime.bind(manifest.model_dump_json().encode(), reg.pack())
    roster = study.roster
    assert len(roster.permissions) == 2
    rights = HistoryRights.model_validate(
        roster.permissions[1].history.model_dump(exclude={"model_text"})
    )
    cited = Mock()
    cited.following.history = rights
    scoped = manifest.model_copy(update={"cited": cited})
    scoped.check_comparison(roster)
    for seconds in (-1, 1):
        cited.following.history = rights.model_copy(
            update={"expires_at": rights.expires_at + timedelta(seconds=seconds)}
        )
        with pytest.raises(PermissionError, match="history rights"):
            scoped.check_comparison(roster)
    with pytest.raises(PermissionError, match="history rights"):
        manifest.check_comparison(roster)


def test_independent_digest_release_and_day_permit() -> None:
    runtime, manifest, reg, queries = setup()
    data = manifest.model_dump_json().encode()
    packet = reg.pack()
    runtime.bind(data, packet)
    for raw in (data + b" ", b"{}", b"", b"x" * 262145):
        with pytest.raises(ValueError):
            Manifest.read(raw, expected=sha256(raw).hexdigest())
    other = manifest.model_copy(update={"licenses": manifest.licenses[::-1]})
    waived = manifest.model_copy(
        update={"mandate": manifest.mandate.model_copy(update={"day": None})}
    )
    for candidate in (other, waived):
        invalid = candidate.model_dump_json().encode()
        with pytest.raises(ValueError):
            runtime.bind(invalid, packet)
        with pytest.raises(ValueError):
            replace(runtime, approved=lambda: sha256(invalid).hexdigest()).bind(
                invalid, packet
            )
    with pytest.raises(ValueError):
        runtime.bind(data, packet + b" ")
    with pytest.raises(PermissionError):
        replace(runtime, approved=lambda: None).bind(data, packet)
    with pytest.raises(PermissionError):
        replace(runtime, isolated=False).bind(data, packet)
    original = runtime.identity()
    for changed in (
        replace(original, release="d" * 40),
        replace(original, owner=uuid4()),
        replace(original, session=UUID(int=0)),
        replace(original, trial=uuid4()),
    ):
        with pytest.raises(PermissionError) as failure:
            replace(runtime, identity=lambda: changed).bind(data, packet)
        assert isinstance(failure.value, EnrollmentMismatch) == bool(
            changed.session.int
        )
    assert not queries


def test_changed_policy_session_and_withdrawal_at_use() -> None:
    runtime, manifest, reg, queries = setup()
    member = runtime.identity()
    current = member
    grant = runtime.approved()
    assert runtime.terms
    live = runtime.terms()
    guarded = replace(
        runtime, identity=lambda: current, approved=lambda: grant, terms=lambda: live
    )
    study = guarded.bind(manifest.model_dump_json().encode(), reg.pack())
    current = replace(member, session=uuid4())
    with pytest.raises(PermissionError):
        study.stage()
    current = member
    live = replace(live, private=live.private[:-1])
    with pytest.raises(PermissionError):
        study.register()
    live = runtime.terms()
    grant = None
    for operation in (study.stage, study.register, study.read):
        with pytest.raises(PermissionError):
            operation()
    assert not queries
    # Still authenticated. The liability path must keep the original owner,
    # task and contact even when dispatch permission has been withdrawn.
    args = (uuid4(), "a" * 64, uuid4(), "b" * 64, uuid4(), {"status": "failed"})
    assert study.bridge.apply("seen", *args) is True
    current = replace(member, session=uuid4())
    with pytest.raises(PermissionError):
        study.bridge.apply("seen", *args)
    assert len(queries) == 1
    assert "study_seen" in str(queries[0].execute.call_args.args[0])
