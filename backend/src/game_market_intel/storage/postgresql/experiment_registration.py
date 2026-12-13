"""SQL adapter for versioned samples. SC125 exposes neither command.

Only use with a reviewed catalog and a caller-owned transaction. There is
no engine construction, credential lookup, fallback or implicit retry.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from game_market_intel.research_reports.quality_pair.experiment_intake import (
    Authorization,
    Declaration,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import Grant


def require_closed(connection: Connection) -> None:
    """Additional read-only negative check after exact application admission."""
    closed = connection.scalar(
        text("""
        SELECT NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_proc
            WHERE pronamespace='gmi'::regnamespace AND proname IN
              ('register_experiment_sample','decide_experiment_sample','lab_command')
        ) AND NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_class
            WHERE relnamespace='gmi'::regnamespace AND relname IN
              ('experiment_samples','lab_runs','lab_events')
        )
    """)
    )
    if closed is not True:
        raise ValueError("Unexpected fixed-input experiment capability.")


def register(session: Session, owner: UUID, wire: bytes) -> Registration:
    request = Declaration.parse(wire)
    receipt = session.scalar(
        text("SELECT gmi.register_experiment_sample(:owner, CAST(:data AS jsonb))"),
        dict(owner=owner, data=wire.decode("utf-8")),
    )
    record = Registration.model_validate_json(json.dumps(receipt))
    if record.owner != owner or record.declaration != request:
        raise ValueError("Registration readback differs.")
    return record


_DECIDE = text(
    "SELECT gmi.decide_experiment_sample(:owner,:id,:digest,CAST(:value AS jsonb))"
)


def revoke_pending(connection: Connection, record: Registration) -> None:
    result = connection.scalar(
        _DECIDE,
        dict(
            owner=record.owner,
            id=record.registration_id,
            digest=record.declaration.key,
            value=None,
        ),
    )
    if result != {"revoked": True}:
        raise ValueError("Revocation readback differs.")


def authorize(
    connection: Connection, record: Registration, decision: Authorization
) -> Grant:
    decision.check(record, datetime.now(UTC))
    issued = connection.scalar(
        _DECIDE,
        dict(
            owner=record.owner,
            id=record.registration_id,
            digest=decision.declaration_sha256,
            value=json.dumps(
                {
                    "grant": decision.grant.model_dump(mode="json"),
                    "binding": decision.grant.binding,
                    "operations": [str(k) for k in decision.operations],
                }
            ),
        ),
    )
    result = Grant.model_validate_json(json.dumps(issued))
    if result != decision.grant:
        raise ValueError("Grant readback differs.")
    return result
