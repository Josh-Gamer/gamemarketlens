"""Three new language finals bound to the closed Hollow Knight study."""

from .graph import LANGUAGES
from .hollow_knight_manifest import HollowKnightNode
from .language_final import OUTPUT_TOKENS

PARENT = "d06c5fb7ddf028151801b18d8cfc1ff5ce6178299db2cdf9bf9be5853721941a"
ORIGINAL_ENGLISH_REQUEST = (
    "31414e76019a7e2d9a9bc3181d5d3455c7ec1bbe2615848f6e9c55eb98c54ca1"
)
MAXIMUM_NANO_USD = 728_364_000


class LanguageFinalNode(HollowKnightNode):
    @property
    def output_cap(self) -> int:
        return OUTPUT_TOKENS


NODES = tuple(
    LanguageFinalNode(ordinal, "candidate", "final_review", language, None, None)
    for ordinal, language in enumerate(LANGUAGES, 60)
)
