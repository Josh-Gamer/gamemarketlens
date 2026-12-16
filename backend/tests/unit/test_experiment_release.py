"""Controlled release records are distinct from product identity evidence."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.identity.igdb import IgdbProjectionError
from game_market_intel.identity.models import IdentityCandidate, IdentityReleaseContext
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
    pc = {"name": "PC (Microsoft Windows)"}
    row = {"date": date, "platform": {"name": "Linux"} if fault == "platform" else pc}
    rows_in = [row]
    if fault == "conflict":
        rows_in = [{**row, "status": {"name": "Full Release"}, "date": date - 86400}]
    if fault in ("other", "missing-receipt"):
        rows_in.append(
            {
                "date": date,
                "platform": {"name": "Linux"},
                "status": {"name": "Full Release"},
            }
        )
    if fault in ("late-date", "late-early"):
        label = "Full Release" if fault == "late-date" else "Early Access"
        rows_in = [row] * 12 + [
            {**row, "status": {"name": label}, "date": date + 86400}
        ]
    raw: dict[str, object] = {
        "id": 1950,
        "name": target.title,
        "slug": "synthetic",
        "game_type": {"type": "Main Game"},
        "platforms": [pc],
        "first_release_date": date,
        "release_dates": rows_in,
        "external_games": [
            {"uid": str(target.steam), "external_game_source": {"name": "Steam"}}
        ],
    }
    if fault in ("Early Access", "beta", "cancelled"):
        raw["game_status"] = {"status": fault.title()}
    if fault in ("later-debut", "later-released"):
        raw["first_release_date"] = date + 86400
        if fault == "later-released":
            raw["game_status"] = {"status": "Released"}
    elif fault == "earlier-debut":
        raw["first_release_date"] = date - 86400
    elif fault == "global":
        raw["game_status"] = {"status": "Released"}
        raw.pop("release_dates")
    item = ScreenedIdentity(target.steam).project_candidates(
        [raw], target.request(), evaluation_instant=NOW.timestamp()
    )[0]
    if fault in ("remake", "DLC", "remaster", "expansion"):
        item = item.model_copy(update={"entity_class": fault})
    if fault == "store":
        item = item.model_copy(update={"external_ids": ()})
    if fault == "edition":
        other = item.version_or_parent_context.model_copy(update={"version_title": "B"})
        item = item.model_copy(update={"version_or_parent_context": other})
    rows = (item, item) if fault == "ambiguous" else (item,)
    found = found.model_copy(update={"candidates": rows})
    receipt = record.receipt if allow and fault != "missing-receipt" else None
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


def test_global_or_other_platform_status_is_not_a_windows_release() -> None:
    for fault in ("global", "other"):
        with pytest.raises(ValueError, match="Unconfirmed game release"):
            select(allow=False, fault=fault)
    item = select(allow=True, fault="other")
    assert item.entity_status == "released"
    check = item.release_context.assessment
    assert check and check.verdict == "insufficient" and not check.windows_full
    with pytest.raises(ValueError, match="Unconfirmed game release"):
        select(allow=True, fault="missing-receipt")
    with pytest.raises(ValueError, match="Conflicting official release dates"):
        select(allow=True, fault="late-date")
    with pytest.raises(ValueError, match="Unconfirmed game release"):
        select(allow=True, fault="late-early")


def test_legacy_observation_can_only_reconstruct_the_old_decision() -> None:
    target, lookup, trace, found, proof = declared()
    old = IdentityReleaseContext(releases=())
    assert old.model_dump() == {"first_release_date": None, "releases": ()}
    candidate = found.candidates[0].model_copy(update={"release_context": old})
    found = found.model_copy(update={"candidates": (candidate,)})
    proof = proof.model_copy(
        update={
            "observation": digest(found.model_dump(mode="json")),
            "candidate": digest(candidate.model_dump(mode="json")),
        }
    )

    def confirm(archived: bool) -> IdentityCandidate:
        return proof.confirm(
            lookup,
            target,
            trace,
            found,
            expected=proof.key,
            approved_lookup=lookup.key,
            owner=trace.owner,
            at=proof.at,
            _archived=archived,
        )

    assert confirm(True) == candidate
    with pytest.raises(ValueError, match="Unconfirmed game release"):
        confirm(False)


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
