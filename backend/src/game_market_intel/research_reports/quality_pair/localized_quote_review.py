"""Review translated passages against the cited Steam comment."""

import re
from enum import Enum
from typing import Annotated, Literal

from pydantic import Field, create_model

from ..joint_report import JointReportExport
from . import finding_revision
from .content import Closed, Row
from .core import encoded
from .followup_review import _Closed
from .saved_game_credit import bound_steam_quote
from .saved_trial import ItemEdit, Revisions, _edited_readings

CLAUSE_INSTRUCTION = (
    "Judge individual claims in the named language against the cited original. "
    "If one clause invents an event or turns an experience into an insult, "
    "return the specific clause and preserve independently supported, unique "
    "testimony in that comment. Check the original pronouns before assigning a "
    "gender. Do not clear a known mistranslation by adding a source label."
)

CONTENT_INSTRUCTION = CLAUSE_INSTRUCTION + (
    " For a passage with reader_wordings, compare each available wording and its "
    "source credit against the cited Steam statement. Check whether a translation "
    "changes who did what, why, how often, or substitutes an insult for the "
    "reported experience. Distinguish an individual impression from a measured "
    "statistic. Use source_supported_revise_readings when the source supports "
    "a narrower personal account or an accurate translation, and explicitly name "
    "every reading whose claim or translation needs that correction. "
    "Identify each such language and the specific clause to fix. Other available "
    "wordings must faithfully represent the original. A missing reading conveys "
    "no testimony in that language."
)

REWRITE_INSTRUCTION = CLAUSE_INSTRUCTION + (
    " For an item with returned_languages, return corrected text only for those "
    "languages, using null for each other language in corrected. Preserve the "
    "player's perspective and the meaning of the cited statement. A paraphrase "
    "can report the experience without repeating invective. Do not edit any "
    "other language or create a reading that was missing."
)

PLACEMENT_INSTRUCTION = (
    " For a passage offering an alternative section, use "
    "accept_in_player_feedback only if its exact wording, source credit "
    "and evidence are suitable there. Return a wording or evidence problem "
    "even if the other chapter would fit."
)

STANDALONE_REWRITE = (
    " Write the unique experience as a complete first paragraph that stands on "
    "its own with the visible credit. Preserve its speaker, conditions, mixed "
    "sentiment and uncertainty. Omit unsupported details. If a separate, "
    "source-supported detail adds value, put it in a second paragraph separated "
    "by one blank line. Keep any qualification essential to the first paragraph "
    "inside that paragraph. One paragraph is enough for a single observation."
)

STANDALONE_REVIEW = (
    " For each offered standalone_reading, assess the full draft and that exact "
    "shorter wording independently against the original and the visible credit. "
    "Check whether the shorter wording on its own preserves the player's claim, "
    "scope, conditions and meaning. Use accept_supported if only the full draft "
    "passes, accept_standalone if only the shorter wording passes, or accept_both "
    "if each passes. Explain any rejected wording precisely. If both fail, return "
    "the specific reason. Never supply a new translation in a verdict."
)


def standalone_reading(revision: str, *, previous: str | None = None) -> str | None:
    """Offer a verbatim first paragraph that differs from the returned reading."""
    parts = re.split(r"\r?\n\r?\n", revision, maxsplit=2)
    if len(parts) != 2 or not all(part.strip() for part in parts):
        return None
    if previous is not None and parts[0].split() == previous.split():
        return None
    return parts[0]


class StandaloneAcceptance(_Closed):
    verdict: Literal["accept_standalone", "accept_both"]
    explanation: str = Field(alias="x", min_length=1, max_length=400)


def first_passages(
    original: JointReportExport, units: Row, readings: Row, evidence: Row
) -> list[Row]:
    """Attach only the available readings of verifiably original Steam quotations."""
    steam_refs = {
        fact.fact_id
        for fact in original.report.structured_facts
        if fact.stream == "steam_reviews"
    }
    steam_claims = {
        claim.claim_id
        for claim in original.report.report_claims
        if claim.classification == "quotation"
        and len(claim.fact_ids) == 1
        and claim.fact_ids[0] in steam_refs
    }
    sources = {source.source_id: source for source in original.report.source_records}
    result: list[Row] = []
    for key, unit in units.items():
        if "reader_wordings" in unit:
            raise ValueError("Reader wordings must come from the checked editions.")
        row = unit
        refs = unit["support"]
        declared_steam = (
            unit["classification"] == "quotation"
            and len(refs) == 1
            and not unit["contrary"]
            and evidence[refs[0]].get("stream") == "steam_reviews"
        )
        if key in steam_claims or declared_steam:
            if not bound_steam_quote(original, unit, evidence):
                raise ValueError(
                    "The quotation does not match its saved Steam evidence."
                )
            record = evidence[unit["support"][0]]
            source = sources[record["source_id"]]
            if (
                record.get("url") != source.canonical_url
                or record.get("attribution") != source.attribution
                or record.get("retrieved_at")
                != source.model_dump(mode="json")["retrieved_at"]
            ):
                raise ValueError("The cited Steam source record differs.")
            wordings = {
                lang: wording
                for lang, wording in readings[key].items()
                if isinstance(wording, str) and wording.strip()
            }
            if wordings:
                row = {**row, "reader_wordings": wordings}
        result.append(row)
    return result


class ReadingReturn(_Closed):
    verdict: Literal["source_supported_revise_readings"]
    explanation: str = Field(alias="x", min_length=1, max_length=400)


def reading_return_schema(
    unit: Row, index: int, reference_type: type[Enum]
) -> type[_Closed]:
    choices = unit["reader_wordings"]
    languages = Enum(  # type: ignore[misc]  # Only present reader languages.
        f"ReaderLanguages{index}", {f"l{i}": v for i, v in enumerate(choices)}, type=str
    )
    return create_model(
        f"ReturnedReadings{index}",
        __base__=ReadingReturn,
        returned_languages=(
            list[languages],
            Field(min_length=1, max_length=len(choices)),
        ),
        evidence_ids=(list[reference_type], Field(alias="e")),  # type: ignore[valid-type]
    )


type Reading = Annotated[str, Field(min_length=1, max_length=4000)]


class CorrectedReadings(Closed):
    en: Reading | None
    simplified: Reading | None = Field(alias="zh-CN")
    traditional: Reading | None = Field(alias="zh-TW")


class QuoteEdit(Closed):
    unit_id: str
    corrected: CorrectedReadings


class ScopedRevisions(Closed):
    edition_sha256: str
    items: list[ItemEdit | QuoteEdit] = Field(min_length=1, max_length=51)


class ScopedFindingRevisions(Closed):
    edition_sha256: str
    items: list[ItemEdit | QuoteEdit | finding_revision.FindingEdit] = Field(
        min_length=1, max_length=51
    )


def edited_readings(
    reply: Row,
    request: Row,
    previous: Row,
    returned: Row,
    finding_fields: Row | None = None,
    *,
    allow_grouped_finding_edits: bool = False,
) -> tuple[Row, dict[str, dict[str, str]]]:
    """Keep each identifiable, in-scope edit and account for rejected wording."""
    schema = ScopedFindingRevisions if finding_fields else ScopedRevisions
    response = schema.model_validate_json(encoded(reply))
    rows = {u["unit_id"]: u for u in request["units"]}
    if (
        response.edition_sha256 != request["edition_sha256"]
        or len(response.items) != len(rows)
        or {item.unit_id for item in response.items} != rows.keys()
    ):
        raise ValueError("Revision changed its scope.")
    revised: Row = {}
    errors: dict[str, dict[str, str]] = {}
    for item in response.items:
        key = item.unit_id
        if finding_fields and key in finding_fields:
            scoped = item if isinstance(item, finding_revision.FindingEdit) else None
            if allow_grouped_finding_edits and isinstance(item, ItemEdit):
                # A grouped field carries all three languages. Accept that encoding
                # only if it names exactly the requested changes, once each.
                corrections = [
                    finding_revision.Correction(
                        location=f"{language}/{edit.field}", wording=wording
                    )
                    for edit in item.edits
                    for language, wording in edit.readings.model_dump(
                        by_alias=True
                    ).items()
                ]
                if sorted(c.location for c in corrections) == sorted(
                    finding_fields[key]
                ):
                    scoped = finding_revision.FindingEdit(
                        unit_id=key, corrections=corrections
                    )
            if scoped is not None:
                revised[key], issues = finding_revision.corrected_readings(
                    previous[key], finding_fields[key], scoped
                )
                if issues:
                    errors[key] = issues
            else:
                revised[key] = previous[key].copy()
                errors[key] = dict.fromkeys(
                    returned[key], "Expected edits to the returned fields."
                )
            continue
        if key not in returned:
            if not isinstance(item, ItemEdit):
                if not finding_fields:
                    raise ValueError("A whole-source revision needs its field edits.")
                revised[key] = previous[key].copy()
                errors[key] = dict.fromkeys(
                    previous[key], "Expected the original field edit format."
                )
                continue
            single = {**request, "units": [rows[key]]}
            patch = Revisions(edition_sha256=response.edition_sha256, items=[item])
            revised.update(_edited_readings(patch, single, previous))
            continue
        revised[key] = previous[key].copy()
        if not isinstance(item, QuoteEdit):
            errors[key] = {
                lang: "The revision did not identify a corrected reading."
                for lang in returned[key]
            }
            continue
        proposed = item.corrected.model_dump(by_alias=True, exclude_none=True)
        issues = {
            lang: "An edit outside the returned languages was discarded."
            for lang in proposed.keys() - set(returned[key])
        }
        for lang in returned[key]:
            wording = proposed.get(lang)
            if (
                not wording
                or not wording.strip()
                or " ".join(wording.split()) == " ".join(previous[key][lang].split())
            ):
                issues[lang] = "No corrected wording for this returned language."
            else:
                revised[key][lang] = wording
        if issues:
            errors[key] = issues
    return revised, errors
