"""Final four-subject C plan through authenticated normal flow; simulated IO only."""

import argparse
import json
import os
from functools import partial
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from tools.verification import commercial_product_pipeline as pipeline
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.event_full_plan_fixture import SUBJECT_IDS, FourSubjectSources
from tools.verification.event_product_pipeline_fixture import activate_events
from tools.verification.event_status_read_recovery import StatusReadRecovery
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def readback(resources, output, *, continuing_web=False):
    admin, _runtime, *_rest, owners = resources
    result = json.loads((output / "normal-result.json").read_text("utf-8"))
    identity = result["task"]["request_id"]
    with admin.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        content, digest = connection.execute(
            text(
                "SELECT content,sha256 FROM gmi.automatic_research_plans "
                "WHERE owner_user_id=:owner AND attempt_id=:request"
            ),
            dict(owner=owners[1], request=identity),
        ).one()
    raw = bytes(content)
    assert sha256(raw).hexdigest() == digest
    plan = AutomaticResearchPlan.model_validate_json(raw)
    assert str(plan.attempt_id) == identity and plan.owner_user_id == owners[1]
    assert plan.version == "automatic-research-plan-v7"
    assert plan.policy.version == "uniform-research-policy-v9"
    assert plan.policy.audience == "all_admitted" and plan.policy.expires_at is None
    assert plan.policy.maximum_profiles == 4 and plan.policy.maximum_histories == 1
    assert plan.policy.news.maximum_subjects == 4
    assert plan.policy.news.maximum_items == 20
    assert plan.policy.gamalytic.maximum_details == 4
    assert plan.policy.gamalytic.detail_contract == "gamalytic-detail-v2"
    assert plan.policy.language_profile == "igdb-language-profile-request-v2"
    assert plan.model_calls == 7 and plan.reserved_usd_nano == 1_698_620_000
    assert plan.deadline_seconds == 4412
    if continuing_web:
        from game_market_intel.research_reports.official_web_allowance import (
            ContinuingWebAllowancePolicy,
            parse_allowance,
        )
        from game_market_intel.storage.postgresql import (
            continuing_web_allowance_catalog as continuing,
        )

        with admin.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            continuing.admit_continuing_web_catalog(connection)
            assert (
                connection.scalar(
                    text("SELECT version_num FROM public.gmi_alembic_version")
                )
                == continuing.REVISION
            )
            allowance_content, allowance_digest = connection.execute(
                text(
                    "SELECT content,policy_sha256 "
                    "FROM gmi.official_web_allowance_policies"
                )
            ).one()
        allowance = parse_allowance(bytes(allowance_content))
        assert isinstance(allowance, ContinuingWebAllowancePolicy)
        assert allowance.sha256 == allowance_digest
        assert (
            plan.policy.official_web.search_quote.allowance_sha256 == allowance_digest
        )
        assert (
            plan.policy.official_web.extract_quote.allowance_sha256 == allowance_digest
        )
    fixture = FourSubjectSources.last
    assert fixture is not None
    assert sorted(fixture.profile_requests) == list(SUBJECT_IDS)
    assert fixture.history_requests == ["/games/history/v2"]
    apps = [fixture.itad.app_id + index for index in range(4)]
    assert [app for mode, app in fixture.news_calls] == apps
    assert [app for mode, app in fixture.commercial_calls] == apps
    saved = json.loads((output / "mixed-independent.json").read_text("utf-8"))
    assert saved["passed"] is True
    artifact = saved["saved"][0]["content"]["artifact"]
    records = artifact["records"]
    assert len(records) == 7
    assert {
        row["request"]["subject_id"]
        if row["request"]["version"] == "steam-news-request-v1"
        else row["request"]["search"]["scope"]["subject_id"]
        for row in records
    } == {
        "subject-0",
        "igdb-1951",
        "igdb-1952",
        "igdb-1953",
    }
    assert len(artifact["draft"]["events"]) == 7
    commercial = json.loads((output / "normal-commercial.json").read_text("utf-8"))
    subjects = [
        subject
        for slot in commercial["data"]["commercial"]["phases"]
        for subject in slot["material"]["subjects"]
    ]
    assert len(subjects) == 4
    assert all(subject["state"] == "available" for subject in subjects)
    assert all(
        subject["countries"]["outcome"]["state"] == "available" for subject in subjects
    )
    usage = json.loads((output / "assessed-ledger-independent.json").read_text("utf-8"))
    assert usage["passed"] and usage["usage"]["paid_attempts"] == 1
    assert usage["usage"]["successful_reports"] == 1
    assert usage["usage"]["held_units"] == 0
    pipeline.save(
        output,
        "full-plan-readback.json",
        dict(
            passed=True,
            continuing_web=continuing_web,
            request_id=identity,
            policy=plan.policy.model_dump(mode="json"),
            plan_sha256=digest,
            profiles=fixture.profile_requests,
            news_apps=apps,
            commercial_apps=apps,
            history_calls=1,
            model_calls=7,
            reserved_usd_nano=plan.reserved_usd_nano,
            deadline_seconds=plan.deadline_seconds,
            saved_records=len(records),
            saved_events=7,
            normal_attempts=1,
            full_success=1,
            actual_model_quality=False,
            live_supplier_acceptance=False,
            live_calls=0,
            production_changes=0,
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--continuing-web", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, backend)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
        StatusReadRecovery(
            resources[0], resources[-1][1], args.output, NewsWire, inject_conflict=False
        ).running() as status,
        patch(
            "tools.verification.event_product_accounting_fixture.AccountedEventSources",
            FourSubjectSources,
        ),
        patch(
            "tools.verification.event_product_pipeline_fixture.activate_events",
            partial(activate_events, expanded_input=True, full_scope=True),
        ),
    ):
        attest_offline_cli_guards()
        pipeline.verify(
            resources,
            args.output,
            ["normal"],
            official_web=True,
            verified_web_receipts=True,
            assessed_web_budget=True,
            status_reader=status.read,
            expected_subjects=4,
            continuing_web=args.continuing_web,
        )
        status.verify()
        readback(resources, args.output, continuing_web=args.continuing_web)


if __name__ == "__main__":
    main()
