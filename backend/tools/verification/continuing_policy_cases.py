"""Continuing policy SQL/Python parity in the already isolated component task."""

import json
from copy import deepcopy
from datetime import timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.continuing_policy_install import (
    install_components,
)
from game_market_intel.storage.postgresql.continuing_policy_plan import SIGNATURE
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.native_identity_pg import snapshot_data


def install_and_validate(resources, finite, passed):
    admin, runtime, url, roles, *_ = resources
    prior = snapshot_data(admin)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    signature = "validate_uniform_research_policy(jsonb)"
    try:
        with migration.connect() as c:
            original = body(c, signature)
            c.rollback()
            tx = c.begin()
            install_components(c)
            assert body(c, signature) != original
            tx.rollback()
            assert body(c, signature) == original
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM pg_proc p "
                        "JOIN pg_namespace n ON n.oid=p.pronamespace "
                        "WHERE n.nspname='gmi' "
                        "AND p.proname='automatic_strategy_plan' AND p.pronargs=3"
                    )
                )
                == 0
            )
        assert snapshot_data(admin) == prior
        with migration.begin() as c:
            install_components(c)
    finally:
        migration.dispose()
    assert snapshot_data(admin) == prior
    data = finite.model_dump(mode="json")
    data.update(version="uniform-research-policy-v3", expires_at=None)
    for grant in data["source_grants"]:
        grant.update(version="strategic-source-permission-v2", expires_at=None)
    for field in ("profile_permission", "history_permission"):
        if data[field] is not None:
            data[field].update(expires_at=None)
    policy = UniformResearchPolicy.model_validate_json(json.dumps(data))
    validate = text("SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))")
    with admin.connect() as c:
        for value in (finite, policy):
            c.execute(validate, dict(p=canonical(value).decode()))
            c.rollback()
        now = c.scalar(text("SELECT clock_timestamp()"))
        c.rollback()
        for when in (now, now.replace(microsecond=0), now + timedelta(days=3650)):
            expected = policy.model_plan(UUID(int=1), when).model_dump(mode="json")
            actual = c.scalar(
                text("SELECT gmi.automatic_strategy_plan(:o,CAST(:p AS jsonb),:t)"),
                dict(o=UUID(int=1), p=canonical(policy).decode(), t=when),
            )
            assert actual == expected
            c.rollback()
        for change in (
            "finite-version",
            "missing-expiry",
            "distant-date",
            "acceptance",
            "missing-source-expiry",
            "source-infinity",
            "old-source-version",
            "non-boolean-right",
        ):
            invalid = deepcopy(data)
            if change == "finite-version":
                invalid["version"] = "uniform-research-policy-v2"
            elif change == "missing-expiry":
                del invalid["expires_at"]
            elif change == "distant-date":
                invalid["expires_at"] = (now + timedelta(days=3650)).isoformat()
            elif change == "acceptance":
                invalid.update(
                    audience="acceptance", acceptance_owners=[str(UUID(int=1))]
                )
            elif change == "missing-source-expiry":
                del invalid["source_grants"][0]["expires_at"]
            elif change == "source-infinity":
                invalid["source_grants"][0]["expires_at"] = "infinity"
            elif change == "old-source-version":
                invalid["source_grants"][0]["version"] = "strategic-source-use-v1"
            else:
                invalid["source_grants"][0]["model_text"] = "true"
            try:
                c.execute(validate, dict(p=json.dumps(invalid)))
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001", (change, error.orig.sqlstate)
            else:
                raise AssertionError(change + " was accepted")
            finally:
                c.rollback()
    with runtime.authenticated_engine.connect() as c:
        assert not c.scalar(
            text("SELECT has_function_privilege(current_user,:f,'EXECUTE')"),
            dict(f="gmi." + SIGNATURE),
        )
    passed.extend(
        (
            "continuing component rollback preserves old policies and rows",
            "finite and continuing policy versions remain explicit and independent",
            "SQL/Python plan parity at fractional, whole-second and future dates",
            "no implicit continuation, infinity, acceptance or source-right relaxation",
            "internal derivation adds no authenticated direct function privilege",
        )
    )
    return policy
