"""Helpers for persisting display-safe custom input review metadata."""

from typing import Literal

from game_market_intel.ingestion import CustomInputPreview
from game_market_intel.storage import CustomInputReviewMetadata, SourceLabelCoverage


def custom_input_review_metadata_from_preview(
    preview: CustomInputPreview,
) -> CustomInputReviewMetadata:
    """Convert a delivery-layer preview into storage-safe review metadata."""

    return CustomInputReviewMetadata(
        competitor_input_kind=preview.competitor_input_kind,
        feedback_input_kind=preview.feedback_input_kind,
        competitor_record_count=preview.competitor_record_count,
        feedback_record_count=preview.feedback_record_count,
        required_competitor_columns_present=(
            preview.required_competitor_columns_recognized
        ),
        required_competitor_columns_missing=(
            preview.required_competitor_columns_missing
        ),
        competitor_source_type_status=_competitor_source_type_status(preview),
        competitor_source_label_coverage=SourceLabelCoverage(
            present_count=preview.competitor_source_label_count,
            total_count=preview.competitor_record_count,
        ),
        feedback_source_metadata_columns_present=(
            preview.feedback_source_metadata_columns_recognized
        ),
        feedback_source_metadata_status=_feedback_source_metadata_status(preview),
        feedback_source_label_coverage=SourceLabelCoverage(
            present_count=preview.feedback_source_label_count,
            total_count=preview.feedback_record_count,
        ),
        supplied_project_context_fields=tuple(
            field.label for field in preview.context_fields if field.supplied
        ),
        missing_project_context_fields=tuple(
            field.label for field in preview.context_fields if not field.supplied
        ),
    )


def _competitor_source_type_status(
    preview: CustomInputPreview,
) -> Literal["values_present", "column_recognized_no_values", "not_supplied"]:
    if preview.competitor_source_type_values_present:
        return "values_present"
    if preview.competitor_source_type_column_present:
        return "column_recognized_no_values"
    return "not_supplied"


def _feedback_source_metadata_status(
    preview: CustomInputPreview,
) -> Literal[
    "values_present",
    "columns_recognized_no_values",
    "not_supplied",
    "not_applicable_for_txt",
]:
    if preview.feedback_input_kind == "TXT":
        return "not_applicable_for_txt"
    if preview.feedback_source_metadata_values_present:
        return "values_present"
    if preview.feedback_source_metadata_columns_recognized:
        return "columns_recognized_no_values"
    return "not_supplied"
