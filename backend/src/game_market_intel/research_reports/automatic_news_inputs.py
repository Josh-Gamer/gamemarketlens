"""Rebuild C inputs from an authenticated snapshot, never from worker memory.

This value is not an execution permit. Registration must recapture its exact
bindings under the current product/lease/session/fee guards before dispatch.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pydantic import TypeAdapter

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    append_candidate_receipts,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_news_plan import (
    AutomaticNewsBinding,
    bind_automatic_news,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteReceipt,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile

_RECEIPTS = TypeAdapter(tuple[CollectionReceipt, ...])
_KEYS = {
    "execution",
    "attempt",
    "original",
    "target",
    "run_id",
    "candidate",
    "prior_receipts",
    "discovery",
    "collection",
    "bundle",
}


def _bytes(value: object, maximum: int) -> bytes:
    if type(value) is not str or not 0 < len(value) <= maximum * 2:
        raise ValueError("Saved news input bytes unavailable.")
    raw = bytes.fromhex(value)
    if raw.hex() != value:
        raise ValueError("Saved news input encoding differs.")
    return raw


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True, slots=True, repr=False)
class AutomaticNewsInput:
    execution: AutomaticResearchPlan
    attempt: ProductAttempt
    original_bytes: bytes
    target: AutomaticCollectionBinding
    run_id: UUID
    candidate: AutomaticCollectionBinding | None
    prior_receipts: tuple[CollectionReceipt, ...] | None
    discovery: RetainedCompetitiveProfile | None
    collection: AutomaticCollectionRun | None
    bundle: CompetitionBundle | None
    site_receipt: RequestSiteReceipt | None = None

    @classmethod
    def capture(cls, value: object) -> AutomaticNewsInput:
        """Parse one SQL snapshot; never turn missing fields into empty evidence."""
        if not isinstance(value, dict) or value.keys() not in (
            _KEYS,
            _KEYS | {"site_receipt"},
        ):
            raise ValueError("Saved news input envelope differs.")
        site_receipt = None
        if "site_receipt" in value:
            entry = value["site_receipt"]
            if not isinstance(entry, dict) or entry.keys() != {"content", "sha256"}:
                raise ValueError("Saved site receipt envelope differs.")
            content = _bytes(entry["content"], 16384)
            if hashlib.sha256(content).hexdigest() != entry["sha256"]:
                raise ValueError("Saved site receipt bytes differ.")
            site_receipt = RequestSiteReceipt.model_validate_json(content)
        execution_bytes = _bytes(value["execution"], 65536)
        execution = AutomaticResearchPlan.model_validate_json(execution_bytes)
        target_bytes = _bytes(value["target"], 32768)
        target = AutomaticCollectionBinding.model_validate_json(target_bytes)
        if (
            hashlib.sha256(execution_bytes).hexdigest() != execution.sha256
            or hashlib.sha256(target_bytes).hexdigest() != target.sha256
        ):
            raise ValueError("Saved execution or target bytes are not canonical.")
        candidate = None
        if value["candidate"] is not None:
            raw = _bytes(value["candidate"], 32768)
            candidate = AutomaticCollectionBinding.model_validate_json(raw)
            if hashlib.sha256(raw).hexdigest() != candidate.sha256:
                raise ValueError("Saved candidate bytes differ.")
        discovery = (
            RetainedCompetitiveProfile.model_validate_json(
                _bytes(value["discovery"], 98304)
            )
            if value["discovery"] is not None
            else None
        )
        collection = (
            AutomaticCollectionRun.model_validate_json(_json(value["collection"]))
            if value["collection"] is not None
            else None
        )
        bundle = None
        if value["bundle"] is not None:
            raw = _bytes(value["bundle"], 1048576)
            bundle = CompetitionBundle.model_validate_json(raw)
            if (
                collection is None
                or hashlib.sha256(raw).hexdigest() != collection.bundle_sha256
                or bundle.sha256 != collection.bundle_sha256
            ):
                raise ValueError("Saved collection bytes differ from its journal.")
        run_id = UUID(value["run_id"])
        if not run_id.int:
            raise ValueError("Saved source operation is missing.")
        return cls(
            execution,
            ProductAttempt.model_validate_json(_json(value["attempt"])),
            _bytes(value["original"], 1048576),
            target,
            run_id,
            candidate,
            _RECEIPTS.validate_json(_json(value["prior_receipts"]))
            if value["prior_receipts"] is not None
            else None,
            discovery,
            collection,
            bundle,
            site_receipt,
        )

    def require_collection(
        self,
        context: ProductExecutionContext,
        current_policy: UniformResearchPolicy,
        *,
        now: datetime,
        started_at: datetime | None = None,
    ) -> tuple[AutomaticCollectionBinding, AutomaticCollectionBinding | None]:
        """Verify shared saved B custody without selecting or granting C sources.

        started_at is not authority. The phase owner must bind it to the saved
        checkpoint before registration; current permissions still use now.
        """
        execution, attempt = self.execution, self.attempt
        if attempt.original is None:
            raise ValueError("Saved root is missing.")
        target = bind_target_collection(
            execution,
            context,
            current_policy,
            report_id=attempt.original.report_id,
            original_sha256=attempt.original.content_sha256,
            original_bytes=self.original_bytes,
            now=now,
        )
        if self.target != target:
            raise ValueError("Captured target differs from the saved root.")
        if target.plan is None:
            if any(
                item is not None
                for item in (
                    self.candidate,
                    self.prior_receipts,
                    self.discovery,
                    self.collection,
                    self.bundle,
                )
            ):
                raise ValueError("Original-only path contains unexpected B custody.")
            return target, None
        if (
            self.candidate is None
            or self.prior_receipts is None
            or self.collection is None
            or self.bundle is None
        ):
            raise ValueError("Expected B collection is missing, not empty evidence.")
        candidate, _ = append_candidate_receipts(
            execution,
            context,
            current_policy,
            target,
            self.prior_receipts,
            self.discovery,
            now=now,
        )
        receipt, bundle = self.collection, self.bundle
        if (
            self.candidate != candidate
            or receipt.state != "collected"
            or receipt.run_id != self.run_id
            or receipt.owner_user_id != execution.owner_user_id
            or receipt.report_id != target.original_report_id
            or receipt.binding_sha256 != candidate.sha256
            or receipt.plan != candidate.plan
            or receipt.automatic_budget != execution.budget
            or receipt.created_at < attempt.original.bound_at
            or receipt.updated_at > now
            or receipt.deadline_at > execution.deadline_at
            or receipt.closed_at is None
            or (started_at is not None and receipt.closed_at > started_at)
            or not receipt.created_at <= bundle.collected_at <= receipt.closed_at
            or bundle.discovery != self.discovery
            or len(bundle.base.scope.subjects) != 1
            or bundle.base.scope.subjects[0].original_report_id
            != target.original_report_id
            or bundle.base.scope.subjects[0].original_sha256 != target.original_sha256
            or bundle.schema_version != receipt.plan.collection_schema_version
            or bundle.news_identities is None
        ):
            raise ValueError("Saved B publication differs from the automatic request.")
        bundle.require_retained(now)
        return target, candidate

    def prepare(
        self,
        context: ProductExecutionContext,
        current_policy: UniformResearchPolicy,
        *,
        now: datetime,
        started_at: datetime | None = None,
    ) -> AutomaticNewsBinding:
        """Select news only after checking its independent saved B inputs."""
        target, _ = self.require_collection(
            context, current_policy, now=now, started_at=started_at
        )
        execution, attempt = self.execution, self.attempt
        if target.plan is None:
            return bind_automatic_news(
                execution,
                context,
                current_policy,
                attempt,
                self.original_bytes,
                (),
                None,
                now=now,
                started_at=started_at,
            )
        receipt, bundle = self.collection, self.bundle
        assert receipt is not None and bundle is not None
        assert bundle.news_identities is not None and self.prior_receipts is not None
        initial_ids = {row.igdb_id for row in target.plan.profiles}
        identities = tuple(
            row
            for row in bundle.news_identities
            if row.content.igdb_id not in initial_ids
        )
        return bind_automatic_news(
            execution,
            context,
            current_policy,
            attempt,
            self.original_bytes,
            self.prior_receipts,
            self.discovery,
            now=now,
            candidate_receipts=receipt.collection_receipts,
            competitor_identities=identities,
            started_at=started_at,
        )
