"""Versioned byte envelopes; token, fee and source bounds remain independent."""

from typing import Final

LEGACY_SYNTHESIS_BYTES: Final = 262_144
LEGACY_REVIEW_BYTES: Final = 524_288
LEGACY_WIRE_BYTES: Final = 1_048_576
LEGACY_SAVED_BYTES: Final = 1_048_576

# Candidate C aggregate: multilingual source text plus retained numeric proofs.
# Full wire includes ASCII JSON escaping, prompts and schemas, not just input.
C_SYNTHESIS_BYTES: Final = 2_097_152
C_REVIEW_BYTES: Final = 4_194_304
C_WIRE_BYTES: Final = 16_777_216
C_SAVED_BYTES: Final = 8_388_608
C_COST_VERSION = "strategic-core-gpt6-v3"
C_SYNTHETIC_COST_VERSION = "strategic-core-synthetic-v2"


def saved_byte_limit(schema_version: object) -> int:
    """Only the unpublished commercial document has the larger read envelope."""
    return (
        C_SAVED_BYTES
        if schema_version
        in {"saved_strategic_research_v5", "saved_strategic_research_v6"}
        else LEGACY_SAVED_BYTES
    )
