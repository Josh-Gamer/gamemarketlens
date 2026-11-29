"""One bounded comparison using the same Hollow Knight material for both arms."""

from uuid import UUID, uuid5

from .graph import HistoricalNode

ORIGINAL = "2dcaeffde238bcd1919a8189c3a9afbeae5232d6953d46973e402dcb8184b20e"
REPORT_HASH = "fba709de3e5d4839278f65b4215a503b6bfa73ff50cf45a1046386e2eaa26d0c"
DRAFT = "ffa3a960200d5c76ca5865940dc8d5611d24111e19ad434bcf12c8aa21a5a68a"
TRANSLATIONS = (
    "5af05850348bfb442348fdef3284c7a9a07733ffd23ad898154ab8b84e5c999b",
    "c57ee96c2439835df2b5a4ba2b0f0eecc83b2f849bdf03f35d5031a6dbf7dae1",
    "900a0c76339e99eb5e660e65f140271bf4df5fb92ef34f4b2546dd8d3447ef85",
)
PREDECESSOR = "2b1db6edba25b5fab4392b0812500c77b1df35f9688914f5c3a2110922196001"
MAXIMUM_NANO_USD = 2_675_276_000
_NAMESPACE = UUID("903cf94f-c830-4da5-b183-4acec96aa60c")


class HollowKnightNode(HistoricalNode):
    @property
    def operation(self) -> UUID:
        return uuid5(
            _NAMESPACE, f"{ORIGINAL}/{self.ordinal}/{self.role}/{self.language}"
        )


NODES = (
    HollowKnightNode(49, "shared", "strategy_draft", None, None, None),
    HollowKnightNode(50, "baseline", "strategy_review", None, None, None),
    HollowKnightNode(51, "shared", "language", "en", None, None),
    HollowKnightNode(52, "shared", "language", "zh-CN", None, None),
    HollowKnightNode(53, "shared", "language", "zh-TW", None, None),
    HollowKnightNode(54, "candidate", "content_review", None, None, None),
    HollowKnightNode(55, "candidate", "content_revision", None, 54, "revise"),
    HollowKnightNode(56, "candidate", "content_review", None, 55, "patched"),
    HollowKnightNode(57, "candidate", "final_review", "en", None, None),
    HollowKnightNode(58, "candidate", "final_review", "zh-CN", None, None),
    HollowKnightNode(59, "candidate", "final_review", "zh-TW", None, None),
)
