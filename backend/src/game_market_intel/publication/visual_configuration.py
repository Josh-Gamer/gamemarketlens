"""Closed, non-secret, one-report presentation contract; no ambient access."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

VISUAL_KEY = "GMI_BFF_SAVED_REPORT_VISUAL"
VISUAL_VERSION = "saved-report-visual-v1"
DURABLE_VISUAL_VERSION = "saved-report-visual-v2"
REPORT_BOUND_VISUAL_VERSION = "saved-report-visual-v3"
VisualUse = Literal["web", "pdf"]


@dataclass(frozen=True, slots=True, repr=False)
class SavedReportVisualConfiguration:
    version: str
    admission_id: UUID
    owner_user_id: UUID
    report_id: str
    canonical_sha256: str
    game_id: int
    starts_at: datetime
    ends_at: datetime
    web_preparations: int
    pdf_preparations: int
    bytes_per_preparation: int
    delivery: str
    use_basis: str
    display_ends_at: datetime | None = None

    @property
    def durable(self) -> bool:
        return self.version in (DURABLE_VISUAL_VERSION, REPORT_BOUND_VISUAL_VERSION)

    @property
    def release_ends_at(self) -> datetime | None:
        if self.version == REPORT_BOUND_VISUAL_VERSION:
            return None
        return self.display_ends_at or self.ends_at

    def release_deadline(self, now: datetime) -> datetime:
        """A finite response lease never becomes permanent with its saved bytes."""
        deadline = now + timedelta(hours=1)
        cutoff = self.release_ends_at
        return min(deadline, cutoff) if cutoff is not None else deadline

    def permits_release(
        self,
        owner: UUID,
        report: str,
        digest: str,
        game: int,
        use: VisualUse,
        now: datetime,
    ) -> bool:
        return (
            owner == self.owner_user_id
            and report == self.report_id
            and digest == self.canonical_sha256
            and game == self.game_id
            and self.starts_at <= now
            and (self.release_ends_at is None or now < self.release_ends_at)
            and (self.web_preparations if use == "web" else self.pdf_preparations) == 1
        )

    def permits(
        self,
        owner: UUID,
        report: str,
        digest: str,
        game: int,
        use: VisualUse,
        now: datetime,
    ) -> bool:
        return (
            owner == self.owner_user_id
            and report == self.report_id
            and digest == self.canonical_sha256
            and game == self.game_id
            and self.starts_at <= now < self.ends_at
            and (self.web_preparations if use == "web" else self.pdf_preparations) == 1
        )

    def document(self) -> dict[str, object]:
        result = asdict(self)
        for key in ("admission_id", "owner_user_id"):
            result[key] = str(result[key])
        for key in ("starts_at", "ends_at", "display_ends_at"):
            if result[key] is None:
                if (
                    key != "display_ends_at"
                    or self.version != REPORT_BOUND_VISUAL_VERSION
                ):
                    del result[key]
            else:
                result[key] = result[key].strftime("%Y-%m-%dT%H:%M:%SZ")
        return result


def load_visual_configuration(
    source: Mapping[str, str],
) -> SavedReportVisualConfiguration | None:
    raw = source.get(VISUAL_KEY, "disabled")
    if raw == "disabled":
        return None
    try:
        if type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 2048:
            raise ValueError()

        # Scalar-only schema; reject duplicate keys and nested structures.
        def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
            value: dict[str, object] = {}
            for key, item in pairs:
                if key in value or type(item) not in (str, int, type(None)):
                    raise ValueError()
                value[key] = item
            return value

        value = json.loads(raw, object_pairs_hook=unique)
        if type(value) is not dict:
            raise ValueError()
        fields = set(SavedReportVisualConfiguration.__dataclass_fields__)
        if value.get("version") == VISUAL_VERSION:
            fields.remove("display_ends_at")
        elif value.get("version") not in (
            DURABLE_VISUAL_VERSION,
            REPORT_BOUND_VISUAL_VERSION,
        ):
            raise ValueError()
        if set(value) != fields or value["delivery"] != "private-owner":
            raise ValueError()
        for key in ("admission_id", "owner_user_id"):
            if type(value[key]) is not str or str(UUID(value[key])) != value[key]:
                raise ValueError()
            value[key] = UUID(value[key])
        for key in ("starts_at", "ends_at", "display_ends_at"):
            if key not in value or (
                key == "display_ends_at"
                and value["version"] == REPORT_BOUND_VISUAL_VERSION
                and value[key] is None
            ):
                continue
            original = value[key]
            parsed = datetime.strptime(original, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=UTC,
            )
            if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != original:
                raise ValueError()
            value[key] = parsed
        if not 0 < (value["ends_at"] - value["starts_at"]).total_seconds() <= 3600:
            raise ValueError()
        if value["version"] == REPORT_BOUND_VISUAL_VERSION:
            if value["display_ends_at"] is not None:
                raise ValueError()
        elif "display_ends_at" in value and not (
            value["ends_at"]
            <= value["display_ends_at"]
            <= value["starts_at"] + timedelta(days=30)
        ):
            raise ValueError()
        if re.fullmatch(r"report-[0-9a-f]{12}", value["report_id"]) is None:
            raise ValueError()
        if not re.fullmatch(r"[0-9a-f]{64}", value["canonical_sha256"]):
            raise ValueError()
        if type(value["game_id"]) is not int or not 1 <= value["game_id"] <= 2**31 - 1:
            raise ValueError()
        for key in ("web_preparations", "pdf_preparations"):
            if type(value[key]) is not int or value[key] not in (0, 1):
                raise ValueError()
        if not value["web_preparations"] + value["pdf_preparations"]:
            raise ValueError()
        if value["bytes_per_preparation"] != 8 * 1024 * 1024:
            raise ValueError()
        basis = value["use_basis"]
        if type(basis) is not str or not 1 <= len(basis) <= 500 or not basis.strip():
            raise ValueError()
        if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in basis):
            raise ValueError()
        return SavedReportVisualConfiguration(**value)
    except Exception:
        raise ValueError("Saved-report visual configuration is invalid.") from None
