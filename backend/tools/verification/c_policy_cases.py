"""C SQL/Python policy and time parity on isolated current-cost SC42 fixtures."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tests.unit.test_automatic_news_planning import news_policy


def current_policy(*, ongoing, profiles, histories):
    now = datetime.now(UTC)
    value = news_policy(
        ongoing=ongoing, version="uniform-research-policy-v7"
    ).model_dump(mode="json")
    value["starts_at"] = (now - timedelta(minutes=1)).isoformat()
    end = (now + timedelta(hours=2)).isoformat()
    retained = (now + timedelta(days=1)).isoformat()
    value["expires_at"] = None if ongoing else end
    for grant in value["source_grants"]:
        grant["expires_at"] = None if ongoing else end
    for key in ("profile_permission", "history_permission"):
        value[key]["expires_at"] = None if ongoing else end
        value[key]["retention_until"] = None if ongoing else retained
    value["news"]["permission"]["expires_at"] = None if ongoing else end
    value["news"]["permission"]["retention_until"] = None if ongoing else retained
    value["news"]["maximum_subjects"] = max(1, profiles)
    value["maximum_comparisons"] = max(0, profiles - 1)
    if not profiles:
        value["profile_permission"] = None
    if not histories:
        value["history_permission"] = None
    if not profiles and not histories:
        value["source_charge"] = None
    return UniformResearchPolicy.model_validate_json(json.dumps(value)), now


def reject(c, statement, value):
    try:
        with c.begin_nested():
            c.execute(statement, dict(value=json.dumps(value)))
    except DBAPIError as error:
        # Invalid JSON shapes may fail casts/operators before the explicit guard.
        # All must reject atomically, not return a usable policy/budget.
        assert error.orig.sqlstate in {"P0001", "22023", "22P02", "22007"}
    else:
        raise AssertionError("Invalid C policy or budget accepted")


def verify(c):
    policy_sql = text(
        "SELECT gmi.validate_uniform_research_policy(CAST(:value AS jsonb))"
    )
    time_sql = text("SELECT gmi.automatic_product_seconds(CAST(:value AS jsonb))")
    plan_sql = text(
        "SELECT gmi.automatic_strategy_plan(:owner,CAST(:value AS jsonb),:created)"
    )
    valid_policies = 0
    for ongoing in (False, True):
        for profiles, histories in ((0, 0), (1, 0), (4, 1), (6, 1)):
            policy, now = current_policy(
                ongoing=ongoing, profiles=profiles, histories=histories
            )
            c.execute(policy_sql, dict(value=policy.model_dump_json()))
            actual = c.scalar(
                plan_sql,
                dict(owner=UUID(int=1), value=policy.model_dump_json(), created=now),
            )
            assert actual == policy.model_plan(UUID(int=1), now).model_dump(mode="json")
            valid_policies += 1
            # Existing A/B paths must retain their own version and exact clock.
            legacy = policy.model_dump(mode="json")
            del legacy["news"]
            for version in (3, 5, 6) if ongoing else (1, 5, 6):
                legacy["version"] = f"uniform-research-policy-v{version}"
                old = UniformResearchPolicy.model_validate_json(json.dumps(legacy))
                c.execute(policy_sql, dict(value=old.model_dump_json()))
                actual = c.scalar(
                    plan_sql,
                    dict(owner=UUID(int=1), value=old.model_dump_json(), created=now),
                )
                assert actual == old.model_plan(UUID(int=1), now).model_dump(
                    mode="json"
                )
                valid_policies += 1

    base, now = current_policy(ongoing=False, profiles=4, histories=1)
    original = base.model_dump(mode="json")
    bad = []
    for path, replacement in (
        (("news",), None),
        (("news", "permission"), None),
        (("news", "permission", "storage"), False),
        (("news", "permission", "model_text"), False),
        (("news", "permission", "model_metrics"), True),
        (("news", "permission", "display"), "true"),
        (("news", "permission", "synthetic"), False),
        (("news", "permission", "expires_at"), None),
        (("news", "permission", "expires_at"), original["starts_at"]),
        (("news", "permission", "expires_at"), (now + timedelta(days=2)).isoformat()),
        (("news", "permission", "retention_until"), original["expires_at"]),
        (("news", "source_charge"), "assumed-free"),
        (("news", "feed_names"), []),
        (("news", "feed_names"), ["same", "same"]),
        (("news", "feed_names"), ["\t\n"]),
        (("news", "feed_names"), [1]),
        (("news", "feed_names"), ["a" * 161]),
        (("news", "maximum_subjects"), 5),
        (("news", "maximum_subjects"), "4"),
        (("news", "maximum_items"), 3),
        (("news", "maximum_items"), 21),
        (("news", "lookback_days"), 366),
        (("news", "cost"), None),
        (("news", "cost", "translation_output"), 512),
        (("news", "cost", "model"), "unapproved-model"),
        (("news", "cost", "input_rate"), 0),
        (("version",), "uniform-research-policy-v6"),
    ):
        value = deepcopy(original)
        target = value
        for part in path[:-1]:
            target = target[part]
        target[path[-1]] = replacement
        bad.append(value)
    for path in (("news",), ("news", "cost"), ("news", "permission", "expires_at")):
        value = deepcopy(original)
        target = value
        for part in path[:-1]:
            target = target[part]
        del target[path[-1]]
        bad.append(value)
    for value in bad:
        try:
            UniformResearchPolicy.model_validate_json(json.dumps(value))
        except ValidationError:
            pass
        else:
            raise AssertionError("Negative policy fixture unexpectedly valid")
        reject(c, policy_sql, value)

    comparisons = 0
    for profiles in range(7):
        for histories in range(2):
            for version in (1, 3, 4):
                counts = range(1, max(1, profiles) + 1) if version == 4 else (None,)
                for news_subjects in counts:
                    budget = AutomaticProductBudget(
                        version=f"automatic-product-v{version}",
                        policy_revision=1,
                        plan_sha256="a" * 64,
                        profiles=profiles,
                        histories=histories,
                        news_subjects=news_subjects,
                    )
                    actual = c.scalar(time_sql, dict(value=budget.model_dump_json()))
                    assert actual == budget.lease_seconds("report")
                    comparisons += 1
    budget = AutomaticProductBudget(
        version="automatic-product-v4",
        policy_revision=1,
        plan_sha256="a" * 64,
        profiles=4,
        histories=1,
        news_subjects=4,
    ).model_dump(mode="json")
    assert c.scalar(time_sql, dict(value=json.dumps(budget))) == 3602
    invalid = [
        dict(budget, **changes)
        for changes in (
            {"news_subjects": 0},
            {"news_subjects": 5},
            {"news_subjects": "4"},
            {"news_subjects": None},
            {"profiles": 7},
            {"histories": 2},
            {"policy_revision": 0},
            {"plan_sha256": "invalid"},
            {"version": "automatic-product-v3"},
            {"version": "automatic-product-v2"},
            {"extra": 1},
        )
    ]
    invalid.append({key: val for key, val in budget.items() if key != "news_subjects"})
    for value in invalid:
        reject(c, time_sql, value)
    return [
        f"{valid_policies} C/legacy policy and exact derived-plan comparisons",
        f"{len(bad)} malformed news/source/cost policies rejected by SQL and Python",
        f"{comparisons} SQL/Python budget comparisons; 3602-second C bound retained",
        f"{len(invalid)} malformed/unsupported budgets rejected",
    ]
