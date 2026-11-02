"""Offline commercial policy/quote/binding SQL parity, not runtime admission.

Uses a new database in the existing networkless test container. Parent tables and
authentication/membership functions are synthetic; the policy, cost validation,
quote, phase inventory/coverage and request binding bodies are the real chain.
No source/model calls, full worker, migration catalog or fee settlement is proved.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import ValidationError

from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import automatic_research_commands as request
from game_market_intel.storage.postgresql import commercial_plan_rules as plan_rules
from game_market_intel.storage.postgresql import commercial_policy_rules as policy_rules
from game_market_intel.storage.postgresql import (
    commercial_product_budget as budget_rules,
)
from game_market_intel.storage.postgresql import continuing_policy_plan as finite
from game_market_intel.storage.postgresql import news_policy_rules as news
from game_market_intel.storage.postgresql import product_job_admission as admission
from game_market_intel.storage.postgresql import product_job_commercial_access as access
from game_market_intel.storage.postgresql import (
    product_job_commercial_inventory as inventory,
)
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import product_job_phase_schema as phase
from game_market_intel.storage.postgresql import (
    semantic_validation_policy_rules as semantic,
)
from game_market_intel.storage.postgresql import strategy_commands as strategy
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing
from game_market_intel.storage.postgresql import uniform_research_authority as authority
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_target_postgresql import bytea

if TYPE_CHECKING:
    from test_automatic_gamalytic_planning import gamalytic_policy
    from test_commercial_policy_admission import (
        OLD_BIND,
        OLD_FINITE,
        OLD_POLICY,
        OLD_QUOTE,
        OLD_STRATEGY,
    )
    from test_joint_game_evidence import manifest, scope
else:
    from tests.unit.test_automatic_gamalytic_planning import gamalytic_policy
    from tests.unit.test_commercial_policy_admission import (
        OLD_BIND,
        OLD_FINITE,
        OLD_POLICY,
        OLD_QUOTE,
        OLD_STRATEGY,
    )
    from tests.unit.test_joint_game_evidence import manifest, scope

DATABASE = "commercial_admission_probe"
DEFINITIONS = (
    (
        request.SECONDS_SIGNATURE,
        budget_rules.seconds(news.seconds(timing.seconds(request.SECONDS))),
    ),
    (authority.STRATEGY_SIGNATURE, policy_rules.strategy_plan(OLD_STRATEGY)),
    (finite.SIGNATURE, policy_rules.finite_plan(OLD_FINITE)),
    (
        "validate_automatic_strategy(uuid,jsonb)",
        semantic.strategy_validator(
            timing.strategy_validator(authority.strategy_validator(strategy.CONFIGURE))
        ),
    ),
    (authority.VALIDATE_SIGNATURE, policy_rules.uniform_validator(OLD_POLICY)),
    (phase.INVENTORY_SIGNATURE, inventory.INVENTORY),
    (coverage.SIGNATURE, access.coverage(coverage.COVERAGE)),
    (admission.QUOTE_SIGNATURE, plan_rules.quote(OLD_QUOTE)),
    (request.BIND_SIGNATURE, plan_rules.bind(OLD_BIND)),
)

# Synthetic parents only. No existing database, policy or journal is modified.
# ruff: noqa: E501
FIXTURE = """
CREATE SCHEMA gmi AUTHORIZATION gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;
CREATE TABLE gmi.research_cost_control(singleton integer, enabled boolean, policy jsonb);
CREATE TABLE gmi.research_cost_owners(owner_user_id uuid, eligible boolean);
CREATE TABLE gmi.private_research_members(owner_user_id uuid, trial_id text);
CREATE TABLE gmi.report_translation_control(singleton integer, enabled boolean, policy jsonb);
CREATE TABLE gmi.uniform_research_policies(revision integer, content bytea, sha256 text, policy jsonb);
CREATE TABLE gmi.uniform_research_control(singleton integer, revision integer, enabled boolean);
CREATE TABLE gmi.application_sessions(user_id uuid, session_id uuid, revoked_at timestamptz,
    idle_expires_at timestamptz, absolute_expires_at timestamptz);
CREATE TABLE gmi.daily_product_attempts(owner_user_id uuid, attempt_id uuid, state jsonb,
    CONSTRAINT daily_product_attempts_state_check2 CHECK(jsonb_typeof(state->'stages')='array'
        AND jsonb_array_length(state->'stages') BETWEEN 1 AND
        (CASE WHEN state#>>'{execution_budget,version}'='automatic-product-v4' THEN 7 ELSE 5 END)));
CREATE TABLE gmi.automatic_research_plans(owner_user_id uuid, attempt_id uuid, request_sha256 text,
    selected_object_sha256 text, policy_revision integer, content bytea, sha256 text, plan jsonb,
    created_at timestamptz, session_id uuid, credential_digest bytea, session_policy text,
    PRIMARY KEY(owner_user_id,attempt_id));
CREATE TABLE gmi.product_jobs(owner_user_id uuid, request_id uuid, kind text, state text,
    closed_at timestamptz, execution_started_at timestamptz, reservation_pending boolean,
    cancellation_requested_at timestamptz, lease_expires_at timestamptz, request_sha256 text,
    worker_id uuid, fence bigint, session_id uuid, credential_digest bytea, session_policy text,
    quote_content bytea, quote_sha256 text, execution_seconds integer, execution_deadline timestamptz,
    execution_checkpoint_content bytea, execution_checkpoint_sha256 text);
CREATE FUNCTION gmi.password_business_guard(p_owner uuid) RETURNS boolean
    LANGUAGE sql AS $$ SELECT p_owner::text=current_setting('app.current_user_id',true) $$;
CREATE FUNCTION gmi.lock_daily_product_execution(p_owner uuid) RETURNS boolean
    LANGUAGE sql AS $$ SELECT gmi.password_business_guard(p_owner) $$;
CREATE FUNCTION gmi.private_research_member(p_owner uuid,p_trial text) RETURNS boolean
    LANGUAGE sql AS $$ SELECT p_owner::text=current_setting('app.current_user_id',true)
        AND p_trial='synthetic' $$;
"""


class DatabaseProof(Proof):
    def docker(
        self, *args: str, input_text: str = ""
    ) -> subprocess.CompletedProcess[str]:
        if args[:2] == ("exec", "-i") and "psql" in args:
            args = (*args, "-d", DATABASE)
        return super().docker(*args, input_text=input_text)


def value_sql(value: Any) -> str:
    return f"convert_from({bytea(value)},'UTF8')::jsonb"


def current_policy(
    *, ongoing: bool, comparisons: int, profiles: bool = True
) -> UniformResearchPolicy:
    now = datetime.now(UTC)
    data = gamalytic_policy(comparisons=comparisons, ongoing=ongoing).model_dump(
        mode="json"
    )
    data["starts_at"] = (now - timedelta(minutes=1)).isoformat()
    end = None if ongoing else (now + timedelta(hours=2)).isoformat()
    data["expires_at"] = end
    for grant in data["source_grants"]:
        grant["expires_at"] = end
    for permission in (
        data["profile_permission"],
        data["history_permission"],
        data["news"]["permission"],
        data["gamalytic"]["permission"],
    ):
        permission["expires_at"] = end
        permission["retention_until"] = (
            None if ongoing else (now + timedelta(days=1)).isoformat()
        )
    if not profiles:
        data["profile_permission"] = data["history_permission"] = data[
            "source_charge"
        ] = None
    return UniformResearchPolicy.model_validate_json(json.dumps(data))


def install(proof: DatabaseProof) -> None:
    proof.check_container()
    created = proof.docker(
        "exec", proof.container, "createdb", "-U", "postgres", DATABASE
    )
    assert created.returncode == 0, created.stderr
    proof.run("synthetic-parent-fixture", FIXTURE, role="postgres")
    proof.run(
        "commercial-admission-definitions",
        "\n".join(body for _, body in DEFINITIONS)
        + "\n"
        + plan_rules.DDL
        + "\n".join(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in DEFINITIONS
        ),
    )


def policy_cases(proof: Proof) -> dict[str, int]:
    positive = negative = 0
    for ongoing in (False, True):
        for comparisons, profiles in ((0, False), (0, True), (3, True), (5, True)):
            policy = current_policy(
                ongoing=ongoing, comparisons=comparisons, profiles=profiles
            )
            for version in (8, 7, 6):
                data = policy.model_dump(mode="json")
                if version < 8:
                    del data["gamalytic"]
                if version < 7:
                    del data["news"]
                data["version"] = f"uniform-research-policy-v{version}"
                candidate = UniformResearchPolicy.model_validate_json(json.dumps(data))
                now = datetime.now(UTC)
                argument = value_sql(candidate.model_dump(mode="json"))
                actual = proof.run(
                    f"policy-and-plan-v{version}-{ongoing}-{comparisons}-{profiles}",
                    "DELETE FROM gmi.research_cost_control;"
                    f"INSERT INTO gmi.research_cost_control VALUES(1,true,{value_sql(candidate.strategy_cost.model_dump(mode='json'))});"
                    f"SELECT gmi.validate_uniform_research_policy({argument});"
                    f"SELECT gmi.automatic_strategy_plan('{identity(1)}',{argument},'{now.isoformat()}')",
                    owner=1,
                )
                assert json.loads(actual) == candidate.model_plan(
                    UUID(int=1), now
                ).model_dump(mode="json")
                positive += 1
    original = current_policy(ongoing=False, comparisons=3).model_dump(mode="json")
    cases = [
        (("gamalytic",), None),
        (("gamalytic", "permission"), None),
        (("gamalytic", "source_charge"), "assumed-free"),
        (("gamalytic", "supplier_allowance_sha256"), "x" * 64),
        (("gamalytic", "detail_contract"), "unknown"),
        (("gamalytic", "maximum_comparison_details"), 4),
        (("gamalytic", "maximum_comparison_details"), "3"),
        (("gamalytic", "maximum_comparison_details"), -1),
        (("gamalytic", "permission", "expires_at"), None),
        (("gamalytic", "permission", "expires_at"), original["starts_at"]),
        (("gamalytic", "permission", "retention_until"), original["expires_at"]),
        (("gamalytic", "permission", "synthetic"), False),
        (("news",), None),
        (("version",), "uniform-research-policy-v7"),
    ]
    cases += [
        (("gamalytic", "permission", name), False)
        for name in (
            "collection",
            "storage",
            "model_text",
            "model_metrics",
            "display",
            "export",
        )
    ]
    for path, replacement in cases:
        data = deepcopy(original)
        target = data
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = replacement
        try:
            UniformResearchPolicy.model_validate_json(json.dumps(data))
        except ValidationError:
            pass
        else:
            raise AssertionError("Negative policy fixture was accepted by Python")
        proof.run(
            "reject-policy-" + "-".join(path),
            f"SELECT gmi.validate_uniform_research_policy({value_sql(data)})",
            error="P0001",
        )
        negative += 1
    for removed in ("gamalytic", "news"):
        data = dict(original)
        del data[removed]
        proof.run(
            "reject-missing-" + removed,
            f"SELECT gmi.validate_uniform_research_policy({value_sql(data)})",
            error="P0001",
        )
        negative += 1
    return dict(
        policies_and_exact_model_plans=positive, invalid_policies_rejected=negative
    )


def request_case(proof: Proof, version: int, number: int) -> dict[str, int]:
    candidate = current_policy(ongoing=True, comparisons=3)
    data = candidate.model_dump(mode="json")
    if version == 7:
        del data["gamalytic"]
        data["version"] = "uniform-research-policy-v7"
    policy = UniformResearchPolicy.model_validate_json(json.dumps(data))
    now = datetime.now(UTC)
    owner, attempt = UUID(int=1), UUID(int=number)
    selected = manifest(scope(("igdb", "steam_store"))).model_copy(
        update=dict(verified_at=now, expires_at=now + timedelta(hours=1))
    )
    command = StoredProductCommand(
        command=ReportJobCommand(identity=selected, report_language=None)
    )
    plan = AutomaticResearchPlan(
        version="automatic-research-plan-v6"
        if version == 8
        else "automatic-research-plan-v5",
        policy=policy,
        owner_user_id=owner,
        attempt_id=attempt,
        request_sha256="a" * 64,
        selected_object_sha256="b" * 64,
        created_at=now,
        model_plan=policy.model_plan(owner, now),
        root_cost=policy.strategy_cost,
    )
    quote = ProductJobQuote.automatic(plan).model_dump(mode="json")
    setup = f"""
DELETE FROM gmi.uniform_research_control; DELETE FROM gmi.uniform_research_policies;
DELETE FROM gmi.research_cost_control; DELETE FROM gmi.research_cost_owners;
DELETE FROM gmi.private_research_members; DELETE FROM gmi.application_sessions;
INSERT INTO gmi.uniform_research_policies VALUES({policy.revision},{bytea(data)},'{policy.sha256}',{value_sql(data)});
INSERT INTO gmi.uniform_research_control VALUES(1,{policy.revision},true);
INSERT INTO gmi.research_cost_control VALUES(1,true,{value_sql(policy.strategy_cost.model_dump(mode="json"))});
INSERT INTO gmi.research_cost_owners VALUES('{owner}',true);
INSERT INTO gmi.private_research_members VALUES('{owner}','synthetic');
INSERT INTO gmi.application_sessions VALUES('{owner}','{identity(2)}',NULL,clock_timestamp()+interval '1 hour',clock_timestamp()+interval '8 hours');
INSERT INTO gmi.product_jobs VALUES('{owner}','{attempt}','report','processing',NULL,NULL,true,NULL,
clock_timestamp()+interval '1 minute','{"a" * 64}','{identity(3)}',1,'{identity(2)}',decode('{"c" * 64}','hex'),'synthetic',
{bytea(quote)},encode(sha256({bytea(quote)}),'hex'),{plan.deadline_seconds},'{plan.deadline_at.isoformat()}',NULL,NULL);
"""
    proof.run(f"request-v{version}-parents", setup, owner=1)

    def quote_call(q: dict[str, Any]) -> str:
        return f"SELECT gmi.product_job_validate_quote('{owner}','{attempt}','{'a' * 64}',{value_sql(command.model_dump(mode='json'))},{value_sql(q)})"

    risk = proof.run(f"quote-v{version}", quote_call(quote), owner=1)
    assert int(risk) == plan.reserved_usd_nano
    for label, altered in (
        (
            "version",
            dict(quote, version=f"product-job-quote-v{2 if version == 8 else 3}"),
        ),
        ("phase", dict(quote, phase_inventory=None)),
        ("time", dict(quote, execution_seconds=plan.deadline_seconds - 1)),
        ("owner", dict(quote, owner_user_id=identity(9))),
        ("request", dict(quote, request_sha256="d" * 64)),
        (
            "fee",
            dict(
                quote,
                stages=[
                    dict(quote["stages"][0], reserved_units=1),
                    *quote["stages"][1:],
                ],
            ),
        ),
    ):
        proof.run(
            f"reject-quote-v{version}-{label}",
            quote_call(altered),
            owner=1,
            error="P0001",
        )
    context = f"""
SET LOCAL app.password_session_id='{identity(2)}';
SET LOCAL app.password_credential_digest='{"c" * 64}';
SET LOCAL app.password_policy_version='synthetic';
SET LOCAL app.password_deadline='{(now + timedelta(hours=1)).isoformat()}';
SET LOCAL app.product_job_worker='{identity(3)}'; SET LOCAL app.product_job_fence='1';
"""
    bind = f"SELECT gmi.bind_automatic_research_plan('{owner}',{bytea(plan.model_dump(mode='json'))})"
    for label, change in (
        ("worker", f"SET LOCAL app.product_job_worker='{identity(9)}';"),
        ("fence", "SET LOCAL app.product_job_fence='2';"),
        ("session", f"SET LOCAL app.password_session_id='{identity(9)}';"),
        (
            "coverage",
            f"SET LOCAL app.password_deadline='{(now + timedelta(seconds=5)).isoformat()}';",
        ),
        (
            "cancel",
            f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE request_id='{attempt}';",
        ),
    ):
        proof.run(
            f"reject-bind-v{version}-{label}",
            context + change + bind,
            owner=1,
            error="P0001",
        )
    result = proof.run(f"bind-v{version}", context + bind, owner=1)
    assert result == plan.sha256
    assert proof.run(f"exact-replay-v{version}", context + bind, owner=1) == result
    changed = plan.model_dump(mode="json") | dict(selected_object_sha256="e" * 64)
    proof.run(
        f"reject-changed-replay-v{version}",
        context
        + f"SELECT gmi.bind_automatic_research_plan('{owner}',{bytea(changed)})",
        owner=1,
        error="P0001",
    )
    saved = json.loads(
        proof.run(
            f"independent-plan-read-v{version}",
            f"SELECT plan FROM gmi.automatic_research_plans WHERE owner_user_id='{owner}' AND attempt_id='{attempt}'",
        )
    )
    assert saved == plan.model_dump(mode="json")
    return dict(
        quoted_risk_units=int(risk),
        paid_stages=len(plan.stages),
        deadline_seconds=plan.deadline_seconds,
    )


def readback(proof: Proof) -> dict[str, Any]:
    counts = json.loads(
        proof.run(
            "independent-admission-counts",
            "SELECT jsonb_build_object('plans',(SELECT count(*) FROM gmi.automatic_research_plans),"
            "'attempts',(SELECT count(*) FROM gmi.daily_product_attempts))",
        )
    )
    assert counts == dict(plans=2, attempts=0)
    for version, count, rejected in (
        (5, 7, False),
        (5, 8, True),
        (4, 7, False),
        (3, 6, True),
    ):
        state = {
            "execution_budget": {"version": f"automatic-product-v{version}"},
            "stages": [None] * count,
        }
        proof.run(
            f"daily-stage-bound-v{version}-{count}",
            "SAVEPOINT stage_bound;"
            f"INSERT INTO gmi.daily_product_attempts VALUES('{identity(1)}','{identity(9)}',{value_sql(state)});"
            "ROLLBACK TO SAVEPOINT stage_bound",
            error="23514" if rejected else None,
        )
    catalog = json.loads(
        proof.run(
            "independent-admission-catalog",
            """SELECT jsonb_agg(jsonb_build_object(
                'name',p.proname,'owner',r.rolname,'definer',p.prosecdef,'config',p.proconfig,
                'public',EXISTS(SELECT 1 FROM aclexplode(p.proacl) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
                'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE'))
                ORDER BY p.proname,p.oid)
            FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner
            WHERE p.pronamespace='gmi'::regnamespace
                AND p.proname NOT IN('password_business_guard','lock_daily_product_execution','private_research_member')""",
        )
    )
    assert len(catalog) == len(DEFINITIONS)
    for item in catalog:
        assert item["owner"] == "gmi_auth_function_owner"
        assert item["definer"] == (item["name"] == "bind_automatic_research_plan")
        assert item["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
        assert not item["public"] and not item["runtime"]
    return dict(counts=counts, private_definitions=len(catalog), stage_bound_cases=4)


def verify(proof: DatabaseProof) -> dict[str, Any]:
    """Run the new-database probe, then independently inspect its stored result."""
    install(proof)
    policies = policy_cases(proof)
    requests = {f"v{v}": request_case(proof, v, 100 + v) for v in (7, 8)}
    assert requests["v7"]["quoted_risk_units"] == requests["v8"]["quoted_risk_units"]
    assert requests["v7"]["paid_stages"] == requests["v8"]["paid_stages"] == 6
    return dict(
        **policies,
        requests=requests,
        independent_readback=readback(proof),
        limitations="synthetic parents/auth; not full migration, worker, supplier or fee settlement",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = DatabaseProof(args.container, args.output)
    result = verify(proof)
    proof.output.write_text(
        json.dumps(dict(status="passed", result=result, calls=proof.calls), indent=2),
        encoding="utf-8",
    )
    print(json.dumps(dict(status="passed", result=result, calls=len(proof.calls))))


if __name__ == "__main__":
    main()
