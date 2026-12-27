"""SC171 synthetic handoff from the frozen English cell through settlement."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import uuid4, uuid5

import pytest

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    UNIT,
    PanelExposure,
    PanelHistory,
    UnresolvedChoice,
    panel_limits,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.services import experiment_panel as panel
from game_market_intel.services import experiment_panel_preflight as preflight
from game_market_intel.services.experiment_panel_admission import _split
from game_market_intel.services.experiment_panel_cell import verify_cell
from game_market_intel.services.experiment_panel_comparison import (
    Comparison,
    panel_request_metrics,
)
from game_market_intel.services.experiment_panel_runtime import PanelGrant
from game_market_intel.services.experiment_review import ReviewCall, _blueprint
from tools.verification import citation_panel_fixture as probe

if TYPE_CHECKING:
    import test_experiment_panel_risk as risk
    from test_experiment_panel_admission import _rows
    from test_experiment_panel_blocks import _accept, _adapt
    from test_experiment_panel_cell import _history
    from test_experiment_panel_choice import from_citation
    from test_experiment_panel_citation import _answer
    from test_experiment_panel_inline import _PRIVATE
    from test_experiment_panel_queue import _Panel
    from test_experiment_panel_relations import linked_answer
    from test_experiment_panel_runtime import _grant, _registration, _with_receipt
    from test_experiment_panel_schema_diagnostics import _break_packet, _candidate
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit import test_experiment_panel_risk as risk
    from tests.unit.test_experiment_panel_admission import _rows
    from tests.unit.test_experiment_panel_blocks import _accept, _adapt
    from tests.unit.test_experiment_panel_cell import _history
    from tests.unit.test_experiment_panel_choice import from_citation
    from tests.unit.test_experiment_panel_citation import _answer
    from tests.unit.test_experiment_panel_inline import _PRIVATE
    from tests.unit.test_experiment_panel_queue import _Panel
    from tests.unit.test_experiment_panel_relations import linked_answer
    from tests.unit.test_experiment_panel_runtime import (
        _grant,
        _registration,
        _with_receipt,
    )
    from tests.unit.test_experiment_panel_schema_diagnostics import (
        _break_packet,
        _candidate,
    )
    from tests.unit.test_experiment_progress import POLICY, Storage


DRAW = digest("new synthetic block assignment")


def _authorized() -> PanelGrant:
    job = _Panel(linked=CHOICE)
    packet = _registration(job)
    raw = _grant(job).model_copy(
        update=dict(version="independent-panel-v6d", execution=DRAW, receipt=None)
    )
    grant = PanelGrant.model_validate_json(_with_receipt(raw).model_dump_json())
    assert grant.blocks and grant.allocated and not grant.inline
    assert grant.protocol == CHOICE and grant.accepts_profile(
        replacement=False, execution=True
    )
    assert grant.queue(packet, job.release) == job.queue
    inline = raw.model_copy(update=dict(version="independent-panel-v6c"))
    previous = _with_receipt(inline)
    assert previous.preview_scope() != grant.preview_scope()
    for change in (
        dict(receipt=previous.receipt),
        dict(version=previous.version),
        dict(execution=None),
        dict(execution=digest("redraw")),
    ):
        altered = grant.model_copy(update=change)
        assert not altered.accepts_profile(replacement=False, execution=True)
        with pytest.raises(PermissionError):
            altered.queue(packet, job.release)
    return grant


def _check_renumbering(call: ReviewCall) -> None:
    """The same expanded menu with different names fails the database binding."""
    body = call.ask.packet.body
    data = call.envelope()
    preflight._verify_blocks(body, data)
    schema = data["text"]["format"]["schema"]
    before = preflight._expanded(schema)
    swap = {"#/$defs/V1": "#/$defs/V2", "#/$defs/V2": "#/$defs/V1"}

    def rename(node: Row) -> Row:
        if node.get("$ref") in swap:
            node["$ref"] = swap[node["$ref"]]
        return node

    altered = json.loads(json.dumps(schema), object_hook=rename)
    defs = altered["$defs"]
    assert defs["V1"] != defs["V2"]
    defs["V1"], defs["V2"] = defs["V2"], defs["V1"]
    assert list(defs) == list(schema["$defs"])
    assert preflight._expanded(altered) == before
    data["text"]["format"]["schema"] = altered
    with pytest.raises(preflight.PanelSchemaError) as denied:
        preflight._verify_blocks(body, data)
    assert denied.value.code == "schema_definition_order"


def _preflight(
    target: CitedPanel, store: Storage
) -> tuple[list[str], list[dict[str, int | str]]]:
    inline = replace(target, blocks=False, inline=True, inherited=None)
    assert inline.key != target.key and inline.allocation() != target.allocation()
    reviewers: list[str] = []
    excluded = set(target.reviewers)
    orientations: list[str] = []
    envelope = ReviewCall.envelope

    def corrupt_last(call: ReviewCall) -> Row:
        data = envelope(call)
        if _candidate(call, store.ticket.ticket, orientations) == 66:
            _break_packet(data, "schema_expansion")
        return data

    with patch.object(preflight, "_blueprint", wraps=_blueprint) as checked:
        report = preflight.measure(
            replace(target, inherited=None), uuid4(), POLICY, comparison=Comparison()
        )
    assert report.summary and report.summary.pairs == 66
    assert report.summary.token_pairs_checked == 66
    assert report.summary.measured_pairs == 66 and report.summary.valid_counts()
    assert report.summary.input_ceiling == 922_000
    assert report.summary.output_ceiling == 32_768
    assert report.summary.context_headroom == 95_232
    assert report.summary.reservation_nano == UNIT
    metrics = []
    for args in checked.call_args_list:
        wire = blind_wire.request_body(_blueprint(*args.args).envelope())
        values = panel_request_metrics(wire)
        assert values["format"] == "blocks" and values["body_bytes"] == len(wire)
        assert values["choice_depth"] == 1
        assert all(type(v) is int for k, v in values.items() if k != "format")
        metrics.append(values)
    assert report.summary.new_schema_bytes == max(v["schema_bytes"] for v in metrics)
    assert report.summary.new_patterns == max(v["patterns"] for v in metrics)
    for metric in ("regex_branches", "regex_depth", "regex_bits"):
        peak = max(v[metric] for v in metrics)
        assert getattr(report.summary, "new_" + metric) == peak
        assert getattr(report.summary, "old_" + metric) > 0
    assert report.summary.new_bytes == max(v["expanded_bytes"] for v in metrics)
    assert not panel_request_metrics(b"invalid")
    assert report.candidates == 33 and 0 < report.largest <= report.limit == 524_288
    for item in checked.call_args_list:
        _, ask, *params = item.args
        assert ask.blocks and not ask.inline and ask.review_protocol == CHOICE
        display = ask.packet.assignment.display
        reviewers.append(display.reviewer)
        excluded.update(inline.roster(display.stage, ask.sample, display.language))
        with pytest.raises(ValueError):
            _blueprint(inline, ask, *params)
    assert len(reviewers) == 66 and reviewers[::2] == reviewers[1::2]
    assert len(excluded) == 36 and excluded.isdisjoint(reviewers)
    assert len(set(reviewers)) == 33
    for item in checked.call_args_list[-2:]:
        _check_renumbering(_blueprint(*item.args))

    with patch.object(ReviewCall, "envelope", corrupt_last):
        with pytest.raises(preflight.PanelSchemaError) as denied:
            panel.advance(target, store.recover(), POLICY)
    assert denied.value.code == "schema_expansion"
    assert _PRIVATE not in repr(denied.value)
    assert orientations == ["left", "right"] * 33

    def misbound(call: ReviewCall) -> Row:
        data = envelope(call)
        data["metadata"][field] = wrong
        return data

    for field, wrong in (
        ("gml_operation_id", str(uuid5(store.ticket.ticket, "different/4"))),
        ("gml_request_sha256", "f" * 64),
    ):
        with patch.object(ReviewCall, "envelope", misbound):
            with pytest.raises(preflight.PanelSchemaError) as bound:
                panel.advance(target, store.recover(), POLICY)
        assert bound.value.code == "schema_binding"
    assert not store.entries and not store.rows and not store.spent
    start = panel.advance(target, store.recover(), POLICY)
    assert isinstance(start, Checkpoint) and start.kind == "panel"
    store.mark(start)
    return reviewers[::2], metrics


def test_two_games_replay_verified_cell_and_only_new_block_answers() -> None:
    source = probe._original(uuid4(), uuid4())
    old = probe._projection(
        source, uuid4(), source.batch.closes + timedelta(hours=1), ORDERED
    ).build()
    before = old.batch.closes + timedelta(hours=1)
    plan = probe._projection(source, uuid4(), before, CHOICE)
    current = replace(plan.build(), execution=DRAW, blocks=True)
    first = current.cases[0].inputs.spec.sample
    assert current.roster("first_visible", first, "en") == old.reviewers
    with pytest.raises(ValueError):
        replace(current, inline=True)
    with pytest.raises(ValueError):
        replace(current, execution=None)

    history, frames = _history(old, probe.ordered_rows(old, uuid4(), history="b" * 64))
    cell = verify_cell(old, current, history, frames, POLICY)
    target = replace(current, inherited=cell)
    store = Storage(target.batch, 0, target.key, registration=target.registration)
    store.ticket = store.ticket.model_copy(update={"opens": target.opened})
    store.now = target.opened
    with pytest.raises(ValueError):
        panel.advance(current, store.recover(), POLICY)
    reviewers, metrics = _preflight(target, store)

    for pos in range(1, 37):
        journal = store.recover()
        step = panel.advance(target, journal, POLICY)
        assert isinstance(step, Action) and step.proposal.position == pos
        assert step.proposal.operation == uuid5(store.ticket.ticket, f"blind-v1/{pos}")
        if pos <= 3:
            assert step.kind == "skip" and step.proposal.request is None
            assert step.proposal.proof == history.reference(target.key, pos)
            store.record(step)
            assert not store.rows[-1].postings
            continue
        req = step.proposal.request
        assert req and req.nonce and DRAW not in json.dumps(req.envelope)
        wire = blind_wire.request_body(req.envelope)
        pair = 2 * (pos - 4)
        assert panel_request_metrics(wire) in metrics[pair : pair + 2]
        votes, _ = panel._recover(journal, target)
        ask = target.advance(
            votes, expected=target.key, at=target.opened, nonce=req.nonce
        ).next_vote
        assert ask and ask.key == step.proposal.proof and ask.blocks and not ask.inline
        assert ask.packet.assignment.display.reviewer == reviewers[pos - 4]
        # Make every second assessment disagree on relations to require arbitration.
        answer = linked_answer(ask.packet.body, disagree=pos % 3 == 2)
        raw = _adapt(from_citation(_answer(ask.packet, answer)))
        assert _accept(req.envelope, raw)
        rid = f"resp_synthetic_blocks_{pos}"
        case = next(c for c in target.cases if c.inputs.spec.sample == ask.sample)
        seal = ask.packet.seal(
            case.plan,
            answer,
            expected=ask.packet.key,
            context=digest(["private-context-v1", rid]),
        )
        store.record(step, rid, raw, seal.key, target)
        assert [p.reason for p in store.rows[-1].postings] == ["reserve", "settle"]
        assert store.spent == (pos - 3) * 15_000

    finish = panel.advance(target, store.recover(), POLICY)
    assert isinstance(finish, Checkpoint) and finish.kind == "review"
    store.mark(finish)
    closed = store.recover()
    result = panel.advance(target, closed, POLICY)
    assert isinstance(result, panel.Reviewed)
    assert len(result.history) == 33 and not result.assessment.skipped
    assert len(result.assessment.results) == 12
    assert result.assessment.results[0] == cell.result
    assert set(json.loads(finish.payload)["inherited"]) == set(cell.references)
    assert len({r.operation for r in store.rows}) == 36
    assert not history.identities.intersection(r.operation for r in store.rows)
    assert panel.advance(target, closed, POLICY) == result
    assert store.spent == 33 * 15_000
    duplicate = (*result.history[:-1], result.history[0])
    with pytest.raises(ValueError):
        target.advance(duplicate, expected=target.key, at=target.opened)


@pytest.mark.parametrize(
    ("expression", "arms", "depth", "bits"),
    (
        ("^$", 0, 0, 0),
        (r"[^\s\u001c-\u001f]", 0, 0, 0),
        ("^(?:x;)?(?:y;)?$", 4, 1, 2),
        ("^(?:x|(?:z|w))?$", 6, 3, 2),
        ("^1:0{5}[01]{3},9:[01]{0,2}1$", 7, 2, 6),
        ("^(?:a|b)(?:c|d|e)$", 5, 1, 3),
        ("^(?:[01]{8}|[01]{8}[01]{8})$", 8, 2, 17),
    ),
)
def test_pattern_structure(expression: str, arms: int, depth: int, bits: int) -> None:
    from game_market_intel.services.experiment_panel_pattern import Pattern, measure

    assert measure(expression) == Pattern(arms, depth, bits)


@pytest.mark.parametrize("expression", [r"a\|b", "[01]{7,2}", "(?:a", "a)", ".*"])
def test_unmeasurable_pattern(expression: str) -> None:
    from game_market_intel.services.experiment_panel_comparison import _stored

    assert _stored({"$defs": {"x": {"pattern": expression}}}) is None


def test_comparison_statistics_coverage() -> None:
    from game_market_intel.api.bff_research_observation import BffResearchObservation
    from game_market_intel.services import experiment_panel_comparison as comparison

    observation: list[str] = []
    observer = BffResearchObservation(observation.append)
    data = Comparison(
        sizes=[(100, 95)] * 66,
        limits=[(922000, 32768, 95232, UNIT)] * 66,
        prior=[comparison.Shape(4, 2, 2, 100)] * 66,
        revised=[comparison.Shape(3, 1, 1, 90)] * 66,
    )
    plain = comparison._stored({"$defs": {}})
    rich = comparison._stored({"$defs": {"sentinel": {"pattern": "abc"}}})
    assert plain is not None and rich is not None
    data.baseline_specs = [plain] * 66
    data.candidate_specs = [rich] * 66

    def capture() -> Row:
        observer.panel_preview(33, 95, blind_wire.POLICY.limit, data.summary())
        event = observation.pop()
        assert "sentinel" not in event
        decoded: Row = json.loads(event)
        return decoded

    full = capture()
    assert "comparison_reason" not in full
    assert full["comparison"]["old_patterns"] == 0
    assert full["comparison"]["new_regex_bits"] == 0
    assert full["comparison"]["regex_depth_grew"] == 0
    assert full["comparison"]["definitions_grew"] == 66
    assert full["comparison"]["longest_grew"] == 66
    with patch.object(comparison, "_count", side_effect=RuntimeError("sentinel")):
        data.candidate_specs[-1] = comparison._stored({})
        missing = capture()
        assert missing["comparison_reason"] == "schema_metrics_unavailable"
        assert missing["comparison"]["new_measured"] == 65
        assert missing["comparison"]["new_definitions"] == 1
        data.baseline_specs[0] = comparison._stored({})
        assert capture()["comparison"]["measured_pairs"] == 64
        data.candidate_specs = [comparison._stored({}) for _ in range(66)]
        none = capture()["comparison"]
        assert none["new_patterns"] is None and none["new_longest_pattern"] is None
        assert none["old_patterns"] == 0 and none["old_measured"] == 65
        assert none["new_regex_depth"] is None and none["old_regex_depth"] == 0
        assert none["measured_pairs"] == none["new_measured"] == 0
        assert none["pattern_bytes_max_growth"] is None
        assert none["pattern_bytes_max_ratio_milli"] is None
        assert none["pattern_bytes_zero_base"] == none["pattern_bytes_from_zero"] == 0

    assert full["comparison"]["pattern_bytes_max_growth"] == 3
    assert full["comparison"]["pattern_bytes_max_ratio_milli"] is None
    assert full["comparison"]["pattern_bytes_zero_base"] == 66
    assert full["comparison"]["pattern_bytes_from_zero"] == 66
    assert full["comparison"]["regex_bits_max_growth"] == 0
    assert full["comparison"]["regex_bits_max_ratio_milli"] is None
    assert full["comparison"]["regex_bits_from_zero"] == 0
    assert missing["comparison"]["pattern_bytes_zero_base"] == 65
    assert missing["comparison"]["pattern_bytes_from_zero"] == 65


def test_comparison_growth_uses_paired_orientations_before_aggregation() -> None:
    from game_market_intel.api.bff_research_observation import BffResearchObservation
    from game_market_intel.services import experiment_panel_comparison as comparison

    def measured(n: int) -> comparison._Stored:
        return replace(
            comparison._count({"$defs": {}}),
            pattern_bytes=n * 3,
            regex_branches=n * 2,
            regex_depth=n,
            regex_bits=n * 4,
        )

    pairs = [(9, 1), (3, 7), (0, 6), (0, 0)] + [(1, 1)] * 62
    data = Comparison(
        sizes=[(1000, 500), (300, 700), (800, 1250)] + [(100, 95)] * 63,
        limits=[(922000, 32768, 95232, UNIT)] * 66,
        prior=[comparison.Shape(4, 2, 2, 100)] * 66,
        revised=[comparison.Shape(3, 1, 1, 90)] * 66,
        baseline_specs=[measured(a) for a, _ in pairs],
        candidate_specs=[measured(b) for _, b in pairs],
    )
    events: list[str] = []
    observer = BffResearchObservation(events.append)
    observer.comparison_adapter(
        catalog="gml-security-v172-panel-renewal", configured=True
    )
    assert json.loads(events.pop())["adapter"] == "configured"
    with pytest.raises(ValueError):
        observer.comparison_adapter(
            catalog="gml-security-v172-unknown", configured=True
        )
    summary = data.summary()
    observer.panel_preview(33, 1250, blind_wire.POLICY.limit, summary)
    record = json.loads(events.pop())["comparison"]
    assert record["larger"] == 2 and record["max_growth"] == 450
    assert record["body_max_ratio_milli"] == 2334
    for metric, scale in (
        ("pattern_bytes", 3),
        ("regex_branches", 2),
        ("regex_depth", 1),
        ("regex_bits", 4),
    ):
        assert record["old_" + metric] == 9 * scale
        assert record["new_" + metric] == 7 * scale
        assert record[metric + "_grew"] == 2
        assert record[metric + "_max_growth"] == 6 * scale
        assert record[metric + "_max_ratio_milli"] == 2334
        assert record[metric + "_zero_base"] == 2
        assert record[metric + "_from_zero"] == 1

    for invalid in (
        replace(summary, body_max_ratio_milli=1000),
        replace(summary, pattern_bytes_max_ratio_milli=None),
        replace(summary, regex_depth_max_growth=None),
        replace(summary, regex_depth_max_growth=8),
        replace(summary, regex_branches_zero_base=0),
        replace(summary, regex_bits_from_zero=3),
        replace(summary, regex_bits_zero_base=66),
    ):
        with pytest.raises(ValueError):
            observer.panel_preview(33, 1250, blind_wire.POLICY.limit, invalid)
    assert not events
    # Never join the remaining observations across an unavailable orientation.
    data.baseline_specs[1] = data.candidate_specs[2] = None
    partial = data.summary()
    assert partial.measured_pairs == 64 and partial.valid_counts()
    assert partial.regex_bits_max_ratio_milli == 1000
    assert partial.regex_bits_zero_base == 1 and partial.regex_bits_max_growth == 0
    data.candidate_specs = [measured(0)] * 66
    reduced = data.summary()
    assert reduced.valid_counts() and reduced.regex_bits_max_ratio_milli == 0
    data.candidate_specs.pop()
    with pytest.raises(ValueError):
        data.summary()


def test_paired_shape_readback_includes_shrinkage_and_zero_depth() -> None:
    from game_market_intel.api.bff_research_observation import BffResearchObservation
    from game_market_intel.services.experiment_panel_comparison import Shape

    # Absolute maxima and the largest paired ratios occur on different requests.
    before = [(8, 900), (3, 300), (0, 700)] + [(0, 20)] * 63
    after = [(0, 90), (1, 250), (1, 510)] + [(0, 15)] * 63
    data = Comparison(
        sizes=[(1200, 900), (1000, 200)] + [(20, 16)] * 64,
        limits=[(922000, 32768, 95232, UNIT)] * 66,
        prior=[Shape(4, 2, *item) for item in before],
        revised=[Shape(3, 1, *item) for item in after],
        baseline_specs=[None] * 66,
        candidate_specs=[None] * 66,
    )
    events: list[str] = []
    observer = BffResearchObservation(events.append)
    summary = data.summary()
    observer.panel_preview(33, 900, blind_wire.POLICY.limit, summary)
    event = json.loads(events.pop())
    assert event["comparison_reason"] == "schema_metrics_unavailable"
    row = event["comparison"]
    assert row["measured_pairs"] == 0 and row["pairs"] == 66
    assert row["max_growth"] == row["larger"] == 0
    assert row["body_max_reduction"] == row["body_max_ratio_milli"] == 800
    assert row["min_reduction"] == 5 and row["expanded_max_reduction"] == 810
    assert row["expanded_max_ratio_milli"] == 834
    assert row["expanded_grew"] == row["expanded_max_growth"] == 0
    assert row["expanded_zero_base"] == row["expanded_from_zero"] == 0
    assert row["nesting_max_reduction"] == 8 and row["nesting_max_ratio_milli"] == 334
    assert row["nesting_zero_base"] == 64 and row["nesting_from_zero"] == 1
    assert row["nesting_grew"] == row["nesting_max_growth"] == 1
    for invalid in (
        replace(summary, body_max_reduction=0),
        replace(summary, body_max_reduction=1200),
        replace(summary, expanded_max_reduction=3),
        replace(summary, expanded_max_growth=1, expanded_grew=1),
        replace(summary, expanded_max_ratio_milli=1001),
        replace(summary, expanded_zero_base=1),
        replace(summary, nesting_max_reduction=6),
        replace(summary, nesting_max_ratio_milli=None),
        replace(summary, nesting_max_growth=-1),
        replace(summary, nesting_grew=True),
        replace(summary, nesting_from_zero=2),
    ):
        with pytest.raises(ValueError):
            observer.panel_preview(33, 900, blind_wire.POLICY.limit, invalid)
    assert not events

    data.prior = [replace(shape, nesting=0) for shape in data.prior]
    observer.panel_preview(33, 900, blind_wire.POLICY.limit, data.summary())
    row = json.loads(events.pop())["comparison"]
    assert row["nesting_max_ratio_milli"] is None and row["nesting_zero_base"] == 66
    assert row["nesting_max_reduction"] == 0 and row["nesting_from_zero"] == 2
    data.revised[-1] = replace(data.revised[-1], expanded=21)
    conflict = data.summary()
    assert conflict.expanded_grew == conflict.expanded_max_growth == 1
    assert conflict.min_reduction == -1 and not conflict.valid_counts()
    with pytest.raises(ValueError):
        observer.panel_preview(33, 900, blind_wire.POLICY.limit, conflict)
    assert not events


def test_four_distinct_holds_and_frozen_two_day_attribution() -> None:
    grant = _authorized()
    prior, old, source = risk.inline_case()
    pending = UnresolvedChoice(
        study=prior.rules.study,
        ticket=old.ticket,
        operation=uuid5(old.ticket, "blind-v1/4"),
        seal=digest("inline registration"),
        pin=digest("inline fourth"),
        request=digest("inline request"),
        decision=digest("inline withdrawal"),
        binding=old.binding,
        held=UNIT,
        checked=old.opens + timedelta(seconds=20),
        closed=old.opens + timedelta(minutes=1),
    )
    order = prior.model_copy(
        update=dict(
            rules=prior.rules.model_copy(update=dict(study=uuid4())),
            approval=digest("block registration"),
            opens=old.opens + timedelta(minutes=2),
        )
    )
    target = risk.ticket(order)
    frames = _rows()
    binding = frames[0][3]
    binding.update(
        source.model_dump(
            mode="json",
            include={
                "excluded",
                "prior_combined",
                "prior_ordered",
                "prior_citation",
                "prior_choice",
                "prior_launch",
            },
        )
    )
    before, *_ = _split(frames)
    with pytest.raises(ValueError):
        before.attach(risk.HISTORY, grant)
    binding["prior_inline"] = pending.model_dump(mode="json")
    after, *_ = _split(frames)
    linked = after.attach(risk.HISTORY, grant)
    assert linked == source.model_copy(update=dict(prior_inline=pending))
    with pytest.raises(ValueError):
        after.attach(risk.HISTORY, grant.model_copy(update=dict(ticket=old.ticket)))

    paid, research = 234_991_490, 137_718_320
    h = linked.model_copy(update=dict(research_paid=research, exposure=research + UNIT))
    assert h.prior_ordered and h.prior_launch and h.prior_inline
    assert len({risk.HOLD.operation, *(c.operation for c in h.contacts)}) == 4
    previous = h.checks[-1].checked.date()
    today = target.opens.date()
    assert previous < today and {c.checked.date() for c in h.contacts} == {today}
    for day, past in ((previous, 3 * UNIT), (today, UNIT)):
        books = risk.books(4 * UNIT, paid, past=past)
        assert h.covered(books, day, paid, reserved=False)
        assert not h.covered(books, day, paid, reserved=True)
        a, s, d = books
        short_a, short_s, short_d = risk.books(3 * UNIT, paid, past=past)
        for wrong in ((short_a, s, d), (a, short_s, d), (a, s, short_d)):
            assert not h.covered(wrong, day, paid, reserved=False)

    # A settled day must keep both original holds even while another
    # day admits a new reservation. The cumulative total alone is insufficient.
    assert h.prior_choice
    delta = previous - today
    contact = h.prior_choice.model_copy(
        update=dict(
            checked=h.prior_choice.checked + delta,
            closed=h.prior_choice.closed + delta,
        )
    )
    paired = h.model_copy(update=dict(prior_choice=contact))
    for day in (previous, today):
        assert paired.covered(
            risk.books(4 * UNIT, paid, past=2 * UNIT), day, paid, reserved=False
        )
        for misplaced in (UNIT, 3 * UNIT):
            assert not paired.covered(
                risk.books(4 * UNIT, paid, past=misplaced), day, paid, reserved=False
            )
    assert paired.covered(
        risk.books(5 * UNIT, paid, past=2 * UNIT, active=1), today, paid, reserved=True
    )
    assert not paired.covered(
        risk.books(5 * UNIT, paid, past=3 * UNIT, active=1), today, paid, reserved=True
    )

    def audit(
        rows: tuple[Record, ...], history: PanelHistory = h, held: int = 4 * UNIT
    ) -> PanelExposure:
        return risk.audit(
            *rows,
            order=order,
            target=target,
            binding=target.binding,
            history=history,
            protocol=CHOICE,
            gates=risk.checks(target, rows, paid, held=held),
        )

    assert panel_limits(CHOICE, replacement=True, blocks=True) == (
        90,
        9_535_085_170,
        9_672_803_490,
    )
    prefix = risk.inherited_rows(order, target, h.prior_ordered)
    base = PanelExposure(1_020_304_000, research, 97_273_170, 57, 33)
    assert audit(()) == audit(prefix) == base and base.ceiling == 9_672_803_490
    new = tuple(
        risk.row(order, target, i, held=4 * UNIT, research=research)
        for i in range(4, 37)
    )
    assert audit(prefix + new) == PanelExposure(
        4 * UNIT, research, base.review_paid + 33 * 15_000, 90, 0
    )
    for held in (3 * UNIT, 5 * UNIT):
        with pytest.raises(ValueError):
            audit(prefix, held=held)
    for change in (dict(prior_launch=None), dict(prior_inline=h.prior_launch)):
        with pytest.raises(ValueError):
            audit(prefix, h.model_copy(update=change))
    for invalid in (
        risk.unknown(new[0]),
        new[0].model_copy(update=dict(request=pending.request)),
        new[0].model_copy(update=dict(operation=pending.operation)),
    ):
        with pytest.raises(ValueError):
            audit((*prefix, invalid))
