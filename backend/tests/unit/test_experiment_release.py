"""Controlled release records are distinct from product identity evidence."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.identity.igdb import IgdbProjectionError
from game_market_intel.identity.models import (
    IdentityCandidate,
    IdentityRelease,
    IdentityReleaseContext,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ReleaseNotice,
    ScreenedIdentity,
)
from game_market_intel.research_reports.quality_pair.experiment_target import (
    Lookup,
    Target,
)

if TYPE_CHECKING:
    from test_experiment_target import declared, order_for
    from test_joint_game_evidence import NOW
else:
    from tests.unit.test_experiment_target import declared, order_for
    from tests.unit.test_joint_game_evidence import NOW


def notice(target: Target, lookup: Lookup) -> ReleaseNotice:
    return ReleaseNotice(
        version="official-windows-release-v1",
        subject=ReleaseNotice.binding(
            lookup.owner,
            lookup.study,
            lookup.approval,
            target.sample,
            target.title,
            target.steam,
        ),
        receipt=digest("official store status and release evidence"),
        issuer="official-store",
        verification_count=2,
        edition="main-game",
        platform="Windows",
        status="full-release",
        released=NOW.date() - timedelta(days=50),
        checked=NOW - timedelta(days=2),
        expires=NOW + timedelta(days=2),
    )


def select(*, allow: bool, fault: str = "") -> IdentityCandidate:
    base, original, trace, found, proof = declared()
    record = notice(base, original)
    if fault == "expired":
        record = record.model_copy(update={"expires": NOW})
    if fault == "future":
        record = record.model_copy(update={"released": NOW.date()})
    if fault == "mixed":
        record = record.model_copy(update={"subject": digest(str(uuid4()))})
    target = base.model_copy(update={"notice": record}) if allow else base
    order = order_for(target, trace)
    lookup = Lookup.start(
        order, target, (), expected=order.key, owner=trace.owner, at=NOW
    )
    trace = trace.model_copy(
        update={
            "receipts": tuple(
                r.model_copy(update={"scope": lookup.key}) for r in trace.receipts
            )
        }
    )
    date = int((NOW - timedelta(days=50)).timestamp())
    row = IdentityRelease(
        platform="Linux" if fault == "platform" else "PC (Microsoft Windows)",
        date=date,
    )
    if fault == "conflict":
        row = row.model_copy(update={"status": "Full Release", "date": date - 86400})
    context = IdentityReleaseContext(first_release_date=date, releases=(row,))
    item = found.candidates[0]
    status = fault if fault in ("Early Access", "beta", "cancelled") else "unknown"
    item = item.model_copy(update={"entity_status": status, "release_context": context})
    if fault in ("remake", "DLC", "remaster", "expansion"):
        item = item.model_copy(update={"entity_class": fault})
    if fault == "store":
        item = item.model_copy(update={"external_ids": ()})
    if fault == "edition":
        other = item.version_or_parent_context.model_copy(update={"version_title": "B"})
        item = item.model_copy(update={"version_or_parent_context": other})
    rows = (item, item) if fault == "ambiguous" else (item,)
    found = found.model_copy(update={"candidates": rows})
    receipt = record.receipt if allow else None
    proof = proof.model_copy(
        update={
            "lookup": lookup.key,
            "issued": trace.key,
            "candidate": digest(item.model_dump(mode="json")),
            "observation": digest(found.model_dump(mode="json")),
            "release_receipt": digest("other") if fault == "wrong" else receipt,
        }
    )
    return proof.confirm(
        lookup,
        target,
        trace,
        found,
        expected=proof.key,
        approved_lookup=lookup.key,
        owner=trace.owner,
        at=proof.at,
    )


def test_secondary_release_preserves_original_status() -> None:
    assert select(allow=True).entity_status == "unknown"
    with pytest.raises(ValueError, match="Unconfirmed game release"):
        select(allow=False)


@pytest.mark.parametrize(
    "fault",
    [
        "expired",
        "future",
        "mixed",
        "wrong",
        "platform",
        "conflict",
        "Early Access",
        "beta",
        "cancelled",
        "remake",
        "DLC",
        "remaster",
        "expansion",
        "store",
        "edition",
        "ambiguous",
    ],
)
def test_no_override(fault: str) -> None:
    with pytest.raises(ValueError):
        select(allow=True, fault=fault)


def test_explicit_unmapped_status_stays_ineligible() -> None:
    target, lookup, _, _, _ = declared()
    assert "notice" not in target.model_dump()
    screened = ScreenedIdentity(target.steam)
    raw = {
        "id": 1950,
        "name": target.title,
        "slug": "synthetic",
        "game_type": {"type": "Main Game"},
        "external_games": [
            {"uid": str(target.steam), "external_game_source": {"name": "Steam"}}
        ],
        "platforms": [{"name": "PC (Microsoft Windows)"}],
    }

    def project(value: str | None) -> IdentityCandidate:
        item = {**raw, "game_status": {"status": value} if value else None}
        return screened.project_candidates(
            [item], target.request(), evaluation_instant=NOW.timestamp()
        )[0]

    assert project("Released").entity_status == "released"
    assert project(None).entity_status == "unknown"
    with pytest.raises(IgdbProjectionError):
        project("Unrecognized")
    for changes in (
        {"status": "Early Access"},
        {"platform": "macOS"},
        {"edition": "demo"},
        {"issuer": "community"},
        {"verification_count": False},
    ):
        with pytest.raises(ValueError):
            ReleaseNotice.model_validate(
                {**notice(target, lookup).model_dump(), **changes}
            )
