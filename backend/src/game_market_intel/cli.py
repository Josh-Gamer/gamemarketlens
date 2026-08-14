"""Minimal command-line delivery layer over the shared analysis service."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from game_market_intel.examples import (
    EXAMPLE_PACKS,
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.ingestion import CustomInputPreview, preview_custom_inputs
from game_market_intel.models import AnalysisExport, AnalysisResult, ProviderMode
from game_market_intel.research_report_examples import RESEARCH_REPORT_EXAMPLES
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_custom_analysis,
    run_sample_analysis,
)
from game_market_intel.services.input_review import (
    custom_input_review_metadata_from_preview,
)
from game_market_intel.services.projects import (
    ProjectContextRequest,
    ProjectInputReferenceRequest,
    ProjectPersistenceService,
    ProjectRunRequest,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_example,
)
from game_market_intel.storage import (
    CustomInputReviewMetadata,
    SafeAnalysisTrace,
    SourceLabelCoverage,
    StorageError,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m game_market_intel.cli",
        description="Run the bounded game-market analysis pipeline.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    sample_parser = subparsers.add_parser(
        "sample",
        help="Analyze the bundled Hades sample through the shared service.",
    )
    _add_output_args(sample_parser)

    custom_parser = subparsers.add_parser(
        "custom",
        help="Analyze a bounded custom title, competitor CSV, and feedback TXT or CSV.",
    )
    _add_custom_input_args(custom_parser)
    custom_parser.add_argument(
        "--project-storage-root",
        type=Path,
        help=(
            "Explicit local storage root for metadata-only project records. "
            "Use with --save-project; no hidden default is used."
        ),
    )
    custom_parser.add_argument(
        "--save-project",
        action="store_true",
        help=(
            "After a successful completed custom run, save display-safe project "
            "and run metadata only; raw inputs and generated exports are not copied."
        ),
    )
    _add_output_args(custom_parser)

    custom_preview_parser = subparsers.add_parser(
        "custom-preview",
        help=(
            "Review custom competitor CSV and feedback TXT/CSV inputs without "
            "running analysis."
        ),
    )
    _add_custom_input_args(custom_preview_parser)
    custom_preview_parser.add_argument(
        "--project-storage-root",
        type=Path,
        help="Not supported for preview; preview does not save local project records.",
    )
    custom_preview_parser.add_argument(
        "--save-project",
        action="store_true",
        help="Not supported for preview; preview does not save local project records.",
    )

    examples_parser = subparsers.add_parser(
        "examples",
        help="List or run checked-in offline example packs.",
    )
    examples_subparsers = examples_parser.add_subparsers(
        dest="examples_command",
        required=True,
    )
    examples_subparsers.add_parser(
        "list",
        help="List available example pack IDs and labels.",
    )
    examples_run_parser = examples_subparsers.add_parser(
        "run",
        help="Run a named checked-in offline example pack.",
    )
    examples_run_parser.add_argument(
        "example_id",
        help="Example pack ID from examples list, for example: hades.",
    )
    _add_output_args(examples_run_parser)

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


def _add_custom_input_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--title",
        required=True,
        help="Project or game title for the custom input set.",
    )
    parser.add_argument(
        "--target-market",
        help="Optional user-supplied target market context.",
    )
    parser.add_argument(
        "--platforms",
        help=(
            "Optional semicolon-separated platform context, for example: "
            "PC; Nintendo Switch."
        ),
    )
    parser.add_argument(
        "--genre",
        help="Optional user-supplied genre context.",
    )
    parser.add_argument(
        "--audience",
        help="Optional user-supplied audience context.",
    )
    parser.add_argument(
        "--business-question",
        help=(
            "Optional user-supplied business question to display as project context."
        ),
    )
    parser.add_argument(
        "--competitors",
        required=True,
        type=Path,
        help="Path to a UTF-8 competitor CSV using the documented columns.",
    )
    parser.add_argument(
        "--feedback",
        required=True,
        type=Path,
        help="Path to a UTF-8 player-feedback TXT or CSV file.",
    )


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


def _read_required_bytes(path: Path, label: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"Could not read {label} at {path}: {exc}") from exc


def _write_output(path: Path, contents: str, label: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise RuntimeError(f"Could not write {label} to {path}: {exc}") from exc


def _with_final_lf(contents: str) -> str:
    return contents.rstrip("\r\n") + "\n"


def _write_result(result: AnalysisResult, markdown_out: Path, json_out: Path) -> None:
    markdown = _with_final_lf(result.markdown)
    export = AnalysisExport.model_validate_json(result.json_export)
    if export.markdown != result.markdown:
        raise RuntimeError("Analysis result Markdown and JSON export do not match.")
    json_export = _with_final_lf(
        export.model_copy(update={"markdown": markdown}).model_dump_json(indent=2)
    )
    _write_output(markdown_out, markdown, "Markdown report")
    _write_output(json_out, json_export, "JSON export")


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


def _run_sample(args: argparse.Namespace) -> None:
    result = run_sample_analysis()
    _write_result(result, args.markdown_out, args.json_out)


def _run_custom(args: argparse.Namespace) -> None:
    _validate_custom_persistence_args(args)
    competitor_csv = _read_required_bytes(args.competitors, "competitor CSV")
    feedback_txt = _read_required_bytes(args.feedback, "player-feedback file")
    result = run_custom_analysis(
        project_title=args.title,
        competitor_csv=competitor_csv,
        competitor_filename=str(args.competitors),
        feedback_txt=feedback_txt,
        feedback_filename=str(args.feedback),
        target_market=args.target_market,
        platforms=args.platforms,
        genre=args.genre,
        audience=args.audience,
        business_question=args.business_question,
    )
    _write_result(result, args.markdown_out, args.json_out)
    if args.save_project:
        preview = preview_custom_inputs(
            project_title=args.title,
            competitor_csv=competitor_csv,
            competitor_filename=_path_display_label(
                args.competitors, "competitors.csv"
            ),
            feedback_txt=feedback_txt,
            feedback_filename=_path_display_label(args.feedback, "player_feedback.txt"),
            target_market=args.target_market,
            platforms=args.platforms,
            genre=args.genre,
            audience=args.audience,
            business_question=args.business_question,
        )
        input_review_metadata = custom_input_review_metadata_from_preview(preview)
        project_id = _save_custom_project(args, result, input_review_metadata)
        print(f"Saved project: {project_id}")
        print(
            "Stored display-safe metadata only; original input files and generated "
            "Markdown/JSON outputs were not copied."
        )


def _run_custom_preview(args: argparse.Namespace) -> None:
    _validate_custom_preview_args(args)
    competitor_csv = _read_required_bytes(args.competitors, "competitor CSV")
    feedback_txt = _read_required_bytes(args.feedback, "player-feedback file")
    preview = preview_custom_inputs(
        project_title=args.title,
        competitor_csv=competitor_csv,
        competitor_filename=_path_display_label(args.competitors, "competitors.csv"),
        feedback_txt=feedback_txt,
        feedback_filename=_path_display_label(args.feedback, "player_feedback.txt"),
        target_market=args.target_market,
        platforms=args.platforms,
        genre=args.genre,
        audience=args.audience,
        business_question=args.business_question,
    )
    _print_custom_preview(preview)


def _validate_custom_preview_args(args: argparse.Namespace) -> None:
    if args.save_project or args.project_storage_root is not None:
        raise RuntimeError(
            "CLI custom input preview does not save local project records; omit "
            "--save-project and --project-storage-root."
        )


def _path_display_label(path: Path, fallback: str) -> str:
    normalized = " ".join(path.name.split())
    return normalized or fallback


def _format_preview_values(values: Sequence[str]) -> str:
    return ", ".join(values) if values else "None"


def _source_label_coverage(present: int, total: int) -> str:
    return f"{present}/{total} records"


def _competitor_source_type_summary(preview: CustomInputPreview) -> str:
    if preview.competitor_source_type_values_present:
        return "Present"
    if preview.competitor_source_type_column_present:
        return "Column recognized; no values supplied"
    return "Not supplied"


def _feedback_source_metadata_summary(preview: CustomInputPreview) -> str:
    if preview.feedback_input_kind == "TXT":
        return "Not applicable for TXT input"
    if preview.feedback_source_metadata_values_present:
        return "Present"
    if preview.feedback_source_metadata_columns_recognized:
        return "Columns recognized; no values supplied"
    return "Not supplied"


def _print_custom_preview(preview: CustomInputPreview) -> None:
    print("Custom input review preview")
    print(
        "Factual input recognition only; not analysis, provider calls, upload "
        "diagnostics scoring, validation scoring, source scoring, dataset "
        "readiness scoring, source-candidate review, load/rerun, raw input "
        "copying, generated snapshot retention, or local project persistence."
    )
    print(f"Project title: {preview.project_title}")
    print("Competitor input:")
    print(f"- Display label: {preview.competitor_display_label}")
    print(f"- Recognized kind: {preview.competitor_input_kind}")
    print(f"- Records: {preview.competitor_record_count}")
    print(
        "- Required columns recognized: "
        f"{_format_preview_values(preview.required_competitor_columns_recognized)}"
    )
    print(
        "- Missing required columns: "
        f"{_format_preview_values(preview.required_competitor_columns_missing)}"
    )
    competitor_source_label_coverage = _source_label_coverage(
        preview.competitor_source_label_count,
        preview.competitor_record_count,
    )
    print(f"- Source-label coverage: {competitor_source_label_coverage}")
    print(
        "- Optional source metadata: source_type: "
        f"{_competitor_source_type_summary(preview)}"
    )
    print("Player-feedback input:")
    print(f"- Display label: {preview.feedback_display_label}")
    print(f"- Recognized kind: {preview.feedback_input_kind}")
    print(f"- Records: {preview.feedback_record_count}")
    print(
        "- Optional source metadata columns recognized: "
        f"{_format_preview_values(preview.feedback_source_metadata_columns_recognized)}"
    )
    feedback_source_label_coverage = _source_label_coverage(
        preview.feedback_source_label_count,
        preview.feedback_record_count,
    )
    print(f"- Source-label coverage: {feedback_source_label_coverage}")
    print(f"- Optional source metadata: {_feedback_source_metadata_summary(preview)}")
    print("Project context fields:")
    for field in preview.context_fields:
        status = "Supplied" if field.supplied else "Not supplied"
        print(f"- {field.label}: {status} - {field.value}")


def _validate_custom_persistence_args(args: argparse.Namespace) -> None:
    if args.save_project and args.project_storage_root is None:
        raise RuntimeError(
            "Saving completed custom run metadata requires --project-storage-root; "
            "rerun custom with an explicit local storage root."
        )
    if args.project_storage_root is not None and not args.save_project:
        raise RuntimeError(
            "Project storage root was provided without --save-project; add "
            "--save-project to opt in to metadata-only local records, or omit "
            "--project-storage-root."
        )


def _save_custom_project(
    args: argparse.Namespace,
    result: AnalysisResult,
    input_review_metadata: CustomInputReviewMetadata,
) -> str:
    service = ProjectPersistenceService(args.project_storage_root)
    feedback_kind = _feedback_input_kind(args.feedback)
    manifest = service.create_project(
        title=args.title,
        context=ProjectContextRequest(
            target_market=args.target_market,
            platforms=_platform_context(args.platforms),
            genre=args.genre,
            audience=args.audience,
            business_question=args.business_question,
        ),
        input_references=(
            ProjectInputReferenceRequest(
                reference_id="competitors",
                kind="competitor_csv",
                display_label="CLI competitor CSV input",
                storage_internal_reference="inputs/competitors.csv",
                last_known_safe_metadata={"extension": ".csv"},
            ),
            ProjectInputReferenceRequest(
                reference_id="feedback",
                kind=feedback_kind,
                display_label=_feedback_display_label(feedback_kind),
                storage_internal_reference=_feedback_storage_reference(feedback_kind),
                last_known_safe_metadata={
                    "extension": ".csv" if feedback_kind == "feedback_csv" else ".txt"
                },
            ),
        ),
    )
    service.add_run(
        manifest.project_id,
        ProjectRunRequest(
            input_reference_ids=("competitors", "feedback"),
            provider_mode=_provider_mode(result),
            safe_analysis_trace=_safe_analysis_trace(result),
            input_review_metadata=input_review_metadata,
            public_json_schema_version=_public_schema_version(result),
        ),
    )
    return manifest.project_id


def _feedback_input_kind(path: Path) -> Literal["feedback_csv", "feedback_txt"]:
    return "feedback_csv" if path.suffix.casefold() == ".csv" else "feedback_txt"


def _feedback_display_label(
    feedback_kind: Literal["feedback_csv", "feedback_txt"],
) -> str:
    suffix = "CSV" if feedback_kind == "feedback_csv" else "TXT"
    return f"CLI player-feedback {suffix} input"


def _feedback_storage_reference(
    feedback_kind: Literal["feedback_csv", "feedback_txt"],
) -> str:
    return (
        "inputs/player_feedback.csv"
        if feedback_kind == "feedback_csv"
        else "inputs/player_feedback.txt"
    )


def _platform_context(raw_platforms: str | None) -> tuple[str, ...] | None:
    if raw_platforms is None:
        return None
    return tuple(
        platform.strip() for platform in raw_platforms.split(";") if platform.strip()
    )


def _json_payload(result: AnalysisResult) -> dict[str, Any]:
    payload = json.loads(result.json_export)
    if not isinstance(payload, dict):
        raise RuntimeError("JSON export is invalid; expected an object.")
    return payload


def _public_schema_version(result: AnalysisResult) -> str:
    schema_version = _json_payload(result).get("schema_version")
    if not isinstance(schema_version, str):
        raise RuntimeError("JSON export is missing schema_version.")
    return schema_version


def _provider_mode(result: AnalysisResult) -> ProviderMode:
    provider_metadata = _json_payload(result).get("provider_metadata")
    if not isinstance(provider_metadata, dict):
        raise RuntimeError("JSON export is missing provider_metadata.")
    mode = provider_metadata.get("mode")
    if mode == "offline":
        return "offline"
    if mode == "online":
        return "online"
    raise RuntimeError("JSON export provider mode is invalid.")


def _safe_analysis_trace(result: AnalysisResult) -> SafeAnalysisTrace:
    analysis_trace = _json_payload(result).get("analysis_trace")
    if not isinstance(analysis_trace, dict):
        raise RuntimeError("JSON export is missing analysis_trace.")
    return SafeAnalysisTrace.model_validate(analysis_trace)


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


def _list_examples() -> None:
    print("Available example packs:")
    for example_pack in EXAMPLE_PACKS:
        print(
            f"- {example_pack.cli_id}: {example_pack.label} - "
            f"{example_pack.description}"
        )


def _run_named_example(args: argparse.Namespace) -> None:
    example_pack = get_example_pack_by_cli_id(args.example_id)
    result = run_example_pack_analysis(example_pack)
    _write_result(result, args.markdown_out, args.json_out)


def _run_examples(args: argparse.Namespace) -> None:
    if args.examples_command == "list":
        _list_examples()
    elif args.examples_command == "run":
        _run_named_example(args)
    else:
        raise ValueError(f"Unsupported examples command: {args.examples_command}")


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
            f"Deleted project: {args.project_id}. Removed storage-owned metadata "
            "records only. Original input files were not deleted. Generated "
            "Markdown/JSON outputs were not retained by local project records."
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
        if args.command == "sample":
            _run_sample(args)
        elif args.command == "custom":
            _run_custom(args)
        elif args.command == "custom-preview":
            _run_custom_preview(args)
        elif args.command == "examples":
            _run_examples(args)
        elif args.command == "research-report":
            _run_research_report(args)
        elif args.command == "projects":
            _run_projects(args)
        else:
            parser.error(f"Unsupported command: {args.command}")
    except (
        AnalysisPipelineError,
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
