"""SC51 owner recovery on a real mixed-source worker; fictional providers only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.services.owned_product_source_phases import (
    OwnedProductSourcePhases,
    ProductSourcesReady,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from tools.verification.commercial_product_pipeline import save
from tools.verification.official_web_wait_pipeline import workflow as wait_workflow
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

RESUMABLE = text(
    "SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j "
    "WHERE owner_user_id=:o AND request_id=:a"
)
CONTEXT = text("SELECT current_setting('app.current_user_id',true)")
OWNER = text("SELECT set_config('app.current_user_id',:v,true)")


def inspect_boundary(admin, owner, request, foreign, output):
    params = dict(o=owner, a=request)
    checks = []
    with admin.connect() as c:
        transaction = c.begin()
        try:
            c.exec_driver_sql("SET LOCAL statement_timeout='5s'")
            c.exec_driver_sql("SET LOCAL lock_timeout='1s'")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            before = c.scalar(
                text(
                    "SELECT to_jsonb(j) FROM gmi.product_jobs j "
                    "WHERE owner_user_id=:o AND request_id=:a"
                ),
                params,
            )
            definition = c.scalar(
                text(
                    "SELECT pg_get_functiondef("
                    "'gmi.product_job_resumable(gmi.product_jobs)'::regprocedure)"
                )
            )
            for context in ("", str(foreign), str(owner)):
                c.scalar(OWNER, dict(v=context))
                resumable = c.scalar(RESUMABLE, params)
                assert resumable is True, "Saved news was not resumable."
                assert c.scalar(CONTEXT) == context
                checks.append(
                    "valid saved news restores "
                    + (
                        "empty"
                        if not context
                        else "owner"
                        if context == str(owner)
                        else "foreign"
                    )
                    + " caller"
                )
                # The historical reader itself remains private and owner-scoped.
                if context != str(owner):
                    with c.begin_nested() as denied:
                        try:
                            c.scalar(
                                text(
                                    "SELECT gmi.product_job_news_reference("
                                    "j,clock_timestamp()) FROM gmi.product_jobs j "
                                    "WHERE owner_user_id=:o AND request_id=:a"
                                ),
                                params,
                            )
                        except DBAPIError as error:
                            assert error.orig.sqlstate == "P0001"
                            assert "reference unavailable" in str(error.orig).lower()
                        else:
                            raise AssertionError("Foreign historical reader admitted.")
                        denied.rollback()
                    assert c.scalar(CONTEXT) == context
                assert (
                    c.scalar(
                        text(
                            "SELECT gmi.product_job_resumable(jsonb_populate_record("
                            "NULL::gmi.product_jobs,to_jsonb(j)||jsonb_build_object("
                            "'cancellation_requested_at',clock_timestamp()))) "
                            "FROM gmi.product_jobs j "
                            "WHERE owner_user_id=:o AND request_id=:a"
                        ),
                        params,
                    )
                    is False
                )
                assert c.scalar(CONTEXT) == context
            # Corrupt only a copied checkpoint, never the stored artifact. Its
            # outer byte hash is correct, so the sealed-reference check must fail
            # inside the owner scope and restore each caller on that error path.
            checkpoint = json.loads(
                bytes.fromhex(before["execution_checkpoint_content"][2:])
            )
            checkpoint["completed"][-1]["reference"]["content_sha256"] = "f" * 64
            payload = json.dumps(checkpoint).encode()
            corrupted = text(
                "SELECT gmi.product_job_resumable(jsonb_populate_record("
                "NULL::gmi.product_jobs,to_jsonb(j)||jsonb_build_object("
                "'execution_checkpoint_content',CAST(:b AS bytea),"
                "'execution_checkpoint_sha256',CAST(:h AS text)))) "
                "FROM gmi.product_jobs j "
                "WHERE owner_user_id=:o AND request_id=:a"
            )
            expired = text(
                "SELECT gmi.product_job_resumable(jsonb_populate_record("
                "NULL::gmi.product_jobs,to_jsonb(j)||jsonb_build_object("
                "'execution_deadline',clock_timestamp()-interval '1 second'))) "
                "FROM gmi.product_jobs j WHERE owner_user_id=:o AND request_id=:a"
            )
            for context in ("", str(foreign), str(owner)):
                c.scalar(OWNER, dict(v=context))
                with c.begin_nested() as invalid:
                    try:
                        c.scalar(
                            corrupted,
                            params
                            | dict(b=payload, h=hashlib.sha256(payload).hexdigest()),
                        )
                    except DBAPIError as error:
                        assert error.orig.sqlstate == "P0001"
                        assert (
                            "checkpoint news reference differs"
                            in str(error.orig).lower()
                        )
                    else:
                        raise AssertionError("Corrupt news reference admitted.")
                    invalid.rollback()
                assert c.scalar(CONTEXT) == context
                assert c.scalar(expired, params) is False
                assert c.scalar(CONTEXT) == context
            if checkpoint["completed"][-1]["reference"]["kind"] == "news_absence":
                # An actual timestamp change must still fail, after equivalent
                # UTC notation has been normalized. The saved row is rolled back.
                with c.begin_nested() as changed_time:
                    c.execute(
                        text(
                            "UPDATE gmi.news_collection_runs SET collection_receipts="
                            "jsonb_set(collection_receipts,'{0,updated_at}',"
                            "to_jsonb(gmi.news_binding_time("
                            "(collection_receipts#>>'{0,updated_at}')::timestamptz"
                            "+interval '1 second')),false) "
                            "WHERE owner_user_id=:o AND attempt_id=:a"
                        ),
                        params,
                    )
                    with c.begin_nested() as rejected_time:
                        try:
                            c.scalar(RESUMABLE, params)
                        except DBAPIError as error:
                            assert error.orig.sqlstate == "P0001"
                            assert "sealed custody" in str(error.orig).lower()
                        else:
                            raise AssertionError("Changed receipt time admitted.")
                        rejected_time.rollback()
                    changed_time.rollback()
                assert c.scalar(CONTEXT) == context
                assert c.scalar(RESUMABLE, params) is True
                checks.append("actual receipt timestamp change remains rejected")
            checks.extend(
                [
                    "corrupt sealed reference fails closed and restores every caller",
                    "expired copied job cannot resume or extend its deadline",
                ]
            )
            # Reproduce SC50 against the unchanged persisted input.
            old = replace_once(
                definition,
                "strategy_reference jsonb; news_reference jsonb;",
                "strategy_reference jsonb;",
            )
            old = replace_once(
                old,
                "                IF checkpoint_value#>>"
                "'{completed,-1,phase}'='news' THEN\n"
                "                    news_reference:="
                "gmi.product_job_news_reference(j,stamp);\n"
                "                END IF;\n",
                "",
            )
            old = replace_once(
                old,
                "checkpoint_value#>'{completed,-1,reference}'=news_reference",
                "checkpoint_value#>'{completed,-1,reference}'="
                "gmi.product_job_news_reference(j,stamp)",
            )
            with c.begin_nested() as historical:
                c.exec_driver_sql("RESET ROLE")
                c.execute(text(old))
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                c.scalar(OWNER, dict(v=""))
                with c.begin_nested() as failure:
                    try:
                        c.scalar(RESUMABLE, params)
                    except DBAPIError as error:
                        assert error.orig.sqlstate == "P0001"
                        assert "reference unavailable" in str(error.orig).lower()
                        checks.append(
                            "SC50 owner-context failure reproduced "
                            "on the same saved input"
                        )
                    else:
                        raise AssertionError("Predecessor defect was not reproduced.")
                    failure.rollback()
                c.scalar(OWNER, dict(v=str(owner)))
                assert c.scalar(RESUMABLE, params) is True
                historical.rollback()
            c.scalar(OWNER, dict(v=""))
            assert c.scalar(RESUMABLE, params) is True
            assert c.scalar(CONTEXT) == ""
            after = c.scalar(
                text(
                    "SELECT to_jsonb(j) FROM gmi.product_jobs j "
                    "WHERE owner_user_id=:o AND request_id=:a"
                ),
                params,
            )
            assert after == before
            checks.append(
                "probe rollback preserves exact job "
                "and leaves worker continuation intact"
            )
        finally:
            transaction.rollback()
    save(output, "saved-news-owner-cases.json", checks)


# Continue the normal worker after the rollback-only boundary probe.
def workflow(resources, output):
    admin, _runtime, *_rest, owners = resources
    original = OwnedProductSourcePhases.execute
    observed = []

    async def inspect(self, claim, product, **kwargs):
        result = await original(self, claim, product, **kwargs)
        if isinstance(result, ProductSourcesReady):
            assert result.progress.checkpoint.completed[-1].phase == "news"
            inspect_boundary(
                admin,
                claim.context.owner_user_id,
                claim.context.attempt_id,
                owners[0],
                output,
            )
            observed.append(str(claim.context.attempt_id))
        return result

    with patch.object(OwnedProductSourcePhases, "execute", inspect):
        wait_workflow(resources, output, wait_verification=True, news_recovery=True)
    assert len(observed) == 1
    save(
        output,
        "recovery-workflow-result.json",
        dict(
            passed=True,
            schema="gml-security-v51-news-recovery",
            genuine_saved_mixed_news=True,
            predecessor_reproduced=True,
            empty_foreign_owner_contexts=True,
            original_guards_preserved=True,
            complete_worker_save_reopen_counts_fees_isolation=True,
            injected_timeout="separate proof required",
            live_calls=0,
            production_changes=0,
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, root)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        workflow(resources, args.output)


if __name__ == "__main__":
    main()
