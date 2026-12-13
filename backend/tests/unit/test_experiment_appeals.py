"""Independent appeals and custody, with no live input."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.quality_pair import claim_review
from game_market_intel.research_reports.quality_pair.claim_editions import Final
from game_market_intel.research_reports.quality_pair.claim_revision import (
    Followup,
    SecondLook,
    finish,
    inspect_content,
)
from game_market_intel.research_reports.quality_pair.experiment_intake import (
    Declaration,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
    FollowupRef,
    replay,
)

if TYPE_CHECKING:
    from test_claim_editions import ORIGINAL, RAW, ballot, change, paired, sample
else:
    from tests.unit.test_claim_editions import (
        ORIGINAL,
        RAW,
        ballot,
        change,
        paired,
        sample,
    )


def restore(item: FixedMaterial) -> FixedMaterial:
    declaration = Declaration.from_custody(item)
    data = item.model_dump_json().encode()
    return FixedMaterial.restore(data, declaration.material_sha256, declaration.spec)


def test_independent_appeals() -> None:
    packet, links, graph, shared, finals = sample()
    first = inspect_content(RAW, packet, links, shared)
    spec, base = paired(packet, graph, finals)
    en, cn, tw = finals
    offer = next(r.unit_id for r in cn.readings if "GOG" in r.credit)

    def challenge(f: Final, name: str) -> Final:
        return replace(f, review=change(f.review, name, action="unsupported"))

    for issue in ("progress", "clarity"):
        blocked = graph.affected(claims=frozenset({issue}))
        assert blocked.isdisjoint(graph.affected(claims=frozenset({offer})))
        if issue == "clarity":
            assert "next" in blocked
        disputed = (en, challenge(cn, offer), challenge(tw, issue))
        raw = finish(RAW, first, disputed)
        keys = tuple(k for k in first.retained if k in {issue, offer})
        ruling = SecondLook(
            raw.raw.proof_sha256,
            change(ballot(graph, packet, keys), issue, action="unsupported"),
        )
        outcome = finish(RAW, first, disputed, adjudication=ruling, corrections=(cn,))
        assert (
            outcome.automatic
            and outcome.automatic.locations[offer]["action"] == "retain"
        )
        result = replay(
            RAW,
            spec,
            first,
            base,
            spec.upstream,
            disputed,
            adjudication=ruling,
            corrections=(cn,),
        )
        assert result.delivery == outcome
        assert [i + 1 for i, s in enumerate(result.steps) if s] == [
            1,
            4,
            5,
            6,
            7,
            8,
            9,
            10,
            13,
            14,
        ]
        for language in outcome.automatic.readings:
            retained = {
                p.unit_id for section in language.sections for p in section.paragraphs
            }
            assert offer in retained and retained.isdisjoint(blocked)
        with pytest.raises(ValueError, match="Missing"):
            replay(RAW, spec, first, base, spec.upstream, disputed, adjudication=ruling)
        with pytest.raises(ValueError, match="authorized"):
            replay(
                RAW,
                spec,
                first,
                base,
                spec.upstream,
                disputed,
                adjudication=ruling,
                corrections=(cn, tw),
            )
        restored = restore(
            FixedMaterial(
                canonical=RAW, baseline=(base[0], base[1], base[2]), result=result
            )
        )
        assert restored.result.audit and restored.result.audit.ruling == ruling
        correction = SecondLook(raw.raw.proof_sha256, ballot(graph, packet, keys))
        later_spec = spec.model_copy(update={"study": uuid4(), "sample": uuid4()})
        corrected = replay(
            RAW,
            later_spec,
            first,
            base,
            spec.upstream,
            disputed,
            adjudication=correction,
            corrections=(cn, tw),
        )
        follow = restore(
            FixedMaterial(canonical=RAW, baseline=restored.baseline, result=corrected)
        )
        original = restored.model_dump_json().encode()
        repair = follow.model_dump_json().encode()
        link = FollowupRef(
            first=spec,
            later=later_spec,
            first_sha256=sha256(original).hexdigest(),
            later_sha256=sha256(repair).hexdigest(),
            trace_sha256=restored.result.delivery.trace_sha256,
        )
        restored, follow = FollowupRef.model_validate_json(
            link.model_dump_json()
        ).restore(original, repair)
        with pytest.raises(ValueError):
            link.restore(repair, original)
        with pytest.raises(ValueError):
            link.model_copy(update={"later": spec}).restore(original, original)
        with pytest.raises(ValueError):
            link.model_copy(update={"trace_sha256": "f" * 64}).restore(original, repair)
        prior, new = Followup(link.trace_sha256, follow.result.delivery).separate(
            restored.result.delivery
        )
        assert prior.state == "partial" and new.state == "complete"
        assert restored.result.delivery.first_visible == prior


def test_raw_final_survives_automatic_repair() -> None:
    packet, links, graph, shared, finals = sample()
    shared_pass = inspect_content(RAW, packet, links, shared)
    spec, base = paired(packet, graph, finals)
    en = finals[0]
    player = next(c.key for c in graph.claims if c.classification == "quotation")
    prose = {r.unit_id: r.draft for r in en.readings if not r.deterministic}
    prose[player] = "This player described 999 distinct choices."
    rows = claim_review.realize(
        ORIGINAL, graph, packet, "en", prose, shared_pass.retained
    )
    raw = Final("en", rows, ballot(graph, packet, shared_pass.retained, "en", rows))
    result = replay(
        RAW,
        spec,
        shared_pass,
        base,
        spec.upstream,
        (raw, *finals[1:]),
        corrections=(en,),
    )
    item = restore(
        FixedMaterial(
            canonical=RAW, baseline=(base[0], base[1], base[2]), result=result
        )
    )
    original = item.result.delivery.raw
    assert original.state == "partial" and original.issues[0].reason == "field_loss"
    assert item.result.delivery.automatic == item.result.delivery.first_visible
    visible = item.result.delivery.first_visible
    assert (
        visible
        and visible.state == "complete"
        and "999 distinct" not in str(visible.readings)
    )
    assert b"999 distinct" in item.model_dump_json().encode()
    trace = item.result.audit
    assert trace and trace.finals[0] == raw and trace.corrections == (en,)
    assert trace.finals[0].review.material_sha256 == raw.review.material_sha256
    edited = item.model_dump_json().encode().replace(b"999 distinct", b"998 distinct")
    with pytest.raises(ValueError):
        FixedMaterial.restore(edited, sha256(edited).hexdigest(), spec)
