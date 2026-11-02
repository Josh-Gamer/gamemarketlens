"""Networkless fresh registration and exact saved-search extraction proof.

Actual journal, source queue, lease, shared money and supplier-credit guards run.
Saved report/plan admission, password issuance and checkpoint validation are
synthetic parents; this is not the full product worker or hosted acceptance.
"""

# Fixed synthetic SQL only; never production credentials.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import sys
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from gamalytic_allowance_postgresql import Proof, encoded
from official_web_allowance_postgresql import configured
from official_web_collection_postgresql import byte_sql, parse
from official_web_completion_postgresql import context as old_context
from official_web_completion_postgresql import seed_job
from official_web_money_recovery_postgresql import readback
from official_web_owned_postgresql import install as owned_install
from official_web_owned_postgresql import owned_statement
from official_web_product_postgresql import statement
from official_web_source_postgresql import turn

from game_market_intel.daily_product_usage import DailyUsage
from game_market_intel.research_reports.automatic_official_web_extract import (
    prepare_official_web_extract,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_allowance import WebAllowancePolicy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.postgresql import (
    automatic_research_commands as automatic,
)
from game_market_intel.storage.postgresql import commercial_product_budget as commercial
from game_market_intel.storage.postgresql import (
    commercial_product_compatibility as compatibility,
)
from game_market_intel.storage.postgresql import news_binding_derivation as news
from game_market_intel.storage.postgresql import news_binding_values as values
from game_market_intel.storage.postgresql import news_policy_rules
from game_market_intel.storage.postgresql import (
    official_web_identity_values as identity,
)
from game_market_intel.storage.postgresql import official_web_plan_rules as plans
from game_market_intel.storage.postgresql import official_web_plan_values as quotes
from game_market_intel.storage.postgresql import official_web_registration as sql
from game_market_intel.storage.postgresql import product_job_execution as jobs
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_automatic_official_web_planning import web_policy
    from test_automatic_official_web_search import case, prepare
    from test_official_web_page_permission import permission
else:
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_automatic_official_web_search import case, prepare
    from tests.unit.test_official_web_page_permission import permission


def definitions() -> tuple[tuple[str, str], ...]:
    seconds = plans.seconds(
        commercial.seconds(news_policy_rules.seconds(timing.seconds(automatic.SECONDS)))
    )
    return (
        *identity.FUNCTIONS,
        (values.TIME_SIGNATURE, values.TIME),
        (quotes.RISK_SIGNATURE, quotes.RISK),
        ("automatic_product_seconds(jsonb)", seconds),
        (
            news.SIGNATURE,
            sql.news_derivation(compatibility.news_permission(news.DERIVE)),
        ),
        (jobs.REQUIRE_SIGNATURE, jobs.REQUIRE),
        *sql.FUNCTIONS,
    )


def install(proof: Proof) -> None:
    owned_install(proof)
    proof.run(
        "install-fresh-registration-and-explicit-synthetic-parents",
        """
ALTER TABLE gmi.automatic_research_plans ADD COLUMN request_sha256 text,ADD COLUMN policy_revision integer;
CREATE TABLE gmi.synthetic_web_input(owner_user_id uuid PRIMARY KEY,input jsonb);
GRANT SELECT ON gmi.synthetic_web_input TO gmi_auth_function_owner;
CREATE FUNCTION gmi.read_automatic_news_input(p_owner uuid,p_attempt uuid,p_execution text)
RETURNS jsonb LANGUAGE sql AS $$ SELECT s.input||jsonb_build_object('attempt',a.state)
FROM gmi.synthetic_web_input s JOIN gmi.daily_product_attempts a USING(owner_user_id)
JOIN gmi.automatic_research_plans e USING(owner_user_id,attempt_id)
WHERE s.owner_user_id=p_owner AND a.attempt_id=p_attempt AND e.sha256=p_execution $$;
CREATE FUNCTION gmi.validate_automatic_product_state(value jsonb)
RETURNS void LANGUAGE plpgsql AS $$ BEGIN
IF value->>'kind' IS DISTINCT FROM 'report' OR jsonb_typeof(value->'stages') IS DISTINCT FROM 'array'
THEN RAISE EXCEPTION 'Synthetic typed state differs.'; END IF;
END $$;
CREATE FUNCTION gmi.product_job_collection_reference(job gmi.product_jobs,stamp timestamptz)
RETURNS jsonb LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Synthetic original-only fixture has no B handoff.'; END $$;
CREATE FUNCTION gmi.lock_daily_product_execution(p_owner uuid) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN PERFORM gmi.password_policy_lock(); PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
RETURN FOUND; END $$;
-- Finite synthetic nano-dollar ceiling: inherited75 + search100 + extract200.
-- No model capacity, account limit or production configuration is changed.
UPDATE gmi.model_risk_control SET max_held_units=375;
"""
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in definitions()
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in definitions()
        )
        + ";".join(sql.security_statements())
        + ";",
        role="postgres",
    )


def fixture(allowance: WebAllowancePolicy) -> Any:
    now = datetime.now(UTC) - timedelta(seconds=35)
    original_policy = web_policy

    def policy(*args: Any, **kwargs: Any) -> UniformResearchPolicy:
        data = original_policy(*args, **kwargs).model_dump()
        for name in ("search_quote", "extract_quote"):
            data["official_web"][name]["allowance_sha256"] = allowance.sha256
        return UniformResearchPolicy.model_validate(data)

    with ExitStack() as stack:
        for name, module in list(sys.modules.items()):
            if name.startswith("tests.unit.") and hasattr(module, "NOW"):
                stack.enter_context(patch.object(module, "NOW", now))
        stack.enter_context(
            patch("tests.unit.test_automatic_official_web_search.web_policy", policy)
        )
        return case(page_permission=permission(model_metrics=False))


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    now = datetime.now(UTC)
    allowance = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="4" * 64,
        authority_sha256="e" * 64,
        period_starts_at=now - timedelta(hours=1),
        period_ends_at=now + timedelta(hours=1),
        verified_at=now,
        allocated_credits=Decimal(2),
        request_limit=2,
    )
    configured(proof, allowance)
    captured, quote, cp, worker = sample = fixture(allowance)
    binding = prepare(sample).binding
    assert binding is not None and cp.current is not None
    journal = OfficialWebCollectionRecord(
        binding=binding, revision=1, state="reserved", updated_at=binding.created_at
    )
    current = captured.attempt
    execution = captured.execution
    usage = DailyUsage.from_attempts(current.owner_user_id, current.window, (current,))
    owner, attempt = str(current.owner_user_id), str(current.attempt_id)
    pbytes = byte_sql(canonical(execution.policy))
    ebytes = byte_sql(canonical(execution))
    before = byte_sql(canonical(current))
    raw_input = {
        "execution": canonical(execution).hex(),
        "attempt": current.model_dump(mode="json"),
        "original": captured.original_bytes.hex(),
        "target": canonical(captured.target).hex(),
        "run_id": str(captured.run_id),
        "candidate": None,
        "prior_receipts": None,
        "discovery": None,
        "collection": None,
        "bundle": None,
    }
    proof.run(
        "seed-typed-current-original-only-parent",
        f"INSERT INTO gmi.automatic_research_plans(owner_user_id,attempt_id,content,sha256,plan,request_sha256,policy_revision)"
        f" VALUES('{owner}','{attempt}',{ebytes},'{execution.sha256}',convert_from({ebytes},'UTF8')::jsonb,'{current.request_sha256}',1);"
        f"INSERT INTO gmi.uniform_research_policies VALUES(1,'{execution.policy.sha256}',{pbytes},convert_from({pbytes},'UTF8')::jsonb);"
        "INSERT INTO gmi.uniform_research_control VALUES(1,1,true);"
        f"INSERT INTO gmi.daily_product_days VALUES('{owner}','{current.window.day}',convert_from({byte_sql(canonical(usage))},'UTF8')::jsonb);"
        f"INSERT INTO gmi.daily_product_attempts VALUES('{owner}','{attempt}','{current.window.day}',1,convert_from({before},'UTF8')::jsonb,'{current.created_at.isoformat()}','{current.created_at.isoformat()}');"
        f"INSERT INTO gmi.daily_product_events VALUES('{owner}','{attempt}',1,'reserve',convert_from({before},'UTF8')::jsonb,'{current.created_at.isoformat()}');"
        f"INSERT INTO gmi.synthetic_web_input VALUES('{owner}',convert_from({byte_sql(encoded(raw_input).encode())},'UTF8')::jsonb);",
        role="postgres",
    )
    seed_job(proof, journal)
    proof.run(
        "seed-exact-checkpoint-and-session-window",
        f"UPDATE gmi.product_jobs SET execution_checkpoint_content={byte_sql(canonical(cp))},"
        f"execution_checkpoint_sha256='{fingerprint(cp.model_dump(mode='json'))}',"
        f"session_deadline='{worker.authorization.admission_deadline.isoformat()}' WHERE owner_user_id='{owner}';",
        role="postgres",
    )
    bound = (
        old_context(journal)
        + f"SET LOCAL app.password_deadline='{worker.authorization.admission_deadline.isoformat()}';"
    )
    baseline = readback(proof, "before-fresh-admission")

    def guard(raw: dict[str, Any]) -> str:
        return f"SELECT gmi.require_official_web_registration_internal('{owner}',{byte_sql(encoded(raw).encode())})"

    base = journal.model_dump(mode="json")
    mutations: dict[str, tuple[list[str], Any]] = {
        "foreign-owner": (
            ["binding", "owner_user_id"],
            "00000000-0000-0000-0000-000000000002",
        ),
        "wrong-request": (["binding", "request_sha256"], "b" * 64),
        "wrong-parent": (["binding", "parent_execution_sha256"], "b" * 64),
        "wrong-fence": (["binding", "fence"], 8),
        "broadened-host": (
            ["binding", "request", "scope", "official_hosts"],
            ["other.example.com"],
        ),
        "provider-purposes": (["binding", "provider_permission", "model_text"], True),
        "extended-window": (
            ["binding", "deadline_at"],
            (binding.deadline_at + timedelta(seconds=1))
            .isoformat()
            .replace("+00:00", "Z"),
        ),
    }
    for label, (path, value) in mutations.items():
        raw = deepcopy(base)
        parent = raw
        for key in path[:-1]:
            parent = parent[key]
        assert parent[path[-1]] != value, label
        parent[path[-1]] = value
        proof.run(label, bound + guard(raw), owner=1, error="Web ")
    proof.run(
        "revoked-session",
        bound + "SET LOCAL app.synthetic_revoked='true';" + guard(base),
        owner=1,
        error="Product execution authentication unavailable.",
    )
    proof.run(
        "revoked-policy",
        "UPDATE gmi.uniform_research_control SET enabled=false;" + bound + guard(base),
        owner=1,
        role="postgres",
        error="Web current parent or policy unavailable.",
    )
    proof.run(
        "private-guard-denied",
        bound + guard(base),
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for function",
    )
    assert readback(proof, "all-refusals-preserve-ledgers") == baseline

    query, after = statement(current, 1, journal, "register")
    query = query.replace(
        "gmi.official_web_product_command_internal(",
        "gmi.register_official_web_collection(",
        1,
    ).replace(",0,'register',", ",", 1)
    result = proof.run(
        "owned-fresh-search", bound + query, owner=1, role="gmi_authenticated_runtime"
    )
    assert parse(result) == journal
    current, revision = after, 2
    registered = readback(proof, "search-registered")
    replay = proof.run(
        "duplicate-registration-is-readback",
        bound + query,
        owner=1,
        role="gmi_authenticated_runtime",
    )
    assert parse(replay) == journal
    assert readback(proof, "duplicate-preserves-ledgers") == registered
    other = deepcopy(base)
    other["binding"]["operation_id"] = "00000000-0000-0000-0000-000000000999"
    other_record = OfficialWebCollectionRecord.model_validate_json(encoded(other))
    changed = current.model_dump(mode="json")
    receipt = changed["source_charges"][0]["receipt"]
    receipt["operation_id"] = str(other_record.binding.operation_id)
    receipt["binding_sha256"] = other_record.binding.sha256
    receipt["journal_sha256"] = fingerprint(other)
    replacement_query = (
        f"SELECT gmi.register_official_web_collection('{owner}',{revision},"
        f"{byte_sql(canonical(current))},{byte_sql(encoded(changed).encode())},"
        f"{byte_sql(canonical(other_record))})"
    )
    proof.run(
        "second-operation-for-same-reservation-refused",
        bound + replacement_query,
        owner=1,
        role="gmi_authenticated_runtime",
        error="Web product projection differs",
    )
    assert readback(proof, "second-operation-preserves-ledgers") == registered
    for action in ("enter", "claim"):
        proof.run(
            "search-source-" + action,
            turn(journal, action).replace(old_context(journal), bound, 1),
            owner=1,
            role="gmi_authenticated_runtime",
        )
    assert isinstance(binding.request, OfficialWebSearch)
    response = json.dumps(
        {
            "query": binding.request.query,
            "results": [
                {"title": "Synthetic event", "url": "https://studio.example.com/news/0"}
            ],
            "usage": {"credits": 1},
        }
    ).encode()
    stamp = datetime.now(UTC)
    snapshot = project_web_search(response, binding.request, stamp)

    def advance(next_record: OfficialWebCollectionRecord, action: str) -> None:
        nonlocal current, revision, journal
        query, after = owned_statement(current, revision, next_record, action)
        result = proof.run(
            action, bound + query, owner=1, role="gmi_authenticated_runtime"
        )
        assert parse(result) == next_record
        journal, current, revision = next_record, after, revision + 1

    advance(journal.dispatch(stamp), "dispatch")
    observation = WebObservation(
        status_code=200,
        received_bytes=len(response),
        body_complete=True,
        elapsed_ms=1,
    )
    advance(journal.observe(observation, stamp), "observe")
    advance(journal.project(snapshot, stamp), "project")
    bound_search = journal
    prepared = prepare_official_web_extract(
        replace(captured, attempt=current),
        worker.product,
        execution.policy,
        quote,
        cp,
        worker,
        journal,
        (0,),
        now=datetime.now(UTC),
    )
    assert prepared.binding is not None
    extract = OfficialWebCollectionRecord(
        binding=prepared.binding,
        revision=1,
        state="reserved",
        updated_at=prepared.binding.created_at,
    )
    original = extract.model_dump(mode="json")
    extract_mutations: tuple[tuple[str, tuple[str | int, ...], Any], ...] = (
        (
            "foreign-page",
            ("binding", "request", "pages", 0, "url"),
            "https://other.example.com/news",
        ),
        (
            "changed-search-response",
            ("binding", "request", "search_response_sha256"),
            "c" * 64,
        ),
        (
            "broadened-page-purpose",
            ("binding", "page_permissions", 0, "permission", "model_metrics"),
            True,
        ),
    )
    for label, keys, value in extract_mutations:
        raw = deepcopy(original)
        item: Any = raw
        for key_part in keys[:-1]:
            item = item[key_part]
        assert item[keys[-1]] != value, label
        item[keys[-1]] = value
        proof.run(label, bound + guard(raw), owner=1, error="Web ")
    query, after = statement(current, revision, extract, "register")
    query = query.replace(
        "gmi.official_web_product_command_internal(",
        "gmi.register_official_web_collection(",
        1,
    ).replace(",0,'register',", ",", 1)
    result = proof.run(
        "owned-exact-extract", bound + query, owner=1, role="gmi_authenticated_runtime"
    )
    assert parse(result) == extract
    current = after
    final = readback(proof, "final-independent-unchanged-unknown-money")
    assert current.source_charges[0].receipt is not None
    assert current.source_charges[0].receipt.money is None
    assert bound_search.money is None
    assert final["control"]["held_units"] == 375
    assert len(final["attempts"]) == 1
    return {
        "fresh_search": True,
        "fresh_extract": True,
        "refusals": 14,
        "preserved_unknown_web_units": 300,
        "fixture_shared_risk_units": 375,
        "limits": "synthetic admission/checkpoint/password parents; no HTTP/model/hosted workflow",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    proof.check_container()
    result = verify(proof)
    args.output.with_suffix(".summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
