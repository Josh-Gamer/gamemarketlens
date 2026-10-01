"""Explicit joint activation; a scope reference never creates source allowances."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    Digest,
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.trial_policy import ResearchTrialWindow
from game_market_intel.sources.itad_projection import Closed

if TYPE_CHECKING:
    from game_market_intel.research_reports.controlled_research import (
        ControlledResearchConfiguration,
    )

FAMILY: Literal["joint_game_evidence"] = "joint_game_evidence"
ONE_ROOT_APPROVAL = "r4-joint-hk-20260926-one-root-v1"
ONE_ROOT_OPERATION = UUID("910c6980-f1ea-4e7f-9ad0-ef1a65bbdc79")
ONE_ROOT_MANIFEST = UUID("f8b1b19f-890b-4855-8915-bfe85b3f3b79")
ONE_ROOT_CRITIC_GRANT = UUID("94ea8a4a-b2a4-490b-94b9-7ac33ed11d3a")
# Explicit September 26 recovery authorization; old operations stay immutable.
ONE_ROOT_RECOVERY_RUNS = (
    (
        UUID("39f426ef-b3ca-427e-a191-8abb46d5e692"),
        UUID("25e30ef5-a225-46e2-95fb-b9604c8d3442"),
        UUID("9684db35-ec06-4b28-99f0-a267d4e39aa7"),
    ),
    (
        UUID("0fe1984c-b302-4a3d-a8d4-f04f7d63f9fa"),
        UUID("0afaa71b-41cf-4f6e-8b72-5586e1a3376f"),
        UUID("50712187-52f4-4568-b56b-fe98ed318226"),
    ),
    (
        UUID("a665d247-6f9c-457e-a75c-3d4073b613f8"),
        UUID("558fc2bd-b6c3-4738-ad61-ee05f2bb31a8"),
        UUID("aea3cc67-d757-4dd1-9f15-0ff4ddd3bb26"),
    ),
)
_ONE_ROOT_RUNS = {
    operation: (manifest, grant)
    for operation, manifest, grant in (
        (ONE_ROOT_OPERATION, ONE_ROOT_MANIFEST, ONE_ROOT_CRITIC_GRANT),
        *ONE_ROOT_RECOVERY_RUNS,
    )
}


class JointOneRootAuthorization(Closed):
    """The approved HK run only; absence never changes ordinary joint identity."""

    approval_reference: Literal["r4-joint-hk-20260926-one-root-v1"]
    operation_id: UUID
    scope_sha256: Digest
    opencritic_grant_id: UUID
    author_confirmed: Literal[True]
    allow_missing_game_type: Literal[True]

    @model_validator(mode="after")
    def exact_operation(self) -> Self:
        allowed = _ONE_ROOT_RUNS.get(self.operation_id)
        if allowed is None or self.opencritic_grant_id != allowed[1]:
            raise ValueError("The one-root authorization is operation-specific.")
        return self

    @property
    def manifest_id(self) -> UUID:
        return _ONE_ROOT_RUNS[self.operation_id][0]

    def require_scope(self, scope: JointScope) -> None:
        bindings = {binding.stream: binding for binding in scope.bindings}
        uses = {use.stream: use for use in scope.use_versions}
        critic, use = bindings.get("opencritic"), uses.get("opencritic")
        expected_ids: tuple[tuple[Stream, str], ...] = (
            ("igdb", "14593"),
            ("steam_store", "367520"),
            ("steam_reviews", "367520"),
            ("opencritic", "4002"),
        )
        if (
            scope.sha256 != self.scope_sha256
            or scope.research_object.canonical_source_id != "14593"
            or scope.research_object.title != "Hollow Knight"
            or scope.locale != "en"
            or scope.requested_streams != STREAMS
            or tuple(bindings) != STREAMS
            or tuple(uses) != STREAMS
            or any(
                bindings[stream].provider_id != identity
                for stream, identity in expected_ids
            )
            or bindings["igdb"].game_type != "base_game"
            or critic is None
            or critic.game_type != "unknown"
            or self.approval_reference not in critic.evidence_references
            or use is None
            or use.version != self.approval_reference + ":opencritic"
            or not all(
                (
                    use.storage,
                    use.model_text,
                    use.model_metrics,
                    use.display,
                    use.export,
                )
            )
        ):
            raise JointStop("identity_admission")

    def require_run(
        self,
        scope: JointScope,
        manifest: UUID,
        operation: UUID,
        critic_grant: UUID | None,
    ) -> None:
        self.require_scope(scope)
        if (
            manifest != self.manifest_id
            or operation != self.operation_id
            or critic_grant != self.opencritic_grant_id
        ):
            raise JointStop("identity_admission")


class JointConfiguration(Closed):
    manifest_id: UUID
    scope: JointScope
    configured_streams: tuple[Stream, ...] = Field(max_length=6)
    one_root: JointOneRootAuthorization | None = None
    trial_window: ResearchTrialWindow | None = None

    @model_validator(mode="after")
    def exact_one_root(self) -> Self:
        if self.trial_window is not None and (
            self.one_root is not None
            or self.trial_window.closed
            or any(
                use.retention_until != self.trial_window.retention_until
                for use in self.scope.use_versions
            )
        ):
            raise ValueError("Trial manifest requires its immutable retention window.")
        if self.one_root is not None:
            self.one_root.require_scope(self.scope)
            if (
                self.manifest_id != self.one_root.manifest_id
                or self.configured_streams != STREAMS
            ):
                raise ValueError("One-root manifest and all six streams are required.")
        return self


def validate_joint_configuration(config: ControlledResearchConfiguration) -> None:
    from game_market_intel.research_reports.controlled_research import (
        CURRENT_POLICY_VERSION,
    )

    joint = config.joint
    if joint is None:
        raise ResearchCostUnavailable()
    scope = joint.scope
    maximum = timedelta(hours=1)
    if joint.trial_window is not None:
        window = joint.trial_window
        if (
            config.owner != window.owner_user_id
            or config.starts_at != window.starts_at
            or config.ends_at != window.ends_at
        ):
            raise ResearchCostUnavailable()
        maximum = timedelta(hours=24)
    if (
        type(config.owner) is not UUID
        or config.owner.int == 0
        or type(config.starts_at) is not datetime
        or type(config.ends_at) is not datetime
        or config.starts_at.tzinfo is not UTC
        or config.ends_at.tzinfo is not UTC
        or not timedelta(0) < config.ends_at - config.starts_at <= maximum
        or config.policy_version != CURRENT_POLICY_VERSION
        or config.families != (FAMILY,)
        or config.igdb_id
        != (
            int(scope.research_object.canonical_source_id)
            if scope.research_object.canonical_source == "IGDB"
            else None
        )
        or config.igdb_title
        != (
            scope.research_object.title
            if scope.research_object.canonical_source == "IGDB"
            else None
        )
        or (
            scope.research_object.canonical_source != "IGDB"
            and (joint.trial_window is None or not joint.trial_window.private_access)
        )
        or config.query != scope.research_object.title
        or config.language != scope.locale
        or len(set(joint.configured_streams)) != len(joint.configured_streams)
        or not set(joint.configured_streams).issubset(scope.requested_streams)
        or any(
            value is not None
            for value in (
                config.opencritic,
                config.saved_parent,
                config.itad_revision,
                config.wikidata_qid,
                config.wikidata_title,
                config.steam_app_id,
                config.steam_title,
            )
        )
    ):
        raise ResearchCostUnavailable()
