"""The paired submitter and receiver must agree before a new offer."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_exchange import fixture

from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.experiment_turn import Unconfirmed


@pytest.mark.parametrize(
    "catalog",
    [
        "gml-security-v180-standing-resume",
        "gml-security-v181-standing-reentry",
        "gml-security-v182-standing-return",
        "gml-security-v183-position-zero",
        "gml-security-v184-standing-tenth",
        "gml-security-v185-standing-eleventh",
        "gml-security-v186-standing-twelfth",
        "gml-security-v187-standing-successions",
        "gml-security-v188-standing-expired",
        "gml-security-v189-standing-replacement",
    ],
)
@pytest.mark.parametrize("profile", [False, True])
@pytest.mark.parametrize("limit", ["lease", "task", "monotonic", "precommit"])
@pytest.mark.parametrize(
    "us",
    [
        24000000,
        24000001,
        40000000,
        53999999,
        54000000,
        54000001,
        65000000,
        76999999,
        77000000,
        77000001,
    ],
)
def test_paired_offer_room(
    monkeypatch: pytest.MonkeyPatch, profile: bool, limit: str, us: int, catalog: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = catalog
    now, auth = s.db.now, s.db.proof
    relay = MagicMock()
    relay.needs_qualification = False
    room = timedelta(microseconds=us)
    window = job.source.window.model_copy(
        update={
            "uses": ("name", "profile"),
            "turns": 4,
            "period_seconds": 600,
            "starts": now - timedelta(seconds=600) + room if limit == "lease" else now,
            "ends": now + timedelta(hours=1),
        }
    )
    job = replace(
        job,
        deadline=now + room if limit == "task" else now + timedelta(seconds=120),
        source=replace(job.source, window=window, choice_relay=relay),
    )
    if profile:
        job = replace(
            job,
            request=GameRead(
                purpose="profile",
                owner=auth.owner,
                trial=s.host.trial,
                parent=uuid4(),
                slot=0,
                rights=pin("rights"),
                game=253,
                target=253,
                until=job.deadline,
            ),
            selection=(pin("challenge"), pin("candidate")),
        )
        db.scalar.side_effect = (now, 2)

    def remaining() -> float:
        if limit == "monotonic" or (
            limit == "precommit" and db.scalar.call_count == (2 if profile else 1)
        ):
            return room.total_seconds()
        return 120

    with authorization_scope(auth), delivery.receiving():
        if us > 77000000:
            assert job.submit(remaining=remaining).ordinal == (2 if profile else 1)
            assert db.begin.return_value.__exit__.call_args.args[0] is None
            assert relay.committed.call_count == int(profile)
        else:
            with pytest.raises(Unconfirmed):
                job.submit(remaining=remaining)
            if limit == "precommit":
                assert db.scalar.call_count == (2 if profile else 1)
                assert db.begin.return_value.__exit__.call_args.args[0] is Unconfirmed
            else:
                db.begin.assert_not_called()
                db.scalar.assert_not_called()
                relay.select.assert_not_called()
            relay.committed.assert_not_called()
