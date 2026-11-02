"""Bounded, game-bound IGDB language relations; no collection or inferred demand."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import Field, ValidationError, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.sources.itad_projection import Closed

LANGUAGE_RELATION_LIMIT = 192
LANGUAGE_PROJECTION_BYTES = 131_072
Id = Annotated[int, Field(gt=0, le=2_147_483_647)]
Name = Annotated[str, Field(min_length=1, max_length=96)]
type SupportKind = Literal["interface", "subtitles", "audio", "other"]
type RowGap = Literal[
    "invalid_row",
    "foreign_game",
    "duplicate_id",
    "conflicting_language",
    "conflicting_support_type",
]
type FieldGap = Literal[
    "not_returned",
    "null",
    "empty",
    "invalid_shape",
    "too_many_relations",
    "projection_too_large",
    "no_valid_rows",
]


def _safe_name(value: str | None) -> str | None:
    if value is not None and (
        value != value.strip()
        or len(value.encode("utf-8")) > 384
        or any(unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in value)
    ):
        raise ValueError("Unsafe language label.")
    return value


class _LanguageProjectionSizeError(ValueError):
    """A valid bounded list exceeds its independent retained-byte ceiling."""


class IgdbLanguage(Closed):
    id: Id
    name: Name | None = None
    native_name: Name | None = None
    locale: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8}){0,3}$",
        max_length=32,
    )
    _names = field_validator("name", "native_name")(_safe_name)

    @model_validator(mode="after")
    def identifiable(self) -> Self:
        if self.name is None and self.native_name is None and self.locale is None:
            raise ValueError("Language identity needs a supplied label or locale.")
        return self


class IgdbLanguageSupportType(Closed):
    id: Id
    name: Name
    _name = field_validator("name")(_safe_name)

    @property
    def kind(self) -> SupportKind:
        # Interpret explicit words, never guess the meaning of numeric IDs.
        names: dict[str, SupportKind] = {
            "interface": "interface",
            "subtitles": "subtitles",
            "audio": "audio",
        }
        return names.get(self.name.casefold(), "other")


class IgdbLanguageSupportRow(Closed):
    source_index: int = Field(ge=0, lt=LANGUAGE_RELATION_LIMIT)
    id: Id
    game: Id
    language: IgdbLanguage
    language_support_type: IgdbLanguageSupportType
    updated_at: datetime | None = None

    @field_validator("updated_at")
    @classmethod
    def optional_utc(cls, value: datetime | None) -> datetime | None:
        return None if value is None else utc(value)

    @property
    def locator(self) -> str:
        return f"/language_supports/{self.source_index}"


class LanguageSupportOmission(Closed):
    source_index: int = Field(ge=0, lt=LANGUAGE_RELATION_LIMIT)
    reason: RowGap


def _conflicts(
    rows: list[IgdbLanguageSupportRow] | tuple[IgdbLanguageSupportRow, ...],
) -> dict[int, RowGap]:
    """Reject all sides of contradictory identities, not just the later row."""
    ids: dict[int, int] = {}
    languages: dict[int, IgdbLanguage] = {}
    types: dict[int, IgdbLanguageSupportType] = {}
    language_conflicts: set[int] = set()
    type_conflicts: set[int] = set()
    for row in rows:
        ids[row.id] = ids.get(row.id, 0) + 1
        if languages.setdefault(row.language.id, row.language) != row.language:
            language_conflicts.add(row.language.id)
        support = row.language_support_type
        if types.setdefault(support.id, support) != support:
            type_conflicts.add(support.id)
    # Decide after indexing the whole inventory. A later contradiction still
    # excludes every earlier side, with the original refusal precedence.
    result: dict[int, RowGap] = {}
    for row in rows:
        if ids[row.id] > 1:
            result[row.source_index] = "duplicate_id"
        elif row.language.id in language_conflicts:
            result[row.source_index] = "conflicting_language"
        elif row.language_support_type.id in type_conflicts:
            result[row.source_index] = "conflicting_support_type"
    return result


class IgdbLanguageSupports(Closed):
    version: Literal["igdb-language-supports-v1"] = "igdb-language-supports-v1"
    igdb_id: Id
    retrieved_at: datetime
    scope: Literal["exact_igdb_game_record"] = "exact_igdb_game_record"
    platform_scope: Literal["not_supplied"] = "not_supplied"
    completeness: Literal["bounded_supplier_list"] = "bounded_supplier_list"
    absence: Literal["unknown_not_unsupported"] = "unknown_not_unsupported"
    state: Literal["available", "partial", "unavailable"]
    rows: tuple[IgdbLanguageSupportRow, ...] = Field(
        default=(), max_length=LANGUAGE_RELATION_LIMIT
    )
    omissions: tuple[LanguageSupportOmission, ...] = Field(
        default=(), max_length=LANGUAGE_RELATION_LIMIT
    )
    reason: FieldGap | None = None
    returned_count: int | None = Field(default=None, ge=0, le=LANGUAGE_RELATION_LIMIT)
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        indices = [row.source_index for row in self.rows] + [
            row.source_index for row in self.omissions
        ]
        if _conflicts(self.rows) or any(
            row.game != self.igdb_id
            or (row.updated_at is not None and row.updated_at > self.retrieved_at)
            for row in self.rows
        ):
            raise ValueError("Language coverage identity or time is invalid.")
        if len(self.model_dump_json().encode("utf-8")) > LANGUAGE_PROJECTION_BYTES:
            raise _LanguageProjectionSizeError("Language projection byte limit.")
        if indices and sorted(indices) != list(range(self.returned_count or 0)):
            raise ValueError("Language rows and omissions need exact source positions.")
        if self.state != "unavailable":
            if (
                not self.rows
                or self.reason is not None
                or self.returned_count != len(indices)
                or (self.state == "partial") != bool(self.omissions)
            ):
                raise ValueError("Language coverage does not match retained outcomes.")
        elif self.rows or self.reason is None:
            raise ValueError("Unavailable coverage cannot publish supported languages.")
        elif self.reason == "no_valid_rows":
            if not self.omissions or self.returned_count != len(self.omissions):
                raise ValueError("Rejected rows require complete omission accounting.")
        elif self.omissions:
            raise ValueError("Whole-field failure cannot invent item omissions.")
        elif self.reason == "empty":
            if self.returned_count != 0:
                raise ValueError("Empty coverage requires a zero row count.")
        elif self.reason == "projection_too_large":
            if self.returned_count is None or self.returned_count == 0:
                raise ValueError("Projection overflow requires its bounded row count.")
        elif self.returned_count is not None:
            raise ValueError("Uncounted coverage cannot invent a row count.")
        return self


def project_igdb_languages(
    payload: Mapping[str, object],
    igdb_id: int,
    retrieved_at: datetime,
) -> IgdbLanguageSupports:
    """Isolate optional-field failures from independent profile/identity evidence."""

    def absent(reason: FieldGap, count: int | None = None) -> IgdbLanguageSupports:
        return IgdbLanguageSupports(
            igdb_id=igdb_id,
            retrieved_at=retrieved_at,
            state="unavailable",
            reason=reason,
            returned_count=count,
        )

    if "language_supports" not in payload:
        return absent("not_returned")
    value = payload["language_supports"]
    if value is None:
        return absent("null")
    if type(value) is not list:
        return absent("invalid_shape")
    if len(value) > LANGUAGE_RELATION_LIMIT:
        return absent("too_many_relations")
    if not value:
        return absent("empty", 0)
    rows: list[IgdbLanguageSupportRow] = []
    omitted: list[LanguageSupportOmission] = []
    allowed = {"id", "game", "language", "language_support_type", "updated_at"}
    for index, raw in enumerate(value):
        reason: RowGap = "invalid_row"
        try:
            if type(raw) is not dict or not set(raw) <= allowed:
                raise ValueError("Unexpected language relation fields.")
            item = dict(raw)
            updated = item.pop("updated_at", None)
            stamp = None
            if updated is not None:
                if type(updated) is not int or not 1 <= updated <= 253_402_300_799:
                    raise ValueError("Invalid update timestamp.")
                stamp = datetime.fromtimestamp(updated, UTC)
                if stamp > retrieved_at:
                    raise ValueError("Future language update.")
            row = IgdbLanguageSupportRow(**item, source_index=index, updated_at=stamp)
            if row.game != igdb_id:
                reason = "foreign_game"
                raise ValueError("Foreign language relation.")
            rows.append(row)
            continue
        except (ValueError, TypeError, OverflowError, OSError):
            omitted.append(LanguageSupportOmission(source_index=index, reason=reason))
    conflicts = _conflicts(rows)
    omitted.extend(
        LanguageSupportOmission(source_index=index, reason=reason)
        for index, reason in conflicts.items()
    )
    rows = [row for row in rows if row.source_index not in conflicts]
    try:
        return IgdbLanguageSupports(
            igdb_id=igdb_id,
            retrieved_at=retrieved_at,
            state=("partial" if omitted else "available") if rows else "unavailable",
            rows=tuple(rows),
            omissions=tuple(sorted(omitted, key=lambda row: row.source_index)),
            reason=None if rows else "no_valid_rows",
            returned_count=len(value),
        )
    except ValidationError as error:
        if any(
            isinstance(issue.get("ctx", {}).get("error"), _LanguageProjectionSizeError)
            for issue in error.errors(include_input=False)
        ):
            return absent("projection_too_large", len(value))
        raise
