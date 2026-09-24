"""Closed nested projections and owned references for joint admission exports."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.storage.postgresql.joint_registry import JointPermissionSnapshot


def validate_joint_export(
    rows: dict[str, list[dict[str, Any]]],
    sessions: set[UUID],
    operations: set[UUID],
) -> None:
    def keyed(table: str, key: str) -> dict[UUID, dict[str, Any]]:
        values = rows.get(table, [])
        result = {row[key]: row for row in values}
        if len(result) != len(values):
            raise ValueError("Duplicate joint export identity.")
        return result

    manifests = keyed("joint_identity_manifests", "manifest_id")
    grants = keyed("joint_source_grants", "grant_id")
    runs = keyed("joint_runs", "run_id")
    permits = keyed("joint_source_permits", "permit_id")
    for manifest in manifests.values():
        scope = JointScope.model_validate_json(
            json.dumps(manifest["scope"]),
            strict=True,
        )
        if manifest["scope_sha256"] != scope.sha256:
            raise ValueError("Joint export scope mismatch.")
    scope_hashes = {row["scope_sha256"] for row in manifests.values()}
    for grant in grants.values():
        JointPermissionSnapshot.model_validate_json(
            json.dumps(grant["permission_snapshot"]),
            strict=True,
        )
        if grant["scope_sha256"] not in scope_hashes:
            raise ValueError("Joint export grant scope unavailable.")
    for run in runs.values():
        linked_manifest = manifests.get(run["manifest_id"])
        if (
            linked_manifest is None
            or run["scope_sha256"] != linked_manifest["scope_sha256"]
            or run["session_id"] not in sessions
            or run["run_id"] not in operations
        ):
            raise ValueError("Joint export run reference unavailable.")
    for permit in permits.values():
        linked_run = runs.get(permit["run_id"])
        linked_grant = grants.get(permit["grant_id"])
        provider = (
            "steam"
            if permit["stream"] in ("steam_store", "steam_reviews")
            else permit["stream"]
        )
        if (
            linked_run is None
            or linked_grant is None
            or linked_run["scope_sha256"] != permit["scope_sha256"]
            or linked_grant["scope_sha256"] != permit["scope_sha256"]
            or linked_grant["provider"] != provider
        ):
            raise ValueError("Joint export permit reference unavailable.")
