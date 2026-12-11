"""One bounded first-delivery comparison on the two saved blind-study originals."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import after_final_manifest, blind_manifest
from .cohort_manifest import Sample

# Replay the shared and content decisions on their original operation IDs.
# Only the language finals and their conditional corrections receive new IDs.
FIRST_LANGUAGE = {blind_manifest.HIKE: 229, blind_manifest.CITIES: 238}


def sample(original: blind_manifest.Original, count: int) -> Sample:
    return replace(
        original.sample(count),
        first_language_ordinal=FIRST_LANGUAGE[original],
        repair_language_finals=True,
        final_reading_version=1,
    )


NODES = tuple(
    node
    for original in FIRST_LANGUAGE
    for node in sample(original, original.claims).nodes[3:]
)
BY_ORDINAL = {
    node.ordinal: original
    for original in FIRST_LANGUAGE
    for node in sample(original, original.claims).nodes[3:]
}
FINALS = {
    ordinal: original
    for ordinal, original in BY_ORDINAL.items()
    if ordinal < FIRST_LANGUAGE[original] + 3
}


def following(ordinal: int) -> tuple[int, ...]:
    first = FIRST_LANGUAGE[BY_ORDINAL[ordinal]]
    offset = ordinal - first
    if offset < 2:
        return (ordinal + 1,)
    # After all three finals, each language may have zero or one correction.
    revisions = tuple(first + i for i in (3, 5, 7) if first + i > ordinal)
    if offset in (3, 5, 7):
        return (ordinal + 1, *revisions)
    return revisions


PREVIEWS = {247: blind_manifest.HIKE, 248: blind_manifest.CITIES}
# Separate delivery of the nine settled ballots from the closed first reading.
REDELIVERY_SAMPLE = blind_manifest.HIKE
REDELIVERY_TERMINAL = 237
REDELIVERY_CHAIN = "850af0a82a6aa16bc6d0950c3005018170b7743720332b25086d8dc0822cc8af"

MAXIMUM_NANO_USD = 4_443_912_000
ROOT = canonical_sha256(
    [
        "before-first-delivery-v1",
        blind_manifest.ROOT,
        sorted(after_final_manifest.PINS.items()),
        [
            [
                n.ordinal,
                str(n.operation),
                n.language,
                n.role,
                n.gate,
                n.trigger,
                n.reserve,
            ]
            for n in NODES
        ],
    ]
)
