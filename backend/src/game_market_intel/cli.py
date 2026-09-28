"""Offline formal reports and explicit-root held-data maintenance."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from game_market_intel.research_report_examples import RESEARCH_REPORT_EXAMPLES
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.services.projects import ProjectPersistenceService
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_example,
)
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    SourceLabelCoverage,
    StorageError,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m game_market_intel.cli",
        description="Run the bounded game-market analysis pipeline.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    research_report_parser = subparsers.add_parser(
        "research-report",
        help="List or run checked-in offline automatic-report foundation examples.",
    )
    research_report_subparsers = research_report_parser.add_subparsers(
        dest="research_report_command",
        required=True,
    )
    research_report_subparsers.add_parser(
        "list",
        help=(
            "List bounded checked-in automatic-report examples without provider calls."
        ),
    )
    research_report_run_parser = research_report_subparsers.add_parser(
        "run",
        help="Run one bounded checked-in automatic-report example.",
    )
    research_report_run_parser.add_argument(
        "example_id",
        help="Research-report example ID from research-report list.",
    )
    _add_output_args(research_report_run_parser)

    projects_parser = subparsers.add_parser(
        "projects",
        help="Inspect or delete explicit-root local project record metadata.",
    )
    projects_subparsers = projects_parser.add_subparsers(
        dest="projects_command",
        required=True,
    )
    projects_list_parser = projects_subparsers.add_parser(
        "list",
        help="List display-safe saved local project record metadata.",
    )
    _add_project_storage_root_arg(projects_list_parser)

    projects_show_parser = projects_subparsers.add_parser(
        "show",
        help="Show display-safe details for one saved local project record.",
    )
    projects_show_parser.add_argument("project_id", help="Local project ID to show.")
    _add_project_storage_root_arg(projects_show_parser)

    projects_delete_parser = projects_subparsers.add_parser(
        "delete",
        help="Delete one storage-owned project record under the explicit storage root.",
    )
    projects_delete_parser.add_argument(
        "project_id",
        help="Local project ID to delete.",
    )
    _add_project_storage_root_arg(projects_delete_parser)

    return parser


def _add_output_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--markdown-out",
        required=True,
        type=Path,
        help="Path where the rendered Markdown report should be written.",
    )
    parser.add_argument(
        "--json-out",
        required=True,
        type=Path,
        help="Path where the schema-versioned JSON export should be written.",
    )


def _add_project_storage_root_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--project-storage-root",
        required=True,
        type=Path,
        help="Explicit local storage root containing metadata-only project records.",
    )


def _stage_output(path: Path, contents: str) -> Path:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(contents)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    return temporary_path


def _write_research_report_result(
    result: ResearchReportResult,
    markdown_out: Path,
    json_out: Path,
) -> None:
    markdown_target = markdown_out.resolve()
    json_target = json_out.resolve()
    if markdown_target == json_target:
        raise RuntimeError(
            "Markdown and JSON outputs must use different explicit paths."
        )

    targets = (
        (markdown_target, result.markdown),
        (json_target, result.json_export),
    )
    staged: dict[Path, Path] = {}
    backups: dict[Path, Path] = {}
    installed: list[Path] = []
    rollback_failed = False
    try:
        for target, contents in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            staged[target] = _stage_output(target, contents)
        for target, _ in targets:
            if target.exists():
                descriptor, backup_name = tempfile.mkstemp(
                    prefix=f".{target.name}.",
                    suffix=".backup",
                    dir=target.parent,
                )
                os.close(descriptor)
                backup = Path(backup_name)
                backup.unlink()
                os.replace(target, backup)
                backups[target] = backup
        for target, _ in targets:
            os.replace(staged[target], target)
            installed.append(target)
    except OSError:
        for target in installed:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                rollback_failed = True
        for target, backup in backups.items():
            try:
                if backup.exists():
                    os.replace(backup, target)
            except OSError:
                rollback_failed = True
        message = "Could not atomically write the Markdown and JSON report outputs."
        if rollback_failed:
            message += " Recovery could not be completed; backup files were retained."
        raise RuntimeError(message) from None
    finally:
        for temporary_path in staged.values():
            temporary_path.unlink(missing_ok=True)
        if not rollback_failed:
            for backup in backups.values():
                backup.unlink(missing_ok=True)


def _format_review_coverage(coverage: SourceLabelCoverage) -> str:
    return f"{coverage.present_count}/{coverage.total_count} records"


def _format_metadata_values(values: Sequence[str]) -> str:
    return ", ".join(values) if values else "None"


def _format_competitor_source_type_status(
    metadata: CustomInputReviewMetadata,
) -> str:
    labels = {
        "values_present": "Present",
        "column_recognized_no_values": "Column recognized; no values supplied",
        "not_supplied": "Not supplied",
    }
    return labels[metadata.competitor_source_type_status]


def _format_feedback_source_metadata_status(
    metadata: CustomInputReviewMetadata,
) -> str:
    labels = {
        "values_present": "Present",
        "columns_recognized_no_values": "Columns recognized; no values supplied",
        "not_supplied": "Not supplied",
        "not_applicable_for_txt": "Not applicable for TXT input",
    }
    return labels[metadata.feedback_source_metadata_status]


def _print_input_review_metadata(
    metadata: CustomInputReviewMetadata | None,
) -> None:
    print("Input review metadata:")
    if metadata is None:
        print("- Not stored for this record.")
        return

    print(
        f"- Competitor input: {metadata.competitor_input_kind}, "
        f"{metadata.competitor_record_count} records"
    )
    print(
        "- Required competitor columns present: "
        f"{_format_metadata_values(metadata.required_competitor_columns_present)}"
    )
    print(
        "- Required competitor columns missing: "
        f"{_format_metadata_values(metadata.required_competitor_columns_missing)}"
    )
    print(
        "- Competitor source-label coverage: "
        f"{_format_review_coverage(metadata.competitor_source_label_coverage)}"
    )
    print(
        "- Competitor optional source metadata: source_type: "
        f"{_format_competitor_source_type_status(metadata)}"
    )
    print(
        f"- Player-feedback input: {metadata.feedback_input_kind}, "
        f"{metadata.feedback_record_count} records"
    )
    print(
        "- Player-feedback metadata columns present: "
        f"{_format_metadata_values(metadata.feedback_source_metadata_columns_present)}"
    )
    print(
        "- Player-feedback source-label coverage: "
        f"{_format_review_coverage(metadata.feedback_source_label_coverage)}"
    )
    print(
        "- Player-feedback optional source metadata: "
        f"{_format_feedback_source_metadata_status(metadata)}"
    )
    print(
        "- Project context supplied: "
        f"{_format_metadata_values(metadata.supplied_project_context_fields)}"
    )
    print(
        "- Project context missing: "
        f"{_format_metadata_values(metadata.missing_project_context_fields)}"
    )


def _list_research_report_examples() -> None:
    print("Available offline automatic research report examples:")
    for example in RESEARCH_REPORT_EXAMPLES:
        print(
            f"- {example.example_id}: {example.label} - {example.description} "
            f"Disclosure: {example.disclosure}"
        )


def _run_research_report(args: argparse.Namespace) -> None:
    if args.research_report_command == "list":
        _list_research_report_examples()
        return
    if args.research_report_command != "run":
        raise ValueError(
            f"Unsupported research-report command: {args.research_report_command}"
        )

    result = run_research_report_example(args.example_id)
    _write_research_report_result(result, args.markdown_out, args.json_out)
    print(f"Wrote current-response Markdown report: {args.markdown_out}")
    print(f"Wrote current-response JSON export: {args.json_out}")
    print("No report history or project record was created.")


def _run_projects(args: argparse.Namespace) -> None:
    service = ProjectPersistenceService(args.project_storage_root)
    if args.projects_command == "list":
        _list_projects(service)
    elif args.projects_command == "show":
        _show_project(service, args.project_id)
    elif args.projects_command == "delete":
        service.delete_project(args.project_id)
        print(
            f"Deleted project: {args.project_id}. Removed its stored project, run "
            "and private decision-context records. Original input files were not "
            "deleted. Existing Markdown/JSON export files were not deleted."
        )
    else:
        raise ValueError(f"Unsupported projects command: {args.projects_command}")


def _list_projects(service: ProjectPersistenceService) -> None:
    projects = service.list_projects()
    if not projects:
        print("No saved local project records under this explicit storage root.")
        return

    print("Saved project records:")
    for project in projects:
        print(
            f"- {project.project_id} | {project.title} | "
            f"updated {project.updated_at.isoformat()} | runs {len(project.runs)}"
        )


def _show_project(service: ProjectPersistenceService, project_id: str) -> None:
    project = service.read_project(project_id)
    runs = service.list_runs(project_id)

    print(f"Project ID: {project.project_id}")
    print(f"Title: {project.title}")
    print(f"Created: {project.created_at.isoformat()}")
    print(f"Updated: {project.updated_at.isoformat()}")
    print("Context:")
    print(f"- Target market: {project.context.target_market}")
    print(f"- Platforms: {', '.join(project.context.platforms)}")
    print(f"- Genre: {project.context.genre}")
    print(f"- Audience: {project.context.audience}")
    print(f"- Business question: {project.context.business_question}")
    print("Reference-only inputs:")
    for reference in project.input_references:
        print(
            f"- {reference.reference_id} ({reference.kind}): {reference.display_label}"
        )
    print("Completed custom run metadata:")
    if not runs:
        print("- No runs saved.")
        return
    for run in runs:
        print(
            f"- {run.run_id} | created {run.created_at.isoformat()} | "
            f"provider mode {run.provider_mode} | schema "
            f"{run.public_json_schema_version} | model {run.safe_analysis_trace.model}"
        )
        _print_input_review_metadata(run.input_review_metadata)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "research-report":
            _run_research_report(args)
        elif args.command == "projects":
            _run_projects(args)
        else:
            parser.error(f"Unsupported command: {args.command}")
    except (
        ResearchReportPipelineError,
        RuntimeError,
        StorageError,
        ValueError,
        ValidationError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
