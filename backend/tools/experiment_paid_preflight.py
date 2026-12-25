"""Non-content checks before the single-use mark in a paid draft inspection."""

from collections.abc import Callable
from datetime import datetime

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.services.experiment_deployment import Manifest
from game_market_intel.services.experiment_paid_identity import preflight
from game_market_intel.services.experiment_repair import ThirdRepair
from tools.experiment_comparison_transfer import verify_book


def check_last(packet: Registration, old: Registration, row: Record) -> None:
    pin = packet.third
    if (
        pin is None
        or old.seal != pin.prior_seal
        or row.study != old.order.rules.study
        or row.owner != old.order.owner
        or row.approval != old.order.approval
        or row.sample != pin.sample
        or row.slot != 3
        or row.operation != pin.operation
        or row.issued is None
        or row.dispatched is None
        or not pin.checked <= row.issued <= row.dispatched <= pin.completed
        or row.state != "answered"
    ):
        raise PermissionError("Unbound historical comparison operation.")
    if row.request != pin.request:
        raise PermissionError("Different historical comparison request.")
    if row.response != pin.response_hash or row.evidence != pin.response:
        raise PermissionError("Different historical comparison reply.")
    if (
        row.consumed != pin.consumed
        or digest(row.model_dump(mode="json")) != pin.ledger
        or row.reconcile(calibrated_cost_policy()) != (0, pin.consumed)
    ):
        raise PermissionError("Different historical comparison settlement.")


def before_mark[T](
    packet: Registration,
    current: Manifest,
    old: Registration,
    saved: Manifest,
    repair: ThirdRepair,
    pair: tuple[Record, ...],
    row: Record,
    *,
    execution: str,
    clock: Callable[[], datetime],
    mark: Callable[[], T],
) -> T:
    """The caller retains lease, custody, revocation and exclusive marker checks."""
    if preflight(packet, current, old, saved) != repair.identity:
        raise PermissionError("Different independent metadata receipt.")
    current.verify_third_repair(packet, repair)
    prefix = packet.comparison
    if prefix is None or len(pair) != 2:
        raise PermissionError("Missing historical root ledger.")
    verify_book(packet.order.owner, pair[0].study, pair[0].approval, prefix, pair)
    check_last(packet, old, row)
    repair.current(packet, execution, clock())
    return mark()
