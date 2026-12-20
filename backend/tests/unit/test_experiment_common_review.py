"""Offline only. No model, desktop window, database, provider, or real archive."""

import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Relation
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_input import reconstruct
from game_market_intel.research_reports.quality_pair.material import material
from tools import experiment_common_review as common
from tools.experiment_custodian import ask, decide, project

if TYPE_CHECKING:
    from test_experiment_input import replies
else:
    from tests.unit.test_experiment_input import replies


def test_cited_and_structured_independent_decisions() -> None:
    data = reconstruct(material(), replies())
    packet = data.packet
    deadline = data.now + timedelta(hours=1)
    license = digest("controlled fixture")
    uses = tuple(
        EvidenceUse.model_validate(
            {
                "key": k,
                "record": digest(v),
                "license_sha256": license,
                "control": frozenset({"review", "display", "export", "retain"}),
                "candidate": frozenset({"review", "display", "export", "retain"}),
                "valid_until": deadline + timedelta(seconds=1),
                "revoked": False,
            }
        )
        for k, v in packet["evidence"].items()
    )
    auth = common.Authority(
        digest("current controlled ticket"),
        digest("leased"),
        digest("unmodified position"),
        packet["edition_sha256"],
        common.evidence_key_rows(uses),
        data.now + timedelta(seconds=55),
    )
    proofs = common.Outline.capture(data, evidence=uses)
    assert all(x.uncertain and not x.premises for x in proofs.claims)
    current = Mock(return_value=auth)
    seen: list[common.Question] = []

    def local(q: common.Question) -> common.Decision:
        view = project(q, lambda _: "cleared")
        assert view.statement.startswith("cleared")
        assert not any("http" in x for x in view.evidence)
        seen.append(q)
        return decide(q, common_role(q.unit["classification"]), ())

    def run(
        outline: common.Outline,
        *,
        rights: tuple[EvidenceUse, ...] = uses,
        advisory: bool = False,
    ) -> common.Verified:
        return common.verify(
            data,
            outline,
            rights,
            authority=auth,
            clock=lambda: data.now,
            deadline=deadline,
            current=current,
            custodian=local,
            assistance=advice,
            clearance=lambda _: license if advisory else None,
        )

    advice = Mock(side_effect=AssertionError)
    receipt = run(proofs)
    assert receipt.assisted == 0 and receipt.personal > 0
    assert receipt.personal == len(seen)
    for block in ("not-cleared", "0" * 64):
        common.verify(
            data,
            proofs,
            uses,
            authority=auth,
            clock=lambda: data.now,
            deadline=deadline,
            current=current,
            custodian=local,
            assistance=advice,
            clearance=Mock(return_value=block),
        )
    advice.assert_not_called()
    for changes in (
        {"license_sha256": "0" * 64},
        {"revoked": True},
        {"valid_until": deadline},
    ):
        stale = (uses[0].model_copy(update=changes), *uses[1:])
        pin = replace(auth, rights=common.evidence_key_rows(stale))
        with pytest.raises((ValueError, PermissionError)):
            common.verify(
                data,
                common.Outline.capture(data, evidence=stale),
                stale,
                authority=pin,
                clock=lambda: data.now,
                deadline=deadline,
                current=lambda: pin,
                custodian=Mock(side_effect=AssertionError),
            )
    first = seen[0]
    with pytest.raises(PermissionError):
        project(first, lambda _: None)
    with pytest.raises(PermissionError):
        project(first, lambda _: "unapproved@example.invalid")
    with pytest.raises(ValueError):
        decide(first, "action", ())
    with pytest.raises(ValueError):
        decide(first, "interpretation", (-1,))
    graph = data.compile(receipt.links)
    proposals = common.Outline.capture(data, receipt.links, evidence=uses)
    assert common.Outline.model_validate_json(proposals.model_dump_json()) == proposals
    assert not any(x.uncertain for x in proposals.claims)
    assert run(proposals).links == receipt.links
    assert "cleared" not in repr(receipt) and "cleared" not in repr(first)
    assert len(graph.claims) >= 3
    a, b, c, *tail = receipt.links
    levels = (
        a,
        b.model_copy(update={"depends_on": (a.unit_id,)}),
        c.model_copy(update={"depends_on": (b.unit_id,)}),
        *tail,
    )
    assert replace(receipt, links=levels).key != receipt.key
    structured = common.Outline.capture(data, levels, evidence=uses)
    assert structured.claims[2].premises[0].statement == structured.claims[1].statement
    # Proposed edges cannot override an independent literal or reviewed finding.
    assert run(structured).links == receipt.links
    assert data.compile(levels).affected(claims=frozenset({a.unit_id})) >= {
        a.unit_id,
        b.unit_id,
        c.unit_id,
    }
    for dest in (c.unit_id, "missing-reference"):
        bad = (a.model_copy(update={"depends_on": (dest,)}), *levels[1:])
        with pytest.raises(ValueError):
            common.Outline.capture(data, bad, evidence=uses)
    one, *others = structured.claims
    for patch in (
        {"unit_id": b.unit_id},
        {"evidence": ("wrong-key",)},
        {"statement": digest("changed")},
        {"direct": (a.unit_id,)},
        {"premises": structured.claims[2].premises},
    ):
        changed = (one.model_copy(update=patch), *others)
        with pytest.raises(ValueError):
            run(structured.model_copy(update={"claims": changed}))
    for subset in (
        uses[:-1],
        (uses[0].model_copy(update={"revoked": True}), *uses[1:]),
    ):
        with pytest.raises(PermissionError):
            run(proofs, rights=subset)
    current.return_value = replace(auth, lease=digest("new lease"))
    with pytest.raises(PermissionError):
        run(proofs)
    current.return_value = auth
    advice.side_effect = lambda key: common.Advice(
        key,
        graph.index[next(x.unit["unit_id"] for x in seen if x.key == key)].link,
        digest("basis"),
        digest("alternative"),
        digest("uncertainty"),
        license,
    )
    with pytest.raises(PermissionError, match="clearance"):
        common.verify(
            data,
            proofs,
            uses,
            authority=auth,
            clock=lambda: data.now,
            deadline=deadline,
            current=current,
            custodian=Mock(side_effect=AssertionError),
            assistance=advice,
            clearance=Mock(side_effect=[license, None]),
        )
    advised = run(proofs, advisory=True)
    assert advised.assisted == receipt.personal == advised.personal
    assert advised.links == receipt.links and advised.audit != receipt.audit
    with pytest.raises(PermissionError):
        common.verify(
            data,
            proofs,
            uses,
            authority=auth,
            clock=lambda: data.now,
            deadline=deadline,
            current=current,
            custodian=lambda _: None,
            assistance=advice,
            clearance=lambda _: license,
        )
    with pytest.raises(PermissionError):
        common.verify(
            data,
            proofs,
            uses,
            authority=auth,
            clock=lambda: auth.until,
            deadline=deadline,
            current=current,
            custodian=local,
        )


def common_role(kind: str) -> Relation:
    if kind == "quotation":
        return "testimony"
    if kind == "observation":
        return "observation"
    return "interpretation"


def test_sharing_a_literal_is_not_a_dependency() -> None:
    records = {"f": {"statement": "Same fact", "kind": "metadata"}}
    links = []
    for uid in ("left", "right"):
        row = dict(
            unit_id=uid,
            classification="observation",
            support=["f"],
            contrary=[],
            draft="Same fact",
        )
        link = common._literal(row, records)
        assert link and not link.depends_on
        links.append(link)
        assert common._literal({**row, "draft": "Different fact"}, records) is None
        assert common._literal({**row, "contrary": ["other"]}, records) is None
    assert links[0].unit_id != links[1].unit_id


def test_expired_during_window_creation_never_shows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tk = MagicMock()
    window = tk.Tk.return_value
    window.winfo_screenheight.return_value = 900
    window.winfo_screenwidth.return_value = 1400
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setattr(
        "tools.experiment_custodian.monotonic", Mock(side_effect=[1.0, 1.0, 50.0])
    )
    question = common.Question(
        digest("limited"),
        {
            "unit_id": "one",
            "draft": "One",
            "classification": "observation",
            "support": ["f"],
        },
        (),
        ({"statement": "One"},),
        Mock(),
        datetime.now(UTC) + timedelta(seconds=30),
        None,
    )
    assert ask(question, lambda value: value) is None
    window.deiconify.assert_not_called()
    window.mainloop.assert_not_called()
    window.destroy.assert_called_once_with()
