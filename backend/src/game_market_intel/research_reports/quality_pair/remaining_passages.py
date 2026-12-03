"""Fixed language ballots extending the four already delivered comparisons."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import scoped_passage_finals as previous
from .scoped_reading_manifest import SETTLED

KONSOLIFIN = {"claim-4e860e1e999e": ("fact-3dff322977a7", "KonsoliFIN")}
PASTE = {"claim-5ac1eae32d0e": ("fact-c6aabe76dabe", "Paste Magazine")}
FEEDBACK = {
    "claim-1c4c93048526": ("fact-9c9d72108906", "Steam"),
    "claim-a58ea7eef45c": ("fact-1cfecd8a8a98", "Steam"),
}
TARGETS = {
    119: {**PASTE, **KONSOLIFIN},
    120: KONSOLIFIN,
    121: KONSOLIFIN,
    122: FEEDBACK,
}
PRECEDING = {119: 111, 120: 112, 121: 113, 122: 114}
FINALS = {
    number: replace(parent, node=replace(parent.node, ordinal=number))
    for number, prior in PRECEDING.items()
    for parent in (previous.BY_ORDINAL[prior],)
}
ROOT = canonical_sha256(
    {
        "rules": "remaining_saved_critic_and_player_feedback_v1",
        "previous_comparisons": previous.ROOT,
        "cases": [
            [
                str(final.node.operation),
                final.node.language,
                final.sample.original,
                final.request,
                SETTLED[PRECEDING[number]],
                TARGETS[number],
                final.node.output_cap,
                final.node.reserve,
            ]
            for number, final in FINALS.items()
        ],
    }
)
