"""Reject unsafe joint export records and drift at the Python/browser boundary."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.joint_export_integrity import (
    validate_joint_export,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.joint_registry import JointPermissionSnapshot

if TYPE_CHECKING:
    from test_joint_game_evidence import scope
else:
    from tests.unit.test_joint_game_evidence import scope


def joint_rows() -> dict[str, list[dict[str, Any]]]:
    selected = scope(("opencritic",))
    digest = selected.sha256
    return {
        "joint_identity_manifests": [
            {
                "manifest_id": UUID(int=1),
                "scope": selected.model_dump(mode="json"),
                "scope_sha256": digest,
            }
        ],
        "joint_source_grants": [
            {
                "grant_id": UUID(int=2),
                "scope_sha256": digest,
                "provider": "opencritic",
                "permission_snapshot": JointPermissionSnapshot(
                    entitlement="prepaid_allowance",
                    plan="synthetic",
                    approval_reference="synthetic:approved",
                    incremental_spend_ceiling=0,
                    overage_exposure=False,
                    use_versions={"opencritic": "synthetic:use-v1"},
                ).model_dump(mode="json"),
            }
        ],
        "joint_runs": [
            {
                "run_id": UUID(int=3),
                "manifest_id": UUID(int=1),
                "scope_sha256": digest,
                "session_id": UUID(int=4),
            }
        ],
        "joint_source_permits": [
            {
                "permit_id": UUID(int=5),
                "run_id": UUID(int=3),
                "grant_id": UUID(int=2),
                "scope_sha256": digest,
                "stream": "opencritic",
            }
        ],
    }


@pytest.mark.parametrize(
    "mutation",
    ["secret_scope", "secret_permission", "manifest", "grant", "session", "duplicate"],
)
def test_export_rejects_nested_secrets_and_unowned_references(mutation: str) -> None:
    rows = joint_rows()
    validate_joint_export(rows, {UUID(int=4)}, {UUID(int=3)})
    if mutation == "secret_scope":
        rows["joint_identity_manifests"][0]["scope"]["credential"] = "synthetic-secret"
    elif mutation == "secret_permission":
        rows["joint_source_grants"][0]["permission_snapshot"]["key"] = "synthetic-key"
    elif mutation == "manifest":
        rows["joint_runs"][0]["manifest_id"] = UUID(int=999)
    elif mutation == "grant":
        rows["joint_source_permits"][0]["grant_id"] = UUID(int=999)
    elif mutation == "session":
        rows["joint_runs"][0]["session_id"] = UUID(int=999)
    else:
        rows["joint_source_permits"].append(
            copy.deepcopy(rows["joint_source_permits"][0])
        )
    with pytest.raises(ValueError):
        validate_joint_export(rows, {UUID(int=4)}, {UUID(int=3)})


def test_browser_joint_schema_matches_public_python_contract() -> None:
    root = Path(__file__).resolve().parents[3]
    actual = json.loads(
        (root / "frontend/src/jointReport.schema.json").read_text("utf-8")
    )
    assert actual == JointReportExport.model_json_schema()


@pytest.mark.parametrize("stream,ceiling", [("igdb", 12), ("itad", 6)])
def test_unused_partitions_cannot_be_borrowed(stream: str, ceiling: int) -> None:
    root = Path(__file__).resolve().parents[3]
    data = json.loads((root / "frontend/src/test/joint-root.json").read_text("utf-8"))
    report = data["report"]
    retained = [fact for fact in report["structured_facts"] if fact["stream"] == stream]
    assert retained
    extra = [
        {**retained[0], "fact_id": f"fact-{index:012d}"}
        for index in range(800, 800 + ceiling + 1 - len(retained))
    ]
    # Still below the global 64 limit: refusal must come from the source partition.
    report["structured_facts"] = retained + extra
    assert len(report["structured_facts"]) < 64
    with pytest.raises(ValueError, match="partition exceeded"):
        JointReportExport.model_validate_json(json.dumps(data), strict=True)
