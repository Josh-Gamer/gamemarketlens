"""One bounded comparison using the same Factorio material for both arms."""

from uuid import UUID, uuid5

from .graph import HistoricalNode

ORIGINAL = "7e9df9f18546e3ced4f4129895673878570e091f9eb2823489d6343649c7a67c"
REPORT_HASH = "e8c9026a1b8f98412315152121bc235f602f960894d59275941b61dd99acc127"
DRAFT = "7b3272f72544a59141f0f8941cd90a01ddbf76cb3011e2a82ef4f1122665bc22"
TRANSLATIONS = (
    "d7a9357013530316a4cb698f7be1c7ca39d798f25096c8609cebbf5cef83f9d6",
    "fe3eeca3c99e9d5d22999797d5c583e6414ef2781ce3cebb75ed9e96c19142a7",
    "982bb5116b9aa889c342f7d52a1ed9df420346b8416035623773a91b8bb58d8a",
)
PREDECESSOR = "35c6ae3e6c9a383f6e41d80783907fa6328e372179ecc0bbcac210d8fb746d36"
MAXIMUM_NANO_USD = 2_675_276_000
_NAMESPACE = UUID("903cf94f-c830-4da5-b183-4acec96aa60c")


class FactorioNode(HistoricalNode):
    @property
    def operation(self) -> UUID:
        return uuid5(
            _NAMESPACE, f"{ORIGINAL}/{self.ordinal}/{self.role}/{self.language}"
        )


NODES = (
    FactorioNode(38, "shared", "strategy_draft", None, None, None),
    FactorioNode(39, "baseline", "strategy_review", None, None, None),
    FactorioNode(40, "shared", "language", "en", None, None),
    FactorioNode(41, "shared", "language", "zh-CN", None, None),
    FactorioNode(42, "shared", "language", "zh-TW", None, None),
    FactorioNode(43, "candidate", "content_review", None, None, None),
    FactorioNode(44, "candidate", "content_revision", None, 43, "revise"),
    FactorioNode(45, "candidate", "content_review", None, 44, "patched"),
    FactorioNode(46, "candidate", "final_review", "en", None, None),
    FactorioNode(47, "candidate", "final_review", "zh-CN", None, None),
    FactorioNode(48, "candidate", "final_review", "zh-TW", None, None),
)
