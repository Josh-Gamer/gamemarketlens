"""Synthetic Owner snapshots, never a provider request or real credential."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.api.bff_lookup_exchange import name_pin, result_pin
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_provider_window import Window
from game_market_intel.api.bff_search_admission import search_draw
from game_market_intel.api.bff_standing_audit import (
    AuditReceipt,
    AuditTarget,
    AuditUnconfirmed,
    Result,
    audit,
)
from game_market_intel.identity.igdb import project_igdb_candidates
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.sources.igdb_game_profile import (
    ProjectedIgdbGameProfile,
    project_igdb_game_profile,
)
from game_market_intel.storage.postgresql.standing_history import Interval

_NOW = datetime(2026, 2, 1, tzinfo=UTC)
_END = _NOW + timedelta(hours=2)
_GAME = dict(id=405, name="Orchard Vale", url="https://www.igdb.com/games/orchard-vale")


class Snapshot:
    def __init__(self, profile: bool) -> None:
        self.c = MagicMock()
        self.c.dialect.name = "postgresql"
        self.c.in_transaction.return_value = True
        self.c.invalidated = False
        self.c.scalar.return_value = True
        w = Window(
            pin=digest("interval"),
            authorization=digest("account"),
            starts=_NOW,
            ends=_END,
            purpose="product",
            uses=("name", "profile"),
            identities=(),
            turns=7,
            period_seconds=600,
        )
        search = NameIdentityRequest(mode="name", game_name="Orchard Vale")
        t = self.target = AuditTarget(
            owner=uuid4(),
            trial=uuid4(),
            app=digest("application"),
            origin=uuid4(),
            deployment="c" * 40,
            window=w,
            cycle=2,
            ordinal=1,
            observation=digest("observation"),
            intent=digest("approved exact") if profile else name_pin(search),
            previous=uuid4(),
            previous_proof=digest("closed"),
            parent=uuid4(),
            game=405 if profile else None,
        )
        self.result: Result
        if profile:
            read = GameRead(
                purpose="profile",
                owner=t.owner,
                trial=t.trial,
                parent=t.parent,
                slot=0,
                rights=t.intent,
                until=_END,
                game=405,
                target=405,
            )
            binding, request = read.key, read.request
            self.result = project_igdb_game_profile([_GAME], 405, retrieved_at=_NOW)
        else:
            binding, request = t.intent, search_draw(t.parent)
            self.result = project_igdb_candidates(
                [dict(id=405, name="Orchard Vale")],
                search,
                evaluation_instant=_NOW.timestamp(),
            )
        op = digest(["provider-draw-v1", w.pin, str(request)])
        self.proof = (
            result_pin(op, binding, self.result)
            if isinstance(self.result, tuple)
            else read.receipt(op, self.result)
        )
        http, size = (4, 541696) if profile else (7, 2376704)
        expires = _NOW + timedelta(minutes=8)
        self.draw = SimpleNamespace(
            request=request,
            binding=binding,
            operation=op,
            claimed=_NOW,
            valid_until=_END,
            expires=expires,
            ends=_END,
            deadline=_END,
            stopped=False,
            withdrawn=False,
            http=http,
            bytes_reserved=size,
        )
        self.history = [
            SimpleNamespace(
                cycle=n,
                ordinal=1,
                observation=t.observation if n == 2 else digest("unused"),
                lane=t.lane,
                expires=expires if n == 2 else _NOW - timedelta(hours=1),
                expired=n == 1,
                http=http,
                bytes_reserved=size,
                claimed=n == 2,
                registered=n == 2,
                normal=True,
            )
            for n in (1, 2)
        ]
        self.summary = dict(
            cycle=2,
            deadline=_END.isoformat(),
            ends=_END.isoformat(),
            stopped=False,
            withdrawn=False,
            history=[
                dict(
                    cycle=x.cycle,
                    ordinal=x.ordinal,
                    observation=x.observation,
                    lane=x.lane,
                    expires=x.expires.isoformat(),
                    repair=False,
                    claimed=x.claimed,
                    registered=x.registered,
                    closed_stage=x.claimed,
                    igdb_reconciled=x.claimed,
                    http=http if x.claimed else 0,
                    bytes=size if x.claimed else 0,
                    search_settled=True if x.claimed and not profile else None,
                    search_failed=False if x.claimed and not profile else None,
                    wikidata_permits=1 if x.claimed and not profile else None,
                )
                for x in self.history
            ],
        )
        self.facts = [
            SimpleNamespace(
                ordinal=n,
                stage=stage,
                bound=True,
                stamp=_NOW + timedelta(seconds=n),
                recorded=_NOW + timedelta(seconds=n),
                expires=expires if n in (3, 4, 7) else None,
                proof=self.proof if stage == "observed" else None,
            )
            for n, stage in enumerate(
                (
                    "reserved issuing granted receiving sealed validating validated "
                    "querying observed recovering claim revoking revoked destroyed "
                    "closed"
                ).split(),
                start=1,
            )
        ]
        self.calls = [
            SimpleNamespace(
                operation_id=request if stage else t.parent,
                permit_id=uuid4(),
                provider="igdb" if stage else "wikidata",
                request_key=key,
                maximum_bytes=cap,
                completed=True,
                response_observed=True,
                received_bytes=length,
                stage=stage,
                request=request if stage else None,
                same_trial=True,
                finished=True,
                at_us=1_700_000_000_000_000 + i,
            )
            for i, (stage, key, cap, length) in enumerate(
                [
                    ("issuing", "token", 8192, 100),
                    ("validating", "validate", 8192, 50),
                    ("querying", "games", 524288, 250),
                    ("revoking", "revoke", 1024, 0),
                    (None, "wikidata:search", 131072, 80),
                ]
            )
            if stage or not profile
        ]

    def run(self) -> AuditReceipt:
        draw, history, facts, calls = (MagicMock() for _ in range(4))
        draw.one.return_value = self.draw
        history.all.return_value = self.history
        facts.all.return_value = self.facts
        calls.all.return_value = self.calls
        self.c.execute.side_effect = [draw, history, facts, calls]
        return audit(self.c, self.target, summary=self.summary, result=self.result)


@pytest.mark.parametrize("profile", [True, False])
def test_independent_projection_and_two_distinct_byte_totals(profile: bool) -> None:
    s = Snapshot(profile)
    result = s.run()
    assert result.phases == 15 and result.proof == s.proof
    assert result.request == s.draw.request
    assert result.closed == _NOW + timedelta(seconds=15)
    assert (result.calls, result.received, result.reserved) == (
        (4, 400, 541696) if profile else (5, 480, 672768)
    )
    view = Interval.model_validate_json(json.dumps(s.summary))
    assert view.reserved == (result.charged_http, result.charged_bytes)
    assert view.reserved == ((4, 541696) if profile else (7, 2376704))
    assert str(s.target.owner) not in repr(result)
    assert s.proof not in repr(result)
    s.c.commit.assert_not_called()
    s.c.rollback.assert_not_called()


def test_stop_is_read_back_not_a_new_grant() -> None:
    s = Snapshot(False)
    s.draw.stopped = True
    with pytest.raises(AuditUnconfirmed):
        s.run()
    s.summary["stopped"] = True
    assert s.run().stopped


@pytest.mark.parametrize(
    ("row", "field", "value"),
    [
        ("draw", "binding", digest("other")),
        ("draw", "operation", digest("replay")),
        ("history", "expired", False),
        ("history", "registered", True),
        ("observed", "proof", digest("another game")),
        ("observed", "bound", False),
        ("receiving", "expires", _NOW + timedelta(seconds=12)),
        ("destroyed", "stage", "uncertain"),
        ("revoke", "response_observed", False),
        ("revoke", "received_bytes", None),
        ("games", "stage", "issuing"),
        ("games", "maximum_bytes", 262144),
        ("games", "received_bytes", 524289),
        ("games", "same_trial", False),
        ("games", "finished", False),
        ("wiki", "provider", "steam"),
        ("wiki", "operation_id", uuid4()),
    ],
)
def test_bad_closure_must_stop(row: str, field: str, value: object) -> None:
    s = Snapshot(False)
    records = {
        "draw": s.draw,
        "history": s.history[0],
        "receiving": s.facts[3],
        "observed": s.facts[8],
        "destroyed": s.facts[13],
        "games": s.calls[2],
        "revoke": s.calls[3],
        "wiki": s.calls[4],
    }
    setattr(records[row], field, value)
    with pytest.raises(AuditUnconfirmed):
        s.run()


@pytest.mark.parametrize("profile", [True, False])
def test_actual_result_required_and_no_replay(profile: bool) -> None:
    s = Snapshot(profile)
    original = s.result
    if isinstance(original, tuple):
        s.result = ()
    else:
        assert isinstance(original, ProjectedIgdbGameProfile)
        s.result = replace(original, content_text="other projection")
    with pytest.raises(AuditUnconfirmed):
        s.run()
    s.result = original
    s.calls[1].permit_id = s.calls[0].permit_id
    with pytest.raises(AuditUnconfirmed):
        s.run()


@pytest.mark.parametrize("lane", ["identity", "prepared", "web", "pdf"])
def test_other_parent_never_relabelled_as_success(lane: str) -> None:
    s = Snapshot(False)
    s.history[1].lane = lane
    with pytest.raises(AuditUnconfirmed):
        s.run()


@pytest.mark.parametrize("error", [False, True])
def test_requires_existing_safe_owner_session(error: bool) -> None:
    s = Snapshot(False)
    if error:
        s.c.scalar.side_effect = ValueError("credential-like sentinel")
    else:
        s.c.scalar.return_value = False
    with pytest.raises(AuditUnconfirmed) as failure:
        s.run()
    assert "sentinel" not in str(failure.value)
    assert failure.value.__context__ is None
    s.c.execute.assert_not_called()
