"""A quote precedes the final identity scope and is reused exactly once."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import JointStop, Stream
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
    check_root,
    schedule,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Intake
from game_market_intel.services.experiment_collection import capture
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    Projection,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from game_market_intel.sources.joint_transport import JointSourceTransport
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_experiment_sources import observed
    from test_experiment_target import declared, order_for
    from test_joint_game_evidence import (
        GRANT,
        NOW,
        RUN,
        SyntheticAdmission,
        manifest,
        scope,
    )
else:
    from tests.unit.test_experiment_sources import observed
    from tests.unit.test_experiment_target import declared, order_for
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        NOW,
        RUN,
        SyntheticAdmission,
        manifest,
        scope,
    )


def test_controlled_capture(monkeypatch: pytest.MonkeyPatch) -> None:
    current = NOW + timedelta(seconds=20)
    for module in (
        "igdb_game_profile",
        "steam_store_product_page",
        "steam_user_reviews",
    ):
        clock = Mock(wraps=datetime)
        clock.now.return_value = current
        monkeypatch.setattr(f"game_market_intel.sources.{module}.datetime", clock)
    target, lookup, first, found, decision = declared()
    choice = decision.confirm(
        lookup,
        target,
        first,
        found,
        expected=decision.key,
        approved_lookup=lookup.key,
        owner=first.owner,
        at=decision.at,
    )
    sources = JointFixtures()
    prices = asyncio.run(
        ItadPriceSource(
            SecretStr(KEY),
            transport=httpx.MockTransport(sources.itad.handle),
            utc_clock=lambda: NOW + timedelta(seconds=8),
        ).acquire(
            igdb_id=choice.source_game_id,
            steam_app_id=target.steam,
            title=target.title,
            revision=1,
        )
    )

    def shifted(rows: Trace, binding: str, seconds: int) -> tuple[Attempt, ...]:
        return tuple(
            r.model_copy(
                update={
                    "scope": binding,
                    "issued": r.issued + timedelta(seconds=seconds),
                    "observed": r.issued + timedelta(seconds=seconds, milliseconds=100),
                }
            )
            for r in rows.receipts
        )

    calls = schedule(0)
    acquired = first.model_copy(
        update={
            "receipts": first.receipts
            + shifted(observed(calls[13:16]), decision.key, 5)
        }
    )
    selected = scope(("igdb", "steam_store", "steam_reviews", "itad"))
    bound = manifest(selected).model_copy(
        update={"verified_at": NOW + timedelta(seconds=9)}
    )
    intake = Intake(
        target=target,
        lookup=lookup,
        decision=decision,
        found=found,
        manifest=bound,
        approved_lookup=lookup.key,
        approved_decision=decision.key,
        approved_manifest=digest(bound.model_dump(mode="json")),
        acquired=acquired.key,
        price_projection=digest(prices.model_dump(mode="json")),
    )
    restored = Intake.model_validate_json(intake.model_dump_json())
    assert restored.key == intake.key
    selection = restored.select(
        acquired, prices, expected=intake.key, owner=first.owner, at=bound.verified_at
    )
    order = order_for(target, first)
    batch = lookup.bind(
        order,
        target,
        (),
        selection,
        expected=lookup.key,
        owner=first.owner,
        at=bound.verified_at,
    )
    assert batch.selections == (selection,) and batch.closes == lookup.closes
    assert batch.total_nano * 2 == order.total_nano
    with pytest.raises(ValueError):
        order.complete((selection,), expected=order.key, owner=first.owner, at=current)
    with pytest.raises(ValueError):
        lookup.bind(
            order,
            target,
            (selection,),
            selection,
            expected=lookup.key,
            owner=first.owner,
            at=current,
        )
    collector = JointCollectorResources(
        selected.requested_streams,
        igdb_credentials=lambda: IdentityCredentials(
            "synthetic-client", "synthetic-secret"
        ),
        synthetic=True,
        transport_factory=sources.transport,
    )
    admission = SyntheticAdmission(selected)
    grants: dict[Stream, UUID] = {s: GRANT for s in selected.requested_streams}
    values: dict[Stream, Projection] = {"itad": prices}
    run = JointRun(first.owner, RUN, bound.manifest_id, selected.sha256)

    async def collect() -> None:
        execution = JointExecution(current + timedelta(seconds=40), lambda: current)
        for stream in selected.requested_streams[:-1]:
            transport = JointSourceTransport(
                admission,
                run,
                GRANT,
                stream,
                selected,
                asyncio.Lock(),
                execution=execution,
                transport=sources.transport(stream),
                clock=lambda: current,
            )
            try:
                values[stream] = await collector.collect(selected, stream, transport)
            finally:
                await transport.close_owned()

    asyncio.run(collect())
    assert len(sources.itad.requests) == 3 and len(sources.requests) == 9
    assert admission.occupations == [c.stage for c in calls[4:13]]
    rest = shifted(observed(calls[4:13]), selected.sha256, 10)
    trace = acquired.model_copy(update={"receipts": acquired.receipts + rest})

    def seal(receipts: Trace, decision_record: Intake) -> Collection:
        return capture(
            decision_record,
            batch,
            receipts,
            collector,
            values,
            grants,
            expected_intake=decision_record.key,
            expected_batch=batch.key,
            expected_trace=receipts.key,
            run=RUN,
            at=current,
        )

    original = seal(trace, restored)
    assert len(original.sources) == 4
    assert original.sources[-1].prices == prices
    assert [o.attempt_count for o in original.outcomes] == [4, 0, 1, 4, 0, 3]
    assert len(sources.itad.requests) == 3
    assert (
        next(
            original.root(expected=original.key, deadline=batch.closes, synthetic=True)
        ).ordinal
        == 1
    )
    with pytest.raises(JointStop):
        check_root(
            batch,
            original,
            trace,
            expected_batch=batch.key,
            expected_collection=original.key,
            intake=restored,
            expected_intake=intake.key,
            at=current,
        )
    for bad in (
        {"price_projection": digest("other")},
        {"approved_lookup": digest("other")},
        {"acquired": trace.key},
    ):
        with pytest.raises(ValueError):
            seal(trace, restored.model_copy(update=bad))
    for rows in (
        trace.receipts[:-1],
        trace.receipts + rest[:1],
        acquired.receipts + shifted(observed(calls[4:13]), selected.sha256, 8),
        acquired.receipts + shifted(observed(calls[4:13]), digest("other"), 10),
    ):
        with pytest.raises((ValueError, JointStop)):
            seal(trace.model_copy(update={"receipts": rows}), restored)
    assert len(sources.itad.requests) == 3 and len(sources.requests) == 9
