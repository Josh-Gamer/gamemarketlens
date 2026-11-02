"""Typed access to the private, inactive official-web journal.

Only an owning admission transaction may use this repository. It deliberately is
not exposed by the application UoW until plan, lease, fee and allowance checks are
integrated. This repository neither commits nor grants permission to send HTTP.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.official_web_collection_schema import (
    MAX_RECORD_BYTES,
)

type WebJournalAction = Literal[
    "dispatch",
    "observe",
    "project",
    "fail",
    "release",
    "money",
    "credits",
    "assessment",
]


def checked_record(
    raw: object, binding: OfficialWebCollectionBinding
) -> OfficialWebCollectionRecord:
    """A stored JSON record must be parsed as JSON, never as Python field types."""
    try:
        if (
            not isinstance(raw, (bytes, memoryview))
            or not 0 < len(raw) <= MAX_RECORD_BYTES
        ):
            raise ValueError("Web journal bytes unavailable.")
        content = bytes(raw)
        result = OfficialWebCollectionRecord.model_validate_json(content)
        if canonical(result) != content or result.binding != binding:
            raise ValueError("Web journal differs from its exact call.")
        return result
    except (TypeError, ValueError):
        raise ResearchCostUnavailable() from None


class InternalOfficialWebCollectionRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session = session
        self._owner = owner
        self._active = assert_active

    def _binding(
        self, binding: OfficialWebCollectionBinding
    ) -> OfficialWebCollectionBinding:
        self._active()
        try:
            checked = OfficialWebCollectionBinding.model_validate_json(
                canonical(binding)
            )
            if checked.owner_user_id != self._owner:
                raise ValueError("Web journal owner differs.")
            return checked
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None

    def _run(
        self,
        statement: str,
        parameters: dict[str, object],
        binding: OfficialWebCollectionBinding,
    ) -> OfficialWebCollectionRecord:
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        raw = risk_command(self._session, text(statement), parameters)
        self._active()
        return checked_record(raw, binding)

    def read(
        self, binding: OfficialWebCollectionBinding
    ) -> OfficialWebCollectionRecord:
        expected = self._binding(binding)
        return self._run(
            "SELECT gmi.read_official_web_collection_internal("
            ":owner,:operation,:binding)",
            dict(
                owner=self._owner,
                operation=expected.operation_id,
                binding=expected.sha256,
            ),
            expected,
        )

    def register(
        self, value: OfficialWebCollectionRecord
    ) -> OfficialWebCollectionRecord:
        expected = self._binding(value.binding)
        checked = checked_record(canonical(value), expected)
        if checked.state != "reserved" or checked.revision != 1:
            raise ResearchCostUnavailable()
        return self._run(
            "SELECT gmi.register_official_web_collection_internal(:owner,:content)",
            dict(owner=self._owner, content=canonical(checked)),
            expected,
        )

    def advance(
        self,
        previous: OfficialWebCollectionRecord,
        action: WebJournalAction,
        result: OfficialWebCollectionRecord,
    ) -> OfficialWebCollectionRecord:
        expected = self._binding(previous.binding)
        before = checked_record(canonical(previous), expected)
        after = checked_record(canonical(result), expected)
        if after.revision != before.revision + 1:
            raise ResearchCostUnavailable()
        received = self._run(
            "SELECT gmi.official_web_collection_command_internal("
            ":owner,:operation,:binding,:revision,:action,:content)",
            dict(
                owner=self._owner,
                operation=expected.operation_id,
                binding=expected.sha256,
                revision=before.revision,
                action=action,
                content=canonical(after),
            ),
            expected,
        )
        if received != after:
            raise ResearchCostUnavailable()
        return received
