"""Restricted operator recovery; callers own commit and service quiescence.

No credential collection, provider requests, automatic retries or flag resets.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Literal
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.identity.discovery_recovery import (
    DiscoveryRecoveryDecision,
    DiscoveryRecoveryReview,
    DiscoveryRecoverySnapshot,
    review_discovery_recovery,
)
from game_market_intel.storage.postgresql.discovery_alias_catalog import (
    admit_alias_catalog,
)
from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    admit_recovery_catalog,
)


@contextmanager
def _access(connection: Connection) -> Iterator[None]:
    # A caught validation error must not leave a recoverable write to commit.
    with connection.begin_nested():
        flags = connection.execute(
            text(
                "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,"
                "rolreplication,rolbypassrls FROM pg_roles WHERE rolname=session_user"
            )
        ).one()
        memberships = connection.execute(
            text(
                "SELECT r.rolname,m.inherit_option,m.set_option,m.admin_option "
                "FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.roleid "
                "WHERE m.member=(SELECT oid FROM pg_roles WHERE rolname=session_user)"
            )
        ).all()
        if tuple(flags) != (True, False, False, False, False, False) or [
            tuple(row) for row in memberships
        ] != [("gmi_schema_owner", False, True, False)]:
            raise ValueError("Discovery recovery requires the migration principal.")
        connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
        connection.execute(text("SET LOCAL lock_timeout='3s'"))
        connection.execute(text("SET LOCAL statement_timeout='10s'"))
        revision = connection.scalar(
            text("SELECT version_num FROM public.gmi_alembic_version")
        )
        if revision not in {
            "r7dr0036",
            "r8da0037",
            "r9rt0038",
            "r10jr0039",
            "r11tp0040",
            "r12lv0041",
            "r6vc0042",
            "r4sr0043",
            "r4mr0044",
            "r4ri0046",
            "r4fq0047",
            "r6vs0048",
            "r4fr0049",
            "r1ci0050",
            "r1ar0051",
            "r1dp0052",
            "r4qw0053",
            "r6ss0054",
            "r5ir0055",
            "r5si0056",
            "r6am0057",
            "r6cp0058",
            "r4ar0059",
            "r4me0045",
        }:
            raise ValueError("Discovery recovery schema is incompatible.")
        # The frozen catalog includes the marker definition. The migration
        # principal can inspect it but deliberately cannot execute that function.
        if revision == "r4ar0059":
            from game_market_intel.storage.postgresql import account_restoration_catalog

            account_restoration_catalog.admit_restoration_catalog(connection)
        elif revision == "r6cp0058":
            from game_market_intel.storage.postgresql import controlled_policy_catalog

            controlled_policy_catalog.admit_controlled_policy_catalog(connection)
        elif revision == "r6am0057":
            from game_market_intel.storage.postgresql import administration_catalog

            administration_catalog.admit_administration_catalog(connection)
        elif revision == "r5si0056":
            from game_market_intel.storage.postgresql import session_idle60_catalog

            session_idle60_catalog.admit_session_idle60_catalog(connection)
        elif revision == "r5ir0055":
            from game_market_intel.storage.postgresql import session_intent_read_catalog

            session_intent_read_catalog.admit_session_intent_catalog(connection)
        elif revision == "r6ss0054":
            from game_market_intel.storage.postgresql import source_schedule_catalog

            source_schedule_catalog.admit_source_schedule_catalog(connection)
        elif revision == "r4qw0053":
            from game_market_intel.storage.postgresql import model_queue_budget_catalog

            model_queue_budget_catalog.admit_queue_budget_catalog(connection)
        elif revision == "r1dp0052":
            from game_market_intel.storage.postgresql import daily_product_catalog

            daily_product_catalog.admit_daily_product_catalog(connection)
        elif revision == "r1ar0051":
            from game_market_intel.storage.postgresql import automatic_recovery_catalog

            automatic_recovery_catalog.admit_automatic_recovery(connection)
        elif revision == "r1ci0050":
            from game_market_intel.storage.postgresql import cost_input_catalog

            cost_input_catalog.admit_cost_input_catalog(connection)
        elif revision == "r4fr0049":
            from game_market_intel.storage.postgresql import finite_model_risk_catalog

            finite_model_risk_catalog.admit_finite_risk_catalog(connection)
        elif revision in {"r4fq0047", "r6vs0048"}:
            from game_market_intel.storage.postgresql import model_queue_catalog

            model_queue_catalog.admit_model_queue_catalog(connection)
            if revision == "r6vs0048":
                from game_market_intel.storage.postgresql import private_visual_schedule

                private_visual_schedule.admit(connection)
        elif revision == "r4ri0046":
            from game_market_intel.storage.postgresql import model_risk_catalog

            model_risk_catalog.admit_model_risk_catalog(connection)
        elif revision == "r4me0045":
            from game_market_intel.storage.postgresql import model_execution_catalog

            model_execution_catalog.admit_model_execution_catalog(connection)
        elif revision == "r4mr0044":
            from game_market_intel.storage.postgresql import model_recovery_catalog

            model_recovery_catalog.admit_model_recovery_catalog(connection)
        elif revision == "r4sr0043":
            from game_market_intel.storage.postgresql import strategy_catalog

            strategy_catalog.admit_strategy_catalog(connection)
        elif revision == "r6vc0042":
            from game_market_intel.storage.postgresql import visual_read_catalog

            visual_read_catalog.admit_visual_read_catalog(connection)
        elif revision == "r12lv0041":
            from game_market_intel.storage.postgresql import report_language_catalog

            report_language_catalog.admit_language_catalog(connection)
        elif revision == "r11tp0040":
            from game_market_intel.storage.postgresql import test_account_catalog

            test_account_catalog.admit_test_account_catalog(connection)
        elif revision == "r10jr0039":
            from game_market_intel.storage.postgresql import joint_recovery_catalog

            joint_recovery_catalog.admit_joint_recovery_catalog(connection)
        elif revision == "r9rt0038":
            from game_market_intel.storage.postgresql import report_translation_catalog

            report_translation_catalog.admit_translation_catalog(connection)
        elif revision == "r8da0037":
            admit_alias_catalog(connection)
        else:
            admit_recovery_catalog(connection)
        yield


def _identity(value: UUID) -> None:
    if type(value) is not UUID or value.int == 0:
        raise ValueError("Discovery recovery identity is unavailable.")


def pending_discovery_recoveries(
    connection: Connection, trial_id: UUID
) -> tuple[UUID, ...]:
    """Return at most twenty operation IDs, without credentials or provider text."""
    _identity(trial_id)
    with _access(connection):
        raw = connection.scalar(
            text("SELECT gmi.pending_discovery_recovery(:trial)"), {"trial": trial_id}
        )
        result = TypeAdapter(tuple[UUID, ...]).validate_json(
            json.dumps(raw), strict=True
        )
        if len(result) > 20 or len(set(result)) != len(result):
            raise ValueError("Discovery recovery inventory is incompatible.")
        for operation in result:
            _identity(operation)
        return result


def review_discovery_operation(
    connection: Connection, operation_id: UUID
) -> DiscoveryRecoveryReview:
    """Read the bounded projection and use database time for the review window."""
    _identity(operation_id)
    with _access(connection):
        raw = connection.scalar(
            text("SELECT gmi.inspect_discovery_recovery(:operation)"),
            {"operation": operation_id},
        )
        snapshot = DiscoveryRecoverySnapshot.model_validate_json(json.dumps(raw))
        if snapshot.operation_id != operation_id:
            raise ValueError("Discovery recovery operation differs.")
        now = connection.scalar(
            text("SELECT floor(extract(epoch FROM clock_timestamp())*1000000)::bigint")
        )
        if type(now) is not int:
            raise ValueError("Discovery recovery clock is unavailable.")
        return review_discovery_recovery(snapshot, observed_at_us=now)


def recover_discovery_operation(
    connection: Connection,
    decision: DiscoveryRecoveryDecision,
    *,
    service_quiesced: bool,
) -> Literal["recorded", "already_recorded"]:
    """Recheck under database locks; do not commit or restore service here."""
    if service_quiesced is not True:
        raise ValueError("Discovery recovery requires service quiescence.")
    # Revalidate even if the caller used model_construct or an unchecked copy.
    validated = DiscoveryRecoveryDecision.model_validate_json(
        decision.model_dump_json()
    )
    with _access(connection):
        raw = connection.scalar(
            text("SELECT gmi.recover_discovery_operation(CAST(:d AS jsonb),:c)"),
            {
                "d": validated.model_dump_json(),
                "c": validated.review.snapshot.canonical_json,
            },
        )
        for outcome in ("recorded", "already_recorded"):
            if raw == {
                "outcome": outcome,
                "operation_id": str(validated.review.snapshot.operation_id),
            }:
                return outcome
        raise ValueError("Discovery recovery response is incompatible.")
