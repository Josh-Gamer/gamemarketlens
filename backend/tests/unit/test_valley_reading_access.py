"""C's one report can be read only from its settled, still-authorized trial."""

from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.quality_pair import valley_review_manifest
from game_market_intel.services import cohort_study, valley_reading
from game_market_intel.services.paired_followup_study import PairedFollowupStudy

REPORT = "report-000000000001"


def test_owner_deadline_and_permissions_are_checked_on_cached_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from uuid import UUID

    owner = UUID(int=1)
    view = cohort_study.ValleyReadings(b"original", {}, {}, {}, {})
    service = PairedFollowupStudy(Mock(), Mock())
    reader = service.valley_reader
    reader.cached = view
    authorize = Mock()
    deadline = datetime.now(UTC) + timedelta(minutes=5)
    guard = Mock(return_value=deadline)
    permit = Mock(return_value=deadline)
    monkeypatch.setattr(reader, "authorize_read", guard)
    monkeypatch.setattr(reader, "_permit", permit)

    assert reader.read(owner, REPORT, authorize) is view
    guard.assert_called_once_with(owner, REPORT, authorize)
    permit.assert_not_called()
    guard.side_effect = ValueError("Original source use is unavailable.")
    with pytest.raises(ValueError, match="source use"):
        reader.read(owner, REPORT, authorize)
    assert guard.call_count == 2
    permit.assert_not_called()


def test_cold_reads_rebuild_only_after_durable_claim_and_share_the_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from uuid import UUID

    owner = UUID(int=1)
    view = cohort_study.ValleyReadings(b"original", {}, {}, {}, {})
    reader = PairedFollowupStudy(Mock(), Mock()).valley_reader
    deadline = datetime.now(UTC) + timedelta(minutes=5)
    permit = Mock(return_value=deadline)
    rebuild = Mock(return_value=view)
    monkeypatch.setattr(reader, "authorize_read", Mock(return_value=deadline))
    monkeypatch.setattr(reader, "_permit", permit)
    monkeypatch.setattr(reader, "_rebuild", rebuild)
    monkeypatch.setattr(valley_reading, "Timer", Mock())
    check = Mock()
    assert reader.read(owner, REPORT, check) is view
    assert reader.read(owner, REPORT, check) is view
    permit.assert_called_once_with(owner, "valley_rebuild", check)
    rebuild.assert_called_once_with(owner, REPORT, deadline, check)
    reader._forget()
    permit.side_effect = ValueError("Study reading unavailable or already claimed.")
    with pytest.raises(ValueError, match="already claimed"):
        reader.read(owner, REPORT, check)
    assert rebuild.call_count == 1


def test_scope_rejection_or_transient_error_cannot_evict_another_session_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from uuid import UUID

    owner = UUID(int=1)
    monkeypatch.setattr(
        valley_reading, "OWNER_SHA256", sha256(str(owner).encode()).hexdigest()
    )
    scoped = Mock()
    factory = Mock(return_value=nullcontext(SimpleNamespace(paired_followup=scoped)))
    study = PairedFollowupStudy(factory, Mock())
    reader = study.valley_reader
    view = cohort_study.ValleyReadings(b"original", {}, {}, {}, {})
    reader.cached = view
    for rejected, report in ((owner, REPORT), (UUID(int=2), "other")):
        with pytest.raises(ValueError, match="original"):
            reader.authorize_read(rejected, report, Mock())
    with pytest.raises(ValueError, match="owner"):
        reader._permit(UUID(int=2), "valley_read", Mock())
    factory.assert_not_called()

    class DatabaseDenial(Exception):
        sqlstate = "42501"

    for code in ("42501", "55P03", "GMV01"):
        problem = DatabaseDenial()
        problem.sqlstate = code
        scoped.valley_read_access.side_effect = DBAPIError(None, None, problem)
        with pytest.raises(DBAPIError):
            reader._permit(owner, "valley_read", Mock())
        assert reader.cached is (None if code == "GMV01" else view)


@pytest.mark.parametrize("ordinal", [94, 97, 98, 99])
def test_valley_status_exposes_only_bound_status_fields(ordinal: int) -> None:
    response = {
        "ord": "unknown field",
        "ordinal": ordinal,
        "state": "settled",
        "parsed_sha256": "a" * 64,
        "review": {"rejected": "private"},
        "editions": {"en": "private"},
        "language_final": {"decisions": "private"},
        "published": {"claim": "private"},
        "partial_editions": {"pending": "private"},
    }
    assert PairedFollowupStudy._valley_status(response) == {
        "ordinal": ordinal,
        "state": "settled",
        "parsed_sha256": "a" * 64,
    }


def test_final_receipt_replay_does_not_claim_or_call_the_provider() -> None:
    from uuid import UUID

    owner = UUID(int=1)
    last = valley_review_manifest.NODES[-1]
    row = SimpleNamespace(
        ordinal=last.ordinal,
        operation=last.operation,
        next_ordinal=None,
        verdict="usable",
        request="f" * 64,
        observation="a" * 64,
        parsed="b" * 64,
    )
    ledger = Mock()
    ledger.history.return_value = SimpleNamespace(
        owner=owner,
        settled_self=row,
        stopped=False,
        deadline=datetime.now(UTC) + timedelta(minutes=5),
    )
    factory = Mock(return_value=nullcontext(SimpleNamespace(paired_followup=ledger)))
    clients = Mock()
    service = PairedFollowupStudy(factory, clients)
    result = service.run(owner, 99, None, Mock())
    assert result["state"] == "settled" and result["response_sha256"] == row.observation
    ledger.history.assert_called_once_with(valley_review_manifest.NODES[-1])
    ledger.reserve.assert_not_called()
    ledger.finish.assert_not_called()
    clients.assert_not_called()


@pytest.mark.parametrize("mismatch", [False, True])
def test_cold_rebuild_replays_settled_transitions_without_reservation(
    mismatch: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from collections.abc import Generator
    from typing import Any
    from uuid import UUID

    from game_market_intel.research_reports.model_recovery import canonical_sha256
    from game_market_intel.research_reports.quality_pair.content import Row
    from game_market_intel.research_reports.quality_pair.core import Answer
    from game_market_intel.research_reports.quality_pair.workflow import Awaiting
    from game_market_intel.storage.postgresql.paired_report_ledger import (
        History,
        Parent,
    )

    owner = UUID(int=1)
    deadline = datetime.now(UTC) + timedelta(minutes=5)
    nodes = [n for n in valley_review_manifest.NODES if n.ordinal not in (95, 96)]
    packets = [Mock(fingerprint=canonical_sha256(n.ordinal)) for n in nodes]
    rows = [
        Parent(
            ordinal=n.ordinal,
            operation=n.operation,
            request=packet.fingerprint,
            response=f"resp_test_{n.ordinal}",
            observation=canonical_sha256(["bound", n.ordinal]),
            parsed=canonical_sha256({"ordinal": n.ordinal}),
            verdict="usable",
            next_ordinal=nodes[i + 1].ordinal if i < 3 else None,
        )
        for i, (n, packet) in enumerate(zip(nodes, packets, strict=True))
    ]
    history = History(
        owner=owner,
        report_id=REPORT,
        deadline=deadline,
        stopped=False,
        response_bound=True,
        lineage=canonical_sha256("lineage"),
        parents=tuple(rows[:-1]),
        settled_self=rows[-1].model_copy(update={"request": "f" * 64})
        if mismatch
        else rows[-1],
    )
    ledger = Mock()
    ledger.history.return_value = history
    client = Mock(base_url="https://api.openai.com/v1/", max_retries=0)
    clients = Mock(return_value=nullcontext(client))
    factory = Mock(return_value=nullcontext(SimpleNamespace(paired_followup=ledger)))
    study = PairedFollowupStudy(factory, clients)

    def source_flow(
        _user: UUID,
        _deadline: datetime,
        _lookup: Any,
        _check: Any,
        scratch: cohort_study.ValleyWork,
        *,
        ordinal: int,
    ) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
        assert ordinal == 99
        scratch.canonical = b"synthetic"
        scratch.material.update(units={"p": {}}, evidence={"f": {}})
        for node, packet in zip(nodes, packets, strict=True):
            answer = yield Awaiting(node.ordinal, packet)
            assert answer.value == {"ordinal": node.ordinal}
        return {"baseline": {}, "candidate": {}}, {"final": {}}

    receipts = Mock(
        side_effect=lambda node, row, *_: Answer(
            row.request, row.response, {"ordinal": node.ordinal}
        )
    )
    monkeypatch.setattr(study, "initial_flow", source_flow)
    monkeypatch.setattr(study, "receipt_answer", receipts)
    if mismatch:
        with pytest.raises(ValueError, match="Different final"):
            study.valley_reader._rebuild(owner, REPORT, deadline, Mock())
    else:
        result = study.valley_reader._rebuild(owner, REPORT, deadline, Mock())
        assert result.canonical == b"synthetic" and result.evidence == {"f": {}}
        assert result.editions == {"baseline": {}, "candidate": {}}
    assert [call.args[0].ordinal for call in receipts.call_args_list] == (
        [94, 97, 98] if mismatch else [94, 97, 98, 99]
    )
    ledger.reserve.assert_not_called()
    ledger.finish.assert_not_called()


@pytest.mark.parametrize("family", ["profile", "language", "play", "history"])
def test_supplement_respects_the_current_grant_for_its_source(family: str) -> None:
    from typing import cast

    from game_market_intel.research_reports.uniform_research_policy import (
        UniformResearchPolicy,
    )

    now = datetime.now(UTC)
    rights = SimpleNamespace(
        storage=True,
        model_metrics=family == "history",
        model_text=family != "history",
        display=True,
        export=True,
        expires_at=None,
        retention_until=None,
    )
    policy = cast(
        UniformResearchPolicy,
        SimpleNamespace(
            history_permission=rights if family == "history" else None,
            profile_permission=rights if family != "history" else None,
        ),
    )
    row = {"source_id": f"s-{family}-subject-1", "subject_id": "subject-1"}
    valley_reading.ValleyReader._supplement_use(policy, row, now)
    rights.export = False
    with pytest.raises(ValueError, match="supplemental source use"):
        valley_reading.ValleyReader._supplement_use(policy, row, now)
    with pytest.raises(ValueError, match="Unbound supplemental source"):
        valley_reading.ValleyReader._supplement_use(
            policy, {**row, "subject_id": "subject-2"}, now
        )


@pytest.mark.parametrize(
    "pdf,pdf_request", [(False, None), (True, None), (True, "bound")]
)
def test_redelivery_fetches_only_the_bound_simplified_receipt_after_claim(
    pdf: bool, pdf_request: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace
    from uuid import UUID

    from game_market_intel.research_reports.model_recovery import canonical_sha256
    from game_market_intel.research_reports.quality_pair import (
        cohort_trial,
        saved_manifest,
        saved_trial,
    )
    from tools.verification.publication_fixtures import canonical

    owner = UUID(int=1)
    deadline = datetime.now(UTC) + timedelta(minutes=15)
    original = canonical("rich-artwork")
    node = saved_manifest.NODES[0]
    rows = [
        SimpleNamespace(
            ordinal=n.ordinal,
            request=str(n.ordinal),
            observation="receipt",
            parsed="verified",
            verdict="usable",
        )
        for n in saved_manifest.NODES[:2]
    ]
    lineage = canonical_sha256(
        [[p.ordinal, p.request, p.observation, p.parsed] for p in rows]
    )
    monkeypatch.setattr(
        valley_review_manifest,
        "SAMPLE",
        replace(valley_review_manifest.SAMPLE, receipts_sha256=lineage),
    )
    monkeypatch.setattr(saved_manifest, "FIRST", rows[0].request)
    ledger = Mock()
    history = SimpleNamespace(owner=owner, report_id=REPORT, stopped=True, parents=rows)
    ledger.history.return_value = history
    study = PairedFollowupStudy(
        Mock(return_value=nullcontext(SimpleNamespace(paired_followup=ledger))),
        Mock(
            return_value=nullcontext(
                Mock(base_url="https://api.openai.com/v1/", max_retries=0)
            )
        ),
    )
    reader = study.valley_reader
    monkeypatch.setattr(
        reader, "_sources", Mock(return_value=(deadline, original, {"units": []}, {}))
    )
    lookup = Mock()
    monkeypatch.setattr(study, "receipt_answer", lookup)
    packet = Mock(fingerprint=rows[0].request)
    monkeypatch.setattr(valley_reading, "required", Mock(return_value=packet))
    permit = Mock(return_value=deadline)
    monkeypatch.setattr(reader, "_permit", permit)
    monkeypatch.setattr(valley_reading, "translation", Mock())
    monkeypatch.setattr(
        saved_trial, "baseline_reading", Mock(return_value={"units": []})
    )
    monkeypatch.setattr(
        valley_reading, "scoped_content_review", Mock(return_value=(None, {}))
    )
    project = Mock(return_value=({}, {}, {}, {}))
    monkeypatch.setattr(cohort_trial, "common_material", project)

    check = Mock()
    single = Mock(return_value=deadline)
    monkeypatch.setattr(reader, "pdf_permit", single)
    result = reader.redeliver(owner, REPORT, check, pdf=pdf, pdf_request=pdf_request)
    if pdf_request is None:
        action = "valley_redelivery_pdf" if pdf else "valley_redelivery_web"
        permit.assert_called_once_with(
            owner, action, check, valley_review_manifest.REDELIVERY_EDITION
        )
        single.assert_not_called()
    else:
        single.assert_called_once_with(owner, "claim", pdf_request, check)
        permit.assert_not_called()
    assert lookup.call_count == 1 and lookup.call_args.args[:3] == (
        node,
        rows[0],
        deadline,
    )
    assert project.call_args.kwargs == {"languages": ("zh-CN",)}
    assert (
        result.editions == {"baseline": {"zh-CN": {"units": []}}}
        and result.retain_until == deadline
    )
    ledger.reserve.assert_not_called()
    ledger.finish.assert_not_called()
    chosen = permit if pdf_request is None else single
    chosen.side_effect = ValueError("Previously claimed")
    with pytest.raises(ValueError, match="Previously claimed"):
        reader.redeliver(owner, REPORT, check, pdf=pdf, pdf_request=pdf_request)
    rows[0].parsed = "different"
    with pytest.raises(ValueError, match="Different settled baseline receipts"):
        reader.redeliver(owner, REPORT, check, pdf=pdf, pdf_request=pdf_request)
    assert chosen.call_count == 2 and lookup.call_count == 1


def test_live_purpose_requires_separate_model_web_pdf_and_retention() -> None:
    """A live commercial permission must cover each use of the two estimates."""
    from typing import cast

    from game_market_intel.research_reports.uniform_research_policy import (
        UniformResearchPolicy,
    )

    now = datetime.now(UTC)
    rights = SimpleNamespace(
        storage=True,
        model_metrics=True,
        display=True,
        export=True,
        expires_at=now + timedelta(minutes=5),
        retention_until=None,
    )
    policy = cast(
        UniformResearchPolicy,
        SimpleNamespace(gamalytic=SimpleNamespace(permission=rights)),
    )
    cohort_study.require_metric_use(policy, now)
    for key in ("model_metrics", "display", "export"):
        setattr(rights, key, False)
        with pytest.raises(ValueError, match="permission"):
            cohort_study.require_metric_use(policy, now)
        setattr(rights, key, True)
    rights.retention_until = now
    with pytest.raises(ValueError, match="permission"):
        cohort_study.require_metric_use(policy, now)
