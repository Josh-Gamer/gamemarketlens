"""Frozen synthetic evidence, including disputes with unchanged ballot scores."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import cast
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_review_decision import (
    Conclusion,
)
from game_market_intel.research_reports.quality_pair.experiment_review_evidence import (
    Claim,
    EvidenceSet,
    Objection,
    Observation,
    SourceReading,
)
from game_market_intel.research_reports.quality_pair.experiment_review_sources import (
    _check_group,
    locate,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case

REPORT = Claim(
    unit=1,
    side="candidate",
    rubric=6,
    claim=digest("local lift"),
    subject=digest("first title"),
    scope=digest("local trial"),
    locations=(digest("table"),),
)
SIBLING = REPORT.model_copy(
    update={"claim": digest("cost"), "rubric": 7, "locations": (digest("cost row"),)}
)
OTHER = Claim(
    unit=4,
    side="control",
    rubric=6,
    claim=digest("second title lift"),
    scope=REPORT.scope,
    subject=digest("second title"),
    locations=(digest("second table"),),
)


def support(claim: Claim) -> Observation:
    return Observation(
        location=claim.locations[0],
        subject=claim.subject,
        claim=claim.claim,
        scope=claim.scope,
        origin=digest(["original", claim.claim]),
        upstream=digest(["study", claim.claim]),
        direction="support",
    )


BASE = support(REPORT)
COPY = BASE.model_copy(update={"location": digest("translated later")})
REPEAT = COPY.model_copy(update={"origin": digest("other trial")})
COUNTER = BASE.model_copy(
    update={
        "location": digest("appendix"),
        "origin": digest("contrary record"),
        "upstream": digest("contrary record"),
        "direction": "oppose",
    }
)
CORRECTION = BASE.model_copy(
    update={
        "location": digest("reconciliation"),
        "origin": digest("separate record"),
        "upstream": digest("separate record"),
        "rebuts": (COUNTER.location,),
    }
)


def evidence(
    claim: Claim,
    *observations: Observation,
    objections: tuple[Objection, ...] = (),
) -> EvidenceSet:
    return EvidenceSet(
        claims=(claim, SIBLING, OTHER),
        observations=(*observations, support(SIBLING), support(OTHER)),
        conclusions=(
            Conclusion(key=digest("expand"), game=0, depends=(claim.claim,)),
            Conclusion(key=digest("cost"), game=0, depends=(SIBLING.claim,)),
            Conclusion(key=digest("other"), game=1, depends=(OTHER.claim,)),
        ),
        objections=objections,
    )


def test_corroboration_follows_cited_original_observations() -> None:
    combined = REPORT.model_copy(
        update={
            "locations": (BASE.location, COPY.location),
            "requirement": "independent",
        }
    )
    repeated = evidence(combined, BASE, COPY)
    verdict = repeated.derive()
    assert verdict.resolve() == {
        digest("expand"): "restricted",
        digest("cost"): "clear",
        digest("other"): "clear",
    }
    assert len(set(verdict.findings[0].observations)) == 1
    spare = REPEAT.model_copy(update={"location": digest("unused trial")})
    assert evidence(combined, BASE, COPY, spare).derive() == verdict
    recognized = combined.model_copy(update={"assessment": "oppose"})
    defect = evidence(recognized, BASE, COPY).derive().findings[0]
    assert (defect.resolution, defect.status()) == ("report-defect", "clear")
    unchanged = evidence(recognized, BASE, COPY, spare).derive().findings[0]
    assert unchanged.status() == "clear"
    uncertain = combined.model_copy(update={"assessment": "uncertain"})
    held = evidence(uncertain, BASE, REPEAT).derive().findings[0]
    assert held.status() == "unresolved"
    unattributed = REPEAT.model_copy(update={"upstream": None})
    unknown = evidence(combined, BASE, unattributed).derive()
    assert unknown.findings[0].status() == "unresolved"
    trial = BASE.model_copy(update={"upstream": digest("study A")})
    repeat = REPEAT.model_copy(update={"upstream": digest("study B")})
    valid = evidence(combined, trial, repeat).derive()
    assert valid.findings[0].status() == "clear"
    listed = combined.model_copy(update={"requirement": "cited"})
    assert evidence(listed, BASE, COPY).derive().findings[0].status() == "clear"
    missing = COPY.model_copy(update={"origin": None, "direction": "unknown"})
    partial = evidence(combined, BASE, missing).derive()
    assert partial.findings[0].status() == "unresolved"
    moved = REPEAT.model_copy(update={"scope": digest("another market")})
    assert evidence(combined, BASE, moved).derive().findings[0].status() == "unresolved"


@pytest.mark.parametrize(
    ("reference", "upstream", "expected"),
    (
        ("mirror", "survey A", "restricted"),
        ("translation", "survey A", "restricted"),
        ("syndication", "survey A", "restricted"),
        ("separate", None, "unresolved"),
        ("separate", "survey B", "clear"),
    ),
)
def test_source_lineage_not_url_count(
    reference: str, upstream: str | None, expected: str
) -> None:
    # Different links and publishers can all report the same survey.
    providers = {"first": "a", "mirror": "a", "syndication": "b", "separate": "c"}
    sources = [
        {"stream": "igdb", "source_id": key, "provider_source_id": value}
        for key, value in providers.items()
    ]
    rows = {
        key: {"stream": "igdb", "url": f"https://example.org/{key}", "source_id": key}
        for key in providers
    }
    rows["mirror"].update(statement="same", locator="index", retrieved_at="prior")
    rows["translation"] = {
        **rows["mirror"],
        "original_fact_id": "mirror",
        "original_sha256": digest("edition"),
        "source_url": rows["mirror"]["url"],
    }
    rows["profile"] = {
        "original_fact_id": "profile-summary",
        "subject_id": "other",
        "source_id": "local",
    }
    inputs = SimpleNamespace(
        spec=SimpleNamespace(original_sha256=digest("edition")),
        canonical=json.dumps({"report": {"source_records": sources}}).encode(),
        packet={"evidence": rows},
    )
    case = cast(Case, SimpleNamespace(key=REPORT.subject, inputs=inputs))

    def observation(key: str, study: str | None) -> Observation:
        place, source = locate(case, REPORT, "en", 0, 0, key)
        return BASE.model_copy(
            update={
                "location": place,
                "origin": source,
                "upstream": digest(study) if study else None,
            }
        )

    a, b = observation("first", "survey A"), observation(reference, upstream)
    assert observation("profile", None).origin not in (a.origin, b.origin)
    assert (a.origin == b.origin) == (reference in ("mirror", "translation"))
    claim = REPORT.model_copy(
        update={"locations": (a.location, b.location), "requirement": "independent"}
    )
    record = evidence(claim, a, b)
    verdict = record.derive()
    record.verify(verdict, expected=record.commitment)
    assert verdict.resolve()[digest("expand")] == expected
    if reference == "syndication":
        # Same incorrect rule on both reads passes an integrity comparison.
        # Only the separately specified disposition catches the common error.
        with patch(f"{EvidenceSet.__module__}._resolve", return_value="unchallenged"):
            wrong = record.derive()
            record.verify(wrong, expected=record.commitment)
            assert wrong.resolve()[digest("expand")] == "clear" != expected


def test_confirmed_defect_remains_scoreable_but_joint_mistake_does_not() -> None:
    observed = COUNTER.model_copy(update={"location": BASE.location})
    correct = REPORT.model_copy(update={"assessment": "oppose"})
    defect = evidence(correct, observed).derive().findings[0]
    assert (defect.resolution, defect.status()) == ("report-defect", "clear")
    for claim, source in ((REPORT, observed), (correct, BASE)):
        error = evidence(claim, source).derive().findings[0]
        assert (error.resolution, error.status()) == ("misreading", "restricted")
    conflict = evidence(REPORT, BASE, COUNTER).derive().findings[0]
    assert (conflict.resolution, conflict.status()) == ("insufficient", "unresolved")
    outside = COUNTER.model_copy(update={"scope": digest("older trial")})
    assert evidence(REPORT, BASE, outside).derive() == evidence(REPORT, BASE).derive()


def challenged(reply: Observation | None) -> EvidenceSet:
    issue = Objection(
        target=REPORT.key,
        locations=(COUNTER.location,),
        rebuttal=(reply.location,) if reply else (),
    )
    rows = (BASE, COUNTER, reply) if reply else (BASE, COUNTER)
    return evidence(REPORT, *rows, objections=(issue,))


def test_only_a_bound_independent_correction_resolves_an_objection() -> None:
    valid = challenged(CORRECTION)
    scope = valid.derive()
    assert valid.rebuttals()[REPORT.claim] == "valid"
    assert scope.findings[0].resolution == "refuted"
    assert scope.findings[0].status() == "clear"
    cases: tuple[tuple[Observation | None, str], ...] = (
        (None, "none"),
        (CORRECTION.model_copy(update={"origin": BASE.origin}), "invalid"),
        (CORRECTION.model_copy(update={"origin": COUNTER.origin}), "invalid"),
        (CORRECTION.model_copy(update={"origin": BASE.upstream}), "invalid"),
        (CORRECTION.model_copy(update={"upstream": BASE.upstream}), "invalid"),
        (CORRECTION.model_copy(update={"upstream": COUNTER.upstream}), "invalid"),
        (CORRECTION.model_copy(update={"upstream": None}), "insufficient"),
        (CORRECTION.model_copy(update={"scope": digest("other")}), "invalid"),
        (CORRECTION.model_copy(update={"direction": "oppose"}), "invalid"),
        (CORRECTION.model_copy(update={"rebuts": ()}), "invalid"),
        (CORRECTION.model_copy(update={"direction": "unknown"}), "insufficient"),
    )
    for reply, expected in cases:
        case = challenged(reply)
        assert case.rebuttals()[REPORT.claim] == expected
        assert case.derive().findings[0].status() == "unresolved"


@pytest.mark.parametrize("origin", (COUNTER.origin, digest("separate objection")))
def test_distinct_counterexamples_need_distinct_corrections(origin: str) -> None:
    more = COUNTER.model_copy(update={"origin": origin, "location": digest("new row")})
    primary = challenged(CORRECTION).objections[0]
    both = primary.model_copy(update={"locations": (COUNTER.location, more.location)})
    for issue, result in ((primary, "valid"), (both, "insufficient")):
        conflict = evidence(
            REPORT, BASE, COUNTER, more, CORRECTION, objections=(issue,)
        )
        assert conflict.derive().findings[0].status() == "unresolved"
        assert conflict.rebuttals()[REPORT.claim] == result


def test_objection_identity_and_source_integrity() -> None:
    wrong = CORRECTION.model_copy(update={"rebuts": (digest("wrong"),)})
    with pytest.raises(ValueError, match="Different challenged observation"):
        challenged(wrong).derive()
    for mismatch in ({"subject": OTHER.subject}, {"claim": SIBLING.claim}):
        with pytest.raises(ValueError, match="Different evidence binding"):
            challenged(CORRECTION.model_copy(update=mismatch)).derive()
    with pytest.raises(ValueError, match="Repeated source location"):
        evidence(REPORT, BASE, BASE).derive()
    with pytest.raises(ValueError, match="Missing observation"):
        evidence(REPORT, BASE.model_copy(update={"origin": None})).derive()
    with pytest.raises(ValueError, match="Different evidence binding"):
        evidence(REPORT, COPY).derive()
    held = challenged(None)
    for field in ({"unit": 2}, {"side": "control"}, {"rubric": 5}):
        misplaced = REPORT.model_copy(update=field)
        with pytest.raises(ValueError, match="repeated objection target"):
            evidence(misplaced, BASE, COUNTER, objections=held.objections).derive()
    with pytest.raises(ValidationError):
        Claim.model_validate({**REPORT.model_dump(), "resolution": "refuted"})


def test_distinct_corrections_are_checked_against_source_measurements() -> None:
    def reading(row: Observation, value: int) -> SourceReading:
        assert row.origin
        return SourceReading(
            original=row.origin,
            subject=row.subject,
            location=row.location,
            scope=row.scope,
            actual=value,
            minimum=5,
            claim=row.claim,
            corrects=row.rebuts,
        )

    objection, correction = reading(COUNTER, 4), reading(CORRECTION, 5)
    case = challenged(CORRECTION)
    with pytest.raises(ValueError, match="Missing source reading"):
        case.verify_register()
    source = case.model_copy(update={"readings": (objection, correction)})
    source.verify_register()
    for edit in (
        {"actual": 4},
        {"original": COUNTER.origin},
        {"scope": SIBLING.claim},
        {"minimum": 4},
        {"corrects": (COPY.location,)},
    ):
        other = correction.model_copy(update=edit)
        forged = source.model_copy(update={"readings": (objection, other)})
        assert forged.derive() == source.derive()
        with pytest.raises(ValueError, match="Different source reading"):
            forged.verify_register()


def test_equivalent_projection_is_checked_per_person() -> None:
    assert BASE.origin and REPEAT.origin
    alias = COPY.model_copy(update={"equivalent_to": BASE.location})
    index = {BASE.location: BASE, alias.location: alias}
    locations = {k: BASE.origin for k in index}
    _check_group(index, REPORT, locations, {BASE.location})
    _check_group(index, REPORT, locations, {alias.location})
    for invalid in (COPY, REPEAT, alias.model_copy(update={"direction": "oppose"})):
        wrong = {**index, alias.location: invalid}
        with pytest.raises(ValueError, match="Different source or cited occurrence"):
            _check_group(wrong, REPORT, locations, {alias.location})
    both = REPORT.model_copy(update={"locations": (BASE.location, REPEAT.location)})
    distinct = {BASE.location: BASE, REPEAT.location: REPEAT}
    observed = {BASE.location: BASE.origin, REPEAT.location: REPEAT.origin}
    for one in observed:
        with pytest.raises(ValueError, match="Different source or cited occurrence"):
            _check_group(distinct, both, observed, {one})
    _check_group(distinct, both, observed, set(observed))


def test_readback_rejects_relabelled_or_omitted_objection() -> None:
    source = challenged(None)
    pin = source.commitment
    original = source.derive()
    reread = EvidenceSet.model_validate_json(source.model_dump_json())
    reread.verify(original, expected=pin)
    first, *rest = original.findings
    free = first.model_copy(update={"resolution": "refuted"})
    changed = original.model_copy(update={"findings": (free, *rest)})
    assert changed.resolve()[digest("expand")] == "clear"
    with pytest.raises(ValueError, match="Different reconstructed review scope"):
        reread.verify(changed, expected=pin)
    with pytest.raises(ValueError, match="Different reconstructed review scope"):
        reread.verify(challenged(CORRECTION).derive(), expected=pin)
    clean = evidence(REPORT, BASE)
    with pytest.raises(ValueError, match="Different frozen evidence"):
        clean.verify(clean.derive(), expected=pin)
