"""Build the single research fixture strictly from the normalized fields and source
grants.
"""

from datetime import datetime
from functools import lru_cache
from importlib.resources import files

from pydantic import BaseModel, ConfigDict

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import (
    JointDescriptor,
    JointFact,
    JointSourceRecord,
    SourceOutcome,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionV1
from game_market_intel.sources.itad_projection import ItadSnapshot


class _FixtureRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class SeedReport(_FixtureRecord):
    generated_at: datetime
    source_records: tuple[JointSourceRecord, ...]
    structured_facts: tuple[JointFact, ...]


class Seed(_FixtureRecord):
    report: SeedReport
    descriptor: JointDescriptor
    outcomes: tuple[SourceOutcome, ...]
    pricing: ItadSnapshot
    igdb_projection: IgdbGameProfileProjectionV1


class Material(_FixtureRecord):
    seed: Seed
    captured: CompetitionBundle
    now: datetime
    protocol: dict[str, str]


@lru_cache(maxsize=1)
def material() -> Material:
    import json

    raw = files(__package__).joinpath("material.json").read_bytes()
    if (
        fingerprint(json.loads(raw))
        != "e954c14ab27cda8a261a06cb737ee3cd4597f63f9e6f4789d1ca942a35b914d2"
    ):
        raise ValueError("Paired material differs.")
    return Material.model_validate_json(raw)
