"""Bind a prepared source license to exact, independently observed receipts.

The host supplies reviewed order and license pins and a current authorization
check. No title selection, source consent or manual retention can originate in a
search result. The deterministic checks can run again after a worker restart.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Final
from uuid import UUID, uuid5

from pydantic import AnyHttpUrl

from game_market_intel.identity.igdb import _PROVIDER_MAIN_UNVERIFIED_NOTE
from game_market_intel.identity.models import IdentityCandidate, IdentityResolveData
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointIdentityManifest,
    JointScope,
    Stream,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import Root
from game_market_intel.research_reports.quality_pair.experiment_release import (
    release_receipt,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Trace,
    schedule,
)
from game_market_intel.research_reports.quality_pair.experiment_target import (
    Intake,
    Lookup,
    SelectionProof,
    Target,
)
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.services.experiment_permissions import REQUIRED, Permissions
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import ItadBinding, ItadSnapshot

_CURRENT_REVIEWS: Final = "english_schinese_positive_negative_first20_keep4_web_api_v1"


@dataclass(frozen=True, repr=False)
class Attestation:
    """Loaded from the reviewed study and current authority, never from an applicant."""

    target: Target
    lookup: Lookup
    permissions: Permissions

    def check(self) -> None:
        proof = self.permissions.license
        ticket = self.lookup
        if (
            proof.key != ticket.evidence_rights
            or proof.target != self.target.key
            or proof.target != ticket.target
            or proof.decision != ticket.approval
            or proof.owner != ticket.owner
            or proof.study != ticket.study
            or proof.unseen != ticket.unseen
            or not proof.valid_from <= ticket.opens < ticket.closes < proof.valid_until
        ):
            raise ValueError("Different custody or research scope.")

    def resolve(
        self,
        trace: Trace,
        found: IdentityResolveData,
        at: datetime,
        *,
        _archived: bool = False,
    ) -> tuple[SelectionProof, IdentityCandidate]:
        self.check()
        target = self.target
        target.check_notice(
            self.lookup.owner,
            self.lookup.study,
            self.lookup.approval,
            self.lookup.opens,
            self.lookup.closes,
        )
        matches = [
            i
            for i in found.candidates
            if any(
                e.source.casefold() == "steam" and e.uid == str(target.steam)
                for e in i.external_ids
            )
        ]
        if not matches:
            raise ValueError("Missing store binding.")
        if len(matches) != 1:
            raise ValueError("Ambiguous title binding.")
        candidate = matches[0]
        if candidate.entity_class != "main/base game" and (
            candidate.entity_class != "unknown"
            or _PROVIDER_MAIN_UNVERIFIED_NOTE not in candidate.ambiguity_notes
        ):
            raise ValueError("Unsupported provider classification.")
        # A provider Main Game label alone is deliberately insufficient.
        grant = self.permissions.license
        proof = SelectionProof(
            lookup=self.lookup.key,
            observation=digest(found.model_dump(mode="json")),
            issued=trace.key,
            candidate=digest(candidate.model_dump(mode="json")),
            main_game_basis=grant.main_game,
            release_receipt=release_receipt(
                candidate, target.notice, archived=_archived
            ),
            at=at,
            revoked=False,
            prior_use=False,
        )
        item = proof.confirm(
            self.lookup,
            target,
            trace,
            found,
            expected=proof.key,
            approved_lookup=self.lookup.key,
            owner=grant.owner,
            at=at,
            _archived=_archived,
        )
        return proof, item

    def identify(
        self,
        item: IdentityCandidate,
        prices: ItadSnapshot,
        trace: Trace,
        proof: SelectionProof,
        at: datetime,
        *,
        archived: JointScope | None = None,
    ) -> JointIdentityManifest:
        self.check()
        binding = prices.binding
        url = item.identity_provenance.entity_url
        if (
            not isinstance(binding, ItadBinding)
            or not url
            or binding.igdb_id != item.source_game_id
            or binding.steam_app_id != self.target.steam
        ):
            raise ValueError("Unbound price identity.")
        original = ResearchObjectInput(
            title=item.canonical_title,
            canonical_source="IGDB",
            canonical_source_id=str(item.source_game_id),
            canonical_url=AnyHttpUrl(url),
            revision=1,
        )
        subject = ResearchObject(
            **original.model_dump(),
            research_object_id=create_research_object_id(original),
        )
        ids = (
            original.canonical_source_id,
            str(self.target.steam),
            str(self.target.steam),
            binding.itad_id,
        )
        bindings = tuple(
            JointBinding(
                stream=s,
                provider_id=i,
                method="canonical_igdb" if s == "igdb" else "official_cross_id",
                evidence_references=(proof.key, proof.main_game_basis, trace.key),
                game_type="base_game",
                platform="Windows",
                region="US",
            )
            for s, i in zip(REQUIRED, ids, strict=True)
        )
        scope = JointScope(
            research_object=subject,
            requested_streams=REQUIRED,
            bindings=bindings,
            use_versions=self.permissions.uses,
            review_strata=archived.review_strata if archived else _CURRENT_REVIEWS,
            locale="en",
        )
        return JointIdentityManifest(
            manifest_id=uuid5(
                self.target.sample,
                digest([self.lookup.key, trace.key, proof.key, scope.sha256]),
            ),
            scope=scope,
            verified_at=at,
            expires_at=self.lookup.closes,
        )

    def certify(
        self,
        intake: Intake,
        trace: Trace,
        prices: ItadSnapshot,
        *,
        archived: JointScope | None = None,
    ) -> str:
        calls = schedule(0)
        first = trace.model_copy(
            update={"receipts": tuple(r for r in trace.receipts if r.call in calls[:4])}
        )
        proof, item = self.resolve(
            first, intake.found, intake.decision.at, _archived=archived is not None
        )
        approved = self.identify(
            item, prices, trace, proof, intake.manifest.verified_at, archived=archived
        )
        record = Intake(
            target=self.target,
            lookup=self.lookup,
            decision=proof,
            found=intake.found,
            manifest=approved,
            approved_lookup=self.lookup.key,
            approved_decision=proof.key,
            approved_manifest=digest(approved.model_dump(mode="json")),
            acquired=trace.key,
            price_projection=digest(prices.model_dump(mode="json")),
        )
        if intake != record:
            raise ValueError("Intake differs from the approved receipt.")
        intake.select(
            trace,
            prices,
            expected=record.key,
            owner=self.lookup.owner,
            at=approved.verified_at,
            _archived=archived is not None,
        )
        return record.key

    def restore(self, root: Root) -> ItadBinding:
        rows = [r.prices for r in root.collection.sources if r.source.stream == "itad"]
        if (
            len(rows) != 1
            or not rows[0]
            or not isinstance(rows[0].binding, ItadBinding)
        ):
            raise ValueError("No unique price binding.")
        prices = rows[0]
        calls = schedule(0)
        trace = root.trace.model_copy(
            update={
                "receipts": tuple(
                    r for r in root.trace.receipts if r.call in calls[:4] + calls[13:16]
                )
            }
        )
        data = root.collection
        # Rebuild the saved protocol and its exact hash only for a completed root.
        self.certify(root.intake, trace, prices, archived=data.descriptor.scope)
        refs = self.permissions.references()
        obtained = tuple(o for o in data.outcomes if o.requested)
        if (
            data.descriptor.scope != root.intake.manifest.scope
            or root.selected.evidence_rights != self.permissions.license.key
            or root.selected.sample != self.target.sample
            or data.owner != self.lookup.owner
            or data.study != self.lookup.study
            or data.sample != self.target.sample
            or tuple(o.stream for o in obtained) != REQUIRED
            or any(
                o.use_grant_reference != str(refs[o.stream])
                or o.binding_reference != str(root.intake.manifest.manifest_id)
                for o in obtained
            )
        ):
            raise ValueError("Unexpected source grants or scope.")
        return rows[0].binding


def _completed(trace: Trace, now: datetime) -> datetime:
    times = [r.observed for r in trace.receipts if r.observed is not None]
    if not times or len(times) != len(trace.receipts) or max(times) > now:
        raise ValueError("Unconfirmed source time.")
    return max(times)


@dataclass(repr=False)
class Custodian:
    scope: Attestation
    clock: Callable[[], datetime]
    # Must independently reject revoked, expired, used and superseded inputs.
    active: Callable[[], Attestation]
    _first: tuple[SelectionProof, IdentityCandidate] | None = field(
        init=False, default=None
    )
    _observed: tuple[Trace, ItadSnapshot] | None = field(init=False, default=None)

    def check(self, lookup: Lookup, target: Target, at: datetime) -> None:
        self.scope.check()
        lookup.check(
            target, expected=self.scope.lookup.key, owner=self.scope.lookup.owner, at=at
        )
        if (
            self.active() != self.scope
            or target != self.scope.target
            or lookup != self.scope.lookup
        ):
            raise ValueError("Different or withdrawn source permission.")

    def select(
        self, lookup: Lookup, target: Target, trace: Trace, found: IdentityResolveData
    ) -> tuple[SelectionProof, str]:
        at = self.clock()
        self.check(lookup, target, at)
        if self._first is not None:
            raise ValueError("Selection already made.")
        # Repeat the same proof after a restart. Authorization above always
        # uses the present clock, never the historical observation time.
        observed = _completed(trace, at)
        self._first = self.scope.resolve(trace, found, observed)
        proof = self._first[0]
        return proof, proof.key

    def manifest(
        self,
        lookup: Lookup,
        candidate: IdentityCandidate,
        prices: ItadSnapshot,
        trace: Trace,
        proof: SelectionProof,
    ) -> tuple[JointIdentityManifest, str, dict[Stream, UUID]]:
        at = self.clock()
        self.check(lookup, self.scope.target, at)
        if self._first != (proof, candidate) or self._observed is not None:
            raise ValueError("No distinct approved selection.")
        verified = max(_completed(trace, at), prices.retrieved_at)
        if verified > at:
            raise ValueError("Unconfirmed price time.")
        result = self.scope.identify(candidate, prices, trace, proof, verified)
        self._observed = trace, prices
        return (
            result,
            digest(result.model_dump(mode="json")),
            self.scope.permissions.references(),
        )

    def seal(self, intake: Intake) -> str:
        self.check(intake.lookup, intake.target, self.clock())
        if (
            self._observed is None
            or not self._first
            or self._first[0] != intake.decision
        ):
            raise ValueError("Missing observed acquisition.")
        return self.scope.certify(intake, *self._observed)

    def _current_binding(self, root: Root) -> ItadBinding:
        self.check(root.intake.lookup, root.intake.target, self.clock())
        if root.intake.historical_release:
            raise ValueError("Historical release evidence is read-only.")
        return self.scope.restore(root)

    def _rights(self, root: Root) -> Permissions:
        self._current_binding(root)
        return self.scope.permissions

    def grants(self, root: Root) -> tuple[StrategySourceGrant, ...]:
        return self._rights(root).grants

    def profile(self, root: Root, number: int) -> CompetitiveProfileUse:
        return self._rights(root).profile.profile(number)

    def comparison_rights(
        self, root: Root, request: HistoryRequest, numbers: tuple[int, ...]
    ) -> tuple[
        tuple[StrategySourceGrant, ...],
        HistoryUse,
        tuple[CompetitiveProfileUse, ...],
    ]:
        """Reconstruct once per check, with live authority reads on both sides.

        All outputs derive from the same immutable attestation. Recheck current
        authority after reconstruction. Nothing survives this dispatch boundary.
        """
        scope = self.scope
        history = self.history(root, request)
        allowed = scope.permissions
        profiles = tuple(allowed.profile.profile(n) for n in numbers)
        self.check(root.intake.lookup, root.intake.target, self.clock())
        if self.scope is not scope:
            raise ValueError("Source attestation changed during verification.")
        return allowed.grants, history, profiles

    def history(self, root: Root, request: HistoryRequest) -> HistoryUse:
        if (
            request.binding != self._current_binding(root)
            or request.window_end != root.collection.generated
            or request.window_end - request.window_start != timedelta(days=365)
            or request.baseline_lookback_days != 30
        ):
            raise ValueError("Different history target or period.")
        return self.scope.permissions.history.history(request)
