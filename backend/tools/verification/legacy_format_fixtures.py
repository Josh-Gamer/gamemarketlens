"""Synthetic compatibility inputs only; no retired generator or provider calls."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from game_market_intel.models import AnalysisExport, AnalysisResult
from game_market_intel.storage import (
    DecisionRecord,
    ProjectManifest,
    ResultSnapshot,
    RunRecord,
    decision_id_for_snapshot,
    snapshot_id_for_run,
)

_FIXTURES = Path(__file__).resolve().parents[2] / "tests/fixtures/legacy_exports"


def legacy_result(name: str = "hades") -> AnalysisResult:
    if name not in {"hades", "trails-first-chapter"}:
        raise ValueError("Unknown synthetic compatibility fixture.")
    raw = (_FIXTURES / f"{name}.json").read_text(encoding="utf-8")
    export = AnalysisExport.model_validate_json(raw)
    return AnalysisResult(
        project=export.normalized_inputs,
        summary=export.competitor_summary,
        player_feedback_themes=export.player_feedback_themes,
        opportunities_and_risks=export.opportunities_and_risks,
        recommendation_candidates=export.recommendation_candidates,
        executive_snapshot=export.executive_snapshot,
        source_register=export.source_register,
        generated_at=export.generated_at,
        markdown=export.markdown,
        json_export=raw,
    )


def continuity_records(
    *, project_id: str = "project-alpha", run_id: str = "run-001"
) -> tuple[ProjectManifest, RunRecord, ResultSnapshot, DecisionRecord]:
    raw: dict[str, Any] = json.loads(
        (_FIXTURES / "continuity-records.json").read_text(encoding="utf-8")
    )
    manifest = next(v for k, v in raw.items() if k.endswith("/manifest.json"))
    run = next(v for k, v in raw.items() if "/runs/" in k)
    snapshot = next(v for k, v in raw.items() if "/snapshots/" in k)
    decision = next(v for k, v in raw.items() if "/decisions/" in k)
    identities = {
        manifest["project_id"]: project_id,
        run["run_id"]: run_id,
        snapshot["snapshot_id"]: snapshot_id_for_run(run_id),
        decision["decision_id"]: decision_id_for_snapshot(snapshot_id_for_run(run_id)),
    }

    def replace(value: Any) -> Any:
        if isinstance(value, str):
            return identities.get(value, value)
        if isinstance(value, list):
            return [replace(v) for v in value]
        if isinstance(value, dict):
            return {k: replace(v) for k, v in value.items()}
        return value

    return (
        ProjectManifest.model_validate(replace(manifest)),
        RunRecord.model_validate(replace(run)),
        ResultSnapshot.model_validate_json(json.dumps(replace(snapshot))),
        DecisionRecord.model_validate_json(json.dumps(replace(decision))),
    )


def write_metadata_fixture(
    root: Path, manifest: ProjectManifest, runs: tuple[RunRecord, ...] = ()
) -> None:
    """Write exact validated synthetic format bytes into a test-owned root."""
    project = root / "projects" / manifest.project_id
    project.mkdir(parents=True, exist_ok=False)
    (project / "manifest.json").write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    if runs:
        (project / "runs").mkdir()
    for run in runs:
        assert run.project_id == manifest.project_id
        (project / "runs" / f"{run.run_id}.json").write_text(
            run.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n"
        )


def seed_cli_metadata_fixture(root: Path) -> str:
    """A synthetic old CLI record; only metadata, with no private sidecars."""
    manifest, run, _, _ = continuity_records()
    context = manifest.context.model_copy(update={"target_market": "North America"})
    refs = tuple(
        reference.model_copy(
            update={
                "display_label": (
                    "CLI competitor CSV input"
                    if reference.kind == "competitor_csv"
                    else "CLI player-feedback TXT input"
                ),
                "storage_internal_reference": (
                    "inputs/competitors.csv"
                    if reference.kind == "competitor_csv"
                    else "inputs/player_feedback.txt"
                ),
            }
        )
        for reference in manifest.input_references
    )
    manifest = manifest.model_copy(
        update={"title": "Custom Hades", "context": context, "input_references": refs}
    )
    write_metadata_fixture(root, manifest, (run,))
    return manifest.project_id


def seed_continuity_fixture(
    root: Path,
    *,
    project_id: str = "project-alpha",
    run_id: str = "run-001",
    with_context: bool = True,
) -> tuple[str, str]:
    manifest, run, snapshot, decision = continuity_records(
        project_id=project_id, run_id=run_id
    )
    write_metadata_fixture(root, manifest, (run,))
    if with_context:
        project = root / "projects" / project_id
        for directory, record_id, record in (
            ("snapshots", snapshot.snapshot_id, snapshot),
            ("decisions", decision.decision_id, decision),
        ):
            destination = project / directory
            destination.mkdir()
            (destination / f"{record_id}.json").write_text(
                record.model_dump_json(indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
    return project_id, run_id
