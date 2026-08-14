"""Normalize source data and assign deterministic, inspectable evidence IDs."""

import hashlib
import json

from pydantic import BaseModel

from game_market_intel.models import (
    CompetitorInput,
    GameInput,
    NormalizedCompetitor,
    NormalizedPlayerFeedback,
    NormalizedProject,
    PlayerFeedbackInput,
)


def _clean_text(value: str) -> str:
    return " ".join(value.split())


def _stable_id(
    prefix: str,
    position: int,
    record: BaseModel,
    *,
    exclude: set[str] | None = None,
) -> str:
    canonical = json.dumps(
        record.model_dump(mode="json", exclude=exclude, exclude_none=True),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    digest = hashlib.sha256(f"{prefix}:{position}:{canonical}".encode()).hexdigest()[
        :12
    ]
    return f"{prefix}-{digest}"


def _normalize_competitor(
    record: CompetitorInput, position: int
) -> NormalizedCompetitor:
    normalized = CompetitorInput.model_validate(
        record.model_dump()
        | {
            "platforms": tuple(
                dict.fromkeys(_clean_text(item) for item in record.platforms)
            ),
            "differentiators": tuple(
                dict.fromkeys(_clean_text(item) for item in record.differentiators)
            ),
            "positioning": _clean_text(record.positioning),
            "source_type": _clean_text(record.source_type)
            if record.source_type is not None
            else None,
        }
    )
    return NormalizedCompetitor.model_validate(
        normalized.model_dump()
        | {
            "evidence_id": _stable_id(
                "cmp", position, normalized, exclude={"source_type"}
            )
        }
    )


def _normalize_feedback(
    record: PlayerFeedbackInput, position: int
) -> NormalizedPlayerFeedback:
    normalized = PlayerFeedbackInput.model_validate(
        record.model_dump() | {"text": _clean_text(record.text)}
    )
    return NormalizedPlayerFeedback.model_validate(
        normalized.model_dump()
        | {"evidence_id": _stable_id("fb", position, normalized)}
    )


def normalize_inputs(
    game: GameInput,
    competitors: tuple[CompetitorInput, ...],
    feedback: tuple[PlayerFeedbackInput, ...],
) -> NormalizedProject:
    """Return canonical records with IDs stable for the same ordered input."""

    normalized_game = GameInput.model_validate(
        game.model_dump()
        | {
            "platforms": tuple(
                dict.fromkeys(_clean_text(item) for item in game.platforms)
            ),
            "business_question": _clean_text(game.business_question),
        }
    )
    normalized_competitors = tuple(
        _normalize_competitor(record, position)
        for position, record in enumerate(competitors, start=1)
    )
    normalized_feedback = tuple(
        _normalize_feedback(record, position)
        for position, record in enumerate(feedback, start=1)
    )
    return NormalizedProject(
        game=normalized_game,
        competitors=normalized_competitors,
        player_feedback=normalized_feedback,
    )
