"""Local report and strategy fixtures. No requests are sent."""

from __future__ import annotations

import json
from collections.abc import Generator
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import core
from game_market_intel.research_reports.quality_pair import experiment_fresh as fresh
from game_market_intel.research_reports.quality_pair.experiment_input import reconstruct
from game_market_intel.research_reports.quality_pair.experiment_stream import Inputs
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.quality_pair.workflow import Awaiting
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_batch import pair
    from test_experiment_input import replies
    from test_experiment_stream import control, independent
    from test_joint_game_evidence import NOW
    from test_joint_guidance import collected
    from test_joint_source_matrix import run_fixture
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_batch import pair
    from tests.unit.test_experiment_input import replies
    from tests.unit.test_experiment_stream import control, independent
    from tests.unit.test_joint_game_evidence import NOW
    from tests.unit.test_joint_guidance import collected
    from tests.unit.test_joint_source_matrix import run_fixture


def feed[T](
    flow: Generator[Awaiting, core.Answer, T],
    answers: tuple[core.Answer, ...],
    *,
    first: int = 1,
) -> T:
    step = next(flow)
    with pytest.raises(StopIteration) as done:
        for i, answer in enumerate(answers, first):
            assert step.ordinal == i and step.packet.fingerprint == answer.request_hash
            step = flow.send(answer)
    return cast(T, done.value.value)


def records(reference: Inputs) -> tuple[fresh.Collection, fresh.StrategyCustody]:
    fixed = material()
    seed = fixed.seed
    rows = core.collected(seed)
    shared = reconstruct(fixed, replies())
    streams = {r.source.stream for r in rows}
    sources = fresh.Collection(
        version="paired-collection-v1",
        owner=uuid4(),
        study=reference.spec.study,
        sample=reference.spec.sample,
        run=core.RUN,
        generated=seed.report.generated_at,
        descriptor=seed.descriptor,
        outcomes=seed.outcomes,
        sources=tuple(PublicationSource.capture(row) for row in rows),
        eligible=tuple(f for row in rows for f in row.facts if f.model_eligible),
        evidence=digest("source observations"),
    )
    grants = tuple(
        StrategySourceGrant(
            stream=u.stream,
            original_use_version=u.version,
            authorization_reference="offline",
            model_text=u.model_text,
            model_metrics=u.model_metrics,
            storage=u.storage,
            display=u.display,
            export=u.export,
            synthetic=False,
            expires_at=fixed.now + timedelta(minutes=20),
        )
        for u in seed.descriptor.scope.use_versions
        if u.stream in streams
    )
    custody = fresh.StrategyCustody(
        version="paired-strategy-v1",
        collection=sources.key,
        proof=digest("strategic observations"),
        at=fixed.now,
        captured=shared.bundle,
        grants=grants,
    )
    return sources, custody


def test_four_stream_root_round_trip_with_isolated_collectors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Match the collector timestamps to the fixture's existing service clock.
    for adapter in (
        "igdb_game_profile",
        "steam_store_product_page",
        "steam_user_reviews",
        "itad_prices",
    ):
        clock = Mock(wraps=datetime)
        clock.now.return_value = NOW
        monkeypatch.setattr(f"game_market_intel.sources.{adapter}.datetime", clock)
    value, _, _ = run_fixture(
        JointFixtures(), ("igdb", "steam_store", "steam_reviews", "itad")
    )
    assert isinstance(value, JointReportExport)
    rows = collected(value)
    start = value.report.generated_at
    deadline = start + timedelta(minutes=5)
    batch = pair()
    scope = value.descriptor.scope
    lookup = {b.stream: b.provider_id for b in scope.bindings}
    first, second = batch.selections
    first = first.model_copy(
        update={
            "igdb": int(lookup["igdb"]),
            "steam": int(lookup["steam_store"]),
            "scope": scope.sha256,
        }
    )
    batch = batch.model_copy(update={"selections": (first, second)}).validate_caps()
    original = fresh.Collection(
        version="paired-collection-v1",
        owner=batch.owner,
        study=batch.rules.study,
        sample=first.sample,
        run=uuid4(),
        generated=start,
        descriptor=value.descriptor,
        outcomes=value.outcomes,
        sources=tuple(PublicationSource.capture(row) for row in rows),
        eligible=tuple(f for row in rows for f in row.facts if f.model_eligible),
        evidence=digest("synthetic source receipts"),
    )

    def admit(data: fresh.Collection) -> None:
        batch.verify_collection(
            data, expected=batch.key, collection_key=data.key, at=start
        )

    # Correct identity and counts get as far as the independent provenance check.
    with pytest.raises(JointStop):
        admit(original)
    for altered in ({"sample": second.sample}, {"study": uuid4()}, {"owner": uuid4()}):
        with pytest.raises(ValueError, match="Unapproved"):
            admit(original.model_copy(update=altered))
    for field in (
        "authorized_dispatch_count",
        "observed_response_count",
        "attempt_count",
    ):
        missing = original.outcomes[0].model_copy(update={field: 0})
        with pytest.raises(ValueError, match="unresolved collection"):
            admit(
                original.model_copy(
                    update={"outcomes": (missing, *original.outcomes[1:])}
                )
            )
    with pytest.raises(JointStop):
        next(original.root(expected=original.key, deadline=deadline))
    resumed = fresh.Collection.model_validate_json(original.model_dump_json())
    flow = resumed.root(expected=original.key, deadline=deadline, synthetic=True)
    step = next(flow)
    fields = {
        r["fact_id"]: True for r in json.loads(step.packet.wire["input"])["facts"]
    }
    selected = {f.fact_id for f in original.eligible if f.stream == "steam_reviews"}
    assert len(selected) == 16 and selected <= fields.keys()
    one = core.Answer(
        step.packet.fingerprint,
        "resp_one",
        dict(
            selected_fact_ids=fields,
            critic_selection=dict(high={}, low={}, opinion=None),
        ),
    )
    step = flow.send(one)
    primary = {
        r["fact_id"]: i == 0
        for i, r in enumerate(json.loads(step.packet.wire["input"])["candidates"])
    }
    two = core.Answer(
        step.packet.fingerprint, "resp_two", dict(primary_fact_ids=primary)
    )
    with pytest.raises(StopIteration) as done:
        flow.send(two)
    saved = done.value.value
    assert isinstance(saved, JointReportExport)
    assert saved.report.source_records == value.report.source_records
    assert saved.report.structured_facts == value.report.structured_facts
    assert saved.outcomes == value.outcomes


def test_restore_common_and_independent_control_packets() -> None:
    reference = independent()
    data, claims = records(reference)
    until = claims.at + timedelta(minutes=10)
    original = feed(data.root(expected=data.key, deadline=until), replies()[:2])
    assert original.model_dump_json().encode() == reference.canonical
    restored = fresh.Collection.restore(
        data.model_dump_json().encode(), expected=data.key, deadline=until
    )
    saved = fresh.StrategyCustody.model_validate_json(claims.model_dump_json())
    prepared, answers = feed(
        fresh.shared(
            restored,
            saved,
            replies()[:2],
            expected_collection=data.key,
            expected_strategy=claims.key,
            deadline=until,
        ),
        replies()[2:],
        first=3,
    )
    assert (
        prepared.packet == reference.packet and prepared.pins == reference.spec.upstream
    )
    plan, receipt = freeze(reference, data.owner, claims.at + timedelta(minutes=1))
    plan = plan.model_copy(update={"deadline": until})
    batch = digest("approved sample and budget")
    initial = fresh.BeforeArms(
        version="before-arms-v1",
        batch=batch,
        collection=data.key,
        strategy=claims.key,
        common=fresh.common_key(prepared, reference.links),
        at=claims.at,
        deadline=until,
        evidence=receipt.evidence,
        inventory=plan.inventory,
    )
    prior = fresh.BeforeArms.model_validate_json(initial.model_dump_json())
    assert prior.key == initial.key

    def process(
        upstream: tuple[core.Answer, core.Answer, core.Answer] = answers,
        snapshot: fresh.BeforeArms = prior,
        expected: str = initial.key,
    ) -> Generator[Awaiting, core.Answer, Inputs]:
        return fresh.control(
            restored,
            saved,
            reference.links,
            upstream,
            expected_collection=data.key,
            expected_strategy=claims.key,
            deadline=until,
            prior=snapshot,
            expected_prior=expected,
            expected_batch=batch,
            at=claims.at,
        )

    actual = feed(process(), control(), first=4)
    assert actual == reference
    # A separate test checks the authorized old/new registration pair.
    # Exercise the real generator here with its derived identity only.
    successor = (uuid4(), uuid4())
    destination = Mock()
    destination.identity.return_value = successor
    linked = feed(
        fresh.control(
            restored,
            saved,
            reference.links,
            answers,
            expected_collection=data.key,
            expected_strategy=claims.key,
            deadline=until,
            prior=prior,
            expected_prior=initial.key,
            expected_batch=batch,
            at=claims.at,
            destination=destination,
        ),
        control(),
        first=4,
    )
    destination.identity.assert_called_once_with(restored, batch, until)
    assert (linked.spec.study, linked.spec.sample) == successor
    assert linked.lineage != actual.lineage
    assert (
        linked.spec.model_copy(
            update={"study": actual.spec.study, "sample": actual.spec.sample}
        )
        == actual.spec
    )
    assert (
        linked.model_copy(update={"spec": actual.spec, "lineage": actual.lineage})
        == actual
    )
    assert restored.key == data.key
    plan.verify(actual, receipt, expected=plan.key, at=plan.at)
    prior.match(plan, receipt, expected=initial.key)
    assert (
        Inputs.restore(
            actual.model_dump_json().encode(),
            sha256(actual.model_dump_json().encode()).hexdigest(),
            actual.spec,
        )
        == actual
    )
    with pytest.raises(ValueError, match="Different common"):
        next(
            process(
                (answers[0], answers[1], replace(answers[2], response_id="resp_other"))
            )
        )
    changed = plan.model_copy(update={"inventory": plan.inventory[:1]})
    with pytest.raises(ValueError, match="pre-control"):
        prior.match(changed, receipt, expected=initial.key)
    with pytest.raises(ValueError, match="Different common"):
        next(
            process(snapshot=prior.model_copy(update={"inventory": changed.inventory}))
        )
    first, *rest = prior.evidence
    for change in (
        {"revoked": True},
        {"valid_until": until},
        {"candidate": frozenset({"retain", "export", "display"})},
    ):
        invalid = prior.model_copy(
            update={"evidence": (first.model_copy(update=change), *rest)}
        )
        with pytest.raises(ValueError, match="joint use"):
            next(process(snapshot=invalid, expected=invalid.key))
    with pytest.raises(ValueError, match="Different predecessor"):
        next(process((answers[1], answers[0], answers[2])))
    other = replace(control()[0], response_id=answers[1].response_id)
    with pytest.raises(ValueError, match="separate observations"):
        feed(process(), (other,), first=4)
    with pytest.raises(ValueError, match="Predecessor"):
        flow = process()
        next(flow)
        flow.send(control()[1])


def test_no_substitution_or_expired_authority() -> None:
    data, claims = records(independent())
    deadline = claims.at + timedelta(minutes=5)
    bad = data.model_copy(update={"owner": uuid4()})
    with pytest.raises(ValueError, match="Unbound collection"):
        fresh.Collection.restore(
            bad.model_dump_json().encode(), expected=data.key, deadline=deadline
        )
    with pytest.raises(ValueError, match="Unbound strategic"):
        next(
            fresh.shared(
                bad,
                claims,
                replies()[:2],
                expected_collection=bad.key,
                expected_strategy=claims.key,
                deadline=deadline,
            )
        )
    with pytest.raises(ValueError, match="Inconsistent"):
        narrow = data.model_copy(update={"sources": data.sources[:-1]})
        narrow.resolve(expected=narrow.key, deadline=deadline)
    with pytest.raises(JointStop):
        fewer = data.model_copy(update={"eligible": data.eligible[1:]})
        fewer.resolve(expected=fewer.key, deadline=deadline)
    original = feed(data.root(expected=data.key, deadline=deadline), replies()[:2])
    for change in (
        {"expires_at": deadline},
        {"synthetic": True},
        {"export": False},
        {"original_use_version": "unrelated"},
    ):
        altered = claims.model_copy(
            update={
                "grants": (
                    claims.grants[0].model_copy(update=change),
                    *claims.grants[1:],
                )
            }
        )
        with pytest.raises(ValueError, match="source authority"):
            altered.validate_original(original, expected=altered.key, deadline=deadline)
    different = claims.model_copy(update={"captured": material().captured})
    with pytest.raises(ValueError, match="Strategic evidence differs"):
        different.validate_original(original, expected=different.key, deadline=deadline)
