"""Intersect the reviewed experiment license with existing private source rights.

The host loads active allowances and the policy independently of the declaration.
These are narrow projections for an already authorized research lane. They never
issue a source call, authorize an account or confer any ordinary product access.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import SourceUseVersion, Stream
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    Order,
    Provider,
    source_limits,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.research_reports.standing_source_permission import (
    StandingSourcePermission,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceAllowance,
    TrialSourceUse,
)

REQUIRED: tuple[Stream, ...] = ("igdb", "steam_store", "steam_reviews", "itad")
PROVIDERS: tuple[Provider, ...] = ("igdb", "steam", "itad")


class _Projection(Frozen):
    private: tuple[TrialSourceUse, ...] = Field(min_length=4, max_length=4, repr=False)
    retention: Literal["until_manual_deletion"]
    allowances: tuple[TrialSourceAllowance, ...] = Field(
        min_length=3, max_length=3, repr=False
    )


class License(Frozen):
    """Independent, preapproved receipt for one target and its comparison data."""

    version: Literal["study-source-license-v1"]
    owner: UUID = Field(repr=False)
    trial: UUID = Field(repr=False)
    study: UUID
    target: Hash
    decision: Hash
    unseen: Hash
    main_game: Hash
    holder: Hash
    profile_and_history: Hash
    source_terms: Hash
    purposes: Literal[
        "both-arms-blind-adjudication-restricted-display-export-retention-v1"
    ]
    valid_from: datetime
    valid_until: datetime
    synthetic: bool
    # Reference each independently issued provider authorization. Both Steam
    # streams draw on the same allowance. Individual permits stay in the trace.
    references: tuple[UUID, UUID, UUID] = Field(repr=False)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


@dataclass(frozen=True, repr=False)
class Terms:
    policy: UniformResearchPolicy
    private: tuple[TrialSourceUse, ...]
    retention: Literal["until_manual_deletion"]
    allowances: tuple[TrialSourceAllowance, ...]

    @classmethod
    def read(cls, policy: bytes, access: bytes) -> Terms:
        if (
            type(policy) is bytes
            and 0 < len(policy) <= 65536
            and type(access) is bytes
            and 0 < len(access) <= 32768
        ):
            try:
                uniform = UniformResearchPolicy.model_validate_json(policy)
                projection = _Projection.model_validate_json(access)
                if (
                    tuple(u.stream for u in projection.private) == REQUIRED
                    and tuple(a.provider for a in projection.allowances) == PROVIDERS
                ):
                    return cls(
                        uniform,
                        projection.private,
                        projection.retention,
                        projection.allowances,
                    )
            except ValueError:
                pass
        raise ValueError("Invalid protected research terms.")

    @property
    def key(self) -> str:
        return digest(
            [
                "trial-use-v1",
                self.policy.sha256,
                self.retention,
                [u.model_dump(mode="json") for u in self.private],
                [a.model_dump(mode="json") for a in self.allowances],
            ]
        )

    def bind(
        self,
        license: License,
        target: Target,
        order: Order,
        *,
        trial: UUID,
        expected_order: Hash,
        synthetic: bool,
    ) -> Permissions:
        order.validate_caps()
        require_utc(license.valid_from)
        require_utc(license.valid_until)
        candidates = [s for s in order.selections if s.sample == target.sample]
        if len(candidates) != 1:
            raise ValueError("Missing target authorization.")
        item = candidates[0]
        policy = self.policy
        expires = license.valid_until
        if (
            License.model_validate_json(license.model_dump_json()) != license
            or order.key != expected_order
            or (
                license.target,
                license.owner,
                license.study,
                license.trial,
                license.decision,
            )
            != (target.key, order.owner, order.rules.study, trial, order.approval)
            or (target.key, target.steam, license.key, license.unseen)
            != (item.target, item.steam, item.evidence_rights, item.unseen)
            or not license.valid_from <= order.opens < order.closes < expires
            or license.synthetic is not synthetic
            or not trial.int
            or len(set(license.references)) != len(PROVIDERS)
            or set(license.references)
            & {trial, order.owner, order.rules.study, target.sample, UUID(int=0)}
            or self.retention != "until_manual_deletion"
            or self.key != license.source_terms
            or policy.strategy_cost.synthetic is not synthetic
            or (
                not synthetic
                and (policy.revision != 39 or policy.sha256 != POSTREVIEW_POLICY)
            )
            or policy.audience != "all_admitted"
            or policy.starts_at > order.opens
            or policy.expires_at is not None
            and policy.expires_at < expires
            or policy.source_charge != "explicitly-included-no-incremental-charge"
            or policy.maximum_comparisons < order.rules.maximum_comparisons
            or policy.history_days < 365
            or policy.baseline_lookback_days < 30
            or tuple(a.provider for a in self.allowances) != PROVIDERS
            or tuple(u.stream for u in self.private) != REQUIRED
        ):
            raise ValueError("Unrelated license, sample, policy or window.")

        grants = []
        uses = []
        caps = source_limits()
        for name, allowance in zip(PROVIDERS, self.allowances, strict=True):
            permission = allowance.permission_snapshot
            calls = caps[name]
            if (
                permission.incremental_spend_ceiling != 0
                or permission.overage_exposure is not False
                or allowance.request_limit < len(order.selections) * len(calls)
                or allowance.byte_limit < len(order.selections) * sum(calls)
            ):
                raise ValueError("Insufficient included source allowance.")

        for private in self.private:
            grant, use = self._projection(private, expires, synthetic)
            grants.append(grant)
            uses.append(use)

        profile, history = policy.profile_permission, policy.history_permission
        if (
            not profile
            or not history
            or not profile.model_text
            or not history.model_metrics
            or history.model_text
        ):
            raise ValueError("Missing comparison or history permission.")
        for access in (profile, history):
            if (
                access.synthetic is not synthetic
                or not (
                    access.collection
                    and access.storage
                    and access.display
                    and access.export
                )
                or access.expires_at is not None
                and access.expires_at < expires
                or access.retention_until is not None
                and access.retention_until <= expires
            ):
                raise ValueError("Invalid comparison or history permission.")
        return Permissions(
            license,
            tuple(uses),
            tuple(grants),
            profile.for_execution(expires),
            history.for_execution(expires),
        )

    def citation_end(
        self,
        archived: Permissions,
        opens: datetime,
        limit: datetime,
        *,
        synthetic: bool,
    ) -> datetime:
        """Read continuing rights only. No collection allowance is created."""
        require_utc(opens)
        require_utc(limit)
        policy = self.policy
        if (
            self.retention != "until_manual_deletion"
            or policy.audience != "all_admitted"
            or policy.strategy_cost.synthetic is not synthetic
            or policy.starts_at > opens
            or not synthetic
            and (policy.revision != 39 or policy.sha256 != POSTREVIEW_POLICY)
            or tuple(a.provider for a in self.allowances) != PROVIDERS
            or tuple(u.stream for u in self.private) != REQUIRED
            or tuple((u.stream, u.version) for u in self.private)
            != tuple((u.stream, u.version) for u in archived.uses)
        ):
            raise PermissionError("Unrelated source terms or private use version.")
        stop = min(limit, policy.expires_at or limit)
        for private in self.private:
            matches = [g for g in policy.source_grants if g.stream == private.stream]
            if len(matches) != 1 or not isinstance(
                matches[0], StandingSourcePermission
            ):
                raise PermissionError("No explicit continuing source permission.")
            stop = min(stop, matches[0].expires_at or limit)
        if stop <= opens:
            raise PermissionError("No time left for all original sources.")
        # The two answers are immutable. Without finer use evidence, require
        # the entire original effective scope, including non-price metrics.
        for private, before in zip(self.private, archived.uses, strict=True):
            _, now = self._projection(private, stop, synthetic)
            if (before.model_metrics and not now.model_metrics) or (
                before.model_text and not now.model_text
            ):
                raise PermissionError("An original model purpose was withdrawn.")
        return stop

    def _projection(
        self, private: TrialSourceUse, expires: datetime, synthetic: bool
    ) -> tuple[StrategySourceGrant, SourceUseVersion]:
        """Apply the same stream rules to new collection and retained use."""
        stream = private.stream
        provider = "steam" if stream in ("steam_store", "steam_reviews") else stream
        available = next(a for a in self.allowances if a.provider == provider)
        original = [
            g
            for g in self.policy.source_grants
            if g.stream == stream and g.original_use_version == private.version
        ]
        if (
            len(original) != 1
            or stream not in available.permission_snapshot.use_versions
        ):
            raise ValueError("Private and strategic source versions differ.")
        grant = original[0]
        if isinstance(grant, StandingSourcePermission):
            grant = grant.for_execution(expires)
        text = private.model_text and grant.model_text and stream != "itad"
        metrics = private.model_metrics and grant.model_metrics
        if (
            grant.synthetic is not synthetic
            or grant.expires_at < expires
            or not (
                private.storage
                and private.display
                and private.export
                and grant.storage
                and grant.display
                and grant.export
            )
            or not (metrics if stream == "itad" else text)
        ):
            raise ValueError("Insufficient rights to use this projection.")
        both = dict(model_text=text, model_metrics=metrics)
        return (
            grant.model_copy(update={**both, "expires_at": expires}),
            private.with_deadline(None).model_copy(update=both),
        )


@dataclass(frozen=True, repr=False)
class Permissions:
    license: License
    uses: tuple[SourceUseVersion, ...]
    grants: tuple[StrategySourceGrant, ...]
    profile: CollectionPermission
    history: CollectionPermission

    def references(self) -> dict[Stream, UUID]:
        igdb, steam, itad = self.license.references
        return {
            "igdb": igdb,
            "steam_store": steam,
            "steam_reviews": steam,
            "itad": itad,
        }
