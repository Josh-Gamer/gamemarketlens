"""Non-content failure evidence. No permission, raw output or billing action."""

from __future__ import annotations

from typing import Literal

from .claim_graph import Frozen

type ReviewRule = Literal["targets", "references", "fields", "citation", "content"]
type PanelRule = Literal[
    "panel_isolation",
    "panel_message",
    "panel_json",
    "panel_schema",
    "panel_missing_field",
    "panel_empty_side",
    "panel_binding",
    "panel_location",  # Historical replies lack a more specific finding.
    "panel_location_format",
    "panel_location_unknown",
    "panel_location_side",
    "panel_location_language",
    "panel_location_repeat",
    "panel_location_order",
    "panel_citation",
    "panel_presence",
    "panel_presence_selected_absent",
    "panel_presence_missing_present",
    "panel_presence_absent_points",
    "panel_presence_absent_limits",
    "panel_opposition_absent_treatment",
    "panel_opposition_unexpected",
    "panel_opposition_required",
    "panel_opposition_missing_error",
    "panel_opposition_extra_error",
    "panel_points_unsupported",
    "panel_points_critical_error",
    "panel_points_retained_zero",
    "panel_points_partial",
    "panel_points_lost_limits",
    "panel_points_missed_minor",
    "panel_alignment_stable_gap",
    "panel_alignment_false_gap",
    "panel_alignment_missing_gap",
    "panel_citation_target",
    "panel_citation_sibling",
    "panel_mode",
    "panel_assessment",
    "panel_siblings",
    "panel_errors",
    "panel_criterion_order",
    "panel_opposition",
    "panel_points",
    "panel_alignment",
    "panel_seal",
    "panel_decode_exception",
    "panel_validate_exception",
    "panel_seal_exception",
    "panel_exception",
]
type FailureCode = (
    ReviewRule
    | PanelRule
    | Literal[
        "provider_terminal",
        "structured_message",
        "strict_json",
        "schema",
        "reader_exception",
        "parser_exception",
        "panel_unclassified",
        "unclassified",
    ]
)


def public_rule(code: str) -> str:
    """The restricted journal alone may retain individual decision failures."""
    for family in (
        "panel_presence",
        "panel_opposition",
        "panel_points",
        "panel_alignment",
        "panel_citation",
    ):
        if code.startswith(family + "_"):
            return family
    if code in (
        "panel_mode",
        "panel_assessment",
        "panel_siblings",
        "panel_errors",
        "panel_criterion_order",
    ):
        return "panel_schema"
    return code


class PanelRejection(ValueError):
    """The first failed invariant, without ballot data or a reviewer identifier."""

    def __init__(self, rule: PanelRule, message: str = "Blind check failed.") -> None:
        self.rule = rule
        super().__init__(message)


class ReviewRejection(ValueError):
    """The journal stores the rule alone."""

    def __init__(self, rule: ReviewRule, message: str = "Review rejected.") -> None:
        self.rule = rule
        super().__init__(message)


class Failure(Frozen):
    """The enclosing reply already binds the provider, request and charge.

    A parser exception identifies a local failure site. It does not establish
    that the response was usable, or that the exception was a program defect.
    """

    code: FailureCode

    @property
    def category(
        self,
    ) -> Literal["provider", "format", "content", "local_exception", "unknown"]:
        if self.code == "provider_terminal":
            return "provider"
        if self.code in (
            "reader_exception",
            "parser_exception",
            "panel_exception",
            "panel_decode_exception",
            "panel_validate_exception",
            "panel_seal_exception",
        ):
            return "local_exception"
        if self.code in ("unclassified", "panel_unclassified"):
            return "unknown"
        if public_rule(self.code) in (
            "citation",
            "content",
            "panel_citation",
            "panel_presence",
            "panel_opposition",
            "panel_points",
            "panel_alignment",
        ):
            return "content"
        return "format"
