"""Networkless native web policy/quote parity, with synthetic account parents.

This proves SQL value validation and quoted risk, not job start, current supplier
credits, worker/session execution, publication, real fees or production grants.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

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
from game_market_intel.storage.postgresql import news_binding_values as canonical
from game_market_intel.storage.postgresql import news_canonical_concurrency
from game_market_intel.storage.postgresql import official_web_plan_rules as plans
from game_market_intel.storage.postgresql import official_web_plan_values as values
from tools.verification.commercial_admission_postgresql import FIXTURE, value_sql
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.gamalytic_target_postgresql import bytea

if TYPE_CHECKING:
    from test_automatic_official_web_planning import web_policy
    from test_joint_game_evidence import manifest, scope
    from test_official_web_policy_admission import PREDECESSORS
else:
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_joint_game_evidence import manifest, scope
    from tests.unit.test_official_web_policy_admission import PREDECESSORS

# Synthetic accounts/permissions only. No existing schema or grants are changed.
# ruff: noqa: E501


def definitions() -> tuple[tuple[str, str], ...]:
    from game_market_intel.storage.postgresql import strategy_capacity_rules as capacity

    if TYPE_CHECKING:
        from test_strategy_capacity_sql_rules import _VALIDATOR
    else:
        from tests.unit.test_strategy_capacity_sql_rules import _VALIDATOR

    policy, model, finite, quote, seconds = [
        transform(prior) for transform, prior in PREDECESSORS
    ]
    return (
        (
            canonical.CANONICAL_SIGNATURE,
            news_canonical_concurrency.canonical(canonical.CANONICAL),
        ),
        *values.FUNCTIONS,
        ("automatic_product_seconds(jsonb)", seconds),
        ("automatic_strategy_plan(uuid,jsonb)", model),
        ("automatic_strategy_plan(uuid,jsonb,timestamp with time zone)", finite),
        (
            "validate_automatic_strategy(uuid,jsonb)",
            capacity.strategy_validator(_VALIDATOR),
        ),
        ("validate_uniform_research_policy(jsonb)", policy),
        (plans.INVENTORY_SIGNATURE, plans.INVENTORY),
        ("product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)", quote),
    )


def current_policy(
    *,
    comparisons: int,
    ongoing: bool,
    included: bool,
    version: int = 9,
    pages: bool = False,
) -> UniformResearchPolicy:
    now = datetime.now(UTC)
    data = web_policy(
        comparisons=comparisons, ongoing=ongoing, included=included
    ).model_dump(mode="json")
    data["starts_at"] = (now - timedelta(minutes=1)).isoformat()
    ends = None if ongoing else (now + timedelta(hours=3)).isoformat()
    data["expires_at"] = ends
    if pages:
        data["official_web"]["page_permission"] = {
            **data["profile_permission"],
            "authorization_reference": "synthetic-independent-page-content",
        }
    for grant in data["source_grants"]:
        grant["expires_at"] = ends
    for permission in (
        data["profile_permission"],
        data["history_permission"],
        data["news"]["permission"],
        data["gamalytic"]["permission"],
        data["official_web"]["provider_permission"],
        *((data["official_web"]["page_permission"],) if pages else ()),
    ):
        permission["expires_at"] = ends
        permission["retention_until"] = (
            None if ongoing else (now + timedelta(days=1)).isoformat()
        )
    data["version"] = f"uniform-research-policy-v{version}"
    if version < 9:
        del data["official_web"]
    if version < 8:
        del data["gamalytic"]
    if version < 7:
        del data["news"]
    return UniformResearchPolicy.model_validate_json(json.dumps(data))


def sample(
    policy: UniformResearchPolicy, *, translated: bool
) -> tuple[AutomaticResearchPlan, StoredProductCommand, dict[str, Any]]:
    now = datetime.now(UTC)
    selected = manifest(scope(("igdb", "steam_store"))).model_copy(
        update=dict(verified_at=now, expires_at=now + timedelta(hours=1))
    )
    command = StoredProductCommand(
        command=ReportJobCommand(
            identity=selected,
            report_language="zh-CN" if translated else None,
        )
    )
    translation = (
        policy.strategy_cost.model_copy(update=dict(translation_output=100))
        if translated
        else None
    )
    plan = AutomaticResearchPlan(
        version=(
            "automatic-research-plan-v7"
            if policy.version == "uniform-research-policy-v9"
            else "automatic-research-plan-v6"
            if policy.version == "uniform-research-policy-v8"
            else "automatic-research-plan-v5"
            if policy.version == "uniform-research-policy-v7"
            else "automatic-research-plan-v4"
        ),
        policy=policy,
        owner_user_id=UUID(int=1),
        attempt_id=UUID(int=2),
        request_sha256="a" * 64,
        selected_object_sha256="b" * 64,
        created_at=now,
        model_plan=policy.model_plan(UUID(int=1), now),
        root_cost=policy.strategy_cost,
        translation_cost=translation,
    )
    return plan, command, ProductJobQuote.automatic(plan).model_dump(mode="json")


def setup(plan: AutomaticResearchPlan) -> str:
    policy = plan.policy
    data = policy.model_dump(mode="json")
    text = f"""
DELETE FROM gmi.uniform_research_control; DELETE FROM gmi.uniform_research_policies;
DELETE FROM gmi.research_cost_control; DELETE FROM gmi.research_cost_owners;
DELETE FROM gmi.private_research_members; DELETE FROM gmi.report_translation_control;
INSERT INTO gmi.uniform_research_policies VALUES({policy.revision},{bytea(data)},'{policy.sha256}',{value_sql(data)});
INSERT INTO gmi.uniform_research_control VALUES(1,{policy.revision},true);
INSERT INTO gmi.research_cost_control VALUES(1,true,{value_sql(plan.root_cost.model_dump(mode="json"))});
INSERT INTO gmi.research_cost_owners VALUES('{plan.owner_user_id}',true);
INSERT INTO gmi.private_research_members VALUES('{plan.owner_user_id}','synthetic');
"""
    if plan.translation_cost is not None:
        text += f"INSERT INTO gmi.report_translation_control VALUES(1,true,{value_sql(plan.translation_cost.model_dump(mode='json'))});"
    return text


def quote_call(
    plan: AutomaticResearchPlan, command: StoredProductCommand, quote: dict[str, Any]
) -> str:
    return f"gmi.product_job_validate_quote('{plan.owner_user_id}','{plan.attempt_id}','{plan.request_sha256}',{value_sql(command.model_dump(mode='json'))},{value_sql(quote)})"


def parity(proof: Proof) -> dict[str, int]:
    cases = 0
    for version in (6, 7, 8, 9):
        for ongoing in (False, True):
            for comparisons in (0, 3, 5) if version == 9 else (3,):
                for translated in (False, True):
                    policy = current_policy(
                        comparisons=comparisons,
                        ongoing=ongoing,
                        included=False,
                        version=version,
                    )
                    plan, command, quote = sample(policy, translated=translated)
                    argument = value_sql(policy.model_dump(mode="json"))
                    observed = json.loads(
                        proof.run(
                            f"parity-v{version}-{ongoing}-{comparisons}-{translated}",
                            setup(plan)
                            + f"SELECT gmi.validate_uniform_research_policy({argument});"
                            + f"SELECT jsonb_build_object('model',gmi.automatic_strategy_plan('{plan.owner_user_id}',{argument},'{plan.created_at.isoformat()}'),"
                            + f"'seconds',gmi.automatic_product_seconds({value_sql(plan.budget.model_dump(mode='json'))}),"
                            + f"'risk',{quote_call(plan, command, quote)})",
                            owner=1,
                        )
                    )
                    assert observed == dict(
                        model=plan.model_plan.model_dump(mode="json"),
                        seconds=plan.deadline_seconds,
                        risk=plan.reserved_usd_nano,
                    )
                    cases += 1
    return dict(old_and_new_exact_policy_model_phase_time_risk_cases=cases)


def rejects(proof: Proof) -> dict[str, int]:
    policy = current_policy(comparisons=3, ongoing=False, included=False)
    original = policy.model_dump(mode="json")
    changes: list[tuple[tuple[str, ...], Any]] = [
        (("official_web",), None),
        (("official_web", "provider_permission"), None),
        (("official_web", "provider_permission", "synthetic"), False),
        (("official_web", "provider_permission", "collection"), False),
        (("official_web", "provider_permission", "storage"), False),
        (("official_web", "provider_permission", "expires_at"), None),
        (("official_web", "provider_permission", "expires_at"), original["starts_at"]),
        (
            ("official_web", "provider_permission", "retention_until"),
            original["expires_at"],
        ),
        (("official_web", "extract_quote", "account_sha256"), "e" * 64),
        (("official_web", "extract_quote", "allowance_sha256"), "f" * 64),
        (("official_web", "extract_quote", "reserve_usd_nano"), 0),
        (("official_web", "search_quote", "charge_basis"), "verified-included-charge"),
        (("official_web", "search_quote", "reserve_usd_nano"), -1),
        (("official_web", "search_quote", "reserve_usd_nano"), 9000000000000001),
        (("official_web", "search_quote", "maximum_requests"), 2),
        (("official_web", "search_quote", "maximum_credits"), 2),
        (("official_web", "search_quote", "currency"), "CNY"),
        (("official_web", "search_quote", "unit"), "credits"),
        (("official_web", "search_quote", "pricing_evidence_sha256"), "x" * 64),
        (("version",), "uniform-research-policy-v8"),
        (("news",), None),
        (("gamalytic",), None),
    ]
    bad_policies = []
    for path, replacement in changes:
        data = deepcopy(original)
        target = data
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = replacement
        bad_policies.append(("-".join(path), data))
    for field in original["official_web"]["search_quote"]:
        data = deepcopy(original)
        del data["official_web"]["search_quote"][field]
        bad_policies.append(("missing-search-" + field, data))
    for field in ("official_web", "news", "gamalytic"):
        data = deepcopy(original)
        del data[field]
        bad_policies.append(("missing-" + field, data))
    data = deepcopy(original)
    data["official_web"]["extra"] = True
    bad_policies.append(("unknown-web-field", data))
    for label, data in bad_policies:
        # Pydantic has intentional defaults for some quote fields. Persisted SQL
        # accepts only the fully serialized quote, never fills a missing value.
        proof.run(
            "reject-policy-" + label,
            f"SELECT gmi.validate_uniform_research_policy({value_sql(data)})",
            error="P0001",
        )
    plan, command, quote = sample(
        current_policy(comparisons=3, ongoing=True, included=False), translated=False
    )
    altered = [
        (
            "missing-source",
            {k: v for k, v in quote.items() if k != "source_reservations"},
        ),
        ("empty-source", dict(quote, source_reservations=[])),
        (
            "reordered-source",
            dict(quote, source_reservations=quote["source_reservations"][::-1]),
        ),
        (
            "duplicate-source",
            dict(quote, source_reservations=[quote["source_reservations"][0]] * 2),
        ),
        ("downgrade", dict(quote, version="product-job-quote-v3")),
        ("phase", dict(quote, phase_inventory=None)),
        ("time", dict(quote, execution_seconds=plan.deadline_seconds - 1)),
        ("owner", dict(quote, owner_user_id=str(UUID(int=8)))),
        ("request", dict(quote, request_sha256="d" * 64)),
        (
            "source-price",
            dict(
                quote,
                source_reservations=[
                    dict(quote["source_reservations"][0], reserved_units=1),
                    quote["source_reservations"][1],
                ],
            ),
        ),
        (
            "source-evidence",
            dict(
                quote,
                source_reservations=[
                    dict(quote["source_reservations"][0], quote_sha256="f" * 64),
                    quote["source_reservations"][1],
                ],
            ),
        ),
        (
            "model-price",
            dict(
                quote,
                stages=[
                    dict(quote["stages"][0], reserved_units=1),
                    *quote["stages"][1:],
                ],
            ),
        ),
    ]
    proof.run("quote-rejection-parents", setup(plan), owner=1)
    for label, data in altered:
        proof.run(
            "reject-quote-" + label,
            "SELECT " + quote_call(plan, command, data),
            owner=1,
            error="P0001",
        )
    for label, change in (
        ("disabled", "UPDATE gmi.uniform_research_control SET enabled=false;"),
        ("ineligible", "UPDATE gmi.research_cost_owners SET eligible=false;"),
        ("membership", "DELETE FROM gmi.private_research_members;"),
    ):
        proof.run(
            "reject-authority-" + label,
            change + "SELECT " + quote_call(plan, command, quote),
            owner=1,
            error="P0001",
        )
    return dict(
        invalid_policy_cases=len(bad_policies),
        invalid_quote_cases=len(altered),
        authority_refusals=3,
    )


def zero_and_overflow(proof: Proof) -> dict[str, int]:
    policy = current_policy(comparisons=0, ongoing=True, included=True)
    plan, command, quote = sample(policy, translated=False)
    assert len(plan.source_charges) == 2 and all(
        not row.resolved for row in plan.source_charges
    )
    observed = int(
        proof.run(
            "included-zero-still-two-reservations",
            setup(plan) + "SELECT " + quote_call(plan, command, quote),
            owner=1,
        )
    )
    assert observed == sum(row.reserved_units for row in plan.stages)
    data = policy.model_dump(mode="json")
    data["official_web"]["search_quote"].update(
        reserve_usd_nano=9000000000000000, charge_basis="bounded-incremental-charge"
    )
    expanded = UniformResearchPolicy.model_validate_json(json.dumps(data))
    raw = deepcopy(quote)
    assert expanded.official_web is not None
    raw.update(
        policy_sha256=expanded.sha256,
        source_reservations=[
            r.model_dump(mode="json") for r in expanded.official_web.reservations
        ],
    )
    # Full risk exceeds the bound only after adding unchanged model reservations.
    proof.run(
        "reject-total-model-plus-source-overflow",
        f"UPDATE gmi.uniform_research_policies SET policy={value_sql(data)},sha256='{expanded.sha256}';"
        + "SELECT "
        + quote_call(plan, command, raw),
        owner=1,
        error="P0001",
    )
    sources = deepcopy(raw["source_reservations"])
    sources[1]["reserved_units"] = 1
    proof.run(
        "reject-source-total-overflow",
        f"SELECT gmi.official_web_reservation_risk({value_sql(sources)})",
        error="P0001",
    )
    return dict(included_unsettled_sources=2, total_risk_overflow_refusals=2)


def page_permissions(proof: Proof) -> dict[str, int]:
    for ongoing in (False, True):
        policy = current_policy(
            comparisons=3, ongoing=ongoing, included=False, pages=True
        )
        plan, command, quote = sample(policy, translated=True)
        original = policy.model_dump(mode="json")
        observed = int(
            proof.run(
                f"independent-page-permission-{ongoing}",
                setup(plan)
                + f"SELECT gmi.validate_uniform_research_policy({value_sql(original)});"
                + "SELECT "
                + quote_call(plan, command, quote),
                owner=1,
            )
        )
        assert observed == plan.reserved_usd_nano
    # The finite grant uses the same typed rules as other source permissions;
    # absent content permission remains valid discovery-only compatibility.
    policy = current_policy(comparisons=3, ongoing=False, included=False, pages=True)
    original = policy.model_dump(mode="json")
    page = original["official_web"]["page_permission"]
    invalid: list[tuple[str, Any]] = [
        ("collection", False),
        ("storage", False),
        ("synthetic", False),
        ("authorization_reference", ""),
        ("expires_at", None),
        ("expires_at", original["starts_at"]),
        ("retention_until", original["expires_at"]),
        ("model_text", "true"),
        ("model_metrics", None),
        ("display", 1),
        ("export", []),
    ]
    refused = 0
    for index, (field, replacement) in enumerate(invalid):
        data = deepcopy(original)
        data["official_web"]["page_permission"][field] = replacement
        proof.run(
            f"reject-page-permission-{index}-{field}",
            f"SELECT gmi.validate_uniform_research_policy({value_sql(data)})",
            error="P0001",
        )
        refused += 1
    for field in page:
        data = deepcopy(original)
        del data["official_web"]["page_permission"][field]
        proof.run(
            "reject-missing-page-field-" + field,
            f"SELECT gmi.validate_uniform_research_policy({value_sql(data)})",
            error="P0001",
        )
        refused += 1
    for label, replacement in (("null", None), ("unknown", dict(page, unknown=True))):
        data = deepcopy(original)
        data["official_web"]["page_permission"] = replacement
        proof.run(
            "reject-page-envelope-" + label,
            f"SELECT gmi.validate_uniform_research_policy({value_sql(data)})",
            error="P0001",
        )
        refused += 1
    data = deepcopy(original)
    for purpose in ("model_text", "model_metrics", "display", "export"):
        data["official_web"]["page_permission"][purpose] = False
    limited = UniformResearchPolicy.model_validate_json(json.dumps(data))
    assert limited.official_web is not None
    assert limited.official_web.page_permission is not None
    assert limited.official_web.page_permission.model_text is False
    proof.run(
        "page-purposes-are-not-inferred-from-provider",
        f"SELECT gmi.validate_uniform_research_policy({value_sql(data)})",
    )
    return dict(page_permission_parity=3, invalid_page_permissions=refused)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Evidence output already exists.")
    if not args.output.parent.is_dir():
        raise SystemExit("Evidence directory is unavailable.")
    bodies = definitions()
    args.output.write_text('{"status":"prepared","calls":[]}', encoding="utf-8")
    proof = Proof(args.container, args.output)
    proof.check_container()
    proof.run("synthetic-parent-fixture", FIXTURE, role="postgres")
    proof.run(
        "actual-web-admission-definitions",
        "\n".join(body for _, body in bodies)
        + "\n"
        + "\n".join(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in bodies
        ),
    )
    result = {}
    result.update(parity(proof))
    result.update(rejects(proof))
    result.update(page_permissions(proof))
    result.update(zero_and_overflow(proof))
    counts = json.loads(
        proof.run(
            "independent-no-execution-or-fees",
            """
SELECT jsonb_build_object('attempts',(SELECT count(*) FROM gmi.daily_product_attempts),
    'plans',(SELECT count(*) FROM gmi.automatic_research_plans),
    'jobs',(SELECT count(*) FROM gmi.product_jobs))
""",
        )
    )
    assert counts == dict(attempts=0, plans=0, jobs=0)
    result["no_runtime_admission_or_dispatch"] = counts
    args.output.write_text(
        json.dumps(dict(status="passed", summary=result, calls=proof.calls), indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
