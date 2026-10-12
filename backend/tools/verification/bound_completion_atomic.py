"""Roll back the real fee command and bound daily update in one transaction."""

from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text

from tools.verification.bound_completion_cases import CALL


def verify(resources, wire):
    admin, runtime, *_ = resources
    operation = UUID(wire.completed["metadata"]["gml_operation_id"])

    def snapshot():
        with admin.connect() as c:
            return {
                table: c.execute(
                    text(
                        f"SELECT to_jsonb(t) FROM gmi.{table} t "
                        "ORDER BY to_jsonb(t)::text"
                    )
                )
                .scalars()
                .all()
                for table in (
                    "report_translation_attempts",
                    "research_cost_control",
                    "research_cost_owners",
                    "model_risk_control",
                    "model_risk_isolations",
                    "daily_product_attempts",
                    "daily_product_days",
                    "daily_product_events",
                )
            }

    with admin.connect() as c:
        item = c.execute(
            text(
                "SELECT t.owner_user_id,t.session_id,"
                "t.credential_digest,t.session_policy,"
                "t.report_id,t.binding,t.policy,a.attempt_id,a.state FROM "
                "gmi.report_translation_attempts t JOIN gmi.daily_product_operations o "
                "ON o.kind='translation' AND o.operation_id=t.attempt_id "
                "JOIN gmi.daily_product_attempts a "
                "ON a.owner_user_id=o.owner_user_id AND a.attempt_id=o.attempt_id "
                "WHERE t.attempt_id=:operation"
            ),
            {"operation": operation},
        ).one()
    owner, session, digest, policy, report, binding, cost_policy, attempt, state = item
    before = snapshot()
    with runtime.authenticated_engine.connect() as c:
        transaction = c.begin()
        c.execute(text("SET LOCAL statement_timeout='5s'"))
        c.execute(text("SET LOCAL lock_timeout='1s'"))
        c.execute(
            text(
                "SELECT set_config('app.current_user_id',:owner,true),"
                "set_config('app.password_session_id',:session,true),"
                "set_config('app.password_credential_digest',:digest,true),"
                "set_config('app.password_policy_version',:policy,true)"
            ),
            dict(
                owner=str(owner),
                session=str(session),
                digest=bytes(digest).hex(),
                policy=policy,
            ),
        )
        assert (
            c.scalar(
                text("SELECT gmi.lock_daily_product_execution(:owner)"),
                {"owner": owner},
            )
            is True
        )
        fee = c.scalar(
            text(
                "SELECT gmi.report_translation_version_command("
                ":owner,:report,:operation,'settle',NULL,"
                "CAST(:binding AS jsonb),CAST(:policy AS jsonb),20000,NULL,"
                ":language,NULL)"
            ),
            dict(
                owner=owner,
                report=report,
                operation=operation,
                language=binding["language"],
                binding=json.dumps(binding),
                policy=json.dumps(cost_policy),
            ),
        )
        assert fee["receipt"]["progress"] == "settled"
        revised = c.scalar(
            CALL,
            dict(
                owner=owner,
                attempt=attempt,
                request=state["request_sha256"],
                kind="translation",
                operation=operation,
                stage="translation",
                binding=None,
                amount=20000,
            ),
        )
        assert revised["stages"][0]["state"] == "settled"
        assert revised["stages"][0]["actual_units"] == 20000
        transaction.rollback()
    assert snapshot() == before
    print(json.dumps({"fee_and_daily_atomic_rollback": True}), flush=True)
