"""SC159. The post-readback signal never retries or issues a signature."""

from dataclasses import replace
from datetime import timedelta

import pytest
import test_experiment_signing_recovery as signing
from test_experiment_dispatch_transfer import _connection

from tools.experiment_source_probe import SourceProbe
from tools.experiment_source_review import Review, notify_readback

pair = signing.pair
candidates = signing.candidates
case = signing.case
probe = signing.probe
ACTOR = signing._ACTOR


def test_notify_keeps_the_exact_endorsement_and_operator(probe: SourceProbe) -> None:
    data = signing._prepare(probe, "strategy", seal=True)
    packet, vote = data.probe.packet, data.vote
    assert isinstance(vote, Review) and packet.comparison
    verified = vote.observed + timedelta(seconds=74)
    cutoff = min(vote.until, packet.comparison.until) - timedelta(seconds=7)
    op = _connection()
    op.execute.return_value.scalar_one_or_none.return_value = True
    op.exec_driver_sql.return_value.scalar_one.return_value = cutoff - timedelta(
        microseconds=1
    )
    notify_readback(op, packet, vote, verified=verified, actor=ACTOR)
    op.execute.assert_called_once()
    sql, params = op.execute.call_args.args
    assert params == {
        **vote.parameters(packet),
        "kind": "strategy_readback",
        "actor": ACTOR,
        "observed": verified,
        "until": cutoff,
    }
    assert "gmi.study_endorse_sources(" in str(sql)
    assert "session_user=current_user" in str(sql)
    assert "gmi_operator_runtime" in str(sql)
    assert "pg_current_xact_id_if_assigned() IS NULL" in str(sql)
    assert "clock_timestamp() < :until" in str(sql)
    settings = op.exec_driver_sql.call_args_list[0].args[0]
    assert "join_collapse_limit','1',true" in settings
    assert "transaction_read_only')='off'" in settings
    op.commit.assert_not_called()
    op.rollback.assert_not_called()


@pytest.mark.parametrize(
    "fault", ["legacy", "root", "authority", "actor", "early", "margin", "nested"]
)
def test_refusal_before_notification(probe: SourceProbe, fault: str) -> None:
    phase = "collection" if fault == "root" else "strategy"
    data = signing._prepare(probe, phase, seal=fault != "legacy")
    packet, vote = data.probe.packet, data.vote
    assert isinstance(vote, Review)
    op = _connection()
    verified = vote.observed
    actor = ACTOR
    if fault == "authority":
        vote = replace(vote, authority=probe.authority)
    elif fault == "actor":
        actor = "0" * 64
    elif fault == "early":
        verified -= timedelta(microseconds=1)
    elif fault == "margin":
        verified = vote.until - timedelta(seconds=7)
    elif fault == "nested":
        op.in_nested_transaction.return_value = True
    with pytest.raises(PermissionError):
        notify_readback(op, packet, vote, verified=verified, actor=actor)
    op.execute.assert_not_called()
    op.commit.assert_not_called()


@pytest.mark.parametrize("fault", ["unmatched", "lost", "late"])
def test_uncertain_ack_never_replays(probe: SourceProbe, fault: str) -> None:
    data = signing._prepare(probe, "strategy", seal=True)
    packet, vote = data.probe.packet, data.vote
    assert isinstance(vote, Review)
    op = _connection()
    if fault == "lost":
        op.execute.side_effect = ConnectionError
    elif fault == "late":
        op.execute.return_value.scalar_one_or_none.return_value = True
        cutoff = vote.until - timedelta(seconds=7)
        op.exec_driver_sql.return_value.scalar_one.return_value = cutoff
    else:
        op.execute.return_value.scalar_one_or_none.return_value = None
    with pytest.raises(ConnectionError if fault == "lost" else PermissionError):
        notify_readback(op, packet, vote, verified=vote.observed, actor=ACTOR)
    op.execute.assert_called_once()
    op.commit.assert_not_called()
    op.rollback.assert_not_called()
