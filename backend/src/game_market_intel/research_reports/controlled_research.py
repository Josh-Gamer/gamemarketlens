"""R3's fixed author/window and server-minted execution binding; no quota store."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Literal
from uuid import UUID

from game_market_intel.research_reports.cost_policy import (
    HISTORIC_MODEL,
    HISTORIC_PRICING,
    LUNA_CONTEXT,
    LUNA_INPUT_POLICY_VERSION,
    LUNA_MAX_INPUT,
    LUNA_MODEL,
    LUNA_PRICING,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.itad_configuration import (
    ItadSavedParentConfiguration,
)
from game_market_intel.research_reports.joint_configuration import (
    JointConfiguration,
    validate_joint_configuration,
)
from game_market_intel.research_reports.opencritic_configuration import (
    OpenCriticConfiguration,
    validate_opencritic_configuration,
)
from game_market_intel.research_reports.trial_policy import ResearchTrialConfiguration

R3_POLICY_VERSION = "r3-hades-igdb-luna-2026-09-15-v1"
CURRENT_POLICY_VERSION = "r1r4-gpt6-luna-2026-09-23-v1"
R3_LIMIT = 5_000_000_000


def r3_cost_policy(*, synthetic: bool = False) -> ResearchCostPolicy:
    """Frozen policy for existing operations and historical accounting."""
    return ResearchCostPolicy(
        version=R3_POLICY_VERSION,
        model=HISTORIC_MODEL,
        currency="USD",
        unit="usd_nano",
        synthetic=synthetic,
        bound_method="responses-full-context-v1",
        settlement=HISTORIC_PRICING,
        input_ceiling=LUNA_CONTEXT,
        extraction_output=4096,
        synthesis_output=6144,
        request_bytes=262144,
        input_rate=500,
        cached_input_rate=40,
        output_rate=1800,
        service_tier="default",
        source_policy="existing-free-sources-v1",
    )


def current_cost_policy(*, synthetic: bool = False) -> ResearchCostPolicy:
    """Approved GPT-6 execution policy, with unchanged stage and source caps."""
    return ResearchCostPolicy(
        version=CURRENT_POLICY_VERSION,
        model=LUNA_MODEL,
        currency="USD",
        unit="usd_nano",
        synthetic=synthetic,
        bound_method="responses-full-context-v1",
        settlement=LUNA_PRICING,
        input_ceiling=LUNA_CONTEXT,
        extraction_output=4096,
        synthesis_output=6144,
        request_bytes=262144,
        input_rate=250,
        cached_input_rate=20,
        output_rate=750,
        service_tier="default",
        source_policy="existing-free-sources-v1",
    )


def calibrated_cost_policy(*, synthetic: bool = False) -> ResearchCostPolicy:
    """Successor selected only by an explicitly adopted database policy."""
    value = current_cost_policy(synthetic=synthetic).model_dump()
    value.update(
        version=LUNA_INPUT_POLICY_VERSION,
        bound_method="responses-max-input-v1",
        input_ceiling=LUNA_MAX_INPUT,
    )
    return ResearchCostPolicy.model_validate(value)


@dataclass(frozen=True, slots=True, repr=False)
class ControlledResearchConfiguration:
    """Source/window authority is independent of the adopted cost receipt."""

    mode: Literal[
        "closed",
        "search_only",
        "igdb_only",
        "metadata_search",
        "metadata_selected",
        "steam_store_selected",
        "steam_feedback_selected",
        "itad_price_selected",
        "opencritic_selected",
        "joint_selected",
        "joint_trial",
    ] = "closed"
    owner: UUID | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    policy_version: str | None = None
    query: str | None = None
    language: str | None = None
    igdb_id: int | None = None
    families: tuple[str, ...] = ()
    igdb_title: str | None = None
    wikidata_qid: str | None = None
    wikidata_title: str | None = None
    steam_app_id: int | None = None
    steam_title: str | None = None
    itad_revision: int | None = None
    saved_parent: ItadSavedParentConfiguration | None = None
    opencritic: OpenCriticConfiguration | None = None
    joint: JointConfiguration | None = None
    trial: ResearchTrialConfiguration | None = None

    def __post_init__(self) -> None:
        if type(self.mode) is not str or self.mode not in {
            "closed",
            "search_only",
            "igdb_only",
            "metadata_search",
            "metadata_selected",
            "steam_store_selected",
            "steam_feedback_selected",
            "itad_price_selected",
            "opencritic_selected",
            "joint_selected",
            "joint_trial",
        }:
            raise ResearchCostUnavailable()
        if self.mode == "joint_trial":
            if (
                self.trial is None
                or self.owner != self.trial.owner_user_id
                or self.policy_version != CURRENT_POLICY_VERSION
                or self.families != ("joint_game_evidence",)
                or any(
                    value is not None
                    for value in (
                        self.starts_at,
                        self.ends_at,
                        self.query,
                        self.language,
                        self.igdb_id,
                        self.igdb_title,
                        self.wikidata_qid,
                        self.wikidata_title,
                        self.steam_app_id,
                        self.steam_title,
                        self.itad_revision,
                        self.saved_parent,
                        self.opencritic,
                        self.joint,
                    )
                )
            ):
                raise ResearchCostUnavailable()
            return
        if self.trial is not None:
            raise ResearchCostUnavailable()
        if self.mode == "joint_selected":
            validate_joint_configuration(self)
            return
        if self.joint is not None:
            raise ResearchCostUnavailable()
        if self.mode == "closed":
            return
        if self.mode == "opencritic_selected":
            validate_opencritic_configuration(self)
            return
        if self.opencritic is not None:
            raise ResearchCostUnavailable()
        if self.mode == "itad_price_selected":
            from game_market_intel.research_reports.itad_configuration import (
                validate_itad_configuration,
            )

            validate_itad_configuration(self)
            return
        if self.itad_revision is not None or self.saved_parent is not None:
            raise ResearchCostUnavailable()
        if self.mode in {"steam_store_selected", "steam_feedback_selected"}:
            from game_market_intel.research_reports.steam_configuration import (
                validate_steam_configuration,
            )

            validate_steam_configuration(self)
            return
        if self.steam_app_id is not None or self.steam_title is not None:
            raise ResearchCostUnavailable()
        if self.mode in {"metadata_search", "metadata_selected"}:
            from game_market_intel.research_reports.metadata_configuration import (
                validate_metadata_configuration,
            )

            validate_metadata_configuration(self)
            return
        if self.families or any(
            value is not None
            for value in (self.igdb_title, self.wikidata_qid, self.wikidata_title)
        ):
            raise ResearchCostUnavailable()
        if (
            type(self.owner) is not UUID
            or self.owner.int == 0
            or type(self.starts_at) is not datetime
            or type(self.ends_at) is not datetime
            or self.starts_at.tzinfo is not UTC
            or self.ends_at.tzinfo is not UTC
            or not timedelta(0) < self.ends_at - self.starts_at <= timedelta(hours=1)
            or self.policy_version != CURRENT_POLICY_VERSION
            or self.query != "Hades"
            or self.language != "en"
            or (self.mode == "search_only" and self.igdb_id is not None)
            or (
                self.mode == "igdb_only"
                and (type(self.igdb_id) is not int or self.igdb_id <= 0)
            )
        ):
            raise ResearchCostUnavailable()


@dataclass(frozen=True, slots=True, init=False, repr=False)
class ControlledResearchExecution:
    """Not deserialized from HTTP; only the owning admission mints this value."""

    authority: object
    owner: UUID
    igdb_id: int | None
    wikidata_qid: str | None
    language: str
    family: str
    selection_json: str
    configuration: ControlledResearchConfiguration
    revision: int
    starts_at: datetime
    ends_at: datetime
    policy_version: str

    def __init__(self) -> None:
        raise ResearchCostUnavailable()


class ControlledResearchAdmission:
    def __init__(
        self,
        config: ControlledResearchConfiguration,
        clock: Callable[[], datetime],
    ) -> None:
        if type(config) is not ControlledResearchConfiguration or not callable(clock):
            raise ResearchCostUnavailable()
        self.config, self._clock = config, clock
        self._configuration = config
        self._authority = object()
        self._lock = Lock()
        # A confirmed response receipt, not a persistent operation-count quota.
        # A restart loses this receipt and cannot reconstruct a consumed intent.
        self._parents: list[tuple[UUID, UUID, str, str]] = []
        self._itad_attempts = 0
        self._opencritic_attempts = 0

    def __repr__(self) -> str:
        return "ControlledResearchAdmission()"

    def check_window(self, owner: UUID, *, paid: bool = False) -> None:
        config = self.config
        try:
            now = self._clock()
            if (
                config is not self._configuration
                or config.mode == "closed"
                or (
                    paid
                    and config.mode
                    not in {
                        "igdb_only",
                        "metadata_selected",
                        "steam_store_selected",
                        "steam_feedback_selected",
                        "itad_price_selected",
                        "opencritic_selected",
                        "joint_selected",
                    }
                )
                or type(owner) is not UUID
                or owner != config.owner
                or type(now) is not datetime
                or now.tzinfo is not UTC
                or config.starts_at is None
                or config.ends_at is None
                or not config.starts_at <= now < config.ends_at
            ):
                raise ResearchCostUnavailable()
        except Exception:
            raise ResearchCostUnavailable() from None

    def search(
        self,
        owner: UUID,
        query: str,
        language: str,
        filters: tuple[str | None, ...],
    ) -> None:
        self.check_window(owner)
        if (
            query != self.config.query
            or language != self.config.language
            or filters != (None, None, None)
        ):
            raise ResearchCostUnavailable()

    def igdb(
        self, owner: UUID, igdb_id: int, title: str, revision: int
    ) -> ControlledResearchExecution:
        from game_market_intel.services.selected_igdb_research_report import (
            SelectedIgdbResearchReportRequest,
        )

        try:
            request = SelectedIgdbResearchReportRequest(
                igdb_id=igdb_id, selected_title=title, research_object_revision=revision
            )
            return self.select(owner, "igdb", request)
        except ValueError:
            raise ResearchCostUnavailable() from None

    def select(
        self, owner: UUID, family: str, request: object
    ) -> ControlledResearchExecution:
        from game_market_intel.research_reports.controlled_selection import (
            controlled_selection,
        )

        self.check_window(owner, paid=True)
        config = self.config
        revision, selection = controlled_selection(config, family, request)
        execution = object.__new__(ControlledResearchExecution)
        for key, value in (
            ("authority", self._authority),
            ("configuration", config),
            ("owner", owner),
            ("family", family),
            ("selection_json", selection),
            (
                "igdb_id",
                config.igdb_id
                if family
                in {
                    "igdb",
                    "combined",
                    "igdb_itad_price_snapshot",
                    "igdb_opencritic_critic_evidence",
                    "joint_game_evidence",
                }
                else None,
            ),
            (
                "wikidata_qid",
                config.wikidata_qid
                if family
                not in {
                    "igdb",
                    "igdb_itad_price_snapshot",
                    "igdb_opencritic_critic_evidence",
                }
                else None,
            ),
            ("language", config.language),
            ("revision", revision),
            ("starts_at", config.starts_at),
            ("ends_at", config.ends_at),
            ("policy_version", config.policy_version),
        ):
            object.__setattr__(execution, key, value)
        return execution

    def check(
        self,
        execution: ControlledResearchExecution | None,
        owner: UUID,
        policy: ResearchCostPolicy | None = None,
    ) -> None:
        self.check_window(owner, paid=True)
        config = self.config
        if (
            type(execution) is not ControlledResearchExecution
            or execution.authority is not self._authority
            or execution.owner != owner
            or execution.configuration is not config
            or execution.language != config.language
            or execution.family
            not in (("igdb",) if config.mode == "igdb_only" else config.families)
            or execution.igdb_id
            != (
                config.igdb_id
                if execution.family
                in {
                    "igdb",
                    "combined",
                    "igdb_itad_price_snapshot",
                    "igdb_opencritic_critic_evidence",
                    "joint_game_evidence",
                }
                else None
            )
            or execution.wikidata_qid
            != (
                config.wikidata_qid
                if execution.family
                not in {
                    "igdb",
                    "igdb_itad_price_snapshot",
                    "igdb_opencritic_critic_evidence",
                }
                else None
            )
            or execution.starts_at != config.starts_at
            or execution.ends_at != config.ends_at
            or execution.policy_version != config.policy_version
            or (
                policy is not None
                and policy not in (current_cost_policy(), calibrated_cost_policy())
                and not (
                    config.mode
                    in {
                        "metadata_selected",
                        "steam_store_selected",
                        "steam_feedback_selected",
                        "itad_price_selected",
                        "opencritic_selected",
                        "joint_selected",
                    }
                    and policy
                    in (
                        current_cost_policy(synthetic=True),
                        calibrated_cost_policy(synthetic=True),
                    )
                )
            )
        ):
            raise ResearchCostUnavailable()

    def check_selection(
        self,
        execution: ControlledResearchExecution | None,
        family: str,
        request: object,
    ) -> None:
        from game_market_intel.research_reports.controlled_selection import (
            controlled_selection,
        )

        if type(execution) is not ControlledResearchExecution:
            raise ResearchCostUnavailable()
        self.check(execution, execution.owner)
        revision, selection = controlled_selection(self.config, family, request)
        if (
            execution.family != family
            or execution.revision != revision
            or execution.selection_json != selection
        ):
            raise ResearchCostUnavailable()

    def consume_source_attempt(self, owner: UUID) -> None:
        self.check_window(owner, paid=True)
        if self.config.mode == "itad_price_selected":
            with self._lock:
                if self._itad_attempts >= 2:
                    raise ResearchCostUnavailable()
                self._itad_attempts += 1
        if self.config.mode == "opencritic_selected":
            critic = self.config.opencritic
            with self._lock:
                if (
                    critic is None
                    or self._opencritic_attempts >= critic.max_generations
                    or (
                        critic.binding.selection_method == "resolve_from_detail"
                        and bool(self._parents)
                    )
                ):
                    raise ResearchCostUnavailable()
                self._opencritic_attempts += 1

    def remember_parent(
        self, owner: UUID, session: UUID, report_id: str, scope: str
    ) -> None:
        # Publication/known settlement remains allowed after the time gate closes.
        if owner != self.config.owner or self.config is not self._configuration:
            raise ResearchCostUnavailable()
        receipt = (owner, session, report_id, scope)
        limit = 1 if self.config.mode == "igdb_only" else 5
        with self._lock:
            # Capacity never revises confirmed publication, evicts a receipt or
            # reconstructs permission from persisted reports after a restart.
            if receipt not in self._parents and len(self._parents) < limit:
                self._parents.append(receipt)

    def check_parent(
        self, owner: UUID, session: UUID, report_id: str, scope: str
    ) -> None:
        self.check_window(owner, paid=True)
        with self._lock:
            if (owner, session, report_id, scope) not in self._parents:
                raise ResearchCostUnavailable()
