"""Checked-in packet parsing and trusted source-record normalization."""

from pathlib import Path

from pydantic import ValidationError

from game_market_intel.research_reports.ids import (
    content_sha256,
    create_research_object_id,
    create_source_id,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchSourcePacket,
    SourceRecord,
    ValidatedSourceMaterial,
)


class PacketValidationError(ValueError):
    """A checked-in packet failed its bounded public-safe contract."""


def load_research_source_packet(path: Path) -> ResearchSourcePacket:
    try:
        payload = path.read_text(encoding="utf-8")
        return ResearchSourcePacket.model_validate_json(payload)
    except (OSError, UnicodeError, ValidationError, ValueError):
        raise PacketValidationError(
            "The checked-in research source packet is missing or invalid."
        ) from None


def normalize_research_packet(
    packet: ResearchSourcePacket,
) -> tuple[ResearchObject, tuple[ValidatedSourceMaterial, ...]]:
    research_object = ResearchObject(
        **packet.research_object.model_dump(),
        research_object_id=create_research_object_id(packet.research_object),
    )
    materials: list[ValidatedSourceMaterial] = []
    source_ids: set[str] = set()
    for source in packet.sources:
        digest = content_sha256(source.content_text)
        source_id = create_source_id(research_object, source, digest)
        if source_id in source_ids:
            raise PacketValidationError("The packet produced a duplicate source ID.")
        source_ids.add(source_id)
        record = SourceRecord(
            source_id=source_id,
            research_object_id=research_object.research_object_id,
            research_object_revision=research_object.revision,
            source_family=source.source_family,
            source_type=source.source_type,
            source_label=source.source_label,
            canonical_url=source.canonical_url,
            provider_source_id=source.provider_source_id,
            retrieved_at=source.retrieved_at,
            published_at=source.published_at,
            language=source.language,
            platform=source.platform,
            region=source.region,
            time_scope=source.time_scope,
            attribution=source.attribution,
            reuse_note=source.reuse_note,
            content_sha256=digest,
            safe_excerpt=source.content_text[:500],
        )
        materials.append(
            ValidatedSourceMaterial(
                source_record=record,
                content_text=source.content_text,
            )
        )
    return research_object, tuple(materials)
