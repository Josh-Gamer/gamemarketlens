"""Restrict finding corrections to printed fields returned by content review."""

from collections import defaultdict
from enum import Enum
from typing import Literal

from pydantic import Field, create_model

from .content import Closed, Row
from .editions import LOCALE, ROLE_WORDS
from .followup_review import _Closed

VERDICT = "source_supported_revise_fields"


class FieldReturn(_Closed):
    verdict: Literal["source_supported_revise_fields"]
    explanation: str = Field(alias="x", min_length=1, max_length=400)


def return_schema(
    readings: Row, index: int, ref_type: type[Enum]
) -> type[_Closed] | None:
    places = [
        f"{lang}/{name}"
        for lang, wording in readings.items()
        for name, text in wording.items()
        if name in ROLE_WORDS
        and name != "priority"
        and isinstance(text, str)
        and text.strip()
    ]
    if not places:
        return None
    choice = Enum(  # type: ignore[misc]  # Bound to this finding's printed fields.
        f"FindingFields{index}",
        {f"f{i}": place for i, place in enumerate(places)},
        type=str,
    )
    return create_model(
        f"ReturnedFields{index}",
        __base__=FieldReturn,
        returned_fields=(list[choice], Field(min_length=1, max_length=len(places))),
        evidence_ids=(list[ref_type], Field(alias="e")),  # type: ignore[valid-type]
    )


class Correction(Closed):
    location: str = Field(min_length=1, max_length=48)
    wording: str = Field(min_length=1, max_length=12000)


class FindingEdit(Closed):
    unit_id: str
    corrections: list[Correction] = Field(min_length=1, max_length=18)


def corrected_readings(
    previous: Row, places: list[str], edit: FindingEdit
) -> tuple[Row, dict[str, str]]:
    corrected = previous.copy()
    issues: dict[str, str] = {}
    words: dict[str, list[str]] = defaultdict(list)
    for change in edit.corrections:
        if change.location not in places:
            # Never use an unrequested edit, including edits to protected siblings.
            language = change.location.partition("/")[0]
            issues[language if language in LOCALE else "unrequested"] = (
                "Edit outside the returned fields was discarded."
            )
        else:
            words[change.location].append(change.wording)
    for lang in LOCALE:
        fields = [p.split("/", 1)[1] for p in places if p.startswith(lang + "/")]
        if not fields or lang in issues:
            continue
        updated = previous[lang].copy()
        for field in fields:
            replacements = words[f"{lang}/{field}"]
            if (
                len(replacements) != 1
                or not replacements[0].strip()
                or replacements[0].split() == previous[lang][field].split()
            ):
                issues[lang] = "A returned field lacks one changed wording."
                break
            updated[field] = replacements[0]
        else:
            corrected[lang] = updated
    return corrected, issues
