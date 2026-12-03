"""Exercise SC100 using isolated PostgreSQL roles, synthetic reports and receipts."""

# Keep the fixture SQL readable alongside its scope and state predicates.
# ruff: noqa: E501

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.storage.postgresql import valley_pdf_delivery_upgrade as schema
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def verify(admin, owner, foreign, bind, second_session, control, denied):
    """Verify original evidence, one binding, content integrity and conservation."""
    db = admin.url.database or ""
    suffix = db.removeprefix("gmi_g16w_")
    if (
        admin.url.host != "127.0.0.1"
        or db != "gmi_g16w_" + suffix
        or len(suffix) != 12
        or any(char not in "0123456789abcdef" for char in suffix)
        or admin.url.username != "gmi_g16w_admin_" + suffix
    ):
        raise ValueError("A task-owned local PostgreSQL fixture is required.")

    edition = schema.study.REDELIVERY_EDITION
    read = "read_valley_pdf_delivery"
    start = "open_valley_pdf_delivery"
    stop = "stop_valley_pdf_delivery"
    ticket, other = str(uuid4()), str(uuid4())
    content = "5" * 64
    size = 16_777_216
    original = control("read_valley_review")
    cases = original["cases"]
    claims = {k: v for k, v in original["reading_claims"].items() if k in schema.CLAIMS}
    charges = {
        str(row["ordinal"]): row["actual_units"] for row in cases if row["settled_at"]
    }
    assert set(claims) == set(schema.CLAIMS) and set(charges) == set(schema.CHARGES)
    assert original["lineage"] != schema.history.CLOSED_LINEAGE
    denied(lambda: control(start, edition))

    # Only fixture-specific identifiers and recorded charges differ. Exercise
    # the unchanged guards with the seed's independently read values.
    with admin.begin() as connection:
        sql = connection.exec_driver_sql
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        for signature in (schema.CLAIM, schema.CONTROL):
            definition = body(connection, signature)
            for old, new, count in (
                (schema.history.CLOSED_LINEAGE, original["lineage"], 2),
                (
                    json.dumps(schema.CLAIMS, sort_keys=True),
                    json.dumps(claims, sort_keys=True),
                    1,
                ),
                (
                    json.dumps(schema.CHARGES, sort_keys=True),
                    json.dumps(charges, sort_keys=True),
                    1,
                ),
            ):
                assert old != new and definition.count(old) == count
                definition = definition.replace(old, new)
            sql(definition, execution_options={"no_parameters": True})
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")

    def permit(action, key=ticket, who=owner, *, commit=True, **kwargs):
        with bind(who) as (session, ledger):
            result = ledger.valley_pdf_delivery(action, key, **kwargs)
            if commit and action != "check":
                session.commit()
            return result.allowed

    def finish(key=ticket, sha=content, length=size, **options):
        return permit("finalize", key, file_sha256=sha, size=length, **options)

    denied(lambda: control(start, edition))
    control("open_valley_redelivery", edition)
    denied(lambda: control(start, edition))
    with bind(owner) as (session, ledger):
        assert ledger.valley_read_access("valley_redelivery_web", edition).allowed
        session.commit()
    denied(lambda: control(start, edition))
    predecessor = control("stop_valley_redelivery")
    assert (
        predecessor["web_at"]
        and predecessor["stopped_at"]
        and predecessor["pdf_at"] is None
    )

    untouched = control(read)
    assert untouched["edition_sha256"] == edition
    assert all(v is None for k, v in untouched.items() if k != "edition_sha256")
    denied(lambda: control(start, edition, foreign))
    denied(lambda: control(start, "0" * 64))
    denied(lambda: permit("check"))

    # Exercise the exact six-claim guard independently of the baseline's own claim.
    key = "valley_pdf/candidate/en"
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.paired_followup_cases SET reading_claims=reading_claims-:key WHERE ordinal=99 AND owner_id=:o"
            ),
            {"key": key, "o": owner},
        )
    try:
        denied(lambda: control(start, edition))
    finally:
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.paired_followup_cases SET reading_claims=reading_claims||CAST(:kv AS jsonb) WHERE ordinal=99 AND owner_id=:o"
                ),
                {"kv": json.dumps({key: claims[key]}), "o": owner},
            )

    opened = control(start, edition)
    assert control(read) == opened
    assert datetime.fromisoformat(opened["deadline"]) - datetime.fromisoformat(
        opened["opened_at"]
    ) == timedelta(minutes=30)
    denied(lambda: control(start, edition))
    denied(lambda: permit("check", who=foreign))
    with bind(owner) as (session, ledger):
        session.execute(text("SELECT set_config('app.password_session_id','',true)"))
        denied(lambda: ledger.valley_pdf_delivery("check", ticket))
    with bind(owner) as (session, _):
        denied(
            lambda: session.execute(
                text(
                    "UPDATE gmi.paired_followup_cases SET pdf_delivery_audit=NULL WHERE ordinal=99"
                )
            )
        )
    with bind(owner) as (session, ledger):
        denied(
            lambda: ledger._invoke(
                schema.study.NODES[-1], "0" * 64, schema.PREFIX + "claim", uuid4()
            )
        )
    assert permit("check") and not finish()
    with second_session() as ledger:
        assert ledger.valley_pdf_delivery("check", ticket).allowed
    assert permit("claim", commit=False) and control(read) == opened
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: permit("claim"), range(2))) == [False, True]
    claimed = control(read)
    assert (
        claimed["binding_sha256"]
        and claimed["claimed_at"]
        and not claimed["finalized_at"]
    )
    assert not permit("claim") and permit("check")
    with second_session() as ledger:
        assert not ledger.valley_pdf_delivery("check", ticket).allowed
        assert not ledger.valley_pdf_delivery("claim", ticket).allowed
    assert (
        not permit("check", other) and not permit("claim", other) and not finish(other)
    )
    assert finish(sha="6" * 64, commit=False)
    assert control(read) == claimed

    def fixture_audit(extra):
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.paired_followup_cases SET "
                    "pdf_delivery_audit=pdf_delivery_audit||CAST(:extra AS jsonb) "
                    "WHERE ordinal=99 AND owner_id=:owner"
                ),
                {"owner": owner, "extra": json.dumps(extra)},
            )

    denied(lambda: fixture_audit({"unknown": True}))
    denied(lambda: fixture_audit({"binding_sha256": int("1" * 64)}))
    denied(lambda: fixture_audit({"stopped_at": "infinity"}))
    assert control(read) == claimed

    def policy(value):
        with admin.begin() as connection:
            connection.execute(
                text("UPDATE gmi.uniform_research_control SET enabled=:value"),
                {"value": value},
            )

    policy(False)
    try:
        denied(lambda: permit("check"))
        denied(finish)
    finally:
        policy(True)
    assert control(read) == claimed
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: finish(), range(2))) == [True, True]
    finalized = control(read)
    assert finalized["content_sha256"] == content and finalized["byte_length"] == size
    assert (
        finalized["finalized_at"] and claimed["claimed_at"] == finalized["claimed_at"]
    )
    assert finish() and not finish(sha="6" * 64) and not finish(length=size - 1)
    assert control(read) == finalized and permit("check")
    assert predecessor == control("read_valley_redelivery") and original == control(
        "read_valley_review"
    )

    # Move all relevant timestamps together only in this synthetic ledger. The
    # original six receipt identities, balances and filled/empty cases stay fixed.
    with admin.begin() as connection:
        connection.execute(
            text("""UPDATE gmi.paired_followup_cases SET
            stopped_at=stopped_at-interval '1 hour',redelivery_opened_at=redelivery_opened_at-interval '1 hour',
            redelivery_web_at=redelivery_web_at-interval '1 hour',redelivery_stopped_at=redelivery_stopped_at-interval '1 hour',
            pdf_delivery_audit=pdf_delivery_audit||jsonb_build_object(
                'opened_at',(pdf_delivery_audit->>'opened_at')::timestamptz-interval '1 hour',
                'claimed_at',(pdf_delivery_audit->>'claimed_at')::timestamptz-interval '1 hour',
                'finalized_at',(pdf_delivery_audit->>'finalized_at')::timestamptz-interval '1 hour')
            WHERE ordinal=99 AND owner_id=:o"""),
            {"o": owner},
        )
    try:
        denied(lambda: permit("check"))
        denied(lambda: permit("claim"))
        denied(finish)
    finally:
        with admin.begin() as connection:
            connection.execute(
                text("""UPDATE gmi.paired_followup_cases SET
                stopped_at=stopped_at+interval '1 hour',redelivery_opened_at=redelivery_opened_at+interval '1 hour',
                redelivery_web_at=redelivery_web_at+interval '1 hour',redelivery_stopped_at=redelivery_stopped_at+interval '1 hour',
                pdf_delivery_audit=pdf_delivery_audit||jsonb_build_object(
                    'opened_at',(pdf_delivery_audit->>'opened_at')::timestamptz+interval '1 hour',
                    'claimed_at',(pdf_delivery_audit->>'claimed_at')::timestamptz+interval '1 hour',
                    'finalized_at',(pdf_delivery_audit->>'finalized_at')::timestamptz+interval '1 hour')
                WHERE ordinal=99 AND owner_id=:o"""),
                {"o": owner},
            )
    assert control(read) == finalized
    stopped = control(stop)
    assert stopped["stopped_at"] and control(read) == control(stop) == stopped
    denied(lambda: permit("check"))
    denied(lambda: permit("claim"))
    denied(finish)
    denied(lambda: control(start, edition))
    assert predecessor == control("read_valley_redelivery") and original == control(
        "read_valley_review"
    )
    return {
        "original_pdf_claims": len(claims),
        "original_paid_cases": len(charges),
        "old_claims_fees_and_window_unchanged": True,
        "separate_readback_at_open_claim_finalize_and_stop": True,
        "concurrent_claims_accepted": 1,
        "claim_rollback_does_not_consume": True,
        "finalize_replay_has_same_stamp_size_and_hash": True,
        "missing_session_other_owner_other_request_wrong_edition_refused": True,
        "another_valid_owner_session_cannot_redeem_same_id": True,
        "expiry_revocation_and_stop_refused": True,
        "direct_runtime_update_refused": True,
    }
