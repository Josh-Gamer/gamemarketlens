"""Private journal readback and transaction boundary; no network or database."""

from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_collection import (
    InternalOfficialWebCollectionRepository,
    checked_record,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_projection import NOW
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_projection import NOW


def test_exact_json_roundtrip_keeps_decimal_and_unknown_money() -> None:
    sent = reserved().dispatch(NOW)
    evidence = WebCreditEvidence(
        binding_sha256=sent.binding.sha256,
        evidence_sha256="c" * 64,
        charged_credits=Decimal("0.5"),
        verified_at=NOW,
    )
    result = sent.verify_credits(evidence, NOW)
    reopened = checked_record(memoryview(canonical(result)), result.binding)
    assert reopened == result
    assert reopened.credits is not None
    assert reopened.credits.charged_credits == Decimal("0.5")
    assert reopened.actual_usd_nano is None and reopened.held_usd_nano == 100
    assert "held_usd_nano" not in reopened.model_dump()


@pytest.mark.parametrize(
    "raw",
    (None, b"", b"{}", b"null", b"x" * 262145, {}),
    ids=("missing", "empty", "object", "null", "oversize", "python-dict"),
)
def test_unavailable_or_oversize_readback_is_not_zero_risk(raw: object) -> None:
    with pytest.raises(ResearchCostUnavailable):
        checked_record(raw, reserved().binding)


def test_noncanonical_or_wrong_owner_readback_is_rejected() -> None:
    value = reserved()
    for content in (b" " + canonical(value), canonical(value) + b"\n"):
        with pytest.raises(ResearchCostUnavailable):
            checked_record(content, value.binding)
    other = value.binding.model_copy(update={"owner_user_id": UUID(int=2)})
    with pytest.raises(ResearchCostUnavailable):
        checked_record(canonical(value), other)


@pytest.mark.parametrize("state", ("reserved", "dispatched", "finished", "released"))
def test_revision_must_describe_retained_events(state: str) -> None:
    value = reserved()
    if state in {"dispatched", "finished"}:
        value = value.dispatch(NOW)
    if state == "finished":
        value = value.fail("web_timeout", NOW)
    if state == "released":
        value = value.release("cancelled_before_dispatch", NOW)
    for revision in range(1, 9):
        if revision != value.revision:
            with pytest.raises(ValueError, match="revision"):
                OfficialWebCollectionRecord.model_validate(
                    {**value.model_dump(), "revision": revision}
                )


def test_private_repository_keeps_commit_owned_and_checks_session_epoch() -> None:
    value = reserved()
    session = Mock(spec=Session)
    session.execute.return_value.scalar_one.return_value = canonical(value)
    active = Mock()
    repository = InternalOfficialWebCollectionRepository(
        cast(Session, session), value.binding.owner_user_id, active
    )
    assert repository.register(value) == value
    session.commit.assert_not_called()
    assert active.call_count == 2
    parameters = session.execute.call_args.args[1]
    assert parameters == dict(
        owner=value.binding.owner_user_id, content=canonical(value)
    )
    active.side_effect = ResearchCostUnavailable()
    before = session.execute.call_count
    with pytest.raises(ResearchCostUnavailable):
        repository.read(value.binding)
    assert session.execute.call_count == before


def test_owner_drift_stops_before_sql_and_bad_ack_stops_after_sql() -> None:
    value = reserved()
    session = Mock(spec=Session)
    active = Mock()
    wrong = InternalOfficialWebCollectionRepository(
        cast(Session, session), UUID(int=99), active
    )
    with pytest.raises(ResearchCostUnavailable):
        wrong.read(value.binding)
    session.execute.assert_not_called()
    repository = InternalOfficialWebCollectionRepository(
        cast(Session, session), value.binding.owner_user_id, active
    )
    sent = value.dispatch(NOW)
    different = value.dispatch(NOW + timedelta(seconds=1))
    session.execute.return_value.scalar_one.return_value = canonical(different)
    with pytest.raises(ResearchCostUnavailable):
        repository.advance(value, "dispatch", sent)
    session.commit.assert_not_called()
    session.execute.return_value.scalar_one.return_value = canonical(sent)
    assert repository.advance(value, "dispatch", sent) == sent
