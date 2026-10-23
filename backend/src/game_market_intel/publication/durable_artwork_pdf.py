"""PDF uses saved artwork only; absence is an outcome, never an acquisition retry."""

from uuid import UUID

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.publication.saved_image_read import SavedImageInvalid

NOTES = {
    "not_started": "Artwork has not been prepared. The saved report remains readable.",
    "preparing": (
        "Artwork is still being prepared. Export again after its saved status is ready."
    ),
    "no_suitable_image": "No suitable artwork was found in the permitted preparation.",
    "fetch_failed": (
        "Artwork could not be retrieved. The saved text report is retained."
    ),
    "save_failed": "Artwork could not be saved. The saved text report is retained.",
    "expired": "The original artwork permission or retention period has ended.",
    "revoked": "Permission for this artwork has been withdrawn.",
    "unknown": (
        "The artwork attempt has no confirmed saved result. "
        "No new acquisition was made."
    ),
    "unavailable": (
        "Artwork is unavailable under the current report or source permissions."
    ),
}


class DurablePdfArtwork:
    def __init__(
        self,
        delivery: PrivateSavedVisualDelivery,
        report: str,
        digest: str,
        game: int,
        owner: UUID,
    ) -> None:
        self.delivery = delivery
        self.binding = (owner, report, digest, game)
        self.reader = delivery.read_saved("pdf", report, digest, game, owner)
        self.bundle = AssetBundle()

    def prepare(self) -> AssetBundle:
        state = "unknown"
        try:
            if self.reader.load() == "available":
                self.bundle = self.reader.bundle
                return self.bundle
            state = self.delivery.admission.artwork_status(*self.binding, "pdf").state
        except SavedImageInvalid:
            state = "unknown"
        self.bundle = AssetBundle(status=NOTES.get(state, NOTES["unknown"]))
        return self.bundle

    def release_permitted(self) -> bool:
        return not self.bundle.images or self.reader.recheck() == "available"

    def close(self) -> None:
        self.reader.close()
        self.bundle = AssetBundle()
