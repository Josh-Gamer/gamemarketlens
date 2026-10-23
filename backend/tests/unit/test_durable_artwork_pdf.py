"""SC42 PDF artwork reads saved bytes without obtaining another image allowance."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock

import pytest

from game_market_intel.publication.artwork_status import ArtworkStatus
from game_market_intel.publication.durable_artwork_pdf import NOTES, DurablePdfArtwork
from game_market_intel.publication.image_copy import COPY, image_status
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.publication.saved_image_read import (
    SavedImageRead,
    SavedImageSnapshot,
)
from game_market_intel.research_reports.report_language import ReportLanguage

if TYPE_CHECKING:
    from test_durable_visual_cache import durable_config
    from test_saved_image_read import payload
    from test_saved_visual_configuration import NOW
else:
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_saved_image_read import payload
    from tests.unit.test_saved_visual_configuration import NOW


def artwork(
    reader: SavedImageRead, state: str = "unknown"
) -> tuple[DurablePdfArtwork, MagicMock]:
    config = durable_config()
    delivery = MagicMock(spec=PrivateSavedVisualDelivery)
    delivery.durable_artwork = True
    delivery.read_saved.return_value = reader
    delivery.admission = Mock()
    delivery.admission.artwork_status.return_value = ArtworkStatus.model_validate(
        {"state": state, "can_prepare": state == "not_started"}
    )
    delivery.lease.side_effect = AssertionError("PDF must not acquire artwork")
    delivery.credentials = Mock(side_effect=AssertionError("No credential access"))
    delivery.transport = Mock(side_effect=AssertionError("No provider access"))
    work = DurablePdfArtwork(
        delivery,
        config.report_id,
        config.canonical_sha256,
        config.game_id,
        config.owner_user_id,
    )
    delivery.read_saved.assert_called_once_with(
        "pdf",
        config.report_id,
        config.canonical_sha256,
        config.game_id,
        config.owner_user_id,
    )
    return work, delivery


def no_acquisition(delivery: MagicMock) -> None:
    delivery.lease.assert_not_called()
    delivery.credentials.assert_not_called()
    delivery.transport.assert_not_called()
    delivery.admission.configuration.assert_not_called()
    delivery.admission.check.assert_not_called()


@pytest.mark.parametrize("state", list(NOTES))
@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_absent_artwork_keeps_truthful_localized_status_without_acquisition(
    state: str,
    language: ReportLanguage,
) -> None:
    config = durable_config()
    reader = SavedImageRead(
        lambda check: SavedImageSnapshot("not_saved"),
        lambda: NOW,
        owner=config.owner_user_id,
        report=config.report_id,
        digest=config.canonical_sha256,
        game=config.game_id,
        use="pdf",
    )
    work, delivery = artwork(reader, state)
    try:
        bundle = work.prepare()
        assert not bundle.images and bundle.status == NOTES[state]
        assert bundle.requests == ()
        rendered = image_status(language, bundle.status)
        if language == "en":
            assert rendered == NOTES[state]
        else:
            assert rendered == COPY[NOTES[state]][0 if language == "zh-CN" else 1]
            assert rendered != NOTES[state]
        assert work.release_permitted()
        delivery.admission.artwork_status.assert_called_once_with(
            config.owner_user_id,
            config.report_id,
            config.canonical_sha256,
            config.game_id,
            "pdf",
        )
        no_acquisition(delivery)
    finally:
        work.close()
    assert not work.bundle.images and not reader.bundle.images


def test_saved_pdf_artwork_rechecks_revocation_and_clears_bytes() -> None:
    config = durable_config()
    current = [SavedImageSnapshot("available", config)]
    reads: list[bool] = []

    def read(check: bool) -> SavedImageSnapshot:
        reads.append(check)
        return (
            current[0] if check else SavedImageSnapshot("available", config, payload())
        )

    reader = SavedImageRead(
        read,
        lambda: NOW,
        owner=config.owner_user_id,
        report=config.report_id,
        digest=config.canonical_sha256,
        game=config.game_id,
        use="pdf",
    )
    work, delivery = artwork(reader)
    try:
        bundle = work.prepare()
        assert len(bundle.images) == 1 and bundle.requests == ()
        assert work.release_permitted()
        current[0] = SavedImageSnapshot("denied")
        assert not work.release_permitted()
        assert reads == [False, True, True]
        delivery.admission.artwork_status.assert_not_called()
        no_acquisition(delivery)
    finally:
        work.close()
    assert not work.bundle.images and not reader.bundle.images
    assert reader.configuration is None


def test_corrupt_saved_pdf_bytes_are_unknown_and_cannot_be_reacquired() -> None:
    config = durable_config()
    reader = SavedImageRead(
        lambda check: SavedImageSnapshot("available", config, b"corrupt-cache"),
        lambda: NOW,
        owner=config.owner_user_id,
        report=config.report_id,
        digest=config.canonical_sha256,
        game=config.game_id,
        use="pdf",
    )
    work, delivery = artwork(reader, "ready")
    try:
        bundle = work.prepare()
        assert not bundle.images and bundle.status == NOTES["unknown"]
        delivery.admission.artwork_status.assert_not_called()
        no_acquisition(delivery)
    finally:
        work.close()
