"""Synthetic position-zero sizing only. No ballot reader or execution grant.

The caller owns the protected snapshot and the frozen input commitment.
The commitment binds the projected panel and request to the independent
registration metadata. It does not replace the fourth-generation SQL guard.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid5

from sqlalchemy import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_review_wire import (
    VERSION,
    ReviewWire,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    Request,
    Round,
)
from game_market_intel.research_reports.strategy_contract import Hash

from . import experiment_preview_lineage as lineage
from .experiment_panel_preflight import _block_schema, _measure, _sides
from .experiment_preview_fourth import verify_guarded_preview


@dataclass(frozen=True, slots=True, repr=False)
class Sizing:
    exclusion: lineage.Exclusion
    candidates: int
    directions: int
    largest: int
    limit: int
    commitment: Hash


def measure_position_zero(
    connection: Connection,
    panel: CitedPanel,
    history: tuple[lineage.Panel, ...],
    anchors: tuple[lineage.Anchor, ...],
    *,
    request: UUID,
    fourth_seal: Hash,
    expected: Hash,
    at: datetime,
) -> Sizing:
    """Size both orders in memory. Never accept a precomputed exclusion or votes."""
    if (
        type(panel) is not CitedPanel
        or panel.synthetic is not True
        or panel.inherited is not None
        or panel.blocks is not True
        or panel.inline is not False
    ):
        raise PermissionError("Synthetic position-zero projection required.")
    require_utc(at)
    if (
        type(request) is not UUID
        or not request.int
        or type(history) is not tuple
        or len(history) != 9
        or any(type(item) is not lineage.Panel for item in history)
        or type(anchors) is not tuple
        or len(anchors) != 8
        or any(type(anchor) is not lineage.Anchor for anchor in anchors)
        or type(fourth_seal) is not str
        or type(expected) is not str
        or panel.batch.owner != anchors[0].owner
        or not panel.opened <= at < panel.batch.closes
        or any(not case.plan.at <= at < case.plan.deadline for case in panel.cases)
    ):
        raise ValueError("Invalid position-zero scope.")
    scope = digest(
        [
            "position-zero-input-v1",
            str(request),
            panel.key,
            fourth_seal,
            [a.model_dump(mode="json") for a in anchors],
        ]
    )
    if scope != expected:
        raise ValueError("Different position-zero registration.")
    origin = anchors[0]
    exclusion = verify_guarded_preview(
        connection,
        history,
        anchors,
        owner=origin.owner,
        old_study=origin.old_study,
        old_task=origin.old_task,
        ledger_pin=origin.ledger_pin,
        fourth_seal=fourth_seal,
    )
    if (
        type(exclusion) is not lineage.Exclusion
        or exclusion.excluded != (1, 2, 3)
        or exclusion.original_seals_reverified
        or exclusion.fourth_binding_reverified
        or exclusion.new_cost != 0
        or exclusion.authorized
    ):
        raise ValueError("Unexpected inherited exclusion.")
    prior = {origin.owner, origin.old_task, origin.old_study}
    for item in history:
        prior.update((item.study, item.ticket, item.sample))
        prior.update(row.operation for row in item.positions)
    operations = {uuid5(request, f"blind-v1/{pos}") for pos in range(4, 37)}
    identities = operations | {request}
    if len(identities) != 34 or not prior.isdisjoint(identities):
        raise ValueError("Reused position-zero identity.")

    probes: list[tuple[Hash, int, int]] = []

    def record(pos: int, ask: Request, native: Row, size: int) -> None:
        number, side = divmod(len(probes), 2)
        if (
            pos != 4 + number
            or pos > 36
            or ask.packet.assignment.candidate != ("left", "right")[side]
            or ask.nonce != _sides(request, pos)[side]
        ):
            raise ValueError("Misordered position-zero probe.")
        phase, local = divmod(pos - 1, 18)
        game, within = divmod(local, 9)
        language, role = divmod(within, 3)
        view = ask.packet.assignment.display
        case = panel.cases[game]
        stage: Round = "raw" if phase else "first_visible"
        locale = tuple(LOCALE)[language]
        roster = panel.roster(stage, case.inputs.spec.sample, locale)
        if (
            ask.sample != case.inputs.spec.sample
            or ask.ordinal != 1 + phase * 9 + within
            or view.freeze != case.plan.key
            or view.stage != stage
            or view.language != locale
            or view.reviewer != roster[role]
        ):
            raise ValueError("Foreign position-zero probe.")
        wire = ReviewWire.build(ask, uuid5(request, f"blind-v1/{pos}"), synthetic=True)
        wire.verify_envelope(ask, native)
        _block_schema(wire.envelope["text"]["format"]["schema"], "candidate")
        probes.append((wire.commitment, size, len(wire.body)))

    native = _measure(
        panel, request, calibrated_cost_policy(synthetic=True), synthetic_check=record
    )
    if (
        native.candidates != 33
        or native.limit != blind_wire.POLICY.limit
        or len(probes) != 66
        or len({pin for pin, _, _ in probes}) != 66
        or max(size for _, size, _ in probes) != native.largest
    ):
        raise ValueError("Incomplete position-zero sizing.")
    return Sizing(
        exclusion,
        native.candidates,
        len(probes),
        max(size for _, _, size in probes),
        native.limit,
        digest([scope, VERSION, blind_wire.SDK_VERSION, native.limit, probes]),
    )
