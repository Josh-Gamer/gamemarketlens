"""Native checks of inactive C collection gates, not dispatch/publication proof."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_news_identity import IgdbNewsIdentityAdapter
from game_market_intel.storage.postgresql.news_competition_rules import (
    profile_query_suffix,
)
from tests.unit.test_automatic_news_inputs import document


def verify(c):
    captured = AutomaticNewsInput.capture(document())
    assert captured.bundle is not None and captured.collection is not None
    bundle = captured.bundle.model_dump(mode="json")
    plan = captured.collection.plan.model_dump(mode="json")
    query = text(
        "SELECT gmi.validate_competition_news_identities("
        "CAST(:plan AS jsonb),CAST(:document AS jsonb))"
    )

    def validate(p, d):
        c.execute(query, dict(plan=json.dumps(p), document=json.dumps(d)))

    validate(plan, bundle)
    empty = dict(bundle, discovery=None, profiles=[], decisions=[], news_identities=[])
    validate(plan, empty)
    for version in (2, 3, 5, 6):
        old_plan = dict(plan, version=f"strategic-competition-plan-v{version}")
        old_bundle = dict(bundle, schema_version="strategy_evidence_v2")
        del old_bundle["news_identities"]
        validate(old_plan, old_bundle)

    cases = []
    for name in (
        "missing",
        "null",
        "duplicate",
        "foreign-profile",
        "profile-hash",
        "content-version",
        "unknown-field",
        "edge-parent",
        "edge-locator",
        "duplicate-edge",
        "missing-field-state",
        "unreturned-edges",
        "steam-leading-zero",
        "steam-overflow",
        "provider-extra",
        "legacy-plan",
        "legacy-bundle",
    ):
        p, d = deepcopy(plan), deepcopy(bundle)
        row = d["news_identities"][1]
        edge = row["content"]["external_games"][0]
        if name == "missing":
            del d["news_identities"]
        elif name == "null":
            d["news_identities"] = None
        elif name == "duplicate":
            d["news_identities"].append(deepcopy(row))
        elif name == "foreign-profile":
            row["profile"] = d["news_identities"][2]["profile"]
        elif name == "profile-hash":
            row["content"]["profile_sha256"] = "0" * 64
        elif name == "content-version":
            row["content"]["version"] = "unknown"
        elif name == "unknown-field":
            row["unverified"] = True
        elif name == "edge-parent":
            edge["game"] += 1
        elif name == "edge-locator":
            edge["locator"] = "/external_games/1"
        elif name == "duplicate-edge":
            row["content"]["external_games"].append(deepcopy(edge))
        elif name == "missing-field-state":
            del row["content"]["field_state"]
        elif name == "unreturned-edges":
            row["content"]["field_state"] = "not_returned"
        elif name == "steam-leading-zero":
            edge["uid"] = "01"
        elif name == "steam-overflow":
            edge["uid"] = "4294967296"
        elif name == "provider-extra":
            edge["external_game_source"]["unverified"] = True
        elif name == "legacy-plan":
            p["version"] = "strategic-competition-plan-v6"
        else:
            d["schema_version"] = "strategy_evidence_v2"
        try:
            with c.begin_nested():
                validate(p, d)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001", name
        else:
            raise AssertionError("Invalid identity accepted: " + name)
        cases.append(name)

    # Evaluate the actual code-owned expression embedded in the candidate owner.
    suffix = profile_query_suffix()
    for version in (2, 3, 5, 6, 7):
        for number in (1, 2147483647):
            actual = c.scalar(
                text(
                    "SELECT 'where id = '||CAST(:number AS text)||"
                    + suffix
                    + " FROM (SELECT CAST(:plan AS jsonb) AS plan) AS input"
                ),
                dict(
                    number=number,
                    plan=json.dumps(
                        dict(plan, version=f"strategic-competition-plan-v{version}")
                    ),
                ),
            )
            adapter = (
                IgdbNewsIdentityAdapter()
                if version == 7
                else IgdbCompetitiveProfileAdapter()
            )
            assert actual == adapter.build_query(number)

    # Current source expiry remains real; a test fixture's old date is rejected.
    plan_query = text("SELECT gmi.validate_competition_plan(CAST(:plan AS jsonb))")
    try:
        with c.begin_nested():
            c.execute(plan_query, dict(plan=json.dumps(plan)))
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
    else:
        raise AssertionError("Expired source grant accepted")
    future = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    custody = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    uses = plan["profiles"] + [row["use"] for row in plan["histories"]]
    for use in uses:
        use["expires_at"] = future
        use["retention_until"] = custody
    plan["model_plan"]["expires_at"] = future
    for version in (6, 7):
        selected = dict(plan, version=f"strategic-competition-plan-v{version}")
        c.execute(plan_query, dict(plan=json.dumps(selected)))
        for key, value in (
            ("deadline_seconds", selected["deadline_seconds"] - 1),
            ("source_retries", 1),
        ):
            try:
                with c.begin_nested():
                    c.execute(
                        plan_query,
                        dict(plan=json.dumps(dict(selected, **{key: value}))),
                    )
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"
            else:
                raise AssertionError("Changed source protection accepted")
    # Continuing custody is explicit v2 use, not a remote future date.
    for use in uses:
        use["version"] = use["version"].replace("-v1", "-v2")
        use["retention_until"] = None
    for version in (6, 7):
        selected = dict(plan, version=f"strategic-competition-plan-v{version}")
        c.execute(plan_query, dict(plan=json.dumps(selected)))
    return [
        "six valid legacy/v3 identity graphs and 17 invalid graphs rejected",
        "ten native SQL profile queries match Python including unchanged old bytes",
        "v6/v7 plan validation retains expiry, timing and zero-retry protection",
    ]
