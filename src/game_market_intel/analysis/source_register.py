"""Build deterministic source-register rows from normalized evidence."""

from pydantic import AnyHttpUrl

from game_market_intel.models import NormalizedProject, SourceRegisterRow


def _evidence_scope(evidence_ids: tuple[str, ...]) -> str:
    has_competitor = any(evidence_id.startswith("cmp-") for evidence_id in evidence_ids)
    has_feedback = any(evidence_id.startswith("fb-") for evidence_id in evidence_ids)
    if has_competitor and has_feedback:
        return "competitor + player-feedback evidence"
    if has_competitor:
        return "competitor evidence"
    if has_feedback:
        return "player-feedback evidence"
    return "unknown evidence"


def _source_key(
    source_label: str,
    source_type: str | None,
    source_url: AnyHttpUrl | None,
) -> tuple[str, str | None, str | None]:
    return (
        source_label,
        source_type,
        str(source_url) if source_url is not None else None,
    )


def build_source_register(project: NormalizedProject) -> tuple[SourceRegisterRow, ...]:
    """Group normalized evidence records by first-seen supplied source metadata."""

    evidence_by_source: dict[tuple[str, str | None, str | None], list[str]] = {}

    for competitor in project.competitors:
        key = _source_key(
            competitor.source_label,
            competitor.source_type,
            competitor.source_url,
        )
        evidence_by_source.setdefault(key, []).append(competitor.evidence_id)

    for feedback in project.player_feedback:
        key = _source_key(
            feedback.source_label,
            feedback.source_type,
            feedback.source_url,
        )
        evidence_by_source.setdefault(key, []).append(feedback.evidence_id)

    return tuple(
        SourceRegisterRow(
            source_label=source_label,
            source_type=source_type,
            source_url=source_url,
            evidence_scope=_evidence_scope(tuple(evidence_ids)),
            evidence_ids=tuple(evidence_ids),
        )
        for (
            source_label,
            source_type,
            source_url,
        ), evidence_ids in evidence_by_source.items()
    )
