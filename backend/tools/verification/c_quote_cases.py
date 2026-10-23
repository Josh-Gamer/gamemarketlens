"""Priced C quotes against real policy controls, not durable admission proof."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.strategy_contract import fingerprint
from tests.unit.test_joint_game_evidence import manifest, scope
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.c_policy_cases import current_policy

QUOTE = text(
    "SELECT gmi.product_job_validate_quote("
    ":owner,:request,:hash,CAST(:command AS jsonb),CAST(:quote AS jsonb))"
)
TOGGLE = text(
    "SELECT gmi.configure_research_cost(policy,limit_units,max_active,"
    ":enabled,NULL,0,1,false) FROM gmi.research_cost_control WHERE singleton=1"
)


def snapshot(c):
    return c.execute(
        text(
            "SELECT (SELECT count(*) FROM gmi.product_jobs),"
            "(SELECT count(*) FROM gmi.daily_product_attempts),"
            "spent_units,held_units,active_count FROM gmi.research_cost_control"
        )
    ).one()


def verify(c):
    baseline = snapshot(c)
    savepoint = c.begin_nested()
    owner = c.scalar(
        text(
            "SELECT o.owner_user_id FROM gmi.research_cost_owners o "
            "JOIN gmi.private_research_members m USING(owner_user_id) "
            "WHERE o.eligible "
            "AND gmi.private_research_member(o.owner_user_id,m.trial_id) "
            "ORDER BY o.owner_user_id LIMIT 1"
        )
    )
    assert owner is not None
    cost = ResearchCostPolicy.model_validate(
        c.scalar(text("SELECT policy FROM gmi.research_cost_control WHERE singleton=1"))
    )
    assert cost.synthetic
    language = ResearchCostPolicy.model_validate(
        {
            **cost.model_dump(),
            "version": cost.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    c.execute(
        text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
        dict(p=language.model_dump_json()),
    )
    positives, negatives = 0, 0
    for version in (6, 7):
        c.execute(TOGGLE, dict(enabled=False))
        policy, _ = current_policy(ongoing=True, profiles=4, histories=1)
        data = policy.model_dump(mode="json")
        data["revision"] = c.scalar(
            text(
                "SELECT COALESCE(max(revision),0)+1 FROM gmi.uniform_research_policies"
            )
        )
        if version == 6:
            data.pop("news")
            data["version"] = "uniform-research-policy-v6"
        policy = type(policy).model_validate_json(json.dumps(data))
        assert c.scalar(
            text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
            dict(p=canonical(policy)),
        )
        c.execute(TOGGLE, dict(enabled=True))
        for lang in (None, "en", "zh-CN", "zh-TW"):
            now = c.scalar(text("SELECT clock_timestamp()"))
            identity = manifest(scope(("igdb", "steam_store"))).model_copy(
                update=dict(verified_at=now, expires_at=now + timedelta(hours=1))
            )
            command = StoredProductCommand(
                command=ReportJobCommand(
                    identity=identity,
                    report_language=lang,
                )
            )
            plan = AutomaticResearchPlan(
                version=f"automatic-research-plan-v{4 if version == 6 else 5}",
                policy=policy,
                owner_user_id=owner,
                attempt_id=uuid4(),
                request_sha256="a" * 64,
                selected_object_sha256=fingerprint(
                    identity.scope.research_object.model_dump(mode="json")
                ),
                created_at=now,
                model_plan=policy.model_plan(owner, now),
                root_cost=cost,
                translation_cost=language if lang else None,
            )
            quote = ProductJobQuote.automatic(plan)
            quote.require_command(command, now)
            parameters = dict(
                owner=owner,
                request=quote.request_id,
                hash=quote.request_sha256,
                command=command.model_dump_json(),
            )
            value = quote.model_dump(mode="json")
            actual = c.scalar(QUOTE, parameters | dict(quote=json.dumps(value)))
            assert actual == quote.risk_units == plan.reserved_usd_nano
            positives += 1
            changed = []
            for key, altered in (
                ("owner_user_id", str(uuid4())),
                ("request_id", str(uuid4())),
                ("request_sha256", "b" * 64),
                ("policy_sha256", "b" * 64),
                ("execution_seconds", quote.execution_seconds + 1),
                ("quoted_at", (now - timedelta(seconds=31)).isoformat()),
                ("version", "product-job-quote-v1"),
            ):
                changed.append(dict(value, **{key: altered}))
            for index in range(len(value["stages"])):
                altered = deepcopy(value)
                altered["stages"][index]["reserved_units"] += 1
                changed.append(altered)
            altered = deepcopy(value)
            altered["stages"][2:4] = []
            changed.append(altered)
            if version == 7:
                for key in ("version", "phase_inventory"):
                    altered = deepcopy(value)
                    del altered[key]
                    changed.append(altered)
                for key in ("seconds", "phase"):
                    altered = deepcopy(value)
                    altered["phase_inventory"]["phases"][0][key] = (
                        631 if key == "seconds" else "news"
                    )
                    changed.append(altered)
                altered = deepcopy(value)
                altered["phase_inventory"]["protected_headroom_seconds"] += 1
                changed.append(altered)
            else:
                changed.append(dict(value, version=None, phase_inventory=None))
            for altered in changed:
                try:
                    with c.begin_nested():
                        c.execute(QUOTE, parameters | dict(quote=json.dumps(altered)))
                except DBAPIError as error:
                    assert error.orig.sqlstate == "P0001"
                else:
                    raise AssertionError("Altered C/legacy quote accepted")
                negatives += 1
    assert snapshot(c) == baseline
    savepoint.rollback()
    assert snapshot(c) == baseline
    return [
        f"{positives} C/legacy quotes bind full risk and language/phase inventories",
        f"{negatives} changed quote bindings, clocks, stages and costs rejected",
        "quote checks create no tasks/attempts/spend/reserves; "
        "fixture controls rolled back",
    ]
