"""Explicit base-source reuse; selected products and ambiguous IDs stay separate."""

from __future__ import annotations

from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.research_reports.edition_base import BASE_STREAMS, EditionBase
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointScope,
    JointStop,
    Stream,
)


def source_ids(
    selected: IdentityCandidate,
    parent: IdentityCandidate | None,
    proof: EditionBase | None,
    source: str,
) -> tuple[set[str], bool]:
    """Reuse a parent edge only after a fresh exact relationship was established."""
    own = {i.uid for i in selected.external_ids if i.source.casefold() == source}
    if parent is None:
        return own, False
    relation = selected.version_or_parent_context.version_parent
    context = parent.version_or_parent_context
    if (
        proof is None
        or proof.selected_igdb_id != selected.source_game_id
        or parent.source_game_id != proof.igdb_id
        or parent.canonical_title != proof.title
        or parent.identity_provenance.entity_url != proof.canonical_url
        or relation is None
        or (relation.source_game_id, relation.name) != (proof.igdb_id, proof.title)
        or context.version_parent is not None
        or context.parent_game is not None
        or context.version_title is not None
    ):
        raise JointStop("identity_conflict")
    shared = {i.uid for i in parent.external_ids if i.source.casefold() == source}
    if not shared or own and (len(own) != 1 or own != shared):
        return own, False
    # An exact shared AppID describes the base game even when the edition repeats
    # it. A distinct own product always keeps its own identity and price scope.
    return shared, True


def label_base(binding: JointBinding, base: EditionBase) -> JointBinding:
    if binding.stream not in BASE_STREAMS or binding.method != "official_cross_id":
        raise JointStop("identity_conflict")
    references = tuple(
        dict.fromkeys((*base.evidence_references, *binding.evidence_references))
    )
    return JointBinding.model_validate(
        {
            **binding.model_dump(),
            "selected_title": base.title,
            "evidence_references": references,
        }
    )


def inherit_subject(
    scope: JointScope, binding: JointBinding, upstream: Stream
) -> JointBinding:
    base = scope.base_for(upstream)
    return label_base(binding, base) if base is not None else binding
