"""Offline only. No model, desktop window, database, provider, or real archive."""

import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast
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
from tools.experiment_custodian import (
    DisplayDenied,
    LocalLimits,
    LocalScope,
    ask,
    decide,
    project,
    screen_key,
)

if TYPE_CHECKING:
    from test_experiment_input import replies
else:
    from tests.unit.test_experiment_input import replies


def _authorized(
    q: common.Question, control: Mock, limits: LocalLimits = LocalLimits()
) -> LocalScope:
    pin = screen_key(q, limits)
    approved = control.return_value
    return LocalScope(approved, q.key, pin, lambda: (control(), pin), limits)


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
        safe = replace(
            q,
            unit={"draft": "cleared"},
            candidates=tuple({"draft": "cleared"} for _ in q.candidates),
            evidence=tuple({"statement": "cleared"} for _ in q.evidence),
            until=datetime.now(UTC) + timedelta(seconds=30),
        )
        grant = _authorized(safe, Mock(return_value=license))
        view = project(safe, str, scope=grant)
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
    assert [q.progress for q in seen] == [
        (i + 1, receipt.personal) for i in range(receipt.personal)
    ]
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


def test_scoped_local_projection_is_exact_and_revocable() -> None:
    text = "word " * 192
    assert len(text) == 960
    control = Mock(return_value=digest("independent review"))
    q = common.Question(
        digest("one question"),
        {"draft": text[:480]},
        ({"draft": text},),
        ({"statement": text},),
        Mock(),
        datetime.now(UTC) + timedelta(seconds=30),
        None,
    )

    def grant(question: common.Question) -> LocalScope:
        return _authorized(question, control)

    def clear(v: str) -> str:
        return v

    with pytest.raises(PermissionError, match="Missing"):
        project(q, clear)
    narrow = LocalLimits(material=480)
    with pytest.raises(DisplayDenied) as err:
        project(
            q,
            clear,
            scope=_authorized(q, control, narrow),
        )
    assert len(err.value.findings) == 2
    assert {f.field for f in err.value.findings} == {"candidate", "evidence"}
    assert {f.rule for f in err.value.findings} == {"D01"}
    assert text not in repr(err.value.findings)
    approved = grant(q)
    view = project(q, clear, scope=approved)
    assert view.candidates == view.evidence == (text,)
    assert len(view.statement) == 480
    for change in (
        replace(q, key=digest("other")),
        replace(q, candidates=()),
        replace(q, evidence=({"statement": "changed"},)),
    ):
        with pytest.raises(PermissionError):
            project(change, clear, scope=approved)
    for bad, rule in [(text * 4 + "x", "D01"), (text[:930] + "@example", "D12")]:
        unsafe = replace(q, candidates=({"draft": bad},))
        with pytest.raises(DisplayDenied) as denied:
            project(unsafe, clear, scope=grant(unsafe))
        assert [f.rule for f in denied.value.findings] == [rule]
    with pytest.raises(DisplayDenied) as denied:
        project(q, lambda _: None, scope=approved)
    assert [f.rule for f in denied.value.findings] == ["D13"] * 3
    control.side_effect = [approved.approval, digest("revoked")]
    with pytest.raises(PermissionError):
        project(q, clear, scope=approved)


@pytest.mark.parametrize("sample", ["separate fixture", "another edition"])
def test_stricter_material_limit_is_bound_to_the_local_screen(sample: str) -> None:
    text = "文字🕒 " * 165
    assert len(text) == 660
    q = common.Question(
        digest(sample),
        {"draft": text},
        ({"draft": text},),
        ({"statement": text},),
        Mock(),
        datetime.now(UTC) + timedelta(seconds=30),
        None,
    )
    control = Mock(return_value=digest(["grant", sample]))

    def grant(q: common.Question, limits: LocalLimits) -> LocalScope:
        return _authorized(q, control, limits)

    def clear(value: str) -> str:
        return value

    assert LocalLimits().resolve(1) == (960, 960)
    for invalid in (0, -1, 3841, True, "500", None, 1.5):
        with pytest.raises(ValueError):
            LocalLimits(material=cast(int, invalid))
    limits = LocalLimits(scenario=800, batch=770, material=660)
    exact = grant(q, limits)
    assert project(q, clear, scope=exact).statement == text
    with pytest.raises(PermissionError):
        project(q, clear, scope=replace(exact, limits=LocalLimits()))
    with pytest.raises(PermissionError):
        raised = replace(exact, limits=LocalLimits(), screen=screen_key(q))
        project(q, clear, scope=raised)
    with pytest.raises(DisplayDenied):
        project(q, lambda v: v[:-1], scope=exact)
    expired = replace(q, until=datetime.now(UTC) - timedelta(seconds=1))
    with pytest.raises(PermissionError):
        project(expired, clear, scope=grant(expired, limits))
    for narrow in (
        replace(limits, batch=510),
        replace(limits, material=510),
        replace(limits, scenario=510),
    ):
        denied = grant(q, narrow)
        with pytest.raises(DisplayDenied) as first:
            project(q, clear, scope=denied)
        with pytest.raises(DisplayDenied) as formal:
            ask(q, clear, scope=denied)
        assert first.value.findings == formal.value.findings
        assert {f.limit for f in formal.value.findings} == {510}
        assert {f.length for f in formal.value.findings} == {"481-960"}
        assert {f.rule for f in formal.value.findings} == {"D01"}
        assert len(formal.value.findings) == 3


def test_controlled_tiers_across_adapters(monkeypatch: pytest.MonkeyPatch) -> None:
    tk = MagicMock()
    tk.Tk.return_value.winfo_screenheight.return_value = 900
    tk.Tk.return_value.winfo_screenwidth.return_value = 1400
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    auth = digest("verified context")
    current = Mock(return_value=auth)
    for size, tier in (
        (960, 960),
        (961, 1920),
        (1920, 1920),
        (1921, 3840),
        (3840, 3840),
    ):
        statement = ("材料 研究 O'Neil 🔍 " * 280)[:size]
        q = common.Question(
            digest(["review", size]),
            {"draft": statement, "classification": "observation", "support": ["f"]},
            (),
            ({"statement": "separate evidence"},),
            Mock(),
            datetime.now(UTC) + timedelta(seconds=30),
            None,
        )
        allowed = _authorized(q, current)
        legacy = replace(q, display=allowed)
        seen = Mock()
        guard = Mock(side_effect=lambda v: v)
        screen = project(q, guard, scope=allowed, audit=seen)
        assert screen.statement == statement and guard.call_count == 2
        assert project(legacy, str) == screen
        rows = seen.call_args.args[0]
        assert [(r.tier, r.limit) for r in rows] == [(tier, tier), (960, 960)]
        assert statement not in repr(rows)
        seen.reset_mock()
        ask(legacy, str, audit=seen)
        seen.assert_called_once_with(rows)
        assert tk.Tk.return_value.deiconify.called
        with pytest.raises(PermissionError, match="Conflicting"):
            project(legacy, str, scope=replace(allowed))

    for size, cap in ((3841, 3840), (1702, 1701), (998, 960)):
        value = ("资料 🔍 " * 999)[:size]
        entry = replace(q, unit={"draft": value})
        narrow = LocalLimits(permission=cap)
        grant = _authorized(entry, current, narrow)
        with pytest.raises(DisplayDenied) as refusal:
            project(entry, str, scope=grant)
        assert refusal.value.findings[0].rule == "D01"
        assert refusal.value.findings[0].limit == cap
        if size == 1702:
            exact = replace(q, unit={"draft": value[:-1]})
            audit = Mock()
            project(
                exact,
                str,
                scope=_authorized(exact, current, narrow),
                audit=audit,
            )
            assert audit.call_args.args[0][0].limit == cap
    for prefix in (statement[:960], statement[:1920], statement):
        for marker in (
            "@",
            "Bearer",
            "api key",
            "account_id",
            "review_id",
            "123456789",
            "www.",
            "\u2066",
        ):
            bad = replace(q, unit={"draft": prefix + " " + marker})
            with pytest.raises(DisplayDenied) as refusal:
                project(bad, str, scope=_authorized(bad, current))
            field = refusal.value.findings[0]
            assert field.rule == "D12" and field.tier == 960
    record = {"statement": statement + " ok", "kind": "metadata"}
    proof = dict(
        draft=record["statement"],
        classification="observation",
        support=["f"],
        unit_id="whole",
        contrary=[],
    )
    assert len(proof["draft"]) > 3840
    assert common._literal(proof, {"f": record}) is not None


@pytest.mark.parametrize(
    "outcome",
    [
        "before",
        "exact",
        "late",
        "shortened",
        "revoked",
        "during_cleanup",
        "stale",
        "expiry_in_check",
        "stop",
        "two_questions",
    ],
)
def test_draft_uses_the_earliest_usable_deadline(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    from tools.experiment_custodian import DraftProgress
    from tools.experiment_observation import Basis, ReviewWatch, Stopped

    second = 10**9
    base = 15_484_000_000_004
    tick = base
    revoked = False

    def eligible() -> None:
        if revoked:
            raise PermissionError

    def now() -> int:
        return tick

    watch = ReviewWatch.from_ns(
        Basis(*(c * 64 for c in "12345")),
        start_ns=base,
        deadline_ns=base + 900 * second,
        eligible=eligible,
        clock_ns=now,
    )
    monkeypatch.setattr("tools.experiment_custodian.monotonic_ns", now)
    step = DraftProgress(3, 5)
    # Grant first, then monitor first. No duplicate deduction of the 90s hold.
    assert step.available(base + 800 * second, watch) == 635 * second
    assert step.available(base + 910 * second, watch) == 735 * second
    if outcome not in ("stale", "two_questions"):
        watch.shorten_ns(base + 169 * second)
    tk = MagicMock()
    window = tk.Tk.return_value
    window.winfo_ismapped.return_value = False
    window.winfo_screenheight.return_value = 900
    window.winfo_screenwidth.return_value = 1400
    tk.Canvas.return_value.yview.return_value = (0, 1)
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    q = common.Question(
        digest("draft"),
        {
            "unit_id": "one",
            "draft": "Fact",
            "classification": "observation",
            "support": ["f"],
        },
        (),
        ({"statement": "Evidence"},),
        Mock(),
        datetime.now(UTC) + timedelta(seconds=910),
        None,
        progress=(step.index, step.count),
    )
    grant = _authorized(q, Mock(return_value=digest("grant")))

    def interact() -> None:
        nonlocal tick, revoked
        confirm = tk.ttk.Button.call_args.kwargs["command"]
        message = tk.StringVar.return_value.set.call_args.args[0]
        if outcome == "two_questions":
            # The first ten seconds spent on one question count against the next.
            if tick == base:
                assert "第 3/5 项" in message and "12:15" in message
                tick += 10 * second
            else:
                assert "第 4/5 项" in message and "12:05" in message
            confirm()
            return
        assert "第 3/5 项" in message
        if outcome == "stale":
            assert "12:15" in message

            # Expire exactly between the grant check and the final display check.
            def lose() -> None:
                nonlocal tick
                tick += 15 * second

            cast(Mock, q.check).side_effect = lose
            confirm()
            assert watch.restart_needed()
            window.quit.assert_not_called()
            return
        assert "00:04" in message
        if outcome == "stop":
            window.protocol.call_args.args[1]()
            window.quit.assert_called_once()
            return
        tick += 4 * second - 1
        beat = window.after.call_args.args[1]
        if outcome == "expiry_in_check":

            def delay() -> None:
                nonlocal tick
                tick += 1

            cast(Mock, q.check).side_effect = delay
            beat()
            window.quit.assert_called_once()
            return
        beat()
        assert "不足 1 秒" in tk.StringVar.return_value.set.call_args.args[0]
        if outcome == "shortened":
            watch.shorten_ns(base + 168 * second)
        if outcome == "revoked":
            revoked = True
            with pytest.raises(Stopped):
                confirm()
            window.report_callback_exception()
            return
        tick += {"exact": 1, "late": 2}.get(outcome, 0)
        confirm()
        if outcome == "during_cleanup":
            tick += 1

    window.mainloop.side_effect = interact
    result = ask(q, str, scope=grant, watch=watch)
    assert bool(result) == (outcome in ("before", "two_questions"))
    window.destroy.assert_called_once_with()
    if outcome == "two_questions":
        other = replace(q, key=digest("other item"), progress=(4, 5))
        assert screen_key(replace(other, progress=None)) == screen_key(other)
        with pytest.raises(PermissionError):
            ask(other, str, scope=grant, watch=watch)
        own = _authorized(other, Mock(return_value=digest("second grant")))
        assert ask(other, str, scope=own, watch=watch) is not None
        assert window.destroy.call_count == 2


def test_draft_progress_needs_a_valid_position_and_watch() -> None:
    from tools.experiment_custodian import DraftProgress

    for args in ((0, 5), (1, 0), (6, 5), (True, 1)):
        with pytest.raises(ValueError):
            DraftProgress(*args)
    with pytest.raises(PermissionError, match="independent"):
        ask(Mock(progress=(1, 5)), str)


def test_expired_during_window_creation_never_shows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Even UI startup consumes the original grant."""
    tk = MagicMock()
    window = tk.Tk.return_value
    window.winfo_screenheight.return_value = 900
    window.winfo_screenwidth.return_value = 1400
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setattr(
        "tools.experiment_custodian.monotonic_ns",
        Mock(side_effect=[10**9, 10**9, 50 * 10**9, 50 * 10**9]),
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
    pin = digest("grant")
    grant = _authorized(question, Mock(return_value=pin))
    assert ask(question, str, scope=grant) is None
    window.deiconify.assert_not_called()
    window.mainloop.assert_not_called()
    window.destroy.assert_called_once_with()
