"""Same-report passage repairs preserve the rest of the previously read edition."""

from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.publication.study_reading import Paragraph, Section, StudyReading
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    valley_passage_repair as repair,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.services.valley_passage_repair import verify_revised
from game_market_intel.storage.postgresql.paired_report_ledger import FollowupLedger


def test_one_paid_operation_and_three_distinct_deliveries() -> None:
    node = repair.FINAL.node
    assert (node.ordinal, node.language, node.output_cap, node.reserve) == (
        171,
        "zh-CN",
        16384,
        242788000,
    )
    assert sorted(repair.CASES) == [106, 107, 108, 110, 166, 167, 168]
    assert [len(rows) for rows in repair.TARGETS.values()] == [2, 1, 1]
    ledger = FollowupLedger(Mock(spec=Session), UUID(int=1), lambda: None)
    with patch.object(ledger, "_fixed_policy") as policy:
        assert ledger.policy_for_node(node) is policy.return_value
        policy.assert_called_once_with(39, POSTREVIEW_POLICY)
    for n, language in repair.READINGS.items():
        payload = dict(
            view="reading",
            arm="candidate",
            ordinal=str(n),
            language=language,
            confirmation=str(uuid4()),
        )
        assert ReadingCommand.model_validate(payload).language == language
        with pytest.raises(ValidationError):
            ReadingCommand.model_validate({**payload, "arm": "baseline"})
        with pytest.raises(ValidationError):
            ReadingCommand.model_validate({**payload, "view": "pdf"})
    with pytest.raises(ValueError):
        ledger.scoped_reading_permit(
            node, "candidate", "check", None, None, repair_language="de"
        )


def test_wrong_wording_language_or_missing_line() -> None:
    target = ("fixture-claim", "fixture-evidence")
    with patch.dict(
        repair.TARGETS, {"en": ((target, canonical_sha256("One player's experience")),)}
    ):
        assert repair.wordings("en", "One player's experience") == {
            target[0]: "One player's experience"
        }
        for text in ["All players agree", "One player's experience\n", ""]:
            with pytest.raises(ValueError):
                repair.wordings("en", text)
        with pytest.raises(ValueError):
            repair.wordings("zh-TW", "One player's experience")


@pytest.mark.parametrize(
    "fault",
    [
        "",
        "missing",
        "wrong_ref",
        "credit",
        "wording",
        "section",
        "duplicate",
        "unrelated",
    ],
)
def test_final_readable_content_and_citations(fault: str) -> None:
    accepted = Paragraph(
        unit_id="one",
        text="A player's translated account.",
        credit="Steam player",
        details=(),
        supporting=("review-a",),
        opposing=(),
    )
    old = accepted.model_copy(
        update={"unit_id": "two", "text": "Existing observation."}
    )
    first = StudyReading(
        report_id="fixture",
        game_title="Example",
        arm="candidate",
        language="en",
        edition_sha256="a" * 64,
        evidence=(),
        sections=(Section(key="feedback", title="Player feedback", paragraphs=(old,)),),
    )
    selected = {
        "one": dict(
            section="feedback",
            draft=accepted.text,
            support=["review-a"],
            reader_visible_source_credit=accepted.credit,
        )
    }
    if fault in ("wrong_ref", "credit", "wording"):
        changes: dict[str, dict[str, object]] = {
            "wrong_ref": {"supporting": ("different",)},
            "credit": {"credit": ""},
            "wording": {"text": "All players think so."},
        }
        accepted = accepted.model_copy(update=changes[fault])
    if fault == "unrelated":
        old = old.model_copy(update={"supporting": ("different",)})
    rows: tuple[Paragraph, ...] = (old,) if fault == "missing" else (old, accepted)
    if fault == "duplicate":
        rows += (accepted,)
    revised = first.model_copy(
        update={
            "sections": (
                Section(
                    key="other" if fault == "section" else "feedback",
                    title="Player feedback",
                    paragraphs=rows,
                ),
            )
        }
    )
    if fault:
        with pytest.raises(ValueError):
            verify_revised(first, revised, selected)
    else:
        verify_revised(first, revised, selected)
