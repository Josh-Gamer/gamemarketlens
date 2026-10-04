"""Reuse exact Steam title evidence without admitting an incompatible IGDB stream."""

from __future__ import annotations

from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.research_reports.joint_contract import JointBinding
from game_market_intel.sources.source_title_aliases import retained_title_aliases


def shared_steam_titles(
    bindings: list[JointBinding], candidate: IdentityCandidate
) -> list[JointBinding]:
    """A shared AppID plus matching title can corroborate that product's aliases."""
    steam_ids = {
        item.uid for item in candidate.external_ids if item.source.casefold() == "steam"
    }
    context = candidate.version_or_parent_context
    if (
        candidate.entity_class
        not in {"main/base game", "remake", "remaster", "port", "expanded game"}
        or context.version_parent is not None
        or context.version_title is not None
        or context.parent_game is not None
        or len(steam_ids) != 1
    ):
        return bindings
    result: list[JointBinding] = []
    for binding in bindings:
        if (
            binding.stream == "steam_store"
            and binding.method == "official_cross_id"
            and steam_ids == {binding.provider_id}
            and candidate.canonical_title.casefold()
            == (binding.selected_title or "").casefold()
        ):
            aliases = retained_title_aliases(
                (
                    *candidate.alternative_titles,
                    *candidate.localized_titles,
                    *binding.verified_title_aliases,
                )
            )
            if aliases == binding.verified_title_aliases:
                result.append(binding)
                continue
            reference = f"igdb:{candidate.source_game_id}/steam:{binding.provider_id}"
            result.append(
                JointBinding.model_validate(
                    {
                        **binding.model_dump(),
                        "verified_title_aliases": aliases,
                        "evidence_references": tuple(
                            dict.fromkeys((*binding.evidence_references, reference))
                        ),
                    }
                )
            )
        else:
            result.append(binding)
    return result
