"""Runnable Streamlit interface for bundled and custom bounded inputs."""

import json
import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Literal

import streamlit as st
from pydantic import ValidationError

from game_market_intel.analysis import (
    build_competitor_comparison_matrix,
    build_evidence_citation_audit,
)
from game_market_intel.examples import EXAMPLE_PACKS, run_example_pack_analysis
from game_market_intel.ingestion import (
    MAX_CUSTOM_CONTEXT_CHARS,
    CustomInputPreview,
    preview_custom_inputs,
)
from game_market_intel.models import AnalysisResult
from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_custom_analysis,
)
from game_market_intel.services.input_review import (
    custom_input_review_metadata_from_preview,
)
from game_market_intel.services.projects import (
    NOT_SUPPLIED_PROJECT_CONTEXT,
    ProjectContextRequest,
    ProjectInputReferenceRequest,
    ProjectPersistenceService,
    ProjectRunRequest,
)

_TEMPLATE_DIR = Path(__file__).resolve().parents[3] / "data" / "templates"
_COMPETITOR_TEMPLATE_PATH = _TEMPLATE_DIR / "competitors_template.csv"
_FEEDBACK_TXT_TEMPLATE_PATH = _TEMPLATE_DIR / "player_feedback_template.txt"
_FEEDBACK_CSV_TEMPLATE_PATH = _TEMPLATE_DIR / "player_feedback_template.csv"
_CUSTOM_UPLOAD_LABELS_STATE_KEY = "analysis_result_custom_upload_labels"
_CUSTOM_INPUT_REVIEW_METADATA_STATE_KEY = "analysis_result_custom_input_review"
_CUSTOM_PROJECT_TITLE_STATE_KEY = "custom_project_title"
_CUSTOM_TARGET_MARKET_STATE_KEY = "custom_target_market"
_CUSTOM_PLATFORMS_STATE_KEY = "custom_platforms"
_CUSTOM_GENRE_STATE_KEY = "custom_genre"
_CUSTOM_AUDIENCE_STATE_KEY = "custom_audience"
_CUSTOM_BUSINESS_QUESTION_STATE_KEY = "custom_business_question"
_CUSTOM_RELINK_NOTICE_STATE_KEY = "custom_relink_notice"
_CUSTOM_NOT_SUPPLIED_CONTEXT = "Not supplied by custom upload"
_CONTEXT_NOT_SUPPLIED_VALUES = {
    _CUSTOM_NOT_SUPPLIED_CONTEXT,
    NOT_SUPPLIED_PROJECT_CONTEXT,
}


def _download_stem(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")
    return f"{slug or 'game'}-market-intelligence-brief"


def _clear_analysis_result() -> None:
    st.session_state.pop("analysis_result", None)
    st.session_state.pop("analysis_result_mode", None)
    st.session_state.pop("analysis_result_example_key", None)
    st.session_state.pop(_CUSTOM_UPLOAD_LABELS_STATE_KEY, None)
    st.session_state.pop(_CUSTOM_INPUT_REVIEW_METADATA_STATE_KEY, None)
    st.session_state.pop(_CUSTOM_RELINK_NOTICE_STATE_KEY, None)


def _explicit_storage_root(storage_root_text: str) -> Path:
    normalized = storage_root_text.strip()
    if not normalized:
        raise ValueError(
            "Enter an explicit local project storage root before using local "
            "project records."
        )
    return Path(normalized)


def _safe_uploaded_filename(filename: str, fallback: str) -> str:
    windows_name = PureWindowsPath(filename).name
    posix_name = PurePosixPath(windows_name).name
    normalized = " ".join(posix_name.split())
    return normalized or fallback


def _feedback_input_kind_from_filename(
    filename: str,
) -> Literal["feedback_csv", "feedback_txt"]:
    return (
        "feedback_csv" if Path(filename).suffix.casefold() == ".csv" else "feedback_txt"
    )


def _file_extension(filename: str, fallback: str) -> str:
    suffix = Path(filename).suffix.casefold()
    return suffix or fallback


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


def _render_custom_input_preview(preview: CustomInputPreview) -> None:
    st.markdown("**Custom input review preview**")
    st.caption(
        "Factual input recognition only; no source scoring, upload diagnostics, "
        "validation scoring, dataset readiness scoring, source candidates, "
        "load/rerun, copied raw inputs, or generated snapshot retention."
    )
    st.table(
        [
            {
                "Input": "Competitor file",
                "Display label": preview.competitor_display_label,
                "Recognized as": preview.competitor_input_kind,
                "Records": str(preview.competitor_record_count),
                "Columns / metadata": (
                    "Required columns recognized: "
                    + ", ".join(preview.required_competitor_columns_recognized)
                ),
                "Source labels": _source_label_coverage(
                    preview.competitor_source_label_count,
                    preview.competitor_record_count,
                ),
                "Source metadata": (
                    "source_type: " + _competitor_source_type_summary(preview)
                ),
            },
            {
                "Input": "Player-feedback file",
                "Display label": preview.feedback_display_label,
                "Recognized as": preview.feedback_input_kind,
                "Records": str(preview.feedback_record_count),
                "Columns / metadata": (
                    "Metadata columns recognized: "
                    + (
                        ", ".join(preview.feedback_source_metadata_columns_recognized)
                        or "Not supplied"
                    )
                ),
                "Source labels": _source_label_coverage(
                    preview.feedback_source_label_count,
                    preview.feedback_record_count,
                ),
                "Source metadata": _feedback_source_metadata_summary(preview),
            },
        ]
    )
    st.markdown("**Project context (user-supplied scope)**")
    st.table(
        [
            {
                "Field": field.label,
                "Status": "Supplied" if field.supplied else "Not supplied",
                "Value": field.value,
            }
            for field in preview.context_fields
        ]
    )


def _streamlit_input_references(
    *,
    competitor_filename: str,
    feedback_filename: str,
) -> tuple[ProjectInputReferenceRequest, ProjectInputReferenceRequest]:
    competitor_label = _safe_uploaded_filename(competitor_filename, "competitors.csv")
    feedback_label = _safe_uploaded_filename(feedback_filename, "player_feedback.txt")
    feedback_kind = _feedback_input_kind_from_filename(feedback_label)
    feedback_extension = ".csv" if feedback_kind == "feedback_csv" else ".txt"
    return (
        ProjectInputReferenceRequest(
            reference_id="competitors",
            kind="competitor_csv",
            display_label=f"Streamlit browser upload: {competitor_label}",
            storage_internal_reference="streamlit-upload-labels/competitors",
            last_known_safe_metadata={
                "filename": competitor_label,
                "input_kind": "browser_upload",
                "extension": _file_extension(competitor_label, ".csv"),
            },
        ),
        ProjectInputReferenceRequest(
            reference_id="feedback",
            kind=feedback_kind,
            display_label=f"Streamlit browser upload: {feedback_label}",
            storage_internal_reference="streamlit-upload-labels/player-feedback",
            last_known_safe_metadata={
                "filename": feedback_label,
                "input_kind": "browser_upload",
                "extension": feedback_extension,
            },
        ),
    )


def _json_payload(result: AnalysisResult) -> dict[str, Any]:
    payload = json.loads(result.json_export)
    if not isinstance(payload, dict):
        raise ValueError("JSON export is invalid; expected an object.")
    return payload


def _public_schema_version(result: AnalysisResult) -> str:
    schema_version = _json_payload(result).get("schema_version")
    if not isinstance(schema_version, str):
        raise ValueError("JSON export is missing schema_version.")
    return schema_version


def _provider_mode(result: AnalysisResult) -> Literal["offline", "online"]:
    provider_metadata = _json_payload(result).get("provider_metadata")
    if not isinstance(provider_metadata, dict):
        raise ValueError("JSON export is missing provider_metadata.")
    mode = provider_metadata.get("mode")
    if mode == "offline":
        return "offline"
    if mode == "online":
        return "online"
    raise ValueError("JSON export provider mode is invalid.")


def _safe_analysis_trace_payload(result: AnalysisResult) -> Any:
    analysis_trace = _json_payload(result).get("analysis_trace")
    if not isinstance(analysis_trace, dict):
        raise ValueError("JSON export is missing analysis_trace.")
    return analysis_trace


def _save_streamlit_custom_project(
    *,
    storage_root: Path,
    result: AnalysisResult,
    competitor_filename: str,
    feedback_filename: str,
    input_review_metadata: Any | None = None,
) -> str:
    service = ProjectPersistenceService(storage_root)
    manifest = service.create_project(
        title=result.project.game.name,
        context=ProjectContextRequest(
            target_market=result.project.game.target_market,
            platforms=result.project.game.platforms,
            genre=result.project.game.genre,
            audience=result.project.game.audience,
            business_question=result.project.game.business_question,
        ),
        input_references=_streamlit_input_references(
            competitor_filename=competitor_filename,
            feedback_filename=feedback_filename,
        ),
    )
    service.add_run(
        manifest.project_id,
        ProjectRunRequest(
            input_reference_ids=("competitors", "feedback"),
            provider_mode=_provider_mode(result),
            safe_analysis_trace=_safe_analysis_trace_payload(result),
            input_review_metadata=input_review_metadata,
            public_json_schema_version=_public_schema_version(result),
        ),
    )
    return manifest.project_id


def _project_summary_rows(
    service: ProjectPersistenceService,
) -> list[dict[str, str]]:
    return [
        {
            "Project ID": project.project_id,
            "Title": project.title,
            "Updated": project.updated_at.isoformat(),
            "Runs": str(len(project.runs)),
        }
        for project in service.list_projects()
    ]


def _format_review_coverage(coverage: Any) -> str:
    return f"{coverage.present_count}/{coverage.total_count} records"


def _format_metadata_values(values: tuple[str, ...]) -> str:
    return ", ".join(values) if values else "None"


def _format_competitor_source_type_status(metadata: Any) -> str:
    labels = {
        "values_present": "Present",
        "column_recognized_no_values": "Column recognized; no values supplied",
        "not_supplied": "Not supplied",
    }
    return labels[metadata.competitor_source_type_status]


def _format_feedback_source_metadata_status(metadata: Any) -> str:
    labels = {
        "values_present": "Present",
        "columns_recognized_no_values": "Columns recognized; no values supplied",
        "not_supplied": "Not supplied",
        "not_applicable_for_txt": "Not applicable for TXT input",
    }
    return labels[metadata.feedback_source_metadata_status]


def _input_review_rows(runs: tuple[Any, ...]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if not runs:
        return [
            {
                "Run ID": "No runs saved.",
                "Fact": "Input review metadata",
                "Value": (
                    "Input review metadata was not stored for this older record."
                ),
            }
        ]

    for run in runs:
        metadata = run.input_review_metadata
        if metadata is None:
            rows.append(
                {
                    "Run ID": run.run_id,
                    "Fact": "Input review metadata",
                    "Value": (
                        "Input review metadata was not stored for this older record."
                    ),
                }
            )
            continue

        rows.extend(
            [
                {
                    "Run ID": run.run_id,
                    "Fact": "Competitor input",
                    "Value": (
                        f"{metadata.competitor_input_kind}, "
                        f"{metadata.competitor_record_count} records"
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Required competitor columns present",
                    "Value": _format_metadata_values(
                        metadata.required_competitor_columns_present
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Required competitor columns missing",
                    "Value": _format_metadata_values(
                        metadata.required_competitor_columns_missing
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Competitor source-label coverage",
                    "Value": _format_review_coverage(
                        metadata.competitor_source_label_coverage
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Competitor optional source metadata",
                    "Value": "source_type: "
                    + _format_competitor_source_type_status(metadata),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Player-feedback input",
                    "Value": (
                        f"{metadata.feedback_input_kind}, "
                        f"{metadata.feedback_record_count} records"
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Player-feedback metadata columns present",
                    "Value": _format_metadata_values(
                        metadata.feedback_source_metadata_columns_present
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Player-feedback source-label coverage",
                    "Value": _format_review_coverage(
                        metadata.feedback_source_label_coverage
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Player-feedback optional source metadata",
                    "Value": _format_feedback_source_metadata_status(metadata),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Project context supplied",
                    "Value": _format_metadata_values(
                        metadata.supplied_project_context_fields
                    ),
                },
                {
                    "Run ID": run.run_id,
                    "Fact": "Project context missing",
                    "Value": _format_metadata_values(
                        metadata.missing_project_context_fields
                    ),
                },
            ]
        )
    return rows


def _project_detail_tables(
    service: ProjectPersistenceService,
    project_id: str,
) -> dict[str, list[dict[str, str]]]:
    project = service.read_project(project_id)
    runs = service.list_runs(project_id)
    return {
        "context": [
            {"Field": "Project ID", "Value": project.project_id},
            {"Field": "Title", "Value": project.title},
            {"Field": "Created", "Value": project.created_at.isoformat()},
            {"Field": "Updated", "Value": project.updated_at.isoformat()},
            {"Field": "Target market", "Value": project.context.target_market},
            {"Field": "Platforms", "Value": ", ".join(project.context.platforms)},
            {"Field": "Genre", "Value": project.context.genre},
            {"Field": "Audience", "Value": project.context.audience},
            {
                "Field": "Business question",
                "Value": project.context.business_question,
            },
        ],
        "inputs": [
            {
                "Input": reference.reference_id,
                "Kind": reference.kind,
                "Display label": reference.display_label,
                "Safe metadata": ", ".join(
                    f"{key}: {value}"
                    for key, value in sorted(reference.last_known_safe_metadata.items())
                )
                or "Not supplied",
            }
            for reference in project.input_references
        ],
        "runs": [
            {
                "Run ID": run.run_id,
                "Created": run.created_at.isoformat(),
                "Provider mode": run.provider_mode,
                "Schema": run.public_json_schema_version,
                "Provider": run.safe_analysis_trace.provider,
                "Model": run.safe_analysis_trace.model,
                "Prompt": run.safe_analysis_trace.prompt_version,
            }
            for run in runs
        ],
        "input_review": _input_review_rows(runs),
    }


def _restore_context_text(value: str) -> str:
    if value in _CONTEXT_NOT_SUPPLIED_VALUES:
        return ""
    return value


def _restore_platforms_text(platforms: tuple[str, ...]) -> str:
    if not platforms or all(
        value in _CONTEXT_NOT_SUPPLIED_VALUES for value in platforms
    ):
        return ""
    return "; ".join(platforms)


def _custom_relink_context_values(
    service: ProjectPersistenceService,
    project_id: str,
) -> dict[str, str]:
    project = service.read_project(project_id)
    return {
        _CUSTOM_PROJECT_TITLE_STATE_KEY: project.title,
        _CUSTOM_TARGET_MARKET_STATE_KEY: _restore_context_text(
            project.context.target_market
        ),
        _CUSTOM_PLATFORMS_STATE_KEY: _restore_platforms_text(project.context.platforms),
        _CUSTOM_GENRE_STATE_KEY: _restore_context_text(project.context.genre),
        _CUSTOM_AUDIENCE_STATE_KEY: _restore_context_text(project.context.audience),
        _CUSTOM_BUSINESS_QUESTION_STATE_KEY: _restore_context_text(
            project.context.business_question
        ),
    }


def _restore_custom_relink_context(storage_root: Path, project_id: str) -> None:
    service = ProjectPersistenceService(storage_root)
    values = _custom_relink_context_values(service, project_id)
    _clear_analysis_result()
    for key, value in values.items():
        st.session_state[key] = value
    st.session_state[_CUSTOM_RELINK_NOTICE_STATE_KEY] = (
        "Saved context restored for a re-link / re-upload rerun. Re-upload the "
        "competitor CSV and player-feedback TXT/CSV before running analysis; "
        "saved input review metadata is display-only and is not analysis input."
    )


def _render_project_record_details(
    service: ProjectPersistenceService,
    project_id: str,
) -> None:
    details = _project_detail_tables(service, project_id)
    st.markdown("**Saved local project record details**")
    st.table(details["context"])
    st.markdown("**Reference-only input metadata**")
    st.table(details["inputs"])
    st.markdown("**Completed custom run metadata**")
    st.table(details["runs"] or [{"Run ID": "No runs saved."}])
    st.markdown("**Input review metadata**")
    st.table(details["input_review"])


def _render_local_project_records_panel(result: AnalysisResult | None) -> None:
    with st.expander("Optional local project records"):
        st.caption(
            "Local single-user display-safe metadata storage for completed "
            "Custom upload runs. Enter an explicit storage root; no hidden "
            "default is used. Saved records keep only project/run metadata and "
            "reference-only browser-upload labels. No raw uploads are copied, "
            "no generated Markdown/JSON snapshots are retained, and public "
            "exports are unchanged. A saved record can restore display-safe "
            "project context for a re-link / re-upload rerun, but it cannot run "
            "analysis from saved metadata."
        )
        storage_root_text = st.text_input(
            "Local project storage root",
            key="local_project_storage_root",
            help=(
                "Required explicit local folder for metadata-only "
                "save/list/view/delete records."
            ),
        )

        save_clicked = False
        if result is None:
            st.caption(
                "Run a completed Custom upload analysis to enable saving the "
                "current run metadata."
            )
        else:
            save_clicked = st.button(
                "Save completed custom run metadata",
                key="save_current_custom_project",
            )

        if not storage_root_text.strip():
            if save_clicked:
                st.error(
                    "Enter an explicit local project storage root before saving a "
                    "display-safe project record."
                )
            else:
                st.info(
                    "Enter an explicit local project storage root to save, list, "
                    "view, or delete metadata-only project records."
                )
            return

        try:
            storage_root = _explicit_storage_root(storage_root_text)
            service = ProjectPersistenceService(storage_root)
            if save_clicked and result is not None:
                labels = st.session_state.get(_CUSTOM_UPLOAD_LABELS_STATE_KEY, {})
                competitor_filename = str(
                    labels.get("competitor_filename", "competitors.csv")
                )
                feedback_filename = str(
                    labels.get("feedback_filename", "player_feedback.txt")
                )
                input_review_metadata = st.session_state.get(
                    _CUSTOM_INPUT_REVIEW_METADATA_STATE_KEY
                )
                project_id = _save_streamlit_custom_project(
                    storage_root=storage_root,
                    result=result,
                    competitor_filename=competitor_filename,
                    feedback_filename=feedback_filename,
                    input_review_metadata=input_review_metadata,
                )
                st.success(
                    f"Saved local project record: {project_id}. Metadata only; "
                    "no raw uploads or generated Markdown/JSON exports were copied."
                )

            project_rows = _project_summary_rows(service)
        except (RuntimeError, ValueError, ValidationError) as exc:
            st.error(
                "Local project records could not be read or saved. Check the "
                f"explicit storage root permissions and retry. Details: {exc}"
            )
            return

        if not project_rows:
            st.info(
                "No saved local project records were found under this explicit "
                "storage root."
            )
            return

        st.table(project_rows)
        project_options = {row["Project ID"]: row for row in project_rows}
        selected_project_id = st.selectbox(
            "Saved project",
            tuple(project_options),
            format_func=lambda project_id: (
                f"{project_options[project_id]['Title']} ({project_id})"
            ),
        )
        if selected_project_id:
            try:
                _render_project_record_details(service, selected_project_id)
            except (RuntimeError, ValueError, ValidationError) as exc:
                st.error(f"Saved project details could not be read: {exc}")
                return

            st.caption(
                "Use the selected saved record only to prefill display-safe "
                "project context. You must re-upload the competitor CSV and "
                "player-feedback TXT/CSV before rerun; saved input review "
                "metadata is not treated as analysis input."
            )
            if st.button(
                "Use saved context for re-link / re-upload rerun",
                key=f"restore_custom_context_{selected_project_id}",
                on_click=_restore_custom_relink_context,
                args=(storage_root, selected_project_id),
            ):
                st.success(
                    "Saved context restored. Re-upload the competitor CSV and "
                    "player-feedback TXT/CSV to rerun analysis."
                )

            st.caption(
                "Delete removes storage-owned metadata records only. Original "
                "uploaded files are not deleted because raw uploads were never "
                "copied, and this panel does not retain generated Markdown/JSON "
                "snapshots."
            )
            confirm_delete = st.checkbox(
                "Confirm deletion of the selected storage-owned project record",
                key=f"delete_project_confirm_{selected_project_id}",
            )
            if st.button(
                "Delete selected project record",
                key=f"delete_project_{selected_project_id}",
                disabled=not confirm_delete,
            ):
                try:
                    service.delete_project(selected_project_id)
                except (RuntimeError, ValueError, ValidationError) as exc:
                    st.error(f"Local project record could not be deleted: {exc}")
                    return
                st.success(
                    "Deleted the selected storage-owned project record. Original "
                    "uploaded files were not deleted, and no generated "
                    "Markdown/JSON snapshots were retained by this panel."
                )


def _render_result(result: AnalysisResult, input_mode: str) -> None:
    (
        competitor_metric,
        feedback_metric,
        theme_metric,
        finding_metric,
        candidate_metric,
    ) = st.columns(5)
    competitor_metric.metric("Competitor records", len(result.project.competitors))
    feedback_metric.metric(
        "Player-feedback records", len(result.project.player_feedback)
    )
    theme_metric.metric("Player-feedback themes", len(result.player_feedback_themes))
    finding_metric.metric(
        "Opportunity/risk findings", len(result.opportunities_and_risks)
    )
    candidate_metric.metric(
        "Recommendation candidates", len(result.recommendation_candidates)
    )

    st.subheader("Executive snapshot (analysis/inference)")
    st.info(
        "This snapshot is deterministically derived from already validated "
        "analysis outputs and supporting evidence. It is not GTM strategy, "
        "localization advice, market sizing, or a guaranteed business "
        "recommendation."
    )
    snapshot_labels = {
        "opportunity_signal": "Primary opportunity signal",
        "risk_signal": "Primary risk signal",
        "recommendation_candidate_signal": "Candidate follow-up signal",
    }
    if result.executive_snapshot.items:
        for item in result.executive_snapshot.items:
            st.markdown(f"**{snapshot_labels[item.item_type]}: {item.label}**")
            st.caption(
                f"Classification: {result.executive_snapshot.classification} | "
                f"Type: {item.item_type}"
            )
            st.write(item.summary)
            st.caption("Evidence: " + ", ".join(item.evidence_ids))
    st.caption("Evidence coverage: " + result.executive_snapshot.coverage_note)

    st.subheader("Competitor comparison matrix")
    st.table(
        [
            row.as_display_record()
            for row in build_competitor_comparison_matrix(result.project)
        ]
    )

    provider_label = "Mock" if result.summary.provider == "mock" else "OpenAI"
    st.subheader(f"{provider_label} cited competitor summary")
    st.caption(
        f"Provider: {result.summary.provider} | Model: {result.summary.model} | "
        f"Prompt contract: {result.summary.prompt_version}"
    )
    st.write(result.summary.overview)
    for claim in result.summary.claims:
        st.write(f"- {claim.text}")
        st.caption("Evidence: " + ", ".join(claim.evidence_ids))

    st.subheader("Player feedback themes (analysis/inference)")
    st.info(
        "Themes and sentiment labels are deterministic inferences from the "
        "supplied inputs, not observed facts or representative measurements."
    )
    for theme in result.player_feedback_themes:
        st.markdown(f"**{theme.title}**")
        st.caption(
            "Classification: analysis/inference | "
            f"Inferred sentiment: {theme.sentiment}"
        )
        st.write(theme.analysis)
        st.caption("Evidence: " + ", ".join(theme.evidence_ids))

    st.subheader("Opportunities and risks (analysis/inference)")
    st.info(
        "Findings are deterministic inferences from supplied competitor and "
        "feedback evidence; they are not recommendations, market sizing, or "
        "GTM/localization advice."
    )
    if result.opportunities_and_risks:
        for finding in result.opportunities_and_risks:
            st.markdown(f"**{finding.kind.capitalize()}: {finding.title}**")
            st.caption("Classification: analysis/inference")
            st.write(finding.analysis)
            st.caption("Evidence: " + ", ".join(finding.evidence_ids))
    else:
        st.write(
            "No supported opportunity or risk findings were generated from the "
            "supplied evidence."
        )

    st.subheader("Recommendation candidates (analysis/inference)")
    st.info(
        "Candidates are deterministic inferences from supplied evidence; they "
        "are not GTM strategy, localization advice, market sizing, or "
        "guaranteed business recommendations."
    )
    if result.recommendation_candidates:
        for candidate in result.recommendation_candidates:
            st.markdown(f"**Candidate: {candidate.title}**")
            st.caption(
                f"Classification: {candidate.classification} | "
                f"Type: {candidate.recommendation_type}"
            )
            st.write(candidate.rationale)
            st.caption(f"Caveat: {candidate.caveat}")
            st.caption(
                "Supporting evidence: " + ", ".join(candidate.supporting_evidence_ids)
            )
    else:
        st.write(
            "No supported recommendation candidates were generated from the "
            "supplied evidence."
        )

    st.subheader("Evidence audit / citation coverage map")
    st.info(
        "This map is derived from already validated analysis outputs; it adds "
        "no new claims beyond showing which evidence IDs each output cites."
    )
    st.table(
        [
            row.as_display_record()
            for row in build_evidence_citation_audit(
                result.project,
                result.summary,
                result.player_feedback_themes,
                result.opportunities_and_risks,
                result.recommendation_candidates,
                result.executive_snapshot,
            )
        ]
    )

    st.subheader("Source register")
    st.info(
        "This register is derived from supplied source metadata on normalized "
        "evidence records. It is not source credibility scoring, input quality "
        "scoring, upload diagnostics, validation scoring, or dataset readiness "
        "assessment."
    )
    st.table([row.as_display_record() for row in result.source_register])

    with st.expander("Inspect normalized inputs and evidence IDs"):
        st.json(result.project.model_dump(mode="json"))

    download_stem = _download_stem(result.project.game.name)
    markdown_download, json_download = st.columns(2)
    markdown_download.download_button(
        "Export Markdown",
        data=result.markdown,
        file_name=f"{download_stem}.md",
        mime="text/markdown",
    )
    json_download.download_button(
        "Export JSON",
        data=result.json_export,
        file_name=f"{download_stem}.json",
        mime="application/json",
    )

    st.divider()
    st.subheader("Markdown report preview")
    st.markdown(result.markdown)


def main() -> None:
    st.set_page_config(page_title="Game Market Intelligence", layout="wide")
    st.title("Game Market Intelligence")
    st.caption(
        "Offline mock mode by default, with selectable checked-in example packs, "
        "bounded custom uploads, custom project context, a competitor comparison "
        "matrix, deterministic opportunities/risks, recommendation candidates, "
        "an evidence audit, executive snapshot, and structured JSON export. "
        "OpenAI remains optional and explicitly configured for competitor "
        "summaries only."
    )

    input_mode = st.radio(
        "Input mode",
        ("Example pack", "Custom upload"),
        horizontal=True,
    )
    selected_example_key: str | None = None

    if input_mode == "Example pack":
        example_by_label = {example.label: example for example in EXAMPLE_PACKS}
        selected_example_label = st.selectbox(
            "Example pack",
            tuple(example_by_label),
        )
        selected_example = example_by_label[selected_example_label]
        selected_example_key = selected_example.key
        st.caption(selected_example.description)
        if st.button("Run example analysis", type="primary"):
            _clear_analysis_result()
            try:
                st.session_state["analysis_result"] = run_example_pack_analysis(
                    selected_example
                )
                st.session_state["analysis_result_mode"] = input_mode
                st.session_state["analysis_result_example_key"] = selected_example.key
            except (
                OSError,
                ValueError,
                ValidationError,
                AnalysisPipelineError,
            ) as exc:
                st.error(f"The example analysis could not be completed: {exc}")
    else:
        project_title = st.text_input(
            "Project/game title",
            key=_CUSTOM_PROJECT_TITLE_STATE_KEY,
        )
        st.caption(
            "Optional project context below is used only to scope the report; "
            "it is displayed as user-supplied context, not observed market facts."
        )
        target_market = st.text_input(
            "Target market (optional)",
            max_chars=MAX_CUSTOM_CONTEXT_CHARS,
            key=_CUSTOM_TARGET_MARKET_STATE_KEY,
        )
        platforms = st.text_input(
            "Platforms (optional)",
            help="Separate platforms with semicolons, for example: PC; Switch.",
            max_chars=MAX_CUSTOM_CONTEXT_CHARS,
            key=_CUSTOM_PLATFORMS_STATE_KEY,
        )
        genre = st.text_input(
            "Genre (optional)",
            max_chars=MAX_CUSTOM_CONTEXT_CHARS,
            key=_CUSTOM_GENRE_STATE_KEY,
        )
        audience = st.text_input(
            "Audience (optional)",
            max_chars=MAX_CUSTOM_CONTEXT_CHARS,
            key=_CUSTOM_AUDIENCE_STATE_KEY,
        )
        business_question = st.text_area(
            "Business question (optional)",
            max_chars=MAX_CUSTOM_CONTEXT_CHARS,
            key=_CUSTOM_BUSINESS_QUESTION_STATE_KEY,
        )
        relink_notice = st.session_state.get(_CUSTOM_RELINK_NOTICE_STATE_KEY)
        if isinstance(relink_notice, str):
            st.info(relink_notice)
        st.caption(
            "Competitor CSV columns: name, genre, platforms, positioning, "
            "differentiators, source_label, source_url. Player-feedback uploads "
            "may be TXT or CSV. Each upload must be UTF-8 and no larger than "
            "1 MiB."
        )
        (
            template_csv_download,
            template_feedback_txt_download,
            template_feedback_csv_download,
        ) = st.columns(3)
        template_csv_download.download_button(
            "Download competitor CSV template",
            data=_COMPETITOR_TEMPLATE_PATH.read_bytes(),
            file_name="competitors_template.csv",
            mime="text/csv",
        )
        template_feedback_txt_download.download_button(
            "Download player-feedback TXT template",
            data=_FEEDBACK_TXT_TEMPLATE_PATH.read_bytes(),
            file_name="player_feedback_template.txt",
            mime="text/plain",
        )
        template_feedback_csv_download.download_button(
            "Download player-feedback CSV template",
            data=_FEEDBACK_CSV_TEMPLATE_PATH.read_bytes(),
            file_name="player_feedback_template.csv",
            mime="text/csv",
        )
        competitor_upload = st.file_uploader(
            "Competitor CSV",
            type=("csv",),
            help="UTF-8 CSV, up to 1 MiB.",
        )
        st.caption(
            "TXT format: <source label><TAB><feedback>. CSV columns: "
            "source_label, source_url, source_type, feedback. Source URL and "
            "source type are optional metadata only."
        )
        feedback_upload = st.file_uploader(
            "Player-feedback TXT or CSV",
            type=("txt", "csv"),
            help="UTF-8 TXT or CSV, up to 1 MiB.",
        )

        competitor_bytes: bytes | None = None
        feedback_bytes: bytes | None = None
        competitor_label: str | None = None
        feedback_label: str | None = None
        preview: CustomInputPreview | None = None
        preview_error: ValueError | ValidationError | None = None

        if competitor_upload is not None:
            competitor_bytes = competitor_upload.getvalue()
            competitor_label = _safe_uploaded_filename(
                competitor_upload.name, "competitors.csv"
            )
        if feedback_upload is not None:
            feedback_bytes = feedback_upload.getvalue()
            feedback_label = _safe_uploaded_filename(
                feedback_upload.name, "player_feedback.txt"
            )

        if competitor_bytes is not None and feedback_bytes is not None:
            if project_title.strip():
                assert competitor_label is not None
                assert feedback_label is not None
                try:
                    preview = preview_custom_inputs(
                        project_title=project_title,
                        competitor_csv=competitor_bytes,
                        competitor_filename=competitor_label,
                        feedback_txt=feedback_bytes,
                        feedback_filename=feedback_label,
                        target_market=target_market,
                        platforms=platforms,
                        genre=genre,
                        audience=audience,
                        business_question=business_question,
                    )
                except (ValueError, ValidationError) as exc:
                    preview_error = exc
                    st.error(f"Input preview could not be prepared: {exc}")
                else:
                    _render_custom_input_preview(preview)
            else:
                st.info(
                    "Enter a project/game title to review the recognized custom inputs."
                )

        if st.button("Run custom analysis", type="primary"):
            _clear_analysis_result()
            missing: list[str] = []
            if not project_title.strip():
                missing.append("a project/game title")
            if competitor_upload is None:
                missing.append("a competitor CSV")
            if feedback_upload is None:
                missing.append("a player-feedback TXT or CSV")

            if missing:
                st.error("Custom analysis requires " + ", ".join(missing) + ".")
            elif preview_error is None:
                assert competitor_bytes is not None
                assert feedback_bytes is not None
                assert competitor_label is not None
                assert feedback_label is not None
                try:
                    st.session_state["analysis_result"] = run_custom_analysis(
                        project_title=project_title,
                        competitor_csv=competitor_bytes,
                        competitor_filename=competitor_label,
                        feedback_txt=feedback_bytes,
                        feedback_filename=feedback_label,
                        target_market=target_market,
                        platforms=platforms,
                        genre=genre,
                        audience=audience,
                        business_question=business_question,
                    )
                    assert preview is not None
                    st.session_state["analysis_result_mode"] = input_mode
                    st.session_state[_CUSTOM_UPLOAD_LABELS_STATE_KEY] = {
                        "competitor_filename": competitor_label,
                        "feedback_filename": feedback_label,
                    }
                    st.session_state[_CUSTOM_INPUT_REVIEW_METADATA_STATE_KEY] = (
                        custom_input_review_metadata_from_preview(preview)
                    )
                except (
                    OSError,
                    ValueError,
                    ValidationError,
                    AnalysisPipelineError,
                ) as exc:
                    st.error(f"The custom analysis could not be completed: {exc}")

    result = st.session_state.get("analysis_result")
    result_mode = st.session_state.get("analysis_result_mode")
    result_example_key = st.session_state.get("analysis_result_example_key")
    has_current_result = (
        isinstance(result, AnalysisResult)
        and result_mode == input_mode
        and (input_mode != "Example pack" or result_example_key == selected_example_key)
    )

    if input_mode == "Custom upload":
        _render_local_project_records_panel(result if has_current_result else None)

    if not has_current_result:
        if input_mode == "Example pack":
            st.info("Run the selected offline example pack to generate a cited brief.")
        else:
            st.info(
                "Provide the bounded competitor CSV and feedback TXT or CSV "
                "inputs to generate a cited brief."
            )
        return

    assert isinstance(result, AnalysisResult)
    _render_result(result, input_mode)


if __name__ == "__main__":
    main()
