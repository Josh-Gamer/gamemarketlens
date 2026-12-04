"""One owner-bound trial of first reader editions on three saved originals."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import cohort_manifest

# SC105 preview actions occupy 123–126. Never reuse a paid operation identity.
SAMPLES = tuple(
    replace(
        previous,
        start=start,
        review_localized_quotes=True,
        review_standalone_feedback=True,
        review_feedback_placement=True,
        bind_duplicate_readings=True,
        attribute_critic_analysis=True,
    )
    for previous, start in zip(cohort_manifest.SAMPLES, (127, 133, 139), strict=True)
)
NODES = tuple(node for sample in SAMPLES for node in sample.nodes)
BY_ORDINAL = {node.ordinal: sample for sample in SAMPLES for node in sample.nodes}
FINALS = {
    node.ordinal: sample
    for sample in SAMPLES
    for node in sample.nodes
    if node.role == "final_review"
}
PREVIEWS = dict(enumerate(SAMPLES, 145))
MAXIMUM_NANO_USD = 4_347_144_000
ROOT = canonical_sha256(
    [
        "three-game-first-editions-v1",
        [
            [
                s.original,
                s.report_hash,
                s.previous_review,
                s.receipts_sha256,
                [
                    [str(n.operation), n.role, n.language, n.output_cap, n.reserve]
                    for n in s.nodes
                ],
            ]
            for s in SAMPLES
        ],
    ]
)
