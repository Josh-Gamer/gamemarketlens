"""An expanded final must conserve coverage, source bindings and old billing."""

import json

import pytest

from game_market_intel.research_reports.automatic_model_recovery import (
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.quality_pair import (
    hollow_final_manifest as study,
)
from game_market_intel.research_reports.quality_pair import (
    hollow_knight_manifest as old,
)
from game_market_intel.research_reports.quality_pair.content import Row, edition
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.edition_review import review
from game_market_intel.research_reports.quality_pair.graph import Node
from game_market_intel.services.paired_report_study import answer_text


def test_new_language_final_defaults_and_old_incomplete_identity() -> None:
    assert [n.language for n in study.NODES] == ["en", "zh-CN", "zh-TW"]
    old_finals = old.NODES[-3:]
    assert {n.operation for n in study.NODES}.isdisjoint(
        n.operation for n in old_finals
    )
    for n, prior in zip(study.NODES, old_finals, strict=True):
        default = Node(n.ordinal, n.arm, n.role, n.language, None, None)
        assert n.output_cap == default.output_cap == 16_384
        assert n.reserve == default.reserve == 242_788_000
        assert prior.output_cap == 8192 and prior.reserve == 236_644_000
    assert sum(n.reserve for n in study.NODES) == study.MAXIMUM_NANO_USD == 728_364_000


@pytest.mark.parametrize(
    "defect",
    [
        "",
        "missing",
        "extra",
        "wrong_source",
        "empty",
        "wrong_digest",
        "unoffered_duplicate",
    ],
)
def test_all_decisions_and_each_evidence_binding(defect: str) -> None:
    rows: list[Row] = [
        dict(
            unit_id=f"claim-{i}",
            classification="observation",
            section="strengths",
            draft=f"Individual comment {i}",
            support=[f"fact-{i}"],
            contrary=[],
        )
        for i in range(38)
    ]
    canonical = {r["unit_id"]: r for r in rows}
    query = edition(
        subject="fixture", units=rows, evidence={r["support"][0]: {} for r in rows}
    )
    old_flow = review(57, query, canonical, "English")
    original = next(old_flow).packet
    old_flow.close()
    flow = review(
        60,
        query,
        canonical,
        "English",
        language_final_review=True,
        predecessor_hash=original.fingerprint,
    )
    packet = next(flow).packet
    assert packet.wire["input"] == original.wire["input"]
    assert packet.fingerprint != original.fingerprint
    votes: Row = {
        r["unit_id"]: dict(a="accept", r="supported", x="Attributed.", e=r["support"])
        for r in rows
    }
    digest = json.loads(packet.wire["input"])["edition_sha256"]
    if defect == "missing":
        del votes["claim-37"]
    elif defect == "extra":
        votes["foreign"] = votes["claim-0"]
    elif defect == "wrong_source":
        votes["claim-2"]["e"] = ["fact-3"]
    elif defect == "empty":
        votes["claim-2"]["e"] = []
    elif defect == "wrong_digest":
        digest = "f" * 64
    elif defect == "unoffered_duplicate":
        votes["claim-2"].update(a="omit", r="duplicate", d="claim-3")
    answer = Answer(
        packet.fingerprint, "resp_offline", dict(edition_sha256=digest, decisions=votes)
    )
    if defect:
        with pytest.raises(ValueError):
            flow.send(answer)
    else:
        with pytest.raises(StopIteration) as done:
            flow.send(answer)
        checked, errors = done.value.value
        assert not errors and checked.keys() == canonical.keys()
        assert all(
            checked[k]["evidence_ids"] == r["support"]
            and checked[k]["duplicate_of"] is None
            for k, r in canonical.items()
        )


def test_duplicate_json_keys_rejected_before_final_validation() -> None:
    with pytest.raises(ResponseLookupInvalid):
        answer_text(
            dict(
                status="completed",
                output=[
                    dict(
                        type="message",
                        status="completed",
                        content=[
                            dict(
                                type="output_text",
                                text='{"decisions":{"claim-A":{},"claim-A":{}}}',
                            )
                        ],
                    )
                ],
            )
        )
