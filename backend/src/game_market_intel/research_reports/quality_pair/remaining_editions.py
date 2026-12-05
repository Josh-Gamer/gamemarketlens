"""Two first-edition comparisons with revalidated, localized finding fields."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import first_edition_manifest as previous

SAMPLES = tuple(
    replace(sample, start=start, review_localized_findings=True)
    for sample, start in zip(previous.SAMPLES[1:], (157, 163), strict=True)
)
NODES = tuple(n for sample in SAMPLES for n in sample.nodes)
BY_ORDINAL = {n.ordinal: sample for sample in SAMPLES for n in sample.nodes}
FINALS = {n.ordinal: BY_ORDINAL[n.ordinal] for n in NODES if n.role == "final_review"}
PREVIEWS = dict(enumerate(SAMPLES, 169))
MAXIMUM_NANO_USD = 2_898_096_000
ROOT = canonical_sha256(
    [
        "two-localized-first-editions-v1",
        [
            [
                sample.original,
                sample.report_hash,
                sample.previous_review,
                sample.receipts_sha256,
                [
                    [str(n.operation), n.role, n.language, n.output_cap, n.reserve]
                    for n in sample.nodes
                ],
            ]
            for sample in SAMPLES
        ],
    ]
)
