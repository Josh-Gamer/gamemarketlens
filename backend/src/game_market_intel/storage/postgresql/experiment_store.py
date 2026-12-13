"""Worker-side transaction adapter for a separately admitted fixed-input catalog.

The caller owns the authenticated unit of work. The role cannot issue grants,
confirm reservations, submit observations or load unreleased material. There
is no fallback to an older trial command or to a product operation.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    Grant,
    Operation,
    ReadingEdition,
)
from game_market_intel.research_reports.quality_pair.experiment_worker import (
    Action,
    Claim,
    Snapshot,
)

# The only reviewed command is installed by the isolated harness. Its
# absence is mandatory on SC125, including for the authenticated principal.
COMMAND = text("SELECT gmi.lab_command(:owner,:id,:a,CAST(:b AS jsonb))")
type OwnerAction = (
    Action | Literal["read", "enter", "take", "cancel", "authorize", "access", "pdf"]
)


def binding(claim: Claim, operation: Operation | None = None) -> dict[str, object]:
    body: dict[str, object] = dict(
        permit=claim.permit.get_secret_value(), fence=claim.lease.fence
    )
    if operation:
        body["operation"] = operation.model_dump(mode="json")
    return body


@dataclass(frozen=True)
class ExperimentStore:
    transaction: Callable[[], AbstractContextManager[Session]]
    grant: Grant

    def _commit(self, action: OwnerAction, body: dict[str, object]) -> str:
        with self.transaction() as session:
            result = session.scalar(
                COMMAND,
                dict(
                    owner=self.grant.owner,
                    id=self.grant.grant_id,
                    a=action,
                    b=json.dumps(body),
                ),
            )
            wire = json.dumps(result)
        return wire

    def _snapshot(self, action: OwnerAction, body: dict[str, object]) -> Snapshot:
        result = Snapshot.model_validate_json(self._commit(action, body))
        if result.run.grant.binding != self.grant.binding:
            raise ValueError("Wrong execution authority.")
        return result

    def read(self) -> Snapshot:
        return self._snapshot("read", {})

    def enter(self) -> Snapshot:
        return self._snapshot("enter", dict(binding=self.grant.binding))

    def take(self) -> Claim:
        raw = self._commit("take", dict(binding=self.grant.binding))
        claimed = Claim.model_validate_json(raw)
        current = claimed.snapshot.run.grant
        if current.binding != self.grant.binding or claimed.snapshot.closure:
            raise ValueError("Unexpected claim scope.")
        claimed.lease.check(current, datetime.now(UTC))
        return claimed

    def exchange(
        self,
        claim: Claim,
        action: Action,
        operation: Operation | None,
        key: UUID | None,
        *,
        editions: tuple[ReadingEdition, ...] = (),
    ) -> Snapshot:
        if claim.snapshot.run.grant.binding != self.grant.binding or (
            operation and operation.grant_sha256 != self.grant.binding
        ):
            raise ValueError("Foreign worker scope.")
        if (
            (action == "publish") != (operation is None)
            or (action == "dispatch") != (key is not None)
            or (action == "publish") != bool(editions)
        ):
            raise ValueError("Wrong command arguments.")
        body = binding(claim, operation)
        if key:
            body["confirmation"] = str(key)
        if editions:
            body.update(
                head=claim.snapshot.run.head,
                readings=[r.model_dump(mode="json") for r in editions],
            )
        return self._snapshot(action, body)

    def cancel(self) -> Snapshot:
        return self._snapshot("cancel", {})

    def _check_owner(self, owner: UUID, grant_id: UUID) -> None:
        if (owner, grant_id) != (self.grant.owner, self.grant.grant_id):
            raise ValueError("Foreign experiment.")

    def authorize(self, owner: UUID, grant_id: UUID, head: str) -> datetime:
        self._check_owner(owner, grant_id)
        stamp = datetime.fromisoformat(
            json.loads(self._commit("authorize", dict(head=head)))
        )
        if stamp != self.grant.deadline or stamp <= datetime.now(UTC):
            raise ValueError("Reading permission expired.")
        return stamp

    def claim_pdf(self, owner: UUID, grant_id: UUID, edition: str) -> None:
        self._check_owner(owner, grant_id)
        self._commit("pdf", dict(edition=edition))
