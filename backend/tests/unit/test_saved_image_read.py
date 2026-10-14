"""Saved-only recovery cannot spend either image acquisition claim."""

from __future__ import annotations

import base64
import json
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.api.bff_visual_receipt import saved_image_headers
from game_market_intel.publication.assets import SIZES, AssetBundle, safe_image
from game_market_intel.publication.durable_visual_codec import encode_bundle
from game_market_intel.publication.saved_image_read import (
    SavedImageRead,
    SavedImageSnapshot,
)
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.publication.visual_configuration import VisualUse
from tools.verification.publication_fixtures import visual

if TYPE_CHECKING:
    from test_durable_visual_cache import durable_config
    from test_saved_visual_configuration import NOW
else:
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_saved_visual_configuration import NOW


def payload() -> bytes:
    c = durable_config()
    image = safe_image(
        visual(),
        game_id=c.game_id,
        kind="artwork",
        asset_id=1,
        image_id="original-synthetic",
        size=SIZES["artwork"],
        fetched_at=NOW,
        use_basis=c.use_basis,
    )
    return encode_bundle(AssetBundle(images=(image,)), c)


@pytest.mark.parametrize("use", ["web", "pdf"])
@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("manual", [False, True])
def test_read_never_acquires_even_when_original_claim_is_unused(
    use: VisualUse,
    cached: bool,
    manual: bool,
) -> None:
    c = durable_config()
    if manual:
        c = replace(c, version="saved-report-visual-v3", display_ends_at=None)
    admission = MagicMock()
    admission.cache.side_effect = lambda config, purpose, action: (
        (b"\x01" if action == "check" else payload()) if cached else None
    )
    secrets = MagicMock(side_effect=AssertionError("Credential access forbidden"))
    network = MagicMock(side_effect=AssertionError("Provider access forbidden"))
    owner = SavedVisualDelivery(c, admission, secrets, lambda: NOW, network)
    read = owner.read_saved(
        use, c.report_id, c.canonical_sha256, c.game_id, c.owner_user_id
    )
    try:
        assert read.load() == ("available" if cached else "not_saved")
        if cached:
            assert read.recheck() == "available"
            assert len(read.bundle.images) == 1 and read.bundle.requests == ()
            receipt = json.loads(
                base64.urlsafe_b64decode(
                    saved_image_headers(
                        read,
                        b"safe",
                        expires=c.release_deadline(NOW).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    )["X-GML-Visual-Receipt"],
                )
            )
            assert receipt["consumed"] is False and receipt["cache_reused"] is True
            assert receipt["requests"] == {} and receipt["cleanup"] == "not_requested"
        assert all(
            call.args[2] in ("load", "check") for call in admission.cache.call_args_list
        )
        admission.check.assert_not_called()
        secrets.assert_not_called()
        network.assert_not_called()
    finally:
        read.close()
        owner.close()
    assert not read.bundle.images and read.configuration is None


@pytest.mark.parametrize("state", ["not_saved", "expired", "denied", "changed"])
def test_closed_finite_states_never_contain_private_bytes(state: str) -> None:
    assert SavedImageSnapshot.parse((state, None, None), check=False).state == state
    for document, data in (({}, None), (None, b"private"), ({}, b"private")):
        with pytest.raises(ValueError):
            SavedImageSnapshot.parse((state, document, data), check=False)


def test_projection_requires_bounded_payload_and_check_returns_no_bytes() -> None:
    c = durable_config()
    assert (
        SavedImageSnapshot.parse(
            ("available", c.document(), payload()), check=False
        ).configuration
        == c
    )
    assert (
        SavedImageSnapshot.parse(("available", c.document(), None), check=True).payload
        is None
    )
    for row, check in (
        (("unknown", None, None), False),
        (("available", c.document(), None), False),
        (("available", c.document(), b"not allowed in check"), True),
        (("available", {}, b"broken"), False),
    ):
        with pytest.raises(ValueError):
            SavedImageSnapshot.parse(row, check=check)


@pytest.mark.parametrize(
    "change", ["owner", "report", "digest", "game", "expired", "revoked"]
)
def test_final_release_rechecks_identity_permission_and_time(change: str) -> None:
    c = durable_config()
    clock = [NOW]
    current = [SavedImageSnapshot("available", c)]
    read = SavedImageRead(
        lambda check: (
            current[0] if check else SavedImageSnapshot("available", c, payload())
        ),
        lambda: clock[0],
        owner=c.owner_user_id,
        report=c.report_id,
        digest=c.canonical_sha256,
        game=c.game_id,
        use="web",
    )
    assert read.load() == "available"
    if change == "expired":
        assert c.release_ends_at is not None
        clock[0] = c.release_ends_at
    elif change == "revoked":
        current[0] = SavedImageSnapshot("denied")
    else:
        changed = (
            replace(c, owner_user_id=UUID(int=999))
            if change == "owner"
            else replace(c, report_id="report-ffffffffffff")
            if change == "report"
            else replace(c, canonical_sha256="b" * 64)
            if change == "digest"
            else replace(c, game_id=1)
        )
        current[0] = SavedImageSnapshot("available", changed)
    assert read.recheck() != "available"
    with pytest.raises(ValueError):
        read.presentation()
    read.close()


def test_failed_reread_discards_previously_decoded_private_bytes() -> None:
    c = durable_config()
    current = [SavedImageSnapshot("available", c, payload())]
    read = SavedImageRead(
        lambda check: current[0],
        lambda: NOW,
        owner=c.owner_user_id,
        report=c.report_id,
        digest=c.canonical_sha256,
        game=c.game_id,
        use="web",
    )
    assert read.load() == "available" and read.bundle.images
    current[0] = SavedImageSnapshot("available", c, b"invalid")
    with pytest.raises(ValueError, match="Invalid private visual cache"):
        read.load()
    assert not read.bundle.images and read.configuration is None


def test_corrupt_saved_bytes_fail_without_falling_back_to_acquisition() -> None:
    c = durable_config()
    read = SavedImageRead(
        lambda check: SavedImageSnapshot("available", c, b"invalid"),
        lambda: NOW,
        owner=c.owner_user_id,
        report=c.report_id,
        digest=c.canonical_sha256,
        game=c.game_id,
        use="web",
    )
    with pytest.raises(ValueError, match="Invalid private visual cache"):
        read.load()
    assert not read.bundle.images
    read.close()
