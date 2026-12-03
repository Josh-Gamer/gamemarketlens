"""Verify the single delivery against an isolated PostgreSQL fixture's closed ledger."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from sqlalchemy import text

from game_market_intel.research_reports.quality_pair import (
    valley_review_manifest as study,
)
from game_market_intel.storage.postgresql import valley_redelivery_upgrade as schema
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

OPEN = "open_valley_redelivery"
READ = "read_valley_redelivery"
STOP = "stop_valley_redelivery"


def verify(admin, owner, foreign, bind, control, denied):
    """Exercise the real controls using synthetic sessions and receipts."""
    database = admin.url.database or ""
    suffix = database.removeprefix("gmi_g16w_")
    if (
        admin.url.host != "127.0.0.1"
        or database != "gmi_g16w_" + suffix
        or len(suffix) != 12
        or any(char not in "0123456789abcdef" for char in suffix)
        or admin.url.username != "gmi_g16w_admin_" + suffix
    ):
        raise ValueError("The probe requires its task-owned local PostgreSQL cluster.")
    digest = study.REDELIVERY_EDITION
    original = control("read_valley_review")
    assert len(original["cases"]) == 6
    assert all(row["stopped_at"] for row in original["cases"])
    assert original["reading_claims"]["valley_pdf/baseline/zh-CN"] == digest
    assert original["lineage"] != schema.CLOSED_LINEAGE

    def permit(action, edition=digest, user=owner, *, commit=True):
        with bind(user) as (session, ledger):
            result = ledger.valley_read_access("valley_redelivery_" + action, edition)
            if commit and action != "check":
                session.commit()
            return result.allowed

    denied(lambda: control(OPEN, digest))
    # The synthetic model receipts have different hashes. Only substitute the
    # fixture's independently read lineage after observing the expected denial.
    with admin.begin() as connection:
        sql = connection.exec_driver_sql
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        for signature in (schema.CLAIM, schema.CONTROL):
            definition = body(connection, signature)
            assert definition.count(schema.CLOSED_LINEAGE) == 1
            sql(
                definition.replace(schema.CLOSED_LINEAGE, original["lineage"]),
                execution_options={"no_parameters": True},
            )
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")

    assert control(READ)["opened_at"] is None
    denied(lambda: control(OPEN, digest, foreign))
    denied(lambda: control(OPEN, "0" * 64))
    denied(lambda: permit("check"))
    # Missing original PDF claim rejects admission even if paid lineage matches.
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.paired_followup_cases SET reading_claims=reading_claims"
                "-'valley_pdf/baseline/zh-CN' WHERE ordinal=99 AND owner_id=:owner"
            ),
            {"owner": owner},
        )
    try:
        denied(lambda: control(OPEN, digest))
    finally:
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.paired_followup_cases SET reading_claims=reading_claims"
                    "||jsonb_build_object('valley_pdf/baseline/zh-CN',"
                    "CAST(:digest AS text))"
                    " WHERE ordinal=99 AND owner_id=:owner"
                ),
                {"owner": owner, "digest": digest},
            )

    opened = control(OPEN, digest)
    assert control(READ) == opened
    assert opened["edition_sha256"] == digest
    assert opened["web_at"] is opened["pdf_at"] is opened["stopped_at"] is None
    assert (
        datetime.fromisoformat(opened["deadline"])
        - datetime.fromisoformat(opened["opened_at"])
    ) == timedelta(minutes=30)
    denied(lambda: control(OPEN, digest))
    denied(lambda: permit("check", user=foreign))
    denied(lambda: permit("check", "0" * 64))
    with bind(owner) as (session, ledger):
        session.execute(text("SELECT set_config('app.password_session_id','',true)"))
        denied(lambda: ledger.valley_read_access("valley_redelivery_check", digest))

    def change_policy(enabled):
        with admin.begin() as connection:
            connection.execute(
                text("UPDATE gmi.uniform_research_control SET enabled=:value"),
                {"value": enabled},
            )

    change_policy(False)
    try:
        denied(lambda: permit("check"))
        denied(lambda: permit("web"))
    finally:
        change_policy(True)

    # Expired access is tested without wall-clock sleeps or changing a real clock.
    with admin.begin() as connection:
        row = connection.execute(
            text(
                "SELECT stopped_at,redelivery_opened_at FROM gmi.paired_followup_cases"
                " WHERE ordinal=99 AND owner_id=:owner"
            ),
            {"owner": owner},
        ).one()
        connection.execute(
            text(
                "UPDATE gmi.paired_followup_cases"
                " SET stopped_at=stopped_at-interval '1 hour',"
                " redelivery_opened_at=redelivery_opened_at-interval '1 hour'"
                " WHERE ordinal=99 AND owner_id=:owner"
            ),
            {"owner": owner},
        )
    try:
        denied(lambda: permit("check"))
        denied(lambda: permit("web"))
    finally:
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.paired_followup_cases SET stopped_at=:closed,"
                    " redelivery_opened_at=:opened WHERE ordinal=99 AND owner_id=:owner"
                ),
                {"owner": owner, "closed": row[0], "opened": row[1]},
            )

    assert permit("check") and permit("check")
    assert not permit("pdf")
    assert permit("web", commit=False)  # A rolled back claim consumes nothing.
    assert control(READ) == opened
    for action in ("web", "pdf"):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: permit(action), range(2)))
        assert sorted(results) == [False, True]
        assert not permit(action)
        assert permit("check")
        independent = control(READ)
        assert independent[action + "_at"] is not None
        if action == "web":
            assert independent["pdf_at"] is None
    stopped = control(STOP)
    assert stopped["web_at"] and stopped["pdf_at"] and stopped["stopped_at"]
    assert control(READ) == control(STOP) == stopped
    denied(lambda: control(OPEN, digest))
    for action in ("check", "web", "pdf"):
        denied(lambda: permit(action))
    assert control("read_valley_review") == original
    return {
        "minutes": 30,
        "owner_and_original_claim_checked": True,
        "paid_lineage_checked": True,
        "missing_session_wrong_owner_wrong_edition_denied": True,
        "withdrawn_policy_expired_and_stopped_denied": True,
        "rollback_consumes_nothing": True,
        "web_and_pdf_accepted_once_each": True,
        "read_only_operator_and_nonconsuming_session_checks": True,
        "original_six_cases_claims_days_account_shared_unchanged": True,
    }
