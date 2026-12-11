"""Bind the two outstanding statements to the earlier settled language decisions."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_quality_study import StudyCommand
from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.quality_pair import after_final_manifest as old
from game_market_intel.research_reports.quality_pair import (
    edition_scope_manifest as batch,
)
from game_market_intel.services import edition_scope_study as study
from game_market_intel.storage.postgresql.paired_report_ledger import History, Parent

OWNER = UUID(int=5)


def test_password_admission_stops_after_matching_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.storage.postgresql import (
        edition_scope_catalog,
        password_recovery_catalog,
    )

    check = Mock()
    monkeypatch.setattr(edition_scope_catalog, "admit_catalog", check)
    c = MagicMock()
    password_recovery_catalog.admit_password_catalog(
        c, revision=edition_scope_catalog.CONTRACT
    )
    check.assert_called_once_with(c)
    check.side_effect = ValueError("different catalog")
    with pytest.raises(ValueError, match="different catalog"):
        password_recovery_catalog.admit_password_catalog(
            c, revision=edition_scope_catalog.CONTRACT
        )


def test_only_registered_local_repairs_and_single_candidate_views() -> None:
    assert (
        batch.ROOT == "810915d4b8d639e51fa65efa5e2622b877d11642a041097d6126bedf38903be5"
    )
    assert tuple(batch.PINS) == tuple(range(211, 215))
    assert len(set(batch.PINS.values())) == 4
    assert tuple(batch.BY_ORDINAL) == tuple(range(223, 227))
    assert tuple(batch.PREVIEWS) == tuple(range(227, 229))
    assert len({node.operation for node in batch.NODES}) == 4
    assert sum(n.reserve for n in batch.NODES) == batch.MAXIMUM_NANO_USD == 995_728_000
    assert [(g.parent, len(g.targets)) for g in batch.GROUPS] == [
        (200, 1),
        (206, 1),
    ]
    for group in batch.GROUPS:
        first, last = group.nodes
        assert (first.role, last.role) == ("language_revision", "final_review")
        assert first.gate == group.parent and last.gate == first.ordinal
        assert first.language == last.language == group.language
        assert len(set(group.targets)) == len(group.targets)
    for ordinal in range(223, 229):
        StudyCommand.model_validate(dict(ordinal=str(ordinal), experiment="followup"))
        for arm in ("baseline", "candidate"):
            cmd = dict(
                view="reading",
                ordinal=str(ordinal),
                arm=arm,
                language="en",
                confirmation="172ba3be-cce5-427f-bd53-2375fbb20a0d",
            )
            if ordinal in batch.FINALS and arm == "candidate":
                cmd["language"] = batch.FINALS[ordinal].language
                ReadingCommand.model_validate(cmd)
                with pytest.raises(ValidationError):
                    ReadingCommand.model_validate({**cmd, "view": "pdf"})
                ReadingCommand.model_validate(
                    {**cmd, "view": "pdf", "edition_sha256": "b" * 64}
                )
            else:
                with pytest.raises(ValidationError):
                    ReadingCommand.model_validate(cmd)


def closed(group: old.Group, monkeypatch: pytest.MonkeyPatch) -> History:
    nodes = batch.PREVIOUS[group.start].nodes
    rows = []
    for i, node in enumerate(nodes):
        request = sha256(str(node.ordinal).encode()).hexdigest()
        observation, parsed = "b" * 64, "c" * 64
        monkeypatch.setitem(
            batch.PINS,
            node.ordinal,
            sha256(f"{request}:{observation}:{parsed}".encode()).hexdigest(),
        )
        rows.append(
            Parent(
                ordinal=node.ordinal,
                operation=node.operation,
                request=request,
                response=f"resp_{i}",
                observation=observation,
                parsed=parsed,
                verdict="usable",
                next_ordinal=nodes[i + 1].ordinal if i + 1 < len(nodes) else None,
            )
        )
    return History(
        owner=OWNER,
        deadline=datetime.now(UTC) - timedelta(hours=3),
        stopped=True,
        response_bound=True,
        report_id=group.sample.report,
        lineage="f" * 64,
        parents=tuple(rows[:-1]),
        settled_self=rows[-1],
    )


@pytest.mark.parametrize("group", batch.GROUPS)
def test_refuse_drift_before_lookup_or_submission(
    group: old.Group, monkeypatch: pytest.MonkeyPatch
) -> None:
    prior = closed(group, monkeypatch)
    rows = study.verified_pair(group, OWNER, prior)
    assert len(rows) == 2
    for delta in (
        {"owner": UUID(int=2)},
        {"stopped": False},
        {"report_id": None},
        {"response_bound": False},
        {"settled_self": None},
        {"parents": prior.parents[1:]},
    ):
        with pytest.raises(ValueError):
            study.verified_pair(group, OWNER, prior.model_copy(update=delta))
    for key, value in [
        ("operation", UUID(int=4)),
        ("verdict", "invalid"),
        ("next_ordinal", None),
        ("request", "0" * 64),
        ("observation", "1" * 64),
        ("parsed", "2" * 64),
        ("response", rows[-1].response),
    ]:
        bad = rows[0].model_copy(update={key: value})
        with pytest.raises(ValueError):
            study.verified_pair(
                group,
                OWNER,
                prior.model_copy(update={"parents": (bad, *prior.parents[1:])}),
            )

    monkeypatch.setattr(study, "OWNER_SHA256", sha256(str(OWNER).encode()).hexdigest())
    app = MagicMock()
    ledger = app.factory.return_value.__enter__.return_value.paired_followup
    deadline = datetime.now(UTC) + timedelta(minutes=12)
    ledger.history.return_value = prior
    lookup = Mock()
    with pytest.raises(ValueError, match="Unavailable edition scope"):
        next(study.resume(app, OWNER, deadline, lookup, Mock(), {}, group.start))
    with pytest.raises(ValueError, match="Expired or mismatched"):
        next(study.resume(app, OWNER, prior.deadline, lookup, Mock(), {}, group.start))
    app.receipt_answer.assert_not_called()
    ledger.reserve.assert_not_called()
    assert not lookup.mock_calls


@pytest.mark.parametrize("group", batch.GROUPS)
def test_retain_prior_endorsements_and_only_revisit_the_exact_return(
    group: old.Group,
) -> None:
    old_keys = batch.PREVIOUS[group.start].targets
    (target,) = group.targets
    readings = {
        k: dict(support=["ev-" + k], contrary=[], draft={"meaning": "first"})
        for k in old_keys
    }
    proposals = {
        k: {**row, "draft": {"meaning": "earlier recheck"}}
        for k, row in readings.items()
    }
    accepted = {
        k: dict(action="accept", reason="supported", evidence_ids=["ev-" + k])
        for k in old_keys
        if k != target
    }
    vote = dict(
        action="revise", reason="missing_qualification", evidence_ids=["ev-" + target]
    )
    baseline = dict(action="revise", reason="overstatement")
    check = dict(
        invalid={},
        withdrawn=[],
        requested=list(old_keys),
        decisions={**accepted, target: vote},
        accepted=list(accepted),
    )
    previous = dict(
        repair=check,
        decisions={**accepted, target: baseline},
        locations={target: dict(action="exclude")},
    )
    localized, decision = study.remaining(group, previous, readings, proposals)
    assert localized == proposals
    assert decision["decisions"] == check["decisions"]
    assert "repair" not in decision
    original_votes = previous["decisions"]
    assert isinstance(original_votes, dict) and original_votes[target] is baseline
    assert all(decision["decisions"][k] is row for k, row in accepted.items())
    for change in (
        dict(action="accept"),
        dict(reason="unsupported"),
        dict(evidence_ids=["other"]),
    ):
        wrong = {**check, "decisions": {**accepted, target: {**vote, **change}}}
        with pytest.raises(ValueError):
            study.remaining(group, {**previous, "repair": wrong}, readings, proposals)
    with pytest.raises(ValueError):
        study.remaining(group, previous, readings, {**proposals, "another": {}})
