"""SC117. Two independent returns, each bound to its own sealed language pair."""

from hashlib import sha256

from ..model_recovery import canonical_sha256
from . import after_final_manifest as prior

# Only the two owned, closed revision/review pairs. No remaining SC116 action
# may be dispatched again by this manifest.
PINS = {
    211: "ebdef451dc1fe96c9ae6a064060ff51b63aa8f8815c693cfbd856e62149f2082",
    212: "e38fe461b0feb06270286d39887e990f9c323bb85b1d834927d6ef2cce562b04",
    213: "8de61b24f5bd42686cadb988512fbb3e5f78dbaf4a55b8fb8c37184df11c582a",
    214: "17496197ac4c199d1c4b2bc7c0db6cad544612f4fec0821554c9cc30fb34b48b",
}
GROUPS = (
    prior.Group(223, 200, "zh-TW", ("f-comparisons",)),
    prior.Group(225, 206, "en", ("claim-96d8dd7c6103",)),
)
PREVIOUS = {223: prior.FINALS[212], 225: prior.FINALS[214]}
NODES = tuple(n for g in GROUPS for n in g.nodes)
BY_ORDINAL = {n.ordinal: g for g in GROUPS for n in g.nodes}
PREVIEWS = {227: GROUPS[0], 228: GROUPS[1]}
FINALS = {g.start + 1: g for g in GROUPS}
MAXIMUM_NANO_USD = 995_728_000
ROOT = canonical_sha256(
    [
        "edition-scope-v1",
        prior.ROOT,
        sorted(PINS.items()),
        [[g.parent, PREVIOUS[g.start].start, g.language, g.targets] for g in GROUPS],
        [
            [str(n.operation), n.ordinal, n.role, n.language, n.output_cap, n.reserve]
            for n in NODES
        ],
    ]
)


def matches(ordinal: int, request: str, observation: str, parsed: str) -> bool:
    return (
        PINS.get(ordinal)
        == sha256(":".join((request, observation, parsed)).encode()).hexdigest()
    )
