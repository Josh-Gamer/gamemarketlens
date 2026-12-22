"""SC147 synthetic language requests through the provider and graph boundaries."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from openai._utils import maybe_transform
from openai._utils._json import openapi_dumps
from openai.types.responses.response_create_params import (
    ResponseCreateParamsNonStreaming,
)

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_review import Review
from game_market_intel.research_reports.quality_pair.claim_revision import finish
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    Candidate,
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_diagnostic import (
    ReviewRejection,
)
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    KEY_ORDER,
    SCOPED_REVIEW,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Request
from game_market_intel.research_reports.quality_pair.experiment_progress import Proposal
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Observation,
    Stream,
)
from game_market_intel.services.experiment_observation import _validate

if TYPE_CHECKING:
    from test_experiment_field_review import named
    from test_experiment_key_order import _message, _negative_cases
    from test_experiment_responses import simulated
    from test_experiment_stream import offers
else:
    from tests.unit.test_experiment_field_review import named
    from tests.unit.test_experiment_key_order import _message, _negative_cases
    from tests.unit.test_experiment_responses import simulated
    from tests.unit.test_experiment_stream import offers


def _wire(stream: Stream, task: Candidate, targets: tuple[str, ...]) -> Proposal:
    req = task.request
    operation = uuid4()
    slot = req.slot.ordinal + 7
    saved = Request.research(task.packet, operation, slot)
    sent = json.loads(
        openapi_dumps(maybe_transform(saved.envelope, ResponseCreateParamsNonStreaming))
    )
    assert sent == saved.envelope
    assert sha256(sent["instructions"].encode()).hexdigest() == SCOPED_REVIEW
    legacy = candidate(stream, protocol=KEY_ORDER)
    assert legacy.request == req
    old = json.loads(legacy.packet.wire["input"])
    assert old["targets"] == list(req.targets)
    payload = json.loads(sent["input"])
    expected = old | {"targets": list(targets)}
    if task.scope:
        prior = next(f for f in stream.finals if f.language == req.slot.language)
        spans: list[Row] = []
        for decision in prior.review.decisions:
            if decision.unit_id not in targets:
                continue
            checks = []
            for source in decision.checked:
                text = old["sources"][source.evidence]["statement"]
                checks.append(
                    dict(
                        evidence=source.evidence,
                        role=source.role,
                        start=source.start,
                        end=source.end,
                        excerpt=text[source.start : source.end],
                    )
                )
            spans.append(dict(unit_id=decision.unit_id, checks=checks))
        if len(spans) == 2:
            a, b = (t["checks"] for t in spans)
            assert a[0]["evidence"] == b[0]["evidence"]
            assert (a[0]["start"], b[0]["start"]) == (1, 0)
            assert a[0]["excerpt"] == b[0]["excerpt"][1:]
            assert a[-1]["role"] == b[-1]["role"] == "contrary"
        expected["checked_spans"] = spans
    assert payload == expected
    assert "Private explanation" not in sent["input"]
    if req.slot.purpose == "final_review":
        assert task.packet.wire == legacy.packet.wire | {
            "instructions": sent["instructions"]
        }
    schema = sent["text"]["format"]["schema"]
    citation = schema["$defs"]["Citation"]
    keys = ["evidence", "role"] + ([] if task.scope else ["excerpt"])
    assert citation["required"] == list(citation["properties"]) == keys
    assert citation["additionalProperties"] is False
    decisions = schema["properties"]["decisions"]
    assert decisions["minItems"] == decisions["maxItems"] == len(targets)
    item = decisions["items"]
    units = []
    for variant in item.get("anyOf", [item]):
        props = schema["$defs"][variant["$ref"].split("/")[-1]]["properties"]
        units.extend(props["unit_id"]["enum"])
        if task.scope:
            fields = props["fields"]
            assert fields["additionalProperties"] is False
            assert fields["required"] == list(fields["properties"])
            assert set(fields["required"]) == {"text", "rationale"}
    assert sorted(units) == sorted(targets)
    return Proposal(
        operation, stream.inputs.spec.sample, slot, slot, req.pin, saved, task
    )


def _volume(output: Row) -> tuple[int, int, int, int]:
    """Synthetic decisions, field grades, evidence reviews and raw UTF-8 bytes."""
    votes = output["decisions"]
    return (
        len(votes),
        sum(len(v["fields"]) for v in votes),
        sum(len(v["checked"]) for v in votes),
        len(encoded(output).encode("utf-8")),
    )


def _invoke(stream: Stream, changed: tuple[str, ...]) -> None:
    if stream.request() is None:
        stream.skip()
        return
    task = candidate(stream, protocol=SCOPED_REVIEW)
    req = task.request
    purpose = req.slot.purpose
    answer = simulated(stream, task, "clean")
    if purpose == "final_review":
        answer = named(answer)
        for vote in answer["decisions"]:
            vote["explanation"] = "Private explanation"
            if vote["unit_id"] == "clarity":
                # Two claims check the same source at distinct, unique offsets.
                vote["checked"][0]["excerpt"] = vote["checked"][0]["excerpt"][1:]
            if vote["unit_id"] in ("clarity", "progress"):
                vote["fields"]["rationale"]["meaning"] = "changed"
    elif purpose == "language_revision":
        assert set(task.editable) == {"clarity", "progress"}
        for item in answer["items"]:
            if item["unit_id"] in changed:
                for field in item["fields"]:
                    if field["field"] in ("text", "rationale"):
                        field["text"] += " Revised."
    elif purpose == "language_recheck":
        full = named(answer)
        # Simulate a compliant, full SC146 recheck, including frozen returns.
        # Reproduce the old model's decisions independently of the new parser.
        for vote in full["decisions"]:
            key = vote["unit_id"]
            if key == "clarity":
                vote["checked"][0]["excerpt"] = vote["checked"][0]["excerpt"][1:]
            if key not in changed:
                vote["explanation"] = "Private explanation"
                if key in ("clarity", "progress"):
                    vote["fields"]["rationale"]["meaning"] = "changed"
        with pytest.raises(ReviewRejection, match="inventory"):
            task.decode(full)
        edits = [deepcopy(v) for v in full["decisions"] if v["unit_id"] in changed]
        answer = {"decisions": edits}
        with pytest.raises(ReviewRejection, match="field membership"):
            task.decode(answer)
        for vote in edits:
            del vote["fields"]["limitations"]
            for cite in vote["checked"]:
                del cite["excerpt"]
        assert task.scope and all(
            set(names) == {"text", "rationale"} for names in task.scope.fields
        )
        same_count = deepcopy(answer)
        fields = same_count["decisions"][0]["fields"]
        fields["limitations"] = fields.pop("rationale")
        with pytest.raises(ReviewRejection, match="field membership"):
            task.decode(same_count)
        legacy = candidate(stream, protocol=KEY_ORDER)
        assert legacy.decode(full) == task.decode(answer)
        initial, delta = _volume(full), _volume(answer)
        assert all(a > b for a, b in zip(initial, delta, strict=True))
        print("synthetic recheck", req.slot.language, initial, delta)
    if purpose in ("final_review", "language_recheck"):
        targets = req.targets if purpose == "final_review" else changed
        proposal = _wire(stream, task, targets)
        if "progress" in targets and "clarity" in targets:
            _negative_cases(proposal, answer)
        mixed = deepcopy(answer)
        for v in mixed["decisions"]:
            v["fields"] = dict(reversed(v["fields"].items()))
        parsed, failure = _validate(proposal, _message(encoded(mixed)))
        assert failure is None and parsed == answer
        assert task.decode(parsed) == task.decode(answer)
    else:
        assert task.packet.wire == candidate(stream, protocol=KEY_ORDER).packet.wire
    body = task.decode(answer)
    result = stream.accept(
        Observation(ordinal=req.slot.ordinal, pin=req.pin, body=body)
    )
    assert not stream.failed
    if purpose == "language_recheck":
        before = next(f for f in stream.finals if f.language == req.slot.language)
        after = Review.model_validate_json(body)
        assert tuple(v.unit_id for v in after.decisions) == req.targets
        for old, new in zip(before.review.decisions, after.decisions, strict=True):
            assert (new == old) == (old.unit_id not in changed)
        assert result.decision == ("usable" if len(changed) == 2 else "returned")


@pytest.mark.parametrize("changed", [("clarity", "progress"), ("progress",)])
def test_all_languages_keep_context_and_inherit_unchanged_votes(
    changed: tuple[str, ...],
) -> None:
    stream = Stream(offers())
    while len(stream.steps) < 16:
        _invoke(stream, changed)
    assert len(stream.fixes) == 3
    delivery = finish(
        stream.inputs.canonical,
        stream.shared,
        tuple(stream.finals),
        corrections=tuple(stream.fixes),
    ).automatic
    assert delivery is not None
    # next depends on clarity. An unchanged returned premise still excludes
    # the dependent in every language even though its own vote was accept.
    expected = "retain" if "clarity" in changed else "exclude"
    assert delivery.locations["next"]["action"] == expected
    assert delivery.locations["clarity"]["action"] == expected


def _first(changed: tuple[str, ...]) -> Stream:
    stream = Stream(offers())
    while len(stream.steps) < 11:
        _invoke(stream, changed)
    return stream


def test_only_a_deterministic_offer_returned_cannot_buy_an_empty_revision() -> None:
    from game_market_intel.research_reports.quality_pair import (
        experiment_replay,
        experiment_scoped_review,
    )

    stream = Stream(offers())
    while len(stream.steps) < 12:
        if not stream.request():
            stream.skip()
            continue
        task = candidate(stream, protocol=SCOPED_REVIEW)
        req = task.request
        value = simulated(stream, task, "mixed")
        if req.slot.purpose == "final_review":
            value = named(value)
        stream.accept(
            Observation(ordinal=req.slot.ordinal, pin=req.pin, body=task.decode(value))
        )
    legacy = candidate(stream, protocol=KEY_ORDER)
    assert legacy.request.allowed and not legacy.editable
    assert legacy.request.slot.language == "zh-CN"
    assert stream.first and stream.ruling
    with pytest.raises(experiment_scoped_review.NoReviewChange) as stop:
        candidate(stream, protocol=SCOPED_REVIEW)
    assert stop.value.reason == "no_editable_fields"
    assert stop.value.slot == legacy.request.slot
    with pytest.raises(ValueError, match="Cannot skip"):
        stream.skip()
    data = stream.inputs
    with pytest.raises(ValueError, match="Missing recheck"):
        experiment_replay.replay(
            data.canonical,
            data.spec,
            stream.first,
            data.baseline,
            data.spec.upstream,
            tuple(stream.finals),
            adjudication=stream.ruling,
        )


def test_no_empty_call_or_rebinding_of_the_frozen_prefix() -> None:
    # Here the proposal had editable fields but returned the original words.
    stream = _first(())
    assert candidate(stream, protocol=KEY_ORDER).request.targets
    with pytest.raises(ReviewRejection, match="No changed"):
        candidate(stream, protocol=SCOPED_REVIEW)
    stream = _first(("progress",))
    rows = stream.rows
    stream.rows = rows[::-1]
    with pytest.raises(ValueError):
        candidate(stream, protocol=SCOPED_REVIEW)
    stream.rows = rows
    old = stream.finals[0]
    first, *rest = old.review.decisions
    altered = first.model_copy(update={"explanation": "Substituted."})
    review = old.review.model_copy(update={"decisions": (altered, *rest)})
    stream.finals[0] = replace(old, review=review)
    with pytest.raises(ReviewRejection, match="Different final"):
        candidate(stream, protocol=SCOPED_REVIEW)


def test_recheck_citations_and_immutable_target_order() -> None:
    stream = _first(("progress",))
    task = candidate(stream, protocol=SCOPED_REVIEW)
    proposal = _wire(stream, task, ("progress",))
    votes = named(simulated(stream, task, "clean"))["decisions"]
    vote = next(v for v in votes if v["unit_id"] == "progress")
    with pytest.raises(ReviewRejection, match="field membership"):
        task.decode({"decisions": [vote]})
    del vote["fields"]["limitations"]
    with pytest.raises(ReviewRejection, match="Unbound citation"):
        task.decode({"decisions": [vote]})
    original = vote["checked"][0]["excerpt"]
    for check in vote["checked"]:
        del check["excerpt"]
    changed = replace(task, request=replace(task.request, pin="0" * 64))
    with pytest.raises(ReviewRejection, match="binding"):
        changed.decode({"decisions": [vote]})
    assert [c["role"] for c in vote["checked"]] == ["support", "contrary"]
    for error, rule in (
        ("sibling", "targets"),
        ("order", "references"),
        ("role", "citation"),
        ("blank", "citation"),
        ("different", "citation"),
        ("ambiguous", "citation"),
    ):
        bad = deepcopy(vote)
        cite = bad["checked"][0]
        if error == "sibling":
            bad["unit_id"] = "clarity"
        elif error == "order":
            bad["checked"].reverse()
        elif error == "role":
            cite["role"] = "contrary"
        elif error == "blank":
            cite["excerpt"] = " "
        elif error == "different":
            cite["excerpt"] = original[1:]
        else:
            cite["excerpt"] = next(
                c for c in original if c.strip() and original.count(c) > 1
            )
        parsed, failure = _validate(proposal, _message(encoded({"decisions": [bad]})))
        assert parsed is None
        assert failure and failure.code == rule


@pytest.mark.parametrize("bad", ["next", "version", "deterministic"])
def test_matching_revision_digest_alone_is_not_authority(bad: str) -> None:
    stream = _first(("progress",))
    rows = list(stream.rows)
    key = "next" if bad == "next" else "progress"
    index = next(i for i, r in enumerate(rows) if r.unit_id == key)
    row = rows[index]
    updates: dict[str, dict[str, object]] = {
        "next": {"credit": "Not in the repair."},
        "version": {"version": "f" * 64},
        "deterministic": {"deterministic": True},
    }
    rows[index] = row.model_copy(update=updates[bad])
    stream.rows = tuple(rows)
    recorded = stream.steps[-1]
    assert recorded
    stream.steps[-1] = replace(
        recorded, output_sha256=digest([r.model_dump(mode="json") for r in rows])
    )
    with pytest.raises(ReviewRejection, match="outside the authorized repair"):
        candidate(stream, protocol=SCOPED_REVIEW)


def test_single_changed_field_cannot_clear_a_frozen_failing_grade() -> None:
    stream = Stream(offers())
    while len(stream.steps) < 10:
        _invoke(stream, ())
    revision = candidate(stream, protocol=SCOPED_REVIEW)
    answer = simulated(stream, revision, "clean")
    item = next(v for v in answer["items"] if v["unit_id"] == "clarity")
    text = next(f for f in item["fields"] if f["field"] == "text")
    text["text"] += " Revised wording."
    stream.accept(
        Observation(ordinal=11, pin=revision.request.pin, body=revision.decode(answer))
    )
    task = candidate(stream, protocol=SCOPED_REVIEW)
    assert task.scope and task.scope.fields == (("text",),)
    original = task.scope.previous
    votes = named(simulated(stream, task, "clean"))["decisions"]
    proposed = next(v for v in votes if v["unit_id"] == "clarity")
    proposed["fields"] = {"text": proposed["fields"]["text"]}
    for check in proposed["checked"]:
        del check["excerpt"]
    body = task.decode({"decisions": [proposed]})
    old = next(v for v in original.decisions if v.unit_id == "clarity")
    new = next(
        v for v in Review.model_validate_json(body).decisions if v.unit_id == "clarity"
    )
    assert new.fields != old.fields
    assert any(f.field == "rationale" and f.meaning == "changed" for f in old.fields)
    for a, b in zip(old.fields, new.fields, strict=True):
        assert (a == b) == (a.field != "text")
    result = stream.accept(Observation(ordinal=12, pin=task.request.pin, body=body))
    assert result.decision == "returned" and old.checked == new.checked


def test_pinned_span_cannot_move_even_inside_the_same_source() -> None:
    stream = _first(("progress",))
    task = candidate(stream, protocol=SCOPED_REVIEW)
    scope = task.scope
    assert scope
    prior = scope.previous
    vote = next(v for v in prior.decisions if v.unit_id == "progress")
    first, *others = vote.checked
    source = task.request.packet["evidence"][first.evidence]["statement"]
    assert first.start == 0 and first.end == len(source)
    valid = named(simulated(stream, task, "clean"))
    answer = next(v for v in valid["decisions"] if v["unit_id"] == "progress")
    del answer["fields"]["limitations"]
    for cite in answer["checked"]:
        del cite["excerpt"]
    payload = {"decisions": [answer]}
    actual = Review.model_validate_json(task.decode(payload))
    bound = next(v for v in actual.decisions if v.unit_id == "progress")
    assert bound.checked == vote.checked
    moved = first.model_copy(update={"start": 1, "span_sha256": digest(source[1:])})
    assert source.count(source[1:]) == 1
    for change in (
        moved,
        first.model_copy(update={"span_sha256": digest("other")}),
        first.model_copy(update={"end": len(source) + 1}),
        first.model_copy(update={"role": "contrary"}),
        first.model_copy(update={"evidence": "another"}),
    ):
        changed = vote.model_copy(update={"checked": (change, *others)})
        altered = tuple(changed if v == vote else v for v in prior.decisions)
        forged = prior.model_copy(update={"decisions": altered})
        stale = replace(scope, previous=forged)
        with pytest.raises(ReviewRejection, match="Changed source review"):
            stale.bind_sources([deepcopy(answer)], scope.checked_spans())
        if change != moved:
            malformed = replace(stale, receipt=digest(forged.model_dump(mode="json")))
            with pytest.raises(ReviewRejection):
                malformed.bind_sources([deepcopy(answer)], scope.checked_spans())
    forged_delta = actual.model_copy(
        update={"decisions": (bound.model_copy(update={"checked": (moved, *others)}),)}
    )
    with pytest.raises(ReviewRejection, match="changed a pinned span"):
        scope.merge(task.request, forged_delta)


def test_span_input_must_match_and_lost_support_returns_the_claim() -> None:
    stream = _first(("clarity", "progress"))
    task = candidate(stream, protocol=SCOPED_REVIEW)
    wire = task.packet.wire
    material = json.loads(wire["input"])
    assert "If support is lost" in wire["instructions"]
    assert task.scope
    votes = named(simulated(stream, task, "clean"))["decisions"]
    edits = [v for v in votes if v["unit_id"] in task.scope.selected.targets]
    for vote in edits:
        del vote["fields"]["limitations"]
        for cite in vote["checked"]:
            del cite["excerpt"]
    answer: Row = {"decisions": edits}
    for fault in ("duplicate", "order", "other_span", "excerpt", "role", "offset"):
        altered = deepcopy(material)
        targets = altered["checked_spans"]
        left, right = (t["checks"] for t in targets)
        if fault == "duplicate":
            left[1] = left[0]
        elif fault == "order":
            targets.reverse()
        elif fault == "other_span":
            left[0] = right[0]
        elif fault == "excerpt":
            left[0]["excerpt"] = "Not a verified statement."
        elif fault == "role":
            left[1]["role"] = "support"
        else:
            left[0]["start"] = True
        packet = replace(task.packet, wire=wire | {"input": encoded(altered)})
        with pytest.raises(ReviewRejection, match="supplied review spans"):
            replace(task, packet=packet).decode(answer)

    duplicated = deepcopy(answer)
    refs = duplicated["decisions"][0]["checked"]
    refs[1] = refs[0]
    with pytest.raises(ReviewRejection, match="citation order"):
        task.decode(duplicated)
    edits[0].update(action="unsupported", explanation="Lost evidence support.")
    body = task.decode(answer)
    result = stream.accept(Observation(ordinal=12, pin=task.request.pin, body=body))
    assert result.decision == "returned"
    delivery = finish(
        stream.inputs.canonical,
        stream.shared,
        tuple(stream.finals),
        corrections=tuple(stream.fixes),
    ).automatic
    assert delivery
    assert delivery.locations["clarity"]["action"] == "exclude"
    assert delivery.locations["next"]["action"] == "exclude"
