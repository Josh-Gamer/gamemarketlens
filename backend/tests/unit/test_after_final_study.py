"""A returned paragraph must trace to one closed first-edition chain."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_quality_study import StudyCommand
from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.quality_pair import (
    after_final_manifest as batch,
)
from game_market_intel.research_reports.quality_pair import blind_manifest
from game_market_intel.services import after_final_study as study
from game_market_intel.storage.postgresql.paired_report_ledger import History, Parent

OWNER = UUID(int=5)


def test_only_registered_local_repairs_and_single_candidate_views() -> None:
    assert (
        batch.ROOT == "95ae5a2cac360100caea9c2a92184cad68f7a8c683afcb6edb930d4f3ad060bc"
    )
    assert tuple(batch.PINS) == tuple(range(195, 209))
    assert len(set(batch.PINS.values())) == 14
    assert tuple(batch.BY_ORDINAL) == tuple(range(211, 219))
    assert tuple(batch.PREVIEWS) == tuple(range(219, 223))
    assert len({node.operation for node in batch.NODES}) == 8
    assert (
        sum(n.reserve for n in batch.NODES) == batch.MAXIMUM_NANO_USD == 1_991_456_000
    )
    assert [(g.parent, len(g.targets)) for g in batch.GROUPS] == [
        (200, 9),
        (206, 1),
        (207, 1),
        (208, 3),
    ]
    for group in batch.GROUPS:
        first, last = group.nodes
        assert (first.role, last.role) == ("language_revision", "final_review")
        assert first.gate == group.parent and last.gate == first.ordinal
        assert first.language == last.language == group.language
        assert len(set(group.targets)) == len(group.targets)
    for ordinal in range(211, 223):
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


def closed(group: batch.Group, monkeypatch: pytest.MonkeyPatch) -> History:
    nodes = [
        n
        for n in blind_manifest.NODES
        if blind_manifest.BY_ORDINAL[n.ordinal] == group.sample
    ]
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
    group: batch.Group, monkeypatch: pytest.MonkeyPatch
) -> None:
    prior = closed(group, monkeypatch)
    rows = study.verified_parents(group.sample, OWNER, prior)
    assert len(rows) == (6 if group.parent == 200 else 8)
    for delta in (
        {"owner": UUID(int=2)},
        {"stopped": False},
        {"report_id": None},
        {"response_bound": False},
        {"settled_self": None},
        {"parents": prior.parents[1:]},
    ):
        with pytest.raises(ValueError):
            study.verified_parents(group.sample, OWNER, prior.model_copy(update=delta))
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
            study.verified_parents(
                group.sample,
                OWNER,
                prior.model_copy(update={"parents": (bad, *prior.parents[1:])}),
            )

    monkeypatch.setattr(study, "OWNER_SHA256", sha256(str(OWNER).encode()).hexdigest())
    app = MagicMock()
    ledger = app.factory.return_value.__enter__.return_value.paired_followup
    deadline = datetime.now(UTC) + timedelta(minutes=12)
    ledger.history.return_value = prior
    lookup = Mock()
    for end in (deadline, prior.deadline):
        with pytest.raises(ValueError, match="mismatched|expired"):
            next(study.resume(app, OWNER, end, lookup, Mock(), {}, group.start))
    app.receipt_answer.assert_not_called()
    ledger.reserve.assert_not_called()
    assert not lookup.mock_calls
