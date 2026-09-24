"""Evaluate the installed report CHECK expressions against finite contract cases."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportRow,
)


def verify_joint_report_checks(connection: Connection) -> None:
    installed = {
        str(row[0]): str(row[1])
        for row in connection.execute(
            text(
                "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint "
                "WHERE conrelid='gmi.automatic_reports'::regclass AND conname IN "
                "('ck_automatic_reports_operation_family',"
                "'ck_automatic_reports_public_contract')"
            )
        )
    }
    declared = {
        str(constraint.name): str(constraint.sqltext)
        for constraint in AutomaticReportRow.metadata.tables[
            "gmi.automatic_reports"
        ].constraints
        if isinstance(constraint, CheckConstraint) and str(constraint.name) in installed
    }
    assert len(installed) == len(declared) == 2
    valid = {
        "operation": "research_report_joint_game_evidence_run",
        "report_family": "joint_game_evidence",
        "public_schema_version": "automatic_joint_game_report_v1",
        "report_contract_version": "joint_game_report_v1",
        "outer_schema_version": "selected_joint_game_evidence_v1",
        "metadata_version": 2,
        "lineage_version": 2,
    }
    cases = [
        (valid, True),
        (valid | {"outer_schema_version": None}, False),
        (valid | {"metadata_version": 1, "lineage_version": 1}, False),
        (
            valid
            | {
                "public_schema_version": "automatic_research_report_v1",
                "report_contract_version": "general_game_report_v1",
                "outer_schema_version": None,
            },
            False,
        ),
        (valid | {"report_family": "igdb_game_profile"}, False),
        (
            valid
            | {
                "operation": "research_report_igdb_game_profile_run",
                "report_family": "igdb_game_profile",
                "public_schema_version": "automatic_research_report_v1",
                "report_contract_version": "general_game_report_v1",
                "outer_schema_version": None,
                "metadata_version": 1,
                "lineage_version": 1,
            },
            True,
        ),
    ]
    columns = ", ".join(
        f"CAST(:{name} AS {
            'integer'
            if name.endswith('_version')
            and name in {'metadata_version', 'lineage_version'}
            else 'text'
        }) AS {name}"
        for name in valid
    )
    for definitions in (installed, declared):
        expression = " AND ".join(f"({value})" for value in definitions.values())
        for candidate, expected in cases:
            # SQL comes only from the installed catalog or our reviewed ORM.
            result = connection.execute(
                text(f"SELECT ({expression}) FROM (SELECT {columns}) AS candidate"),
                candidate,
            ).scalar_one()
            assert result is expected, "Joint report CHECK admitted a wrong contract."
