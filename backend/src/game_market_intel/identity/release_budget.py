"""Keep the original wire budget even for many long regional release rows."""

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .models import (
    MAX_CONTEXT_RELEASES,
    MAX_PROJECTED_RESPONSE_BYTES,
    IdentityCandidate,
    IdentityReleaseContext,
    IdentityResolveData,
    IdentityResolveRequest,
    NameIdentityRequest,
)
from .platform_release import retention_order


def fit_releases(
    request: IdentityResolveRequest,
    ranked: tuple[IdentityCandidate, ...],
    raw: list[Mapping[str, Any]],
    at: float,
    matches: Callable[[str | None, Iterable[str]], bool],
) -> tuple[IdentityCandidate, ...]:
    """Clip disclosure after validation and ranking. Never drop identities."""

    def fits(rows: tuple[IdentityCandidate, ...]) -> bool:
        data = IdentityResolveData(request_mode=request.mode, candidates=rows)
        return (
            len(data.model_dump_json().encode("utf-8")) <= MAX_PROJECTED_RESPONSE_BYTES
        )

    if fits(ranked):
        return ranked
    source = {item["id"]: item for item in raw}
    order: list[tuple[int, ...]] = []
    for candidate in ranked:
        releases = candidate.release_context.releases
        priority = retention_order(source[candidate.source_game_id], at)
        # Client-side selection recomputes the ranking hints from public rows.
        needed: list[int] = []
        if isinstance(request, NameIdentityRequest):
            for hint, field in (
                (request.region, "region"),
                (request.release_or_edition, "human"),
            ):
                for i in priority:
                    if matches(hint, [getattr(releases[i], field) or ""]):
                        needed.append(i)
                        break
        order.append(tuple(dict.fromkeys((*needed, *priority))))

    def clip(limit: int) -> tuple[IdentityCandidate, ...]:
        updated = []
        for row, indices in zip(ranked, order, strict=True):
            original = row.release_context
            if len(indices) <= limit or original.assessment is None:
                updated.append(row)
                continue
            exposed = IdentityReleaseContext(
                first_release_date=original.first_release_date,
                releases=tuple(original.releases[i] for i in sorted(indices[:limit])),
                assessment=original.assessment.with_retention(limit),
            )
            updated.append(row.model_copy(update={"release_context": exposed}))
        return tuple(updated)

    # At most two ranking hints plus both Full Release and conflict witnesses.
    low, high = 4, MAX_CONTEXT_RELEASES - 1
    best = ranked
    while low <= high:
        middle = (low + high) // 2
        candidate_rows = clip(middle)
        if fits(candidate_rows):
            best = candidate_rows
            low = middle + 1
        else:
            high = middle - 1
    # If even the minimum is too large the existing response guard must reject.
    return best
