"""One sequential Clockwork Orchard trial. Ordinals, protected triggers and
reserves are fixed.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid5

NAMESPACE = UUID("978a7b08-65c4-48aa-bf7c-cf13550afe57")
# Frozen role caps for reproducing historical study requests and migrations.
LANGUAGE_FINAL_OUTPUT_TOKENS = 16_384
OUTPUT = {
    "extraction": 4096,
    "synthesis": 6144,
    "strategy_draft": 16384,
    "strategy_review": 8192,
    "language": 32768,
    "content_review": 8192,
    "content_revision": 22528,
    "final_review": 8192,
    "language_revision": 32768,
}
LANGUAGES = ("en", "zh-CN", "zh-TW")


@dataclass(frozen=True)
class Node:
    ordinal: int
    arm: str
    role: str
    language: str | None
    gate: int | None
    trigger: str | None

    @property
    def operation(self) -> UUID:
        return uuid5(
            NAMESPACE, f"{self.ordinal}/{self.arm}/{self.role}/{self.language}"
        )

    @property
    def output_cap(self) -> int:
        if self.role == "final_review":
            return LANGUAGE_FINAL_OUTPUT_TOKENS
        return OUTPUT[self.role]

    @property
    def reserve(self) -> int:
        return 922000 * 250 + self.output_cap * 750


class HistoricalNode(Node):
    """Earlier ledgers keep their original wire hashes and reserves."""

    @property
    def output_cap(self) -> int:
        return OUTPUT[self.role]


def nodes() -> tuple[Node, ...]:
    result: list[Node] = []

    def add(
        arm: str,
        role: str,
        language: str | None = None,
        gate: int | None = None,
        trigger: str | None = None,
    ) -> int:
        row = HistoricalNode(len(result) + 1, arm, role, language, gate, trigger)
        result.append(row)
        return row.ordinal

    for role in ("extraction", "synthesis", "strategy_draft"):
        add("shared", role)
    add("baseline", "strategy_review")
    for lang in LANGUAGES:
        add("baseline", "language", lang)
    review = add("candidate", "content_review")
    revise = add("candidate", "content_revision", gate=review, trigger="revise")
    add("candidate", "content_review", gate=revise, trigger="patched")
    for lang in LANGUAGES:
        add("candidate", "language", lang)
        review = add("candidate", "final_review", lang)
        revise = add("candidate", "language_revision", lang, review, "revise")
        add("candidate", "final_review", lang, revise, "patched")
    return tuple(result)


NODES: tuple[Node, ...] = nodes()
