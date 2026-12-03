"""One fixed successor review of one saved report and its two commercial facts."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import saved_manifest
from .cohort_manifest import VALLEY
from .saved_estimate import REFERENCES

SAMPLE = replace(VALLEY, start=94)
NODES = SAMPLE.nodes
MAXIMUM_NANO_USD = 1_449_048_000
ROOT = canonical_sha256(
    {
        "rules": "valley_independent_passages_and_scoped_estimates_v1",
        "report": SAMPLE.report_hash,
        "original": SAMPLE.original,
        "analysis": saved_manifest.ANALYSIS,
        "english": saved_manifest.ENGLISH,
        "input": saved_manifest.COMMON_EDITION,
        "shared_receipts": SAMPLE.receipts_sha256,
        "commercial_refs": sorted(REFERENCES),
        "nodes": [
            [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
            for n in NODES
        ],
        "maximum_nano_usd": MAXIMUM_NANO_USD,
    }
)
