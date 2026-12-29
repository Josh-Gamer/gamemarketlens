"""Verify the decoded position-zero history against independent registration pins."""

from collections.abc import Mapping, Sequence
from uuid import UUID

from sqlalchemy import Connection

from game_market_intel.services import experiment_preview_lineage as lineage
from game_market_intel.storage.postgresql.preview_history_fourth import decode
from game_market_intel.storage.postgresql.preview_history_visibility import read_visible


def verify_guarded_preview(
    connection: Connection,
    history: tuple[lineage.Panel, ...],
    anchors: tuple[lineage.Anchor, ...],
    *,
    owner: UUID,
    old_study: UUID,
    old_task: UUID,
    ledger_pin: str,
    fourth_seal: str,
) -> lineage.Exclusion:
    """Compose the same-snapshot history check, never issue a reading permit."""
    rows = read_visible(
        connection,
        owner=owner,
        old_study=old_study,
        old_task=old_task,
        ledger_pin=ledger_pin,
        fourth_seal=fourth_seal,
    )
    return verify_preview(
        history,
        anchors,
        rows,
        owner=owner,
        old_study=old_study,
        old_task=old_task,
        ledger_pin=ledger_pin,
        fourth_seal=fourth_seal,
    )


def project(
    rows: Sequence[Mapping[str, object]],
    *,
    owner: UUID,
    old_study: UUID,
    old_task: UUID,
    ledger_pin: str,
    fourth_seal: str,
) -> lineage.FourthEvidence:
    """Decode one restricted result. Only verify_preview validates the full chain."""
    records = decode(rows)
    proof = lineage.FourthEvidence.model_validate(records)
    seals = (proof.enrollment.seal, proof.plan.seal, proof.preview.old_seal)
    if seals != (fourth_seal,) * 3:
        raise ValueError("Different fourth registration seal.")
    for link, n in ((proof.enrollment, 4), (proof.successor, 5)):
        if (
            link.singleton != n
            or link.owner_id != owner
            or link.old_study != old_study
            or link.old_task != old_task
            or link.ledger_pin != ledger_pin
        ):
            raise ValueError("Foreign fourth history.")
    if (proof.preview.owner_id, proof.preview.ledger_pin) != (owner, ledger_pin):
        raise ValueError("Foreign fourth history.")
    return proof


def verify_preview(
    history: tuple[lineage.Panel, ...],
    anchors: tuple[lineage.Anchor, ...],
    rows: Sequence[Mapping[str, object]],
    *,
    owner: UUID,
    old_study: UUID,
    old_task: UUID,
    ledger_pin: str,
    fourth_seal: str,
) -> lineage.Exclusion:
    """Position zero accepts independent anchors only for the other generations."""
    expected = (3, 5, 6, 7, 8, 9, 10, 11)
    if (
        type(anchors) is not tuple
        or any(type(item) is not lineage.Anchor for item in anchors)
        or tuple(item.singleton for item in anchors) != expected
    ):
        raise ValueError("Unexpected preview anchors.")
    fourth = project(
        rows,
        owner=owner,
        old_study=old_study,
        old_task=old_task,
        ledger_pin=ledger_pin,
        fourth_seal=fourth_seal,
    )
    return lineage.verify_lineage(history, (anchors[0], fourth, *anchors[1:]))
