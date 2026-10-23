"""Deliver saved artwork before optional analysis/language, without a browser.

This uses each original allowance once. Image failure never deletes the saved
text or grants a product/model retry. The SQL boundary checks the live task fence
at every claim, dispatch check and store; local cancellation is additional only.
"""

import hashlib
from collections.abc import Callable
from threading import Event
from uuid import UUID

from game_market_intel.api.bff_report_history_models import report_detail
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.publication.visual_configuration import VisualUse
from game_market_intel.publication.visual_diagnostics import visual_event
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.joint_report import JointReportExport


def prepare_product_artwork(
    runtime: BffReportHistoryRuntime,
    owner: UUID,
    report_id: str,
    original_sha256: str,
    cancelled: Event,
    check: Callable[[], None],
) -> None:
    delivery = runtime.saved_visual
    if (
        not isinstance(delivery, PrivateSavedVisualDelivery)
        or not delivery.durable_artwork
    ):
        return
    check()
    original = runtime.reports.read(owner, report_id)
    report_detail(original, owner, report_id)
    if hashlib.sha256(original.report_json_bytes).hexdigest() != original_sha256:
        raise ValueError("Saved artwork original changed.")
    report = JointReportExport.model_validate_json(original.report_json_bytes)
    game = bound_visual_game_id(report)
    if game is None:
        visual_event("configuration", "identity_unbound")
        return
    uses: tuple[VisualUse, ...] = ("web", "pdf")
    for use in uses:
        check()
        try:
            state = delivery.admission.artwork_status(
                owner, report_id, original_sha256, game, use
            )
            # Ready, consumed, ambiguous and finite historical claims never refill.
            # can_prepare is the browser's permission; the active task instead
            # has its own freshly checked lease and original binding.
            if state.state != "not_started":
                continue
            with delivery.lease(
                use, report_id, original_sha256, game, owner, cancelled
            ) as preparation:
                preparation.prepare()
        except Exception as error:
            visual_event("preparation", "failed", error=error)
        check()
