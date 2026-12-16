"""Unknown provider IDs, independent identity evidence and a single quote."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.identity.igdb import IgdbIdentityAdapter
from game_market_intel.identity.models import IdentityResolveData
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    Order,
    Pending,
    Selection,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Trace,
    schedule,
)
from game_market_intel.research_reports.quality_pair.experiment_target import (
    Lookup,
    SelectionProof,
    Target,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from tools.verification.itad_fixtures import KEY
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_experiment_batch import capacity, pair
    from test_experiment_sources import observed
    from test_joint_game_evidence import NOW, OWNER, manifest, scope
else:
    from tests.unit.test_experiment_batch import capacity, pair
    from tests.unit.test_experiment_sources import observed
    from tests.unit.test_joint_game_evidence import NOW, OWNER, manifest, scope


def other_target() -> Target:
    return Target(
        version="paired-target-v1", sample=UUID(int=456), title="Other", steam=75
    )


def order_for(target: Target, first: Trace) -> Order:
    other = other_target()
    declaration = tuple(
        Pending(
            sample=t.sample,
            target=t.key,
            steam=t.steam,
            evidence_rights=digest("use"),
            unseen=digest("screen"),
        )
        for t in (target, other)
    )
    base = pair()
    return Order(
        version="serial-control-v1",
        owner=first.owner,
        rules=base.rules.model_copy(update={"study": first.study}),
        approval=first.approval,
        quote=base.quote,
        selections=declaration,
        opens=NOW,
        closes=base.closes,
        research_nano=base.research_nano,
        review_nano=base.review_nano,
        total_nano=base.total_nano,
    )


def declared() -> tuple[Target, Lookup, Trace, IdentityResolveData, SelectionProof]:
    first = observed(schedule(0)[:4]).model_copy(update={"owner": OWNER})
    target = Target(
        version="paired-target-v1",
        sample=first.sample,
        title="Clockwork Orchard",
        steam=123456,
    )
    order = order_for(target, first)
    n = order.total_nano
    order.preflight(
        expected=order.key,
        owner=first.owner,
        at=NOW,
        sources=capacity(),
        account_nano=n,
        site_nano=n,
        day_nano=n,
    )
    lookup = Lookup.start(
        order, target, (), expected=order.key, owner=first.owner, at=NOW
    )
    lookup.check(target, expected=lookup.key, owner=first.owner, at=NOW)
    first = first.model_copy(
        update={
            "receipts": tuple(
                r.model_copy(update={"scope": lookup.key}) for r in first.receipts
            )
        }
    )
    row = {
        "id": 1950,
        "name": target.title,
        "slug": "synthetic",
        "game_type": {"type": "Main Game"},
        "game_status": {"status": "Released"},
        "release_dates": [
            {
                "date": int((NOW - timedelta(days=50)).timestamp()),
                "platform": {"name": "PC (Microsoft Windows)"},
                "status": {"name": "Full Release"},
            }
        ],
        "external_games": [
            {"uid": str(target.steam), "external_game_source": {"name": "Steam"}}
        ],
        "platforms": [{"name": "PC (Microsoft Windows)"}],
    }
    found = IdentityResolveData(
        request_mode="name",
        candidates=IgdbIdentityAdapter().project_candidates(
            [row], target.request(), evaluation_instant=NOW.timestamp()
        ),
    )
    proof = SelectionProof(
        lookup=lookup.key,
        observation=digest(found.model_dump(mode="json")),
        issued=first.key,
        candidate=digest(found.candidates[0].model_dump(mode="json")),
        main_game_basis=digest("separate confirmation"),
        at=NOW + timedelta(seconds=4),
        revoked=False,
        prior_use=False,
    )
    return target, lookup, first, found, proof


def test_order_precedes_resolution() -> None:
    target, lookup, first, _, _ = declared()
    ordered = order_for(target, first)
    assert ordered.key == lookup.order
    second = Target(
        version="paired-target-v1", sample=UUID(int=456), title="Other", steam=75
    )
    samples = tuple(
        Selection(
            sample=t.sample,
            steam=t.steam,
            scope=digest(t.key),
            igdb=i,
            evidence_rights=lookup.evidence_rights,
            unseen=lookup.unseen,
        )
        for i, t in enumerate((target, second), 1)
    )
    with pytest.raises(ValueError):
        Lookup.start(
            ordered, second, (), expected=ordered.key, owner=first.owner, at=NOW
        )
    with pytest.raises(ValueError):
        ordered.complete(
            tuple(reversed(samples)), expected=ordered.key, owner=first.owner, at=NOW
        )
    start = NOW + timedelta(hours=3)
    later = Lookup.start(
        ordered, second, samples[:1], expected=ordered.key, owner=first.owner, at=start
    )
    assert later.opens == lookup.closes and later.closes == NOW + timedelta(hours=6)
    with pytest.raises(ValueError):
        Lookup.start(
            ordered,
            second,
            samples[:1],
            expected=ordered.key,
            owner=first.owner,
            at=later.closes,
        )
    at = start + timedelta(minutes=1)
    bound = later.bind(
        ordered,
        second,
        samples[:1],
        samples[1],
        expected=later.key,
        owner=first.owner,
        at=at,
    )
    assert bound.total_nano * 2 == ordered.total_nano
    assert (
        ordered.complete(
            samples, expected=ordered.key, owner=first.owner, at=at
        ).selections
        == samples
    )
    for change in (
        {"evidence_rights": digest("new")},
        {"unseen": digest("new")},
        {"sample": target.sample},
        {"igdb": samples[0].igdb},
        {"scope": samples[0].scope},
    ):
        replacement = samples[1].model_copy(update=change)
        with pytest.raises(ValueError):
            ordered.complete(
                (samples[0], replacement),
                expected=ordered.key,
                owner=first.owner,
                at=at,
            )
    with pytest.raises(ValueError):
        ordered.model_copy(
            update={"research_nano": ordered.research_nano - 1}
        ).validate_caps()


def test_data_only_and_exact_lookup_approval() -> None:
    target, lookup, trace, _, _ = declared()
    wire = target.model_dump_json().encode()
    assert Target.parse(wire) == target
    for invalid in (
        wire + b" ",
        wire[:-1] + b',"steam":123456}',
        wire[:-1] + b',"result":{}}',
        wire[:-1] + b',"igdb":1950}',
        b" " * 2049,
    ):
        with pytest.raises(ValueError):
            Target.parse(invalid)
    for other in (
        target.model_copy(update={"sample": uuid4()}),
        target.model_copy(update={"title": "Other"}),
        target.model_copy(update={"steam": 123}),
    ):
        with pytest.raises(ValueError):
            lookup.check(other, expected=lookup.key, owner=trace.owner, at=NOW)
    for bad in ({"opens": NOW - timedelta(seconds=1)}, {"closes": NOW}):
        invalid_window = lookup.model_copy(update=bad)
        with pytest.raises(ValueError):
            invalid_window.check(
                target, expected=invalid_window.key, owner=trace.owner, at=NOW
            )


def test_confirmation_precedes_price_binding() -> None:
    target, lookup, first, found, proof = declared()
    choice = proof.confirm(
        lookup,
        target,
        first,
        found,
        expected=proof.key,
        approved_lookup=lookup.key,
        owner=first.owner,
        at=proof.at,
    )
    assert choice.requires_confirmation and choice.source_game_id == 1950
    mock = JointFixtures().itad
    prices = asyncio.run(
        ItadPriceSource(
            SecretStr(KEY),
            transport=httpx.MockTransport(mock.handle),
            utc_clock=lambda: NOW + timedelta(seconds=8),
        ).acquire(
            igdb_id=choice.source_game_id,
            steam_app_id=target.steam,
            title=target.title,
            revision=1,
        )
    )
    assert [r.url.path for r in mock.requests] == [
        "/games/lookup/v1",
        "/games/info/v2",
        "/games/prices/v3",
    ]
    later = observed(schedule(0)[13:16])
    captured = first.model_copy(
        update={
            "receipts": first.receipts
            + tuple(
                r.model_copy(
                    update={
                        "scope": proof.key,
                        "issued": r.issued + timedelta(seconds=5),
                        "observed": r.issued + timedelta(seconds=5, milliseconds=100),
                    }
                )
                for r in later.receipts
            )
        }
    )
    bound = manifest(
        scope(("igdb", "steam_store", "steam_reviews", "itad"))
    ).model_copy(update={"verified_at": NOW + timedelta(seconds=9)})

    def resolve() -> Selection:
        return proof.resolve(
            lookup,
            target,
            captured,
            found,
            bound,
            prices,
            expected=proof.key,
            approved_lookup=lookup.key,
            approved_manifest=digest(bound.model_dump(mode="json")),
            acquired=captured.key,
            owner=first.owner,
            at=NOW + timedelta(seconds=10),
        )

    selected = resolve()
    assert (selected.sample, selected.igdb, selected.steam, selected.scope) == (
        target.sample,
        1950,
        target.steam,
        bound.scope.sha256,
    )
    assert len(mock.requests) == 3
    original = bound
    for update in ({"revoked": True}, {"verified_at": NOW}):
        bound = original.model_copy(update=update)
        with pytest.raises((ValueError, JointStop)):
            resolve()
    bound = original
    prices = prices.model_copy(
        update={"binding": prices.binding.model_copy(update={"steam_app_id": 777})}
    )
    with pytest.raises(ValueError):
        resolve()


def test_same_title_is_insufficient_and_cannot_reuse_permits() -> None:
    target, lookup, trace, found, proof = declared()
    at = proof.at
    candidate = found.candidates[0]
    for rows in (
        (),
        (candidate, candidate),
        (candidate.model_copy(update={"canonical_title": "Other"}),),
        (candidate.model_copy(update={"external_ids": ()}),),
        (candidate.model_copy(update={"platforms": ()}),),
    ):
        changed = found.model_copy(update={"candidates": rows})
        new = proof.model_copy(
            update={
                "observation": digest(changed.model_dump(mode="json")),
                "candidate": digest(rows[0].model_dump(mode="json"))
                if rows
                else proof.candidate,
            }
        )
        with pytest.raises(ValueError):
            new.confirm(
                lookup,
                target,
                trace,
                changed,
                expected=new.key,
                approved_lookup=lookup.key,
                owner=trace.owner,
                at=at,
            )
    for invalid in (
        {"prior_use": True},
        {"revoked": True},
        {"at": NOW},
        {"issued": digest("other")},
    ):
        new = proof.model_copy(update=invalid)
        with pytest.raises(ValueError):
            new.confirm(
                lookup,
                target,
                trace,
                found,
                expected=new.key,
                approved_lookup=lookup.key,
                owner=trace.owner,
                at=at,
            )
    for owner, stamp, pin in (
        (uuid4(), at, proof.key),
        (trace.owner, lookup.closes, proof.key),
        (trace.owner, at, digest("other")),
    ):
        with pytest.raises(ValueError):
            proof.confirm(
                lookup,
                target,
                trace,
                found,
                expected=pin,
                approved_lookup=lookup.key,
                owner=owner,
                at=stamp,
            )
    missing = trace.model_copy(update={"receipts": trace.receipts[:-1]})
    new = proof.model_copy(update={"issued": missing.key})
    with pytest.raises(ValueError):
        new.confirm(
            lookup,
            target,
            missing,
            found,
            expected=new.key,
            approved_lookup=lookup.key,
            owner=trace.owner,
            at=at,
        )
