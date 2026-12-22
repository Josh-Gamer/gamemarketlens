"""Non-content failure evidence. No permission, raw output or billing action."""

from __future__ import annotations

from typing import Literal

from .claim_graph import Frozen

type ReviewRule = Literal["targets", "references", "fields", "citation", "content"]
type FailureCode = (
    ReviewRule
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


class ReviewRejection(ValueError):
    """A fixed rule from the reviewer. Only the rule enters the receipt."""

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
        if self.code in ("reader_exception", "parser_exception"):
            return "local_exception"
        if self.code in ("unclassified", "panel_unclassified"):
            return "unknown"
        if self.code in ("citation", "content"):
            return "content"
        return "format"
