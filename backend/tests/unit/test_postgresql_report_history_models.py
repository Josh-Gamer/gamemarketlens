"""Independent G17AI mapping, graph and frozen migration contract."""

from __future__ import annotations

import ast
import hashlib
import io
import runpy
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Table
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql.base import PGDialect
from sqlalchemy.orm import RelationshipProperty
from sqlalchemy.schema import CreateIndex, CreateTable

from alembic import command
from game_market_intel.research_reports.published_results import OPERATION_REPORT_FAMILY
from game_market_intel.storage.postgresql import (
    POSTGRESQL_METADATA,
    AutomaticReportArtifactRow,
    AutomaticReportRow,
    PostgresqlBase,
)
from game_market_intel.storage.postgresql.report_history_models import (
    REPORT_ARTIFACT_MAX_BYTES,
    REPORT_JSON_PROJECTIONS,
    REPORT_OPERATION_FAMILIES,
    REPORT_PROJECTION_MAX_BYTES,
)

BACKEND = Path(__file__).resolve().parents[2]
VERSIONS = BACKEND / "alembic/versions"
MIGRATION = VERSIONS / "g17ai0012_add_automatic_report_history_foundation.py"
REPORT_COLUMNS = (
    "owner_user_id report_id operation report_family saved_at generated_at "
    "public_schema_version report_contract_version outer_schema_version "
    "research_object_id research_object_title research_object_metadata "
    "metadata_version lineage_version root_report_id parent_report_id "
    "generation_number refinement_kind refinement_note scope_sha256 "
    "parent_snapshot regeneration_descriptor source_summary section_status_summary "
    "provider_summary safe_operation_metadata retention_metadata lifecycle_state "
    "retired_at retirement_reason"
).split()
ARTIFACT_COLUMNS = (
    "owner_user_id report_id artifact_kind media_type content byte_count sha256 "
    "created_at"
).split()
JSON_COLUMNS = {
    "research_object_metadata",
    "parent_snapshot",
    "regeneration_descriptor",
    "source_summary",
    "section_status_summary",
    "provider_summary",
    "safe_operation_metadata",
    "retention_metadata",
}
REPORT_NULLABLE = JSON_COLUMNS | {
    "outer_schema_version",
    "research_object_title",
    "parent_report_id",
    "refinement_note",
    "retired_at",
    "retirement_reason",
}
REPORT_CHECKS = {
    "report_id",
    "operation_family",
    "public_contract",
    "metadata_lineage_versions",
    "research_object_id",
    "research_object_title",
    "root_report_id",
    "parent_report_id",
    "generation_number",
    "refinement_kind",
    "refinement_note",
    "scope_sha256",
    "timestamps",
    "lineage_shape",
    "lifecycle_shape",
    "active_projection",
    "retired_projection",
    "projection_bytes",
} | {f"{column}_shape" for column in JSON_COLUMNS}
ARTIFACT_CHECKS = {
    "report_id",
    "kind",
    "media_type",
    "content_bounds",
    "byte_count",
    "sha256",
    "created_at",
}
PREDECESSOR_HASHES = {
    "g16b0001_create_gmi_schema.py": (
        "980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a"
    ),
    "g16c0002_create_account_identity_invitation_session_foundation.py": (
        "c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804"
    ),
    "g16g0003_add_account_rls_and_preauth_resolvers.py": (
        "27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8"
    ),
    "g16i0004_remove_dormant_invitation_surface.py": (
        "f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7"
    ),
    "g16j0005_add_oidc_attempt_and_security_audit_foundation.py": (
        "f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f"
    ),
    "g16l0006_add_verified_activation_and_first_session.py": (
        "d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564"
    ),
    "g16n0007_add_existing_binding_sign_in_and_repeat_session.py": (
        "92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8"
    ),
    "g16p0008_add_stable_session_eviction.py": (
        "b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c"
    ),
    "g16r0009_add_current_session_touch_and_revocation.py": (
        "784694d9a59a721ea0d6d708b47d8ec2afc3942b39a17aa44a922dca73aa272d"
    ),
    "g16t0010_add_application_session_rotation.py": (
        "6379f6ee0872766089be3cfa3a871827a2b03deb9bdeec5ff2949063405591f1"
    ),
    "g16v0011_add_own_session_inventory_and_revocation.py": (
        "50827c3fc7781a9e199b011a88f53271d8aba9dc812ccec3bdab38a69187c24e"
    ),
}


def _migration_literals() -> dict[str, object]:
    return {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in ast.parse(MIGRATION.read_text(encoding="utf-8")).body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
    }


def test_shared_mapping_exact_columns_types_nullability_and_no_defaults() -> None:
    for row, names, nullable in (
        (AutomaticReportRow, REPORT_COLUMNS, REPORT_NULLABLE),
        (AutomaticReportArtifactRow, ARTIFACT_COLUMNS, set()),
    ):
        table = cast(Table, row.__table__)
        assert row.metadata is POSTGRESQL_METADATA is PostgresqlBase.metadata
        assert table.schema == "gmi"
        assert list(table.columns.keys()) == names
        assert {c.name for c in table.columns if c.nullable} == nullable
        assert not any(
            isinstance(a, RelationshipProperty) for a in row.__mapper__.attrs
        )
        for column in table.columns:
            assert column.default is None and column.server_default is None
            assert column.onupdate is None and column.server_onupdate is None
            assert column.computed is None and column.identity is None
            expected = "TEXT"
            if column.name == "owner_user_id":
                expected = "UUID"
            elif column.name.endswith("_at"):
                expected = "TIMESTAMP WITH TIME ZONE"
            elif column.name in JSON_COLUMNS:
                expected = "JSONB"
                assert isinstance(column.type, JSONB)
                assert column.type.none_as_null is True
            elif column.name in {"metadata_version", "lineage_version"}:
                expected = "SMALLINT"
            elif column.name in {"generation_number", "byte_count"}:
                expected = "INTEGER"
            elif column.name == "content":
                expected = "BYTEA"
            elif column.name in {"report_id", "root_report_id", "parent_report_id"}:
                expected = 'TEXT COLLATE "C"'
            assert (
                str(
                    column.type.compile(
                        dialect=cast(Callable[[], PGDialect], PGDialect)()
                    )
                )
                == expected
            )
    assert len(REPORT_COLUMNS) == 30
    assert len(ARTIFACT_COLUMNS) == 8


def test_exact_keys_checks_indexes_and_owner_safe_relations() -> None:
    for row, suffixes, keys in (
        (AutomaticReportRow, REPORT_CHECKS, ("owner_user_id", "report_id")),
        (
            AutomaticReportArtifactRow,
            ARTIFACT_CHECKS,
            ("owner_user_id", "report_id", "artifact_kind"),
        ),
    ):
        table = cast(Table, row.__table__)
        assert tuple(table.primary_key.columns.keys()) == keys
        assert table.primary_key.name == f"pk_{table.name}"
        assert {
            c.name for c in table.constraints if isinstance(c, CheckConstraint)
        } == {f"ck_{table.name}_{suffix}" for suffix in suffixes}
        assert all(
            isinstance(c.name, str) and len(c.name) <= 63 for c in table.constraints
        )
        assert all(type(c).__name__ != "UniqueConstraint" for c in table.constraints)
        for fk in table.foreign_key_constraints:
            assert isinstance(fk, ForeignKeyConstraint)
            assert tuple(fk.columns.keys())[0] == "owner_user_id"
            assert fk.ondelete is None and fk.onupdate is None
            assert fk.deferrable is None and fk.initially is None
            assert fk.match is None
    assert {
        fk.name: (
            tuple(fk.columns.keys()),
            tuple(e.target_fullname for e in fk.elements),
        )
        for fk in POSTGRESQL_METADATA.tables[
            "gmi.automatic_reports"
        ].foreign_key_constraints
    } == {
        "fk_automatic_reports_owner_user_id_users": (
            ("owner_user_id",),
            ("gmi.users.user_id",),
        ),
        "fk_automatic_reports_owner_root_report": (
            ("owner_user_id", "root_report_id"),
            ("gmi.automatic_reports.owner_user_id", "gmi.automatic_reports.report_id"),
        ),
        "fk_automatic_reports_owner_parent_report": (
            ("owner_user_id", "parent_report_id"),
            ("gmi.automatic_reports.owner_user_id", "gmi.automatic_reports.report_id"),
        ),
    }
    assert {
        i.name for i in POSTGRESQL_METADATA.tables["gmi.automatic_reports"].indexes
    } == {
        "ix_automatic_reports_owner_active_order",
        "ix_automatic_reports_owner_root",
        "ix_automatic_reports_owner_parent",
    }
    assert not POSTGRESQL_METADATA.tables["gmi.automatic_report_artifacts"].indexes
    assert all(
        not i.unique
        for i in POSTGRESQL_METADATA.tables["gmi.automatic_reports"].indexes
    )


def test_constants_match_existing_public_contract_without_importing_it() -> None:
    assert dict(REPORT_OPERATION_FAMILIES) == OPERATION_REPORT_FAMILY
    assert REPORT_PROJECTION_MAX_BYTES == 262144
    assert REPORT_ARTIFACT_MAX_BYTES == 1048576
    assert set(REPORT_JSON_PROJECTIONS) == JSON_COLUMNS
    tree = ast.parse(
        (
            BACKEND / "src/game_market_intel/storage/postgresql/"
            "report_history_models.py"
        ).read_text(encoding="utf-8")
    )
    modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert modules == {
        "__future__",
        "datetime",
        "typing",
        "uuid",
        "sqlalchemy",
        "sqlalchemy.dialects.postgresql",
        "sqlalchemy.orm",
        "game_market_intel.storage.postgresql.base",
    }


def test_all_eleven_predecessors_and_linear_child_are_independently_fixed() -> None:
    actual = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in VERSIONS.glob("g16*.py")
    }
    assert actual == PREDECESSOR_HASHES == _migration_literals()["_PREDECESSOR_HASHES"]
    script = ScriptDirectory.from_config(Config(str(BACKEND / "alembic.ini")))
    revisions = tuple(script.walk_revisions())
    assert script.get_heads() == ["r6rp0220"]
    assert script.get_bases() == ["g16b0001"]
    assert len(revisions) == 219
    for head, parent in (
        ("r6rp0220", "r6ex0219"),
        ("r6ex0219", "r6su0218"),
        ("r6su0218", "r6tw0217"),
        ("r6tw0217", "r6el0216"),
        ("r6el0216", "r6tn0215"),
        ("r6tn0215", "r6pz0214"),
        ("r6pz0214", "r6rt0213"),
        ("r6rt0213", "r6re0212"),
        ("r6re0212", "r6sr0211"),
        ("r6sr0211", "r6sz0210"),
        ("r6sz0210", "r6nz0209"),
        ("r6nz0209", "r6fz0208"),
        ("r6fz0208", "r6ov0207"),
        ("r6ov0207", "r6rp0206"),
        ("r6rp0206", "r6sf0205"),
        ("r6sf0205", "r6pa0204"),
        ("r6pa0204", "r6pn0203"),
        ("r6pn0203", "r6pb0202"),
        ("r6pb0202", "r6pi0201"),
        ("r6pi0201", "r6pr0200"),
        ("r6pr0200", "r6pe0199"),
        ("r6pe0199", "r6pc0198"),
        ("r6pc0198", "r6rp0197"),
        ("r6rp0197", "r6ct0196"),
        ("r6ct0196", "r6op0195"),
        ("r6op0195", "r6cp0194"),
        ("r6cp0194", "r6ip0193"),
        ("r6ip0193", "r6fs0192"),
        ("r6fs0192", "r6th0191"),
        ("r6th0191", "r6sr0190"),
        ("r6sr0190", "r6or0189"),
        ("r6or0189", "r6sx0188"),
        ("r6sx0188", "r6rg0187"),
        ("r6rg0187", "r6dr0186"),
        ("r6dr0186", "r6cy0185"),
        ("r6cy0185", "r6cr0184"),
        ("r6cr0184", "r6or0183"),
        ("r6or0183", "r6sl0182"),
        ("r6sl0182", "r6lr0181"),
        ("r6lr0181", "r6sp0180"),
        ("r6sp0180", "r6cd0179"),
        ("r6cd0179", "r6sr0178"),
        ("r6sr0178", "r6ko0177"),
        ("r6ko0177", "r6rt0176"),
        ("r6rt0176", "r6it0175"),
        ("r6it0175", "r6rv0174"),
        ("r6rv0174", "r6rr0173"),
        ("r6rr0173", "r6rc0172"),
        ("r6rc0172", "r6dr0171"),
        ("r6dr0171", "r6ac0170"),
        ("r6ac0170", "r6st0169"),
        ("r6st0169", "r6sr0168"),
        ("r6sr0168", "r6cc0167"),
        ("r6cc0167", "r6sc0166"),
        ("r6sc0166", "r6it0165"),
        ("r6it0165", "r6pd0164"),
        ("r6pd0164", "r6pi0163"),
        ("r6pi0163", "r6po0162"),
        ("r6po0162", "r6so0161"),
        ("r6so0161", "r6pt0160"),
        ("r6pt0160", "r6al0159"),
        ("r6al0159", "r6sp0158"),
        ("r6sp0158", "r6cp0157"),
        ("r6cp0157", "r6ce0156"),
        ("r6ce0156", "r6rr0155"),
        ("r6rr0155", "r6vr0154"),
        ("r6vr0154", "r6rc0153"),
        ("r6rc0153", "r6ra0152"),
        ("r6ra0152", "r6rd0151"),
        ("r6rd0151", "r6rh0150"),
        ("r6rh0150", "r6pd0149"),
        ("r6pd0149", "r6es0148"),
        ("r6es0148", "r6af0147"),
        ("r6af0147", "r6be0146"),
        ("r6be0146", "r6lf0145"),
        ("r6lf0145", "r6qf0144"),
        ("r6qf0144", "r6fc0143"),
        ("r6fc0143", "r6fs0142"),
        ("r6fs0142", "r6vp0141"),
        ("r6vp0141", "r6re0140"),
        ("r6re0140", "r6sf0139"),
        ("r6sf0139", "r6ar0138"),
        ("r6ar0138", "r6fe0137"),
        ("r6fe0137", "r6rf0136"),
        ("r6rf0136", "r6rd0135"),
        ("r6rd0135", "r6sf0134"),
        ("r6sf0134", "r6vr0133"),
        ("r6vr0133", "r6vq0132"),
        ("r6vq0132", "r6pf0131"),
        ("r6pf0131", "r6rd0130"),
        ("r6rd0130", "r6sv0129"),
        ("r6sv0129", "r6cg0128"),
        ("r6cg0128", "r6re0127"),
        ("r6re0127", "r6tr0126"),
        ("r6tr0126", "r6sf0125"),
        ("r6sf0125", "r6tf0124"),
        ("r6tf0124", "r6rb0123"),
        ("r6rb0123", "r6lr0122"),
        ("r6lr0122", "r6lf0121"),
        ("r6lf0121", "r6hk0120"),
        ("r6hk0120", "r6fg0119"),
        ("r6fg0119", "r6cg0118"),
        ("r6cg0118", "r6sg0117"),
        ("r6sg0117", "r6rr0116"),
        ("r6rr0116", "r6rf0115"),
        ("r6rf0115", "r6sq0114"),
        ("r6sq0114", "r6pr0113"),
        ("r6pr0113", "r6er0112"),
        ("r6er0112", "r6cf0111"),
        ("r6cf0111", "r6uw0110"),
        ("r6uw0110", "r6ob0109"),
        ("r6ob0109", "r6fp0108"),
        ("r6fp0108", "r6qf0107"),
        ("r6qf0107", "r6pr0106"),
        ("r6pr0106", "r6qp0105"),
        ("r6qp0105", "r6qr0104"),
    ):
        assert (revisions[0].revision, revisions[0].down_revision) == (head, parent)
        assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
        revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6qr0104",
        "r6md0103",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6md0103",
        "r6of0102",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6of0102",
        "r6vo0101",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6vo0101",
        "r6rr0100",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6rr0100",
        "r6hs0099",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6hs0099",
        "r6ds0098",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ds0098",
        "r6ei0097",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ei0097",
        "r6sb0096",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sb0096",
        "r6sr0095",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sr0095",
        "r6eo0094",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6eo0094",
        "r6ef0093",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ef0093",
        "r6oa0092",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6oa0092",
        "r6os0091",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6os0091",
        "r4mf0089",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4mf0089",
        "r6sr0088",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sr0088",
        "r6pr0087",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pr0087",
        "r6rw0086",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6rw0086",
        "r6cr0085",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6cr0085",
        "r6es0084",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6es0084",
        "r6sd0083",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sd0083",
        "r6nr0082",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6nr0082",
        "r6wv0081",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6wv0081",
        "r6wr0080",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6wr0080",
        "r6wa0079",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6wa0079",
        "r6ew0078",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ew0078",
        "r6gc0077",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6gc0077",
        "r6po0076",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6po0076",
        "r6af0075",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6af0075",
        "r6np0074",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6np0074",
        "r6da0073",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6da0073",
        "r6hr0072",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6hr0072",
        "r6mc0071",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6mc0071",
        "r6pq0070",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pq0070",
        "r6sv0069",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sv0069",
        "r6st0068",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6st0068",
        "r6pe0067",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pe0067",
        "r5or0066",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5or0066",
        "r6rc0065",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6rc0065",
        "r6ar0064",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ar0064",
        "r6bp0063",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6bp0063",
        "r6bc0062",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6bc0062",
        "r1bc0061",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1bc0061",
        "r6an0060",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6an0060",
        "r4ar0059",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4ar0059",
        "r6cp0058",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6cp0058",
        "r6am0057",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6am0057",
        "r5si0056",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5si0056",
        "r5ir0055",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5ir0055",
        "r6ss0054",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ss0054",
        "r4qw0053",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4qw0053",
        "r1dp0052",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1dp0052",
        "r1ar0051",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1ar0051",
        "r1ci0050",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1ci0050",
        "r4fr0049",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4fr0049",
        "r6vs0048",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6vs0048",
        "r4fq0047",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4fq0047",
        "r4ri0046",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4ri0046",
        "r4me0045",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4me0045",
        "r4mr0044",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4mr0044",
        "r4sr0043",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4sr0043",
        "r6vc0042",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6vc0042",
        "r12lv0041",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r12lv0041",
        "r11tp0040",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r11tp0040",
        "r10jr0039",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r10jr0039",
        "r9rt0038",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r9rt0038",
        "r8da0037",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r8da0037",
        "r7dr0036",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r7dr0036",
        "r6pv0035",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pv0035",
        "r6nv0034",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6nv0034",
        "r4wb0033",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4wb0033",
        "r4ni0032",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4ni0032",
        "r5ic0031",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5ic0031",
        "r4pa0030",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4pa0030",
        "r4tr0029",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4tr0029",
        "r6sc0028",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sc0028",
        "r5na0027",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5na0027",
        "r5ri0026",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5ri0026"
    assert revisions[0].down_revision == "r5ae0025"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5ae0025",
        "r5pt0024",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5pt0024"
    assert revisions[0].down_revision == "r5pc0023"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5pc0023"
    assert revisions[0].down_revision == "r5ir0022"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5ir0022"
    assert revisions[0].down_revision == "r5su0021"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5su0021"
    assert revisions[0].down_revision == "r4jg0020"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r4jg0020"
    assert revisions[0].down_revision == "r4oc0019"
    assert revisions[1].revision == "r4oc0019"
    assert revisions[1].down_revision == "r1lm0018"
    assert revisions[2].revision == "r1lm0018"
    assert revisions[2].down_revision == "r5ps0017"
    assert revisions[3].revision == "r5ps0017"
    assert revisions[3].down_revision == "r4it0016"
    assert revisions[4].revision == "r4it0016"
    assert revisions[4].down_revision == "r4ad0015"
    assert revisions[5].down_revision == "g18m0014"
    assert revisions[6].down_revision == "g17aj0013"
    assert revisions[7].down_revision == "g17ai0012"
    assert revisions[8].revision == "g17ai0012"
    assert revisions[8].down_revision == "g16v0011"
    assert all(not r.is_branch_point and not r.is_merge_point for r in revisions)


@pytest.mark.parametrize(
    "row,literal",
    (
        (AutomaticReportRow, "_REPORT_DDL"),
        (AutomaticReportArtifactRow, "_ARTIFACT_DDL"),
    ),
)
def test_frozen_ddl_matches_mapping(row: type[PostgresqlBase], literal: str) -> None:
    compiled = (
        str(
            CreateTable(cast(Table, row.__table__)).compile(
                dialect=cast(Callable[[], PGDialect], PGDialect)()
            )
        ).strip()
        + ";"
    )
    if row is AutomaticReportRow:
        predecessor = runpy.run_path(
            str(VERSIONS / "r4oc0019_opencritic_critic_evidence.py")
        )
        joint_operation = predecessor["NEW_OPERATION"] + (
            " OR (operation = 'research_report_joint_game_evidence_run' "
            "AND report_family = 'joint_game_evidence')"
        )
        joint_public = (
            "(operation <> 'research_report_joint_game_evidence_run' AND "
            + predecessor["NEW_PUBLIC"]
            + ") OR (operation = 'research_report_joint_game_evidence_run' "
            "AND report_family = 'joint_game_evidence' "
            "AND public_schema_version = 'automatic_joint_game_report_v1' "
            "AND report_contract_version = 'joint_game_report_v1' "
            "AND outer_schema_version = 'selected_joint_game_evidence_v1' "
            "AND outer_schema_version IS NOT NULL "
            "AND metadata_version = 2 AND lineage_version = 2)"
        )
        for new, old in (
            (joint_operation, predecessor["NEW_OPERATION"]),
            (joint_public, predecessor["NEW_PUBLIC"]),
        ):
            assert compiled.count(new) == 1
            compiled = compiled.replace(new, old, 1)
        for migration in (
            "r4oc0019_opencritic_critic_evidence.py",
            "r4it0016_itad_price_snapshot.py",
        ):
            current = runpy.run_path(str(VERSIONS / migration))
            for suffix in ("OPERATION", "PUBLIC"):
                new, old = current["NEW_" + suffix], current["OLD_" + suffix]
                assert compiled.count(new) == 1
                compiled = compiled.replace(new, old, 1)
    assert str(_migration_literals()[literal]).split() == compiled.split()
    # All other columns, constraints and indexes remain byte-for-byte equivalent.
    frozen_indexes = {
        tuple(statement.split())
        for statement in str(_migration_literals()["_INDEX_DDL"]).split(";")
        if statement.strip()
    }
    expected_indexes = {
        tuple(
            str(
                CreateIndex(index).compile(
                    dialect=cast(Callable[[], PGDialect], PGDialect)()
                )
            ).split()
        )
        for mapped_row in (AutomaticReportRow, AutomaticReportArtifactRow)
        for index in POSTGRESQL_METADATA.tables[
            f"gmi.{mapped_row.__tablename__}"
        ].indexes
    }
    assert frozen_indexes == expected_indexes


def test_offline_upgrade_downgrade_sql_and_empty_only_security_contract() -> None:
    config = Config(str(BACKEND / "alembic.ini"))
    config.output_buffer = io.StringIO()
    command.upgrade(config, "g16v0011:g17ai0012", sql=True)
    upgrade = config.output_buffer.getvalue()
    config.output_buffer = io.StringIO()
    command.downgrade(config, "g17ai0012:g16v0011", sql=True)
    downgrade = config.output_buffer.getvalue()
    assert upgrade.count("CREATE TABLE gmi.") == 2
    assert upgrade.count("CREATE POLICY ") == 6
    assert upgrade.count("ENABLE ROW LEVEL SECURITY") == 2
    assert upgrade.count("FORCE ROW LEVEL SECURITY") == 2
    assert (
        upgrade.index("DO $g17ai_role_guard$")
        < upgrade.index("SET LOCAL ROLE gmi_schema_owner")
        < upgrade.index("DO $g17ai_upgrade_guard$")
    )
    assert "app.current_user_id" in upgrade
    assert "WITH CHECK (owner_user_id" in upgrade
    for forbidden in (
        "CREATE FUNCTION",
        "CREATE ROLE",
        "CREATE TRIGGER",
        "CASCADE",
        "IF NOT EXISTS",
        "GRANT UPDATE",
        "CREATE SCHEMA",
        "UNLOGGED",
    ):
        assert forbidden not in upgrade
    assert downgrade.index("LOCK TABLE gmi.automatic_reports ") < downgrade.index(
        "LOCK TABLE gmi.automatic_report_artifacts "
    )
    assert "NO FORCE ROW LEVEL SECURITY" in downgrade
    assert "SELECT 1 FROM gmi.automatic_reports" in downgrade
    assert "SELECT 1 FROM gmi.automatic_report_artifacts" in downgrade
    assert "g17ai nonempty downgrade rejected" in downgrade
    assert downgrade.index(
        "DROP TABLE gmi.automatic_report_artifacts"
    ) < downgrade.index("DROP TABLE gmi.automatic_reports")
    assert "CASCADE" not in downgrade
    assert "DISABLE ROW LEVEL SECURITY" not in downgrade
