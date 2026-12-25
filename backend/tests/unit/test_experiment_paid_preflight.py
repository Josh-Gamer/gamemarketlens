"""Reproduce a changed run before the irreversible inspection marker."""

from dataclasses import replace
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_third_review as prior

from game_market_intel.services.experiment_native_strategy import Reference
from game_market_intel.services.experiment_paid_identity import preflight
from tools import experiment_paid_preflight as guard

pair = prior.pair
candidates = prior.candidates
case = prior.case
probe = prior.probe
review = prior.review


def test_paid_metadata_precedes_marker_and_does_not_replace_replay(
    review: prior.Review, monkeypatch: pytest.MonkeyPatch
) -> None:
    packet, inspection, _ = review
    old, row = inspection.registration, inspection.record
    records = (Mock(), Mock())
    # Pair accounting has separate tests. Isolate marker ordering here and use
    # the complete synthetic third-operation ledger, reply and replay checks.
    saved, current = Mock(), Mock()
    saved.mandate.seal = old.seal
    current.mandate.seal = packet.seal
    pin = packet.third
    assert pin is not None and packet.comparison
    a = saved.cited.following
    b = current.cited.following
    a.paid_target_run = None
    a.ticket, a.sample = pin.ticket, pin.sample
    b.ticket = uuid4()
    before = saved.enrollment.review.return_value
    after = current.enrollment.review.return_value
    before.live = [Mock(), Mock()]
    after.live = [Mock(), Mock()]
    before.order.lanes = after.order.lanes = [Mock(), Mock()]
    before.live[1].plan.target.steam = after.live[1].plan.target.steam = 42
    run = before.live[1].plan.run = uuid4()
    b.paid_target_run = run
    grant = Reference(uuid4(), uuid4(), uuid4(), uuid4())
    a.grants = b.grants = (grant,)
    b.sample = packet.targets[1].sample
    a.root = b.root
    a.mapping = b.mapping = None
    a.screening = b.screening
    b.screening.facts = (Mock(),)
    a.scopes = b.scopes = (Mock(),)
    a.original_trace = b.original_trace
    a.comparison_trace = b.comparison_trace
    a.history = b.history
    b.paid_history_expiry = a.history.expires_at
    a.terms = b.terms = ()
    current.enrollment.plans = [Mock(), after.live[1].plan]
    after.live[1].plan.run = uuid4()
    after.live[1].plan.key = "f" * 64
    b.model_dump.return_value = {"evidence": "synthetic"}
    repair = Mock()
    repair.identity = preflight(packet, current, old, saved)
    mark = Mock(return_value="once")
    ledger = Mock()
    monkeypatch.setattr(guard, "verify_book", ledger)

    def attempt() -> str:
        value = guard.before_mark(
            packet,
            current,
            old,
            saved,
            repair,
            records,
            row,
            execution="b" * 40,
            clock=lambda: packet.order.opens,
            mark=mark,
        )
        assert isinstance(value, str)
        return value

    for changed, target in (
        (grant, uuid4()),
        (replace(grant, run=uuid4()), run),
        (replace(grant, manifest=uuid4()), run),
        (replace(grant, reviews=uuid4()), run),
    ):
        b.grants = (changed,)
        b.paid_target_run = target
        with pytest.raises(PermissionError, match="Historical"):
            attempt()
    b.grants, b.paid_target_run = a.grants, run
    b.original_trace = None
    with pytest.raises(PermissionError, match="source"):
        attempt()
    b.original_trace = a.original_trace
    ledger.side_effect = PermissionError("closed pair")
    with pytest.raises(PermissionError, match="closed pair"):
        attempt()
    ledger.side_effect = None
    for field, value in (
        ("request", "0" * 64),
        ("evidence", "0" * 64),
        ("consumed", 0),
        ("operation", uuid4()),
        ("dispatched", None),
        ("postings", ()),
    ):
        row = inspection.record.model_copy(update={field: value})
        with pytest.raises(PermissionError):
            attempt()
    row = inspection.record
    repair.current.side_effect = PermissionError("expired repair")
    with pytest.raises(PermissionError, match="expired repair"):
        attempt()
    repair.current.assert_called_once_with(packet, "b" * 40, packet.order.opens)
    mark.assert_not_called()
    repair.current.side_effect = None
    assert attempt() == "once"
    ledger.assert_called_with(
        packet.order.owner,
        records[0].study,
        records[0].approval,
        packet.comparison,
        records,
    )
    mark.assert_called_once_with()
    assert inspection.replay(packet).value == {"count": 1}
    with pytest.raises((PermissionError, ValueError)):
        incomplete = replace(inspection, entries=inspection.entries[:-1])
        incomplete.replay(packet)


def test_only_three_changes_reconstruct_issuing_manifest(
    review: prior.Review, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hashlib import sha256

    from test_experiment_cited_sources import prepared
    from test_experiment_deployment import setup as runtime
    from test_experiment_fresh_run import setup as sources
    from test_experiment_third_repair import _repair

    from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
    from game_market_intel.services.experiment_deployment import Enrollment, Manifest
    from game_market_intel.services.experiment_paid_identity import identity

    packet, inspected, _ = review
    binding, _ = _repair(review)
    _, base, _, _ = runtime()
    with monkeypatch.context() as local:
        reader, cited, _ = prepared(local)
        entry = Enrollment.freeze(reader.bridge.registration, reader.sources)
    with monkeypatch.context() as local:
        fresh, _, _ = sources(local)
        following = fresh.sources.plan
        plans = tuple(s.plan for s in fresh.sources.evidence.sources.live)
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=packet.order.owner,
        study=packet.order.rules.study,
        sample=following.sample,
        approval=packet.order.approval,
        receipts=(),
    )
    grant = following.grants[0]
    original = following.model_copy(
        update={
            "ticket": binding.ticket,
            "original_trace": trace,
            "comparison_trace": trace,
            "paid_history_expiry": inspected.registration.order.closes,
        }
    )
    fixed = original.model_copy(
        update={
            "grants": (replace(grant, run=uuid4(), manifest=uuid4()),),
            "paid_target_run": uuid4(),
        }
    )

    def wrap(plan: object) -> Manifest:
        return base.model_copy(
            update={
                "enrollment": entry.model_copy(update={"plans": plans}),
                "cited": cited.model_copy(update={"following": plan}),
            }
        )

    def pin(item: Manifest) -> str:
        return sha256(item.model_dump_json().encode()).hexdigest()

    patched = wrap(fixed)
    receipt = binding.model_copy(
        update={
            "manifest": pin(patched),
            "original_manifest": pin(wrap(original)),
            "replaced_run": grant.run,
            "replaced_manifest": grant.manifest,
            "identity": identity(packet, patched),
        }
    )
    raw = patched.model_dump_json().encode()
    assert Manifest.read(raw, expected=receipt.manifest, repair=receipt) == patched
    with pytest.raises(ValueError):
        Manifest.read(raw, expected=receipt.manifest)
    patched.verify_third_repair(packet, receipt)
    changed = wrap(fixed.model_copy(update={"sample": uuid4()}))
    repinned = receipt.model_copy(
        update={"manifest": pin(changed), "identity": identity(packet, changed)}
    )
    with pytest.raises(PermissionError, match="issuing manifest"):
        changed.verify_third_repair(packet, repinned)
