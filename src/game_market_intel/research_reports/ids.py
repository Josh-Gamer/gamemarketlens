"""Deterministic trusted-ID ownership for automatic research reports."""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from game_market_intel.research_reports.models import (
    ClaimDraft,
    FactDraft,
    ResearchObject,
    ResearchObjectInput,
    SectionId,
    SourceMaterialInput,
)


def _normalize(value: Any) -> Any:
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, Mapping):
        return {key: _normalize(value[key]) for key in sorted(value)}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [_normalize(item) for item in value]
    return value


def canonical_payload(value: Any) -> str:
    """Return one stable normalized JSON representation for hashing/dup checks."""

    return json.dumps(
        _normalize(value),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def _digest(prefix: str, payload: Any) -> str:
    value = hashlib.sha256(canonical_payload(payload).encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{value}"


def content_sha256(content_text: str) -> str:
    return hashlib.sha256(content_text.encode("utf-8")).hexdigest()


def create_research_object_id(research_object: ResearchObjectInput) -> str:
    return _digest("game", research_object.model_dump(mode="json"))


def create_source_id(
    research_object: ResearchObject,
    source: SourceMaterialInput,
    content_digest: str,
) -> str:
    return create_source_id_from_components(
        research_object,
        source_key=source.source_key,
        canonical_url=str(source.canonical_url),
        provider_source_id=source.provider_source_id,
        content_digest=content_digest,
    )


def create_source_id_from_components(
    research_object: ResearchObject,
    *,
    source_key: str,
    canonical_url: str,
    provider_source_id: str,
    content_digest: str,
) -> str:
    """Create one trusted source ID without requiring a packet-only input model."""

    return _digest(
        "src",
        {
            "research_object_id": research_object.research_object_id,
            "research_object_revision": research_object.revision,
            "source_key": source_key,
            "canonical_url": canonical_url,
            "provider_source_id": provider_source_id,
            "content_sha256": content_digest,
        },
    )


def fact_canonical_payload(
    research_object: ResearchObject,
    draft: FactDraft,
) -> dict[str, Any]:
    payload = draft.model_dump(mode="json")
    payload["source_references"] = sorted(
        payload["source_references"],
        key=lambda item: (item["source_id"], item["locator"]),
    )
    return {
        "research_object_id": research_object.research_object_id,
        "research_object_revision": research_object.revision,
        "fact": payload,
    }


def create_fact_id(research_object: ResearchObject, draft: FactDraft) -> str:
    return _digest("fact", fact_canonical_payload(research_object, draft))


def claim_canonical_payload(
    research_object: ResearchObject,
    section_id: SectionId,
    draft: ClaimDraft,
) -> dict[str, Any]:
    payload = draft.model_dump(mode="json")
    payload["fact_ids"] = sorted(payload["fact_ids"])
    return {
        "research_object_id": research_object.research_object_id,
        "research_object_revision": research_object.revision,
        "section_id": section_id,
        "claim": payload,
    }


def create_claim_id(
    research_object: ResearchObject,
    section_id: SectionId,
    draft: ClaimDraft,
) -> str:
    return _digest(
        "claim",
        claim_canonical_payload(research_object, section_id, draft),
    )
