"""Persistent bytes retain independent claims and fail closed across instances."""

from __future__ import annotations

import json
import threading
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import httpx
import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.publication.durable_visual_codec import (
    MAX_CACHE_BYTES,
    decode_bundle,
    encode_bundle,
)
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
    VisualUse,
    load_visual_configuration,
)
from game_market_intel.publication.web_images import WebPresentation
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_saved_visual_cache import prepare
    from test_saved_visual_configuration import NOW, visual_config
else:
    from tests.unit.test_saved_visual_cache import prepare
    from tests.unit.test_saved_visual_configuration import NOW, visual_config


def durable_config() -> SavedReportVisualConfiguration:
    return replace(
        visual_config(),
        version="saved-report-visual-v2",
        display_ends_at=NOW + timedelta(days=30),
    )


def test_v2_windows_do_not_expand_acquisition_or_v1() -> None:
    c = durable_config()
    assert load_visual_configuration({VISUAL_KEY: json.dumps(c.document())}) == c
    later = NOW + timedelta(days=2)
    assert not c.permits(
        c.owner_user_id, c.report_id, c.canonical_sha256, c.game_id, "web", later
    )
    assert c.permits_release(
        c.owner_user_id, c.report_id, c.canonical_sha256, c.game_id, "web", later
    )
    for cutoff in (NOW, NOW + timedelta(days=30, seconds=1)):
        bad = replace(c, display_ends_at=cutoff)
        with pytest.raises(ValueError):
            load_visual_configuration({VISUAL_KEY: json.dumps(bad.document())})
    with pytest.raises(ValueError):
        load_visual_configuration(
            {
                VISUAL_KEY: json.dumps(
                    replace(c, version="saved-report-visual-v1").document()
                ),
            }
        )


@pytest.mark.parametrize("first_use", ["web", "pdf"])
@pytest.mark.parametrize("manual", [False, True])
@pytest.mark.parametrize("held", [False, True])
def test_rebuild_and_current_session_release_without_new_network(
    first_use: str,
    manual: bool,
    held: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c = durable_config()
    if manual:
        c = replace(c, version="saved-report-visual-v3", display_ends_at=None)
    clock = [NOW]
    scenario = VisualScenario()
    secrets = MagicMock(return_value=("synthetic-client", "synthetic-secret"))
    claims: dict[str, UUID] = {}
    payloads: dict[str, bytes] = {}
    valid = [True]

    def check(config: object, use: str, claim: UUID, *, consume: bool = False) -> bool:
        assert config == c
        if not valid[0]:
            return False
        if consume:
            if use in claims:
                return False
            claims[use] = claim
        return claims.get(use) == claim

    def cache(
        config: object,
        use: str,
        action: str,
        claim: UUID | None = None,
        payload: bytes | None = None,
    ) -> bytes | None:
        assert config == c
        if not valid[0]:
            return None
        if action == "store":
            assert (
                claim == claims.get(use) and payload is not None and use not in payloads
            )
            payloads[use] = payload
            return b"\x01"
        if action == "check":
            return b"\x01" if use in payloads else None
        assert action == "load"
        return payloads.get(use)

    admission = MagicMock()
    admission.check.side_effect = check
    admission.cache.side_effect = cache

    def owner() -> SavedVisualDelivery:
        return SavedVisualDelivery(
            c,
            admission,
            secrets,
            lambda: clock[0],
            lambda: httpx.MockTransport(scenario.wire),
        )

    first = owner()
    order: tuple[VisualUse, VisualUse] = (
        ("web", "pdf") if first_use == "web" else ("pdf", "web")
    )
    originals = {}
    for use in order:
        bundle, reused = prepare(first, use)
        assert len(bundle.images) == 3 and not reused
        originals[use] = bundle
    first.close()
    calls = tuple(scenario.calls)
    assert scenario.calls.count("metadata") == 2 and scenario.calls.count("cdn") == 6
    clock[0] = NOW + timedelta(days=3650 if manual else 2)
    if held:
        policy = igdb_maintenance.IssuanceHold()
        policy.bind("a" * 64)
        monkeypatch.setattr(igdb_maintenance, "issuance", policy)
    rebuilt = owner()
    try:
        for use in order:
            bundle, reused = prepare(rebuilt, use)
            assert reused and bundle.images == originals[use].images
            assert bundle.requests == () and bundle.cleanup == "not_requested"
        with rebuilt.lease(
            "web",
            c.report_id,
            c.canonical_sha256,
            c.game_id,
            c.owner_user_id,
            threading.Event(),
        ) as work:
            bundle = work.prepare()
            capability = work.web_release()
            presentation = WebPresentation(capability, bundle)
            assert presentation.select(
                c.game_id, c.canonical_sha256, clock[0], c.owner_user_id
            )
            assert (capability.ends_at - capability.starts_at).total_seconds() <= 3600
            valid[0] = False
            assert not work.release_permitted()
            presentation.close()
        assert not prepare(rebuilt)[0].images
        valid[0] = True
        payloads["web"] = b"malformed"
        with pytest.raises(ValueError, match="private visual cache"):
            prepare(rebuilt)
        del payloads["web"]
        clock[0] = NOW
        assert not prepare(rebuilt)[0].images
        assert tuple(scenario.calls) == calls and secrets.call_count == 2
        if manual:
            clock[0] = NOW + timedelta(days=36500)
            assert prepare(rebuilt, "pdf")[0].images
        else:
            assert c.release_ends_at is not None
            clock[0] = c.release_ends_at
            assert not prepare(rebuilt, "pdf")[0].images
    finally:
        rebuilt.close()


def test_manual_custody_is_explicit_and_response_lease_stays_finite() -> None:
    c = replace(
        durable_config(), version="saved-report-visual-v3", display_ends_at=None
    )
    document = c.document()
    assert document["display_ends_at"] is None
    assert load_visual_configuration({VISUAL_KEY: json.dumps(document)}) == c
    later = NOW + timedelta(days=36500)
    assert c.release_ends_at is None
    assert c.release_deadline(later) == later + timedelta(hours=1)
    assert not c.permits(
        c.owner_user_id, c.report_id, c.canonical_sha256, c.game_id, "web", later
    )
    assert c.permits_release(
        c.owner_user_id, c.report_id, c.canonical_sha256, c.game_id, "web", later
    )
    for changed in (
        {k: v for k, v in document.items() if k != "display_ends_at"},
        document | {"version": "saved-report-visual-v2"},
        document | {"display_ends_at": "2099-01-01T00:00:00Z"},
        document | {"display_ends_at": "infinity"},
    ):
        with pytest.raises(ValueError):
            load_visual_configuration({VISUAL_KEY: json.dumps(changed)})


def test_codec_rejects_unbounded_untrusted_or_changed_bytes() -> None:
    c = durable_config()
    from game_market_intel.publication.assets import (
        IgdbPresentationAssets,
        VisualAdmission,
    )

    adapter = IgdbPresentationAssets(
        VisualAdmission(
            c.game_id,
            c.canonical_sha256,
            c.starts_at,
            c.ends_at,
            c.use_basis,
            True,
            True,
            True,
            c.owner_user_id,
        ),
        lambda: ("synthetic-client", "synthetic-secret"),
        clock=lambda: NOW,
        transport=httpx.MockTransport(VisualScenario().wire),
    )
    bundle = adapter.prepare(
        c.game_id, c.canonical_sha256, threading.Event(), owner_user_id=c.owner_user_id
    )
    encoded = encode_bundle(bundle, c)
    assert decode_bundle(encoded, c).images == bundle.images
    for bad in (
        b"",
        b"x" * (MAX_CACHE_BYTES + 1),
        encoded + b"x",
        encoded[:-1],
        b"x" + encoded[1:],
        encoded[:8] + b"\xff" * 4 + encoded[12:],
    ):
        with pytest.raises(ValueError):
            decode_bundle(bad, c)
    for changed in (
        replace(c, game_id=1),
        replace(c, use_basis="different"),
        replace(c, starts_at=NOW + timedelta(seconds=1)),
    ):
        with pytest.raises(ValueError):
            decode_bundle(encoded, changed)
