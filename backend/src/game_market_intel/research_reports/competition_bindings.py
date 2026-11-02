"""Verify full history identity against owner-read immutable source originals."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime

from game_market_intel.research_reports.automatic_collection_run import (
    parse_collection_run,
)
from game_market_intel.research_reports.collection_receipt import COLLECTION_TERMINAL
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.sources.itad_history_contract import HistoryRequest
from game_market_intel.sources.itad_projection import ItadBinding


def history_subject(
    base: StrategyBundle, request: HistoryRequest, originals: Mapping[str, bytes]
) -> str:
    binding = request.binding
    identity = (
        f"IGDB:{binding.igdb_id}"
        if isinstance(binding, ItadBinding)
        else f"Steam:{binding.steam_app_id}"
        if binding.native_identity == "steam"
        else f"ITAD:{binding.itad_id}"
    )
    subject = next(
        (row for row in base.scope.subjects if row.identity == identity), None
    )
    if subject is None:
        raise ValueError("History needs an independently bound saved subject.")
    raw = originals.get(subject.original_report_id)
    if raw is None or hashlib.sha256(raw).hexdigest() != subject.original_sha256:
        raise ValueError("History original is absent or changed.")
    original = JointReportExport.model_validate_json(raw)
    if (
        original.report.report_id != subject.original_report_id
        or original.pricing is None
        or original.pricing.binding != binding
        or original.descriptor.scope.base_for("itad") is not None
        or (request.platform, request.country, request.currency)
        != (
            original.descriptor.scope.price_platform,
            original.descriptor.scope.country,
            original.descriptor.scope.currency,
        )
    ):
        raise ValueError("History product, edition or price binding differs.")
    return subject.subject_id


def collection_payload(
    bundle: CompetitionBundle,
    receipt: CompetitionCollectionRun,
    *,
    expected_base: StrategyBundle,
    originals: Mapping[str, bytes],
    now: datetime,
) -> bytes:
    """Bind validated source bytes before publication, outside the transaction.

    Originals and expected_base must come from the authenticated immutable read.
    This creates no storage, dispatch permit, model charge or execution release;
    the owning database transaction must recheck current publication authority.
    """
    utc(now)
    bundle = CompetitionBundle.model_validate_json(bundle.model_dump_json())
    receipt = parse_collection_run(receipt.model_dump_json())
    if (
        bundle.schema_version != receipt.plan.collection_schema_version
        or bundle.base != expected_base
        or bundle.base.scope.subjects[0].original_report_id != receipt.report_id
        or bundle.synthetic != receipt.plan.model_plan.cost.synthetic
        or receipt.state != "collecting"
        or not receipt.created_at <= bundle.collected_at <= now < receipt.deadline_at
        or receipt.updated_at > now
        or collection_unresolved(receipt.collection_receipts)
        or any(
            row.state not in COLLECTION_TERMINAL for row in receipt.collection_receipts
        )
    ):
        raise ValueError("Collection publication binding is unavailable.")
    receipt.plan.require_current(receipt.owner_user_id, now)
    bundle.require_retained(now)
    for subject in bundle.base.scope.subjects:
        raw = originals.get(subject.original_report_id)
        if raw is None or hashlib.sha256(raw).hexdigest() != subject.original_sha256:
            raise ValueError("Collection original is absent or changed.")
    calls = {row.call.call_id: row for row in receipt.collection_receipts}

    def require_response(call_id: str) -> None:
        row = calls.get(call_id)
        if (
            row is None
            or row.state != "settled"
            or row.observation is None
            or row.observation.status_code != 200
            or not row.observation.body_complete
        ):
            raise ValueError("Collected source lacks its confirmed response.")

    for profile in bundle.all_profiles:
        number = profile.content.profile.source_game_id
        if profile.use not in receipt.plan.profiles or not (
            receipt.created_at <= profile.content.retrieved_at <= bundle.collected_at
        ):
            raise ValueError("Collected profile differs from the admitted source.")
        for stage in ("token", "validate", "games", "revoke"):
            require_response(f"igdb-{number}-{stage}")
    for language in bundle.language_profiles or ():
        if language.use != receipt.plan.language_use(language.use.profile_use):
            raise ValueError(
                "Language query or purpose differs from the admitted source."
            )
    for row in bundle.histories:
        source = row.snapshot
        index = next(
            (
                i
                for i, planned in enumerate(receipt.plan.histories)
                if planned.request == source.request and planned.use == source.use
            ),
            None,
        )
        if (
            index is None
            or not receipt.created_at <= source.retrieved_at <= bundle.collected_at
            or row.subject_id != history_subject(bundle.base, source.request, originals)
        ):
            raise ValueError("Collected history differs from the admitted source.")
        require_response(f"history-{index}")
    payload = json.dumps(
        bundle.model_dump(mode="json"),
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(payload) > 1_048_576:
        raise ValueError("Collected source bundle exceeds its byte boundary.")
    return payload
