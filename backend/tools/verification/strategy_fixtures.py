"""Original fictional strategy cases through the existing typed source projections."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, tzinfo
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import AnyHttpUrl

from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointDescriptor,
    JointScope,
    SourceOutcome,
    Stream,
)
from game_market_intel.research_reports.joint_metadata_originals import _igdb_original
from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.joint_synthesis import (
    JointExtractionContent,
    JointSynthesisContent,
    synthesize_joint,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionV1
from game_market_intel.sources.itad_projection import ItadSnapshot

if TYPE_CHECKING:
    from test_joint_game_evidence import scope as base_scope
else:
    from tests.unit.test_joint_game_evidence import scope as base_scope

TITLES = ("Orchard Relay", "Brass Conveyor", "Harvest Rival")
DESCRIPTIONS = (
    "A cooperative orchard puzzle with short sessions.",
    "A cooperative factory puzzle with longer sessions.",
    "A competitive orchard strategy with longer sessions.",
)


class OriginalModel:
    @property
    def responses(self) -> OriginalModel:
        return self

    def parse(self, **request: Any) -> SimpleNamespace:
        payload = json.loads(request["input"])
        text_format = request["text_format"]
        if issubclass(text_format, JointExtractionContent):
            content = {
                "selected_fact_ids": {row["fact_id"]: True for row in payload["facts"]},
                "critic_selection": {
                    "high": {},
                    "low": {},
                    "opinion": None,
                    "opinion_fact_ids": {},
                },
            }
        else:
            assert issubclass(text_format, JointSynthesisContent)
            content = {
                "primary_fact_ids": {
                    row["fact_id"]: index == 0
                    for index, row in enumerate(payload["candidates"])
                }
            }
        return SimpleNamespace(
            output_parsed=text_format.model_validate_json(json.dumps(content))
        )


def originals(
    now: datetime,
    *,
    prices: bool = True,
    offer_timezone: tzinfo = UTC,
    steam_identity: bool = True,
    manual_retention: bool = False,
) -> tuple[bytes, ...]:
    result = []
    for index, title in enumerate(TITLES):
        streams: tuple[Stream, ...] = (
            ("igdb", "itad") if prices and index < 2 else ("igdb",)
        )
        original = ResearchObjectInput(
            title=title,
            canonical_source="IGDB",
            canonical_source_id=str(100 + index),
            canonical_url=AnyHttpUrl(f"https://www.igdb.com/games/strategy-{index}"),
            revision=1,
        )
        subject = ResearchObject(
            **original.model_dump(),
            research_object_id=create_research_object_id(original),
        )
        data = base_scope(streams, at=now).model_dump(mode="json")
        data["research_object"] = subject.model_dump(mode="json")
        if manual_retention:
            for use in data["use_versions"]:
                use["retention_until"] = None
        for binding in data["bindings"]:
            if binding["stream"] == "igdb":
                binding["provider_id"] = str(100 + index)
            elif binding["stream"] == "itad":
                binding["provider_id"] = str(UUID(int=61 + index))
            elif binding["stream"] in {"steam_store", "steam_reviews"}:
                binding["provider_id"] = str(1000 + index)
        if not steam_identity:
            data["bindings"] = [
                row
                for row in data["bindings"]
                if row["stream"] not in {"steam_store", "steam_reviews"}
            ]
        scope = JointScope.model_validate_json(json.dumps(data))
        profile = IgdbGameProfileProjectionV1(
            canonical_title=title,
            canonical_url=str(original.canonical_url),
            developers=("Fictional Studio",),
            first_release_date=None,
            game_modes=("Co-operative",) if index < 2 else ("Competitive",),
            game_status=None,
            game_type="Main Game",
            genres=("Puzzle",),
            parent_game=None,
            platforms=("PC (Microsoft Windows)",),
            player_perspectives=(),
            projection_limitations=("Original fictional snapshot; demand unknown.",),
            publishers=(),
            release_dates=(),
            schema_version="igdb_game_profile_source_v1",
            source_game_id=100 + index,
            storyline=None,
            summary=DESCRIPTIONS[index],
            themes=(),
            version_parent=None,
            version_title=None,
        )
        collected = [
            project_joint_source(
                scope,
                "igdb",
                _igdb_original(profile, now),
                scope.use_versions[0],
                synthetic=True,
            )
        ]
        if "itad" in streams:
            price = ("20.00", "30.00")[index]
            money = {
                "amount": price,
                "amountInt": (20 + index * 10) * 100,
                "currency": "USD",
            }
            snapshot = ItadSnapshot.model_validate_json(
                json.dumps(
                    {
                        "binding": {
                            "igdb_id": 100 + index,
                            "steam_app_id": 1000 + index,
                            "itad_id": str(UUID(int=61 + index)),
                            "selection_revision": 1,
                        },
                        "title": title,
                        "canonical_url": (
                            f"https://isthereanydeal.com/game/strategy-{index}/info/"
                        ),
                        "retrieved_at": now.isoformat(),
                        "offers": [
                            {
                                "shop": {"id": 61, "name": "Steam"},
                                "price": money,
                                "regular": money,
                                "cut": 0,
                                "voucher": None,
                                "platforms": [{"id": 1, "name": "Windows"}],
                                "drm": [],
                                "timestamp": now.astimezone(offer_timezone).isoformat(),
                                "expiry": None,
                                "url": (
                                    "https://store.steampowered.com/app/"
                                    f"{1000 + index}/"
                                ),
                            }
                        ],
                        "omissions": [],
                        "coverage": "partial",
                    }
                )
            )
            collected.append(
                project_joint_source(
                    scope, "itad", snapshot, scope.use_versions[1], synthetic=True
                )
            )
        outcomes = tuple(
            SourceOutcome(
                stream=stream,
                requested=stream in streams,
                disposition="acquired" if stream in streams else "excluded",
                coverage="partial"
                if stream == "itad" and stream in streams
                else ("complete" if stream in streams else None),
                reason="substantive_evidence" if stream in streams else "not_requested",
                attempt_at=now if stream in streams else None,
                started_at=now if stream in streams else None,
                ended_at=now if stream in streams else None,
                supplier_observed_at=None,
                supplier_updated_at=None,
                attempt_count=int(stream in streams),
                authorized_dispatch_count=int(stream in streams),
                observed_response_count=int(stream in streams),
                received_count=None,
                excluded_count=None,
                retained_count=None,
                binding_reference=str(UUID(int=171)),
                use_grant_reference=None,
                limitations=(),
            )
            for stream in STREAMS
        )
        value = synthesize_joint(
            JointDescriptor(scope=scope),
            tuple(collected),
            outcomes,
            run_id=UUID(int=4300 + index),
            generated_at=now,
            client=OriginalModel(),
            model="synthetic-model",
            provider="mock",
            before_stage=lambda: None,
        )
        result.append(value.model_dump_json().encode("utf-8"))
    return tuple(result)


def request_for(raw: tuple[bytes, ...], now: datetime) -> StrategyRequest:
    return StrategyRequest(
        purpose="Evaluate a short cooperative puzzle for a publisher discussion",
        platform="Windows",
        region="US",
        as_of=now,
        selections=tuple(
            StrategySelection(
                report_id=json.loads(content)["report"]["report_id"],
                original_sha256=hashlib.sha256(content).hexdigest(),
                role="target" if index == 0 else "direct_competitor",
                selection_reason="Selected for puzzle play; demand remains unmeasured.",
            )
            for index, content in enumerate(raw)
        ),
    )
