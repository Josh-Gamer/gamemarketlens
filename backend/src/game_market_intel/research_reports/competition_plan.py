"""Explicit finite collection authority alongside the existing two model roles."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.identity.transport import (
    GAMES_RESPONSE_BYTES,
    REVOKE_RESPONSE_BYTES,
    TOKEN_RESPONSE_BYTES,
    VALIDATE_RESPONSE_BYTES,
)
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_language_profile import (
    IgdbLanguageProfileAdapter,
    LanguageProfileRequest,
    LanguageProfileUse,
    LanguageProfileVersion,
)
from game_market_intel.sources.igdb_news_identity import (
    IgdbNewsIdentityAdapter,
)
from game_market_intel.sources.itad_history_contract import (
    HISTORY_BYTES,
    HistoryRequest,
    HistoryUse,
)
from game_market_intel.sources.itad_projection import Closed

type CollectionStage = Literal["token", "validate", "games", "revoke", "history"]
CAPS: dict[CollectionStage, int] = {
    "token": TOKEN_RESPONSE_BYTES,
    "validate": VALIDATE_RESPONSE_BYTES,
    "games": GAMES_RESPONSE_BYTES,
    "revoke": REVOKE_RESPONSE_BYTES,
    "history": HISTORY_BYTES,
}
SECONDS: dict[CollectionStage, int] = {
    "token": 4,
    "validate": 3,
    "games": 8,
    "revoke": 4,
    "history": 8,
}


class PlannedHistory(Closed):
    request: HistoryRequest
    use: HistoryUse

    @model_validator(mode="after")
    def exact_request(self) -> Self:
        if self.request.sha256 != self.use.request_sha256:
            raise ValueError("History authority must bind the exact planned request.")
        return self


class CollectionCall(Closed):
    call_id: str = Field(
        pattern=r"^(igdb-[1-9][0-9]{0,9}-(token|validate|games|revoke)|history-[0-5])$"
    )
    stage: CollectionStage
    request_sha256: Hash
    response_bytes: int = Field(gt=0, le=HISTORY_BYTES)
    timeout_seconds: int = Field(gt=0, le=8)

    @model_validator(mode="after")
    def fixed_bounds(self) -> Self:
        if (
            self.response_bytes != CAPS[self.stage]
            or self.timeout_seconds != SECONDS[self.stage]
            or (self.stage == "history" and not self.call_id.startswith("history-"))
            or (self.stage != "history" and not self.call_id.endswith("-" + self.stage))
        ):
            raise ValueError("Collection call does not match its fixed protocol.")
        return self


class CompetitionPlan(Closed):
    """An operator-granted source envelope; never inferred from old API keys.

    Only explicitly included/no-incremental-charge source access is supported.
    Request quotas remain finite even when the authorized incremental price is
    zero. Unknown dispatch and credential custody remain recorded independently
    of execution-slot expiry. A future metered source needs its own reservation
    and settlement policy, not this zero-price contract.
    """

    version: Literal[
        "strategic-competition-plan-v1",
        "strategic-competition-plan-v2",
        "strategic-competition-plan-v3",
        "strategic-competition-plan-v4",
        "strategic-competition-plan-v5",
        "strategic-competition-plan-v6",
        "strategic-competition-plan-v7",
        "strategic-competition-plan-v8",
        "strategic-competition-plan-v9",
    ] = "strategic-competition-plan-v1"
    model_plan: StrategyPlan
    collection_authorization_reference: str = Field(min_length=1, max_length=160)
    source_charge: Literal["explicitly-included-no-incremental-charge"]
    profiles: tuple[CompetitiveProfileUse, ...] = Field(max_length=6)
    histories: tuple[PlannedHistory, ...] = Field(max_length=6)
    maximum_subjects: Literal[6] = 6
    maximum_candidates: Literal[20] = 20
    source_concurrency: Literal[1] = 1
    source_retries: Literal[0] = 0
    # V1 retains its historical300-second value for exact saved-data parsing.
    # V2 separates collection from queue/role execution; V3 adds explicit
    # report-bound retention without changing those execution deadlines. V4
    # explicitly binds the C cross-identity query, with the same call/byte caps.
    # V5 binds A/B strategic-plan-v2 timing with unchanged collection calls.
    # V6 binds the semantic model protocol with the same time and call envelope.
    # V7 binds the semantic protocol to C identity; V8 also selects the exact
    # language query. V9 adds play structure to that same request. These versions
    # preserve call, response-byte and execution budgets.
    deadline_seconds: int = Field(default=300, ge=300, le=2646)

    @model_validator(mode="after")
    def finite_authority(self) -> Self:
        uses: tuple[CompetitiveProfileUse | HistoryUse, ...] = (
            *self.profiles,
            *(row.use for row in self.histories),
        )
        if (
            not uses
            or (self.version == "strategic-competition-plan-v5")
            != (self.model_plan.version == "strategic-plan-v2")
            or (
                self.version
                in {
                    "strategic-competition-plan-v6",
                    "strategic-competition-plan-v7",
                    "strategic-competition-plan-v8",
                    "strategic-competition-plan-v9",
                }
            )
            != self.model_plan.semantic
            or (
                self.model_plan.version == "strategic-plan-v4"
                and self.version
                not in {
                    "strategic-competition-plan-v7",
                    "strategic-competition-plan-v8",
                    "strategic-competition-plan-v9",
                }
            )
            or (
                self.version
                not in {
                    "strategic-competition-plan-v4",
                    "strategic-competition-plan-v5",
                    "strategic-competition-plan-v6",
                    "strategic-competition-plan-v7",
                    "strategic-competition-plan-v8",
                    "strategic-competition-plan-v9",
                }
                and (self.version == "strategic-competition-plan-v3")
                != any(row.retention_until is None for row in uses)
            )
            or len({row.igdb_id for row in self.profiles}) != len(self.profiles)
            or len({row.request.sha256 for row in self.histories})
            != len(self.histories)
            or any(
                row.synthetic != self.model_plan.cost.synthetic
                or row.expires_at > self.model_plan.expires_at
                or (
                    row.retention_until is not None
                    and row.retention_until <= row.expires_at
                )
                or not row.collection
                or not row.storage
                for row in uses
            )
            or len(self.model_dump_json().encode()) > 16_384
        ):
            raise ValueError("Unsupported competitive collection authority.")
        expected = (
            300
            if self.version == "strategic-competition-plan-v1"
            else CompetitionBudget(
                len(self.profiles),
                len(self.histories),
                self.model_plan.deadline_seconds,
            ).strategy_seconds
        )
        if self.deadline_seconds != expected:
            raise ValueError("Competition plan deadline does not match its version.")
        return self

    @property
    def supports_collection_lifecycle(self) -> bool:
        """Format capability only; owner, live authority and deadlines still apply."""
        return self.version in {
            "strategic-competition-plan-v2",
            "strategic-competition-plan-v3",
            "strategic-competition-plan-v4",
            "strategic-competition-plan-v5",
            "strategic-competition-plan-v6",
            "strategic-competition-plan-v7",
            "strategic-competition-plan-v8",
            "strategic-competition-plan-v9",
        }

    @property
    def supports_news_identity(self) -> bool:
        """Query capability only; it grants no collection or dispatch authority."""
        return self.version in {
            "strategic-competition-plan-v4",
            "strategic-competition-plan-v7",
            "strategic-competition-plan-v8",
            "strategic-competition-plan-v9",
        }

    @property
    def supports_language_profile(self) -> bool:
        """Explicit query selection; existing grants alone never opt in."""
        return self.version in {
            "strategic-competition-plan-v8",
            "strategic-competition-plan-v9",
        }

    @property
    def supports_play_structure(self) -> bool:
        return self.version == "strategic-competition-plan-v9"

    @property
    def language_profile_version(self) -> LanguageProfileVersion:
        if not self.supports_language_profile:
            raise ValueError("Language query is outside the exact collection plan.")
        return (
            "igdb-language-profile-request-v2"
            if self.supports_play_structure
            else "igdb-language-profile-request-v1"
        )

    @property
    def collection_schema_version(
        self,
    ) -> Literal[
        "strategy_evidence_v2",
        "strategy_evidence_v3",
        "strategy_evidence_v6",
        "strategy_evidence_v7",
    ]:
        if self.supports_play_structure:
            return "strategy_evidence_v7"
        if self.supports_language_profile:
            return "strategy_evidence_v6"
        return (
            "strategy_evidence_v3"
            if self.supports_news_identity
            else "strategy_evidence_v2"
        )

    def language_use(self, use: CompetitiveProfileUse) -> LanguageProfileUse:
        if not self.supports_language_profile or use not in self.profiles:
            raise ValueError("Language use is outside the exact collection plan.")
        return LanguageProfileUse(
            request_sha256=LanguageProfileRequest(
                version=self.language_profile_version, igdb_id=use.igdb_id
            ).sha256,
            profile_use=use,
        )

    def profile_query(self, igdb_id: int) -> str:
        if igdb_id not in {row.igdb_id for row in self.profiles}:
            raise ValueError("Profile query is outside the exact collection plan.")
        adapter = (
            IgdbLanguageProfileAdapter(self.language_profile_version)
            if self.supports_language_profile
            else IgdbNewsIdentityAdapter()
            if self.supports_news_identity
            else IgdbCompetitiveProfileAdapter()
        )
        return adapter.build_query(igdb_id)

    def require_current(self, owner: UUID, now: datetime) -> None:
        self.model_plan.require_current(owner, now)
        for profile in self.profiles:
            profile.authorize(profile.igdb_id, now)
        for history in self.histories:
            history.use.authorize(history.request, now)

    @property
    def calls(self) -> tuple[CollectionCall, ...]:
        rows: list[CollectionCall] = []
        for profile in self.profiles:
            binding = fingerprint(
                {
                    "use": profile.model_dump(mode="json"),
                    "query": self.profile_query(profile.igdb_id),
                }
            )
            stages: tuple[CollectionStage, ...] = (
                "token",
                "validate",
                "games",
                "revoke",
            )
            for stage in stages:
                rows.append(
                    CollectionCall(
                        call_id=f"igdb-{profile.igdb_id}-{stage}",
                        stage=stage,
                        request_sha256=binding,
                        response_bytes=CAPS[stage],
                        timeout_seconds=SECONDS[stage],
                    )
                )
        for index, history in enumerate(self.histories):
            rows.append(
                CollectionCall(
                    call_id=f"history-{index}",
                    stage="history",
                    request_sha256=history.request.sha256,
                    response_bytes=HISTORY_BYTES,
                    timeout_seconds=8,
                )
            )
        return tuple(rows)

    @property
    def source_calls(self) -> int:
        return len(self.calls)

    @property
    def source_response_bytes(self) -> int:
        return sum(call.response_bytes for call in self.calls)

    @property
    def reservation_usd_nano(self) -> int:
        return self.model_plan.reservation_usd_nano

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))
