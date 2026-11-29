"""One four-item English repair, then the first two Chinese language finals."""

from .graph import LANGUAGES
from .hollow_final_manifest import LanguageFinalNode

PARENT = "9bebed7de42ea1f536b79b3401776477423aa46a6bcd9af8646556aa76b55add"
REQUEST = "5e224fc9c2a2499589c59ae06a45fb39cef6ae7f8e8b55b3419383e512043c8f"
OBSERVATION = "db9f0dd14ed5c2a6dc25fb6b6d1247825be83e68052f84b1c6189d42aa6f6405"
# SC91's historical OBSERVATION value is the edition digest. Its migration
# must continue to reproduce that catalog. Live receipt matching uses the
# independently read response digest from the original finance observation.
LEDGER_RESPONSE_SHA256 = (
    "594fa3023cd633ddad6e12713078c214388ab39f9dacabd7c625ff9cd33f9523"
)
DECODED = "6d8de2346c7f751aeaa473f6bdad72548c3c4492f6dae76c192f6366cb6944cb"
MAXIMUM_NANO_USD = 728_364_000
TARGETS = frozenset(
    {
        "claim-5617370f3365",
        "claim-fd3420cf510a",
        "claim-30b0e7bd8f45",
        "claim-88a8fb92132c",
    }
)
NODES = tuple(
    LanguageFinalNode(ordinal, "candidate", "final_review", language, None, None)
    for ordinal, language in enumerate(LANGUAGES, 64)
)
