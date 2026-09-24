"""Adapter-private canonical report storage; no publication or application wiring."""

from __future__ import annotations

from datetime import datetime
from typing import Final
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import BYTEA, JSONB
from sqlalchemy.dialects.postgresql import UUID as POSTGRESQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from game_market_intel.storage.postgresql.base import PostgresqlBase

REPORT_OPERATION_FAMILIES: Final = (
    ("research_report_igdb_game_profile_run", "igdb_game_profile"),
    ("research_report_wikidata_game_profile_run", "wikidata_game_profile"),
    ("research_report_igdb_wikidata_game_profile_run", "igdb_wikidata_game_profile"),
    ("research_report_igdb_steam_store_profile_run", "igdb_steam_store_profile"),
    (
        "research_report_igdb_steam_store_browser_page_run",
        "igdb_steam_store_browser_profile",
    ),
    (
        "research_report_igdb_steam_store_player_feedback_run",
        "igdb_steam_player_feedback",
    ),
    (
        "research_report_igdb_steam_store_player_feedback_browser_page_run",
        "igdb_steam_player_feedback_browser",
    ),
    ("research_report_igdb_itad_price_snapshot_run", "igdb_itad_price_snapshot"),
    (
        "research_report_igdb_opencritic_critic_evidence_run",
        "igdb_opencritic_critic_evidence",
    ),
    ("research_report_joint_game_evidence_run", "joint_game_evidence"),
)
REPORT_PROJECTION_MAX_BYTES: Final = 262_144
REPORT_ARTIFACT_MAX_BYTES: Final = 1_048_576
REPORT_JSON_PROJECTIONS: Final = (
    "research_object_metadata",
    "parent_snapshot",
    "regeneration_descriptor",
    "source_summary",
    "section_status_summary",
    "provider_summary",
    "safe_operation_metadata",
    "retention_metadata",
)


def _report_id_check(column: str) -> str:
    return f"char_length({column}) = 19 AND {column} ~ '^report-[0-9a-f]{{12}}$'"


def _projection_check(column: str) -> CheckConstraint:
    shape = (
        f"CASE WHEN jsonb_typeof({column}) = 'array' "
        f"THEN jsonb_array_length({column}) BETWEEN 1 AND 12 ELSE false END"
        if column == "source_summary"
        else f"jsonb_typeof({column}) = 'object'"
    )
    return CheckConstraint(
        f"{column} IS NULL OR (({shape}) AND "
        f"octet_length({column}::text) <= {REPORT_PROJECTION_MAX_BYTES}) IS TRUE",
        name=f"{column}_shape",
    )


class AutomaticReportRow(PostgresqlBase):
    """Bounded owner-scoped metadata and minimal lineage tombstones."""

    __tablename__ = "automatic_reports"

    owner_user_id: Mapped[UUID] = mapped_column(POSTGRESQL_UUID, primary_key=True)
    report_id: Mapped[str] = mapped_column(Text(collation="C"), primary_key=True)
    operation: Mapped[str] = mapped_column(Text)
    report_family: Mapped[str] = mapped_column(Text)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    public_schema_version: Mapped[str] = mapped_column(Text)
    report_contract_version: Mapped[str] = mapped_column(Text)
    outer_schema_version: Mapped[str | None] = mapped_column(Text)
    research_object_id: Mapped[str] = mapped_column(Text)
    research_object_title: Mapped[str | None] = mapped_column(Text)
    research_object_metadata: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    metadata_version: Mapped[int] = mapped_column(SmallInteger)
    lineage_version: Mapped[int] = mapped_column(SmallInteger)
    root_report_id: Mapped[str] = mapped_column(Text(collation="C"))
    parent_report_id: Mapped[str | None] = mapped_column(Text(collation="C"))
    generation_number: Mapped[int] = mapped_column(Integer)
    refinement_kind: Mapped[str] = mapped_column(Text)
    refinement_note: Mapped[str | None] = mapped_column(Text)
    scope_sha256: Mapped[str] = mapped_column(Text)
    parent_snapshot: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    regeneration_descriptor: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    source_summary: Mapped[list[dict[str, object]] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    section_status_summary: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    provider_summary: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    safe_operation_metadata: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    retention_metadata: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    lifecycle_state: Mapped[str] = mapped_column(Text)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retirement_reason: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_user_id"],
            ["gmi.users.user_id"],
            name="fk_automatic_reports_owner_user_id_users",
        ),
        ForeignKeyConstraint(
            ["owner_user_id", "root_report_id"],
            ["gmi.automatic_reports.owner_user_id", "gmi.automatic_reports.report_id"],
            name="fk_automatic_reports_owner_root_report",
        ),
        ForeignKeyConstraint(
            ["owner_user_id", "parent_report_id"],
            ["gmi.automatic_reports.owner_user_id", "gmi.automatic_reports.report_id"],
            name="fk_automatic_reports_owner_parent_report",
        ),
        CheckConstraint(_report_id_check("report_id"), name="report_id"),
        CheckConstraint(
            " OR ".join(
                f"(operation = '{operation}' AND report_family = '{family}')"
                for operation, family in REPORT_OPERATION_FAMILIES
            ),
            name="operation_family",
        ),
        CheckConstraint(
            "(operation <> 'research_report_joint_game_evidence_run' AND "
            "public_schema_version = 'automatic_research_report_v1' "
            "AND report_contract_version = 'general_game_report_v1' AND ("
            "(operation = 'research_report_igdb_wikidata_game_profile_run' "
            "AND outer_schema_version IS NOT NULL "
            "AND outer_schema_version = 'selected_igdb_wikidata_research_report_v1') "
            "OR (operation = 'research_report_igdb_itad_price_snapshot_run' "
            "AND outer_schema_version IS NOT NULL "
            "AND outer_schema_version = 'selected_igdb_itad_price_snapshot_v1' "
            "AND metadata_version = 2 AND lineage_version = 2) "
            "OR (operation = 'research_report_igdb_opencritic_critic_evidence_run' "
            "AND outer_schema_version IS NOT NULL "
            "AND outer_schema_version = 'selected_igdb_opencritic_critic_evidence_v1' "
            "AND metadata_version = 2 AND lineage_version = 2) "
            "OR (operation NOT IN ('research_report_igdb_wikidata_game_profile_run', "
            "'research_report_igdb_itad_price_snapshot_run', "
            "'research_report_igdb_opencritic_critic_evidence_run') "
            "AND outer_schema_version IS NULL))) "
            "OR (operation = 'research_report_joint_game_evidence_run' "
            "AND report_family = 'joint_game_evidence' "
            "AND public_schema_version = 'automatic_joint_game_report_v1' "
            "AND report_contract_version = 'joint_game_report_v1' "
            "AND outer_schema_version = 'selected_joint_game_evidence_v1' "
            "AND outer_schema_version IS NOT NULL "
            "AND metadata_version = 2 AND lineage_version = 2)",
            name="public_contract",
        ),
        CheckConstraint(
            "(metadata_version = 1 AND lineage_version = 1) OR "
            "(metadata_version = 2 AND lineage_version = 2)",
            name="metadata_lineage_versions",
        ),
        CheckConstraint(
            "char_length(research_object_id) = 17 "
            "AND research_object_id ~ '^game-[0-9a-f]{12}$'",
            name="research_object_id",
        ),
        CheckConstraint(
            "research_object_title IS NULL OR "
            "char_length(research_object_title) BETWEEN 1 AND 200",
            name="research_object_title",
        ),
        CheckConstraint(_report_id_check("root_report_id"), name="root_report_id"),
        CheckConstraint(
            f"parent_report_id IS NULL OR ({_report_id_check('parent_report_id')})",
            name="parent_report_id",
        ),
        CheckConstraint(
            "generation_number BETWEEN 0 AND 1000000", name="generation_number"
        ),
        CheckConstraint(
            "refinement_kind IN ('initial', 'rerun_same_scope')",
            name="refinement_kind",
        ),
        CheckConstraint(
            "refinement_note IS NULL OR char_length(refinement_note) BETWEEN 1 AND 500",
            name="refinement_note",
        ),
        CheckConstraint(
            "char_length(scope_sha256) = 64 AND scope_sha256 ~ '^[0-9a-f]{64}$'",
            name="scope_sha256",
        ),
        CheckConstraint(
            "isfinite(saved_at) AND isfinite(generated_at) "
            "AND (retired_at IS NULL OR "
            "(isfinite(retired_at) AND retired_at >= saved_at))",
            name="timestamps",
        ),
        CheckConstraint(
            "(refinement_kind = 'initial' AND root_report_id = report_id "
            "AND parent_report_id IS NULL AND generation_number = 0 "
            "AND parent_snapshot IS NULL) OR "
            "(refinement_kind = 'rerun_same_scope' AND parent_report_id IS NOT NULL "
            "AND parent_report_id <> report_id AND root_report_id <> report_id "
            "AND generation_number >= 1 AND "
            "(lifecycle_state <> 'active' OR parent_snapshot IS NOT NULL))",
            name="lineage_shape",
        ),
        CheckConstraint(
            "(lifecycle_state = 'active' AND retired_at IS NULL "
            "AND retirement_reason IS NULL) OR "
            "(lifecycle_state IN ('user_deleted', 'retention_evicted') "
            "AND retired_at IS NOT NULL AND retirement_reason IS NOT NULL "
            "AND retirement_reason = lifecycle_state)",
            name="lifecycle_shape",
        ),
        CheckConstraint(
            "lifecycle_state <> 'active' OR (research_object_title IS NOT NULL "
            "AND research_object_metadata IS NOT NULL AND source_summary IS NOT NULL "
            "AND section_status_summary IS NOT NULL AND provider_summary IS NOT NULL "
            "AND safe_operation_metadata IS NOT NULL "
            "AND retention_metadata IS NOT NULL "
            "AND ((metadata_version = 1 AND regeneration_descriptor IS NULL) OR "
            "(metadata_version = 2 AND regeneration_descriptor IS NOT NULL)))",
            name="active_projection",
        ),
        CheckConstraint(
            "lifecycle_state = 'active' OR (research_object_title IS NULL "
            "AND refinement_note IS NULL AND "
            + " AND ".join(f"{column} IS NULL" for column in REPORT_JSON_PROJECTIONS)
            + ")",
            name="retired_projection",
        ),
        CheckConstraint(
            " + ".join(
                f"COALESCE(octet_length({column}::text), 0)"
                for column in REPORT_JSON_PROJECTIONS
            )
            + f" <= {REPORT_PROJECTION_MAX_BYTES}",
            name="projection_bytes",
        ),
        *(_projection_check(column) for column in REPORT_JSON_PROJECTIONS),
        Index(
            "ix_automatic_reports_owner_active_order",
            "owner_user_id",
            text("saved_at DESC"),
            text("report_id ASC"),
            postgresql_where=text("lifecycle_state = 'active'"),
        ),
        Index("ix_automatic_reports_owner_root", "owner_user_id", "root_report_id"),
        Index(
            "ix_automatic_reports_owner_parent",
            "owner_user_id",
            "parent_report_id",
            postgresql_where=text("parent_report_id IS NOT NULL"),
        ),
    )


class AutomaticReportArtifactRow(PostgresqlBase):
    """Exact canonical bytes; digest/content/publication validation is external."""

    __tablename__ = "automatic_report_artifacts"

    owner_user_id: Mapped[UUID] = mapped_column(POSTGRESQL_UUID, primary_key=True)
    report_id: Mapped[str] = mapped_column(Text(collation="C"), primary_key=True)
    artifact_kind: Mapped[str] = mapped_column(Text, primary_key=True)
    media_type: Mapped[str] = mapped_column(Text)
    content: Mapped[bytes] = mapped_column(BYTEA)
    byte_count: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_user_id", "report_id"],
            ["gmi.automatic_reports.owner_user_id", "gmi.automatic_reports.report_id"],
            name="fk_automatic_report_artifacts_owner_report",
        ),
        CheckConstraint(_report_id_check("report_id"), name="report_id"),
        CheckConstraint("artifact_kind IN ('markdown', 'json')", name="kind"),
        CheckConstraint(
            "(artifact_kind = 'markdown' AND media_type = "
            "'text/markdown; charset=utf-8') OR "
            "(artifact_kind = 'json' AND media_type = 'application/json')",
            name="media_type",
        ),
        CheckConstraint(
            f"octet_length(content) BETWEEN 1 AND {REPORT_ARTIFACT_MAX_BYTES}",
            name="content_bounds",
        ),
        CheckConstraint(
            f"byte_count BETWEEN 1 AND {REPORT_ARTIFACT_MAX_BYTES} "
            "AND byte_count = octet_length(content)",
            name="byte_count",
        ),
        CheckConstraint(
            "char_length(sha256) = 64 AND sha256 ~ '^[0-9a-f]{64}$'", name="sha256"
        ),
        CheckConstraint("isfinite(created_at)", name="created_at"),
    )
