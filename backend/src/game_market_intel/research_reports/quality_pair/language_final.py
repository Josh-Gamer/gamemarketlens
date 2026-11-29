"""Wire format and output allowance for new independent reader-language finals."""

from typing import Literal

from pydantic import Field

from .content import Row
from .followup_review import _Closed
from .graph import LANGUAGE_FINAL_OUTPUT_TOKENS
from .reader_row_review import _NON_DUPLICATE

OUTPUT_TOKENS = LANGUAGE_FINAL_OUTPUT_TOKENS


class UnusableLanguageFinal(ValueError):
    """Keep individually verified decisions available for a targeted follow-up."""

    def __init__(self, checked: Row, errors: dict[str, str]) -> None:
        super().__init__(
            "Final decisions conflict with their bound evidence or destination."
        )
        self.checked = checked
        self.errors = errors


class FinalVote(_Closed):
    action: Literal["accept", "omit", "revise"] = Field(alias="a")
    reason: _NON_DUPLICATE = Field(alias="r")
    explanation: str = Field(alias="x", min_length=1, max_length=400)


class DuplicateVote(FinalVote):
    action: Literal["omit"] = Field(alias="a")
    reason: Literal["duplicate"] = Field(alias="r")  # type: ignore[assignment]


def expand(result: Row) -> Row:
    """Expand only schema-validated item fields; preserve the exact IDs."""
    return {
        "edition_sha256": result["edition_sha256"],
        "decisions": {
            key: {
                "action": row["a"],
                "reason": row["r"],
                "explanation": row["x"],
                "evidence_ids": row["e"],
                "duplicate_of": row.get("d"),
            }
            for key, row in result["decisions"].items()
        },
    }
