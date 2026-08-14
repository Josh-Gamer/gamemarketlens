"""Checked-in offline example packs for demo delivery layers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from game_market_intel.config import AppSettings
from game_market_intel.llm import CompetitorSummaryProvider
from game_market_intel.models import AnalysisResult
from game_market_intel.services.analysis import run_custom_analysis, run_sample_analysis

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
TRAILS_FIRST_CHAPTER_DIR = (
    REPOSITORY_ROOT / "data" / "examples" / "trails_first_chapter"
)


@dataclass(frozen=True)
class ExamplePack:
    key: str
    cli_id: str
    label: str
    description: str
    service_path: Literal["sample", "custom"]
    project_title: str | None = None
    target_market: str | None = None
    platforms: tuple[str, ...] | None = None
    genre: str | None = None
    audience: str | None = None
    business_question: str | None = None
    competitor_csv_path: Path | None = None
    feedback_txt_path: Path | None = None


EXAMPLE_PACKS: tuple[ExamplePack, ...] = (
    ExamplePack(
        key="hades_bundled_sample",
        cli_id="hades",
        label="Hades bundled sample",
        description=(
            "Bundled offline sample for the default portfolio demo; illustrative "
            "and not statistically representative."
        ),
        service_path="sample",
    ),
    ExamplePack(
        key="trails_first_chapter",
        cli_id="trails-first-chapter",
        label="Trails in the Sky 1st Chapter offline example pack",
        description=(
            "Checked-in illustrative offline CSV/TXT example pack; not live "
            "research or representative market data."
        ),
        service_path="custom",
        project_title="Trails in the Sky 1st Chapter",
        target_market="North America and Western Europe",
        platforms=("Nintendo Switch", "Nintendo Switch 2", "PlayStation 5", "Steam"),
        genre="JRPG remake",
        audience=(
            "Newcomers and returning JRPG players interested in story-rich "
            "classic series remakes"
        ),
        business_question=(
            "What positioning signals and onboarding risks should be considered "
            "when evaluating a classic JRPG remake for modern audiences?"
        ),
        competitor_csv_path=TRAILS_FIRST_CHAPTER_DIR / "competitors.csv",
        feedback_txt_path=TRAILS_FIRST_CHAPTER_DIR / "player_feedback.txt",
    ),
)


def get_example_pack(key: str) -> ExamplePack:
    for example_pack in EXAMPLE_PACKS:
        if example_pack.key == key:
            return example_pack
    raise ValueError(f"Unknown example pack: {key}")


def get_example_pack_by_cli_id(cli_id: str) -> ExamplePack:
    for example_pack in EXAMPLE_PACKS:
        if example_pack.cli_id == cli_id:
            return example_pack

    available_ids = ", ".join(example_pack.cli_id for example_pack in EXAMPLE_PACKS)
    raise ValueError(
        f"Unknown example pack ID: {cli_id}. Available example pack IDs: "
        f"{available_ids}"
    )


def _relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPOSITORY_ROOT))
    except ValueError:
        return path.name


def _read_example_file(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        reason = exc.strerror or exc.__class__.__name__
        raise ValueError(
            f"Could not read example pack file {_relative_path(path)}: {reason}"
        ) from exc


def run_example_pack_analysis(
    example_pack: ExamplePack,
    *,
    provider: CompetitorSummaryProvider | None = None,
    settings: AppSettings | None = None,
) -> AnalysisResult:
    if example_pack.service_path == "sample":
        return run_sample_analysis(provider=provider, settings=settings)

    project_title = example_pack.project_title
    competitor_csv_path = example_pack.competitor_csv_path
    feedback_txt_path = example_pack.feedback_txt_path
    if (
        project_title is None
        or competitor_csv_path is None
        or feedback_txt_path is None
    ):
        raise ValueError(f"Example pack {example_pack.key} is missing custom inputs")

    return run_custom_analysis(
        project_title=project_title,
        competitor_csv=_read_example_file(competitor_csv_path),
        competitor_filename=_relative_path(competitor_csv_path),
        feedback_txt=_read_example_file(feedback_txt_path),
        feedback_filename=_relative_path(feedback_txt_path),
        target_market=example_pack.target_market,
        platforms=example_pack.platforms,
        genre=example_pack.genre,
        audience=example_pack.audience,
        business_question=example_pack.business_question,
        provider=provider,
        settings=settings,
    )
