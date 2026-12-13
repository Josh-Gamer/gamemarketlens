"""Derive the restricted evidence list from approved observations before scoring.

Only use inputs reconstructed through the controlled journal. The independent
custodian reviews placement roles and dependencies against the common material,
pins the resulting approval separately, and supplies its pin on every read.
No arm output, ballot, API response text or model-supplied permission is used
to choose the denominator.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_inventory as inventory,
)
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen, Link
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
    check_inventory,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import common_key
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Root,
    Strategic,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_custody import Attestation


class Review(Frozen):
    """One decision per placement in the independently verified shared draft."""

    version: Literal["paired-placement-review-v1"]
    policy: Hash
    batch: Hash
    sample: Hash
    head: Hash
    upstream: Hash
    links: tuple[Link, ...] = Field(min_length=1, max_length=144, repr=False)

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class Material:
    root: Root
    strategy: Strategic
    data: Prepared
    head: Hash

    @property
    def key(self) -> Hash:
        return digest(
            [
                "pre-arm-v1",
                self.head,
                self.root.key,
                self.strategy.key,
                self.data.pins,
                self.data.packet,
                self.data.excluded,
            ]
        )

    def review(self, links: tuple[Link, ...]) -> Review:
        data = self.data
        if tuple(x.unit_id for x in links) != tuple(
            u["unit_id"] for u in data.packet["units"]
        ):
            raise ValueError("Unexpected placement inventory.")
        data.compile(links)
        return Review(
            version="paired-placement-review-v1",
            policy=inventory.POLICY,
            batch=self.root.intake.lookup.order,
            sample=self.root.intake.target.key,
            head=self.head,
            upstream=self.key,
            links=links,
        )

    def _check(self, scope: Attestation, at: datetime, deadline: datetime) -> None:
        require_utc(at)
        require_utc(deadline)
        rights = scope.permissions
        license = rights.license
        binding = scope.restore(self.root)
        strategy = self.strategy.data
        bundle = strategy.captured
        data = self.data
        if (
            not strategy.at
            <= at
            < scope.lookup.closes
            <= deadline
            < license.valid_until
            or strategy.collection != self.root.collection.key
            or data.original.descriptor != self.root.collection.descriptor
            or data.original.report.generated_at != self.root.collection.generated
            or data.now != strategy.at
            or data.bundle != bundle
            or strategy.grants != rights.grants
            or self.strategy.trace.key != strategy.proof
            or any(
                p.use != rights.profile.profile(p.content.profile.source_game_id)
                for p in bundle.all_profiles
            )
            or len(bundle.histories) != 1
        ):
            raise ValueError("Inconsistent upstream scope or granted version.")
        history = bundle.histories[0].snapshot
        if (
            history.request.binding != binding
            or history.use != rights.history.history(history.request)
            or history.use.request_sha256 != history.request.sha256
        ):
            raise ValueError("Unrelated history rights.")
        strategy.validate_original(
            data.original,
            expected=strategy.key,
            deadline=deadline,
            synthetic=license.synthetic,
        )

    def _evidence(
        self, scope: Attestation, decision: Review
    ) -> tuple[EvidenceUse, ...]:
        permissions = scope.permissions
        license = permissions.license
        graph = self.data.compile(decision.links)
        direct = {f.fact_id: f for f in self.data.original.report.structured_facts}
        source = {s.source_id: s for s in self.data.original.report.source_records}
        terms = {u.stream: u for u in permissions.uses}
        bundle = self.data.bundle
        supplements = {r.evidence_id: r for r in bundle.evidence}
        if (
            len(supplements) != len(bundle.evidence)
            or direct.keys() & supplements.keys()
        ):
            raise ValueError("Ambiguous evidence key.")
        receipts = []
        for f in graph.facts:
            if f.evidence in direct:
                row = direct[f.evidence]
                stream = source[row.source_id].stream
                grant = terms[stream]
                metric = row.kind in {"offer", "steam_offer", "critic_metric"}
                if not (
                    row.model_eligible
                    and row.stream == stream
                    and grant.storage
                    and grant.display
                    and grant.export
                    and (grant.model_metrics if metric else grant.model_text)
                ):
                    raise ValueError("Unlicensed root item.")
                basis = digest(
                    [
                        permissions.references()[stream].hex,
                        grant.model_dump(mode="json"),
                        metric,
                    ]
                )
            else:
                item = supplements.get(f.evidence)
                if (
                    item is None
                    or not (
                        item.model_allowed and item.web_allowed and item.pdf_allowed
                    )
                    or digest(item.model_dump(mode="json")) != f.record_sha256
                ):
                    raise ValueError("Unlicensed or substituted comparison item.")
                basis = digest(
                    [
                        license.profile_and_history,
                        self.strategy.key,
                        item.original_sha256,
                        item.content_sha256,
                    ]
                )
            rights = digest(
                [
                    "paired-use-v1",
                    decision.key,
                    license.key,
                    basis,
                    f.evidence,
                    f.record_sha256,
                ]
            )
            receipts.append(
                EvidenceUse(
                    key=f.evidence,
                    record=f.record_sha256,
                    license_sha256=rights,
                    control=frozenset({"review", "display", "export", "retain"}),
                    candidate=frozenset({"review", "display", "export", "retain"}),
                    valid_until=license.valid_until,
                    revoked=False,
                )
            )
        return tuple(receipts)

    def approve(
        self,
        scope: Attestation,
        decision: Review,
        *,
        expected: Hash,
        at: datetime,
        deadline: datetime,
    ) -> inventory.Approval:
        if decision.key != expected or decision != self.review(decision.links):
            raise ValueError("Different reviewed placement list.")
        self._check(scope, at, deadline)
        evidence = self._evidence(scope, decision)
        graph = self.data.compile(decision.links)
        units, _ = inventory.questions(graph, self.data)
        check_inventory(graph, evidence, units, deadline)
        return inventory.Approval(
            version="evidence-inventory-v1",
            policy=inventory.POLICY,
            batch=decision.batch,
            rights=scope.permissions.license.key,
            collection=self.root.collection.key,
            strategy=self.strategy.data.key,
            common=common_key(self.data, decision.links),
            head=self.head,
            denominator=inventory.denominator(units),
            links=decision.links,
            evidence=evidence,
        )
