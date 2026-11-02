"""Native commercial web-plan guards; synthetic parents, no provider calls.

Runs actual capture/lease, derivation, binding and saved-read definitions.
Binding is checked not to reserve quota; this proof does not acquire source quota.
Password/daily-fee guards and historical B/result rows are explicit fixtures.
This is not full runtime admission, publication, migration or hosted acceptance.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID

from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.joint_contract import JointIdentityManifest
from game_market_intel.research_reports.joint_report import (
    JointReportExport,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_comparison_schema as comparison_sql,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_input_schema as input_sql,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_target_schema as target_sql,
)
from game_market_intel.storage.postgresql import (
    automatic_research_commands as automatic,
)
from game_market_intel.storage.postgresql import (
    commercial_product_budget as commercial,
)
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as seal
from game_market_intel.storage.postgresql import (
    gamalytic_report_read_schema as report_sql,
)
from game_market_intel.storage.postgresql import (
    gamalytic_strategy_read_schema as strategy_sql,
)
from game_market_intel.storage.postgresql import (
    news_policy_rules as news,
)
from game_market_intel.storage.postgresql import (
    official_web_commercial_access as sql,
)
from game_market_intel.storage.postgresql import (
    official_web_plan_rules as plans,
)
from game_market_intel.storage.postgresql import (
    official_web_plan_values as values,
)
from game_market_intel.storage.postgresql import (
    strategy_timing_policy_rules as timing,
)
from game_market_intel.storage.postgresql.commercial_report import (
    PostgresqlCommercialReportRepository,
)
from tools.verification.gamalytic_allowance_postgresql import (
    Proof,
    encoded,
    identity,
)
from tools.verification.gamalytic_comparison_owned_postgresql import (
    TABLES,
    bind_sql,
    install,
    literal,
    seed_saved,
)
from tools.verification.gamalytic_comparison_postgresql import (
    document,
)
from tools.verification.gamalytic_comparison_postgresql import (
    query as comparison_query,
)
from tools.verification.gamalytic_input_postgresql import context, read, seed
from tools.verification.gamalytic_target_postgresql import bytea, derived

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import READY, case
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import Inputs, inputs
    from test_automatic_official_web_planning import product
    from test_commercial_product_phases import checkpoint
    from test_gamalytic_presentation import saved
    from test_official_web_commercial_routing import web_comparisons, web_target
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_comparisons import READY, case
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import Inputs, inputs
    from tests.unit.test_automatic_official_web_planning import product
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_gamalytic_presentation import saved
    from tests.unit.test_official_web_commercial_routing import (
        web_comparisons,
        web_target,
    )
    from tests.unit.test_strategy_core import NOW

# Fixed fixture SQL, not an operator entry point.
# ruff: noqa: E501
TABLE_NAMES = (
    "product_job_events",
    "product_jobs",
    "automatic_research_plans",
    "daily_product_attempts",
    "uniform_research_policies",
    "uniform_research_control",
    "gamalytic_collection_events",
    "gamalytic_collection_phases",
    "gamalytic_collection_records",
    "gamalytic_allowance_requests",
    *TABLES,
)
CONSERVATION = (
    "SELECT jsonb_build_object("
    + ",".join(
        f"'{name}',(SELECT COALESCE(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)::text),'[]'::jsonb) FROM gmi.{name} t)"
        for name in TABLE_NAMES
    )
    + ")"
)


@contextmanager
def clocks(now: datetime) -> Any:
    delta = now - NOW
    with ExitStack() as stack:
        for name, module in tuple(sys.modules.items()):
            if name.startswith("tests.unit."):
                for field in ("NOW", "READY"):
                    stamp = getattr(module, field, None)
                    if isinstance(stamp, datetime):
                        stack.enter_context(patch.object(module, field, stamp + delta))
        yield


def definitions(proof: Proof) -> tuple[tuple[str, str], ...]:
    install(proof)
    bodies = (
        (
            "automatic_product_seconds(jsonb)",
            plans.seconds(
                commercial.seconds(news.seconds(timing.seconds(automatic.SECONDS)))
            ),
        ),
        (values.RISK_SIGNATURE, values.RISK),
        (input_sql.CAPTURE_SIGNATURE, sql.capture(input_sql.CAPTURE)),
        (target_sql.DERIVE_SIGNATURE, sql.target(target_sql.DERIVE)),
        (comparison_sql.SIGNATURE, sql.comparisons(comparison_sql.DERIVE)),
        (seal.EXPIRED_CAPTURE_SIGNATURE, sql.capture(seal.EXPIRED_CAPTURE)),
        (seal.READ_SIGNATURE, seal.READ),
        (report_sql.SIGNATURE, sql.report(report_sql.READ)),
        (strategy_sql.SIGNATURE, sql.strategy(strategy_sql.READ)),
    )
    proof.run(
        "exact-private-successors",
        seal.DDL
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in bodies
        )
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{name} FROM PUBLIC,gmi_authenticated_runtime;"
            for name, _ in bodies
        ),
        role="postgres",
    )
    return bodies


def reset_fixture(proof: Proof, label: str) -> None:
    proof.run(
        label,
        "TRUNCATE " + ",".join("gmi." + name for name in TABLE_NAMES),
        role="postgres",
    )


def expired_cases(proof: Proof, web: bool) -> None:
    began = datetime.now(UTC) - timedelta(seconds=160)
    with clocks(began):
        current = web_target() if web else inputs()
    seed(proof, current)
    proof.run(
        "synthetic-current-worker-renewal",
        "UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()+interval '60 seconds'",
        role="postgres",
    )
    execution = current.execution
    before = proof.run("expiry-before", CONSERVATION, role="postgres")
    proof.run(
        "expired-phase-cannot-use-live-input",
        context(current) + read(current),
        owner=1,
        error="P0001",
    )
    raw = proof.run(
        "expired-input-keeps-original-clocks",
        context(current) + "SELECT gmi.capture_expired_gamalytic_input("
        f"'{execution.owner_user_id}','{execution.attempt_id}',"
        f"'{execution.sha256}','commercial_target')",
        owner=1,
    )
    assert json.loads(raw) == snapshot(current)
    after = proof.run("expiry-after", CONSERVATION, role="postgres")
    assert json.loads(after) == json.loads(before)


def altered_hex(raw: str, field: str, value: str) -> str:
    data = json.loads(bytes.fromhex(raw))
    data[field] = value
    return encoded(data).encode().hex()


def target_cases(proof: Proof, web: bool) -> None:
    now = datetime.now(UTC) - timedelta(seconds=1)
    with clocks(now):
        current = web_target() if web else inputs()
    seed(proof, current)
    expected = snapshot(current)
    before = proof.run("target-before", CONSERVATION, role="postgres")
    for index in range(2):
        raw = proof.run(
            f"target-capture-replay-{index}", context(current) + read(current), owner=1
        )
        assert json.loads(raw) == expected
    derived(proof, current, now, "target-independent-derivation")
    for name, mutation in (
        ("worker", f"SET LOCAL app.product_job_worker='{identity(501)}';"),
        ("fence", "SET LOCAL app.product_job_fence='2';"),
        ("session", f"SET LOCAL app.password_session_id='{identity(401)}';"),
        ("authentication", "SET LOCAL test.authentication='deny';"),
        ("fees", "SET LOCAL test.fees='deny';"),
    ):
        proof.run(
            name + "-still-refused",
            context(current) + mutation + read(current),
            owner=1,
            error="P0001",
        )
    proof.run("foreign-owner", context(current) + read(current), owner=2, error="P0001")
    proof.run(
        "no-runtime-grant",
        context(current) + read(current),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    # Each rejected transaction rolls back the deliberately corrupt fixture.
    for column, hash_column, key, bad in (
        (
            "quote_content",
            "quote_sha256",
            "quote",
            "product-job-quote-v3" if web else "product-job-quote-v4",
        ),
        (
            "execution_checkpoint_content",
            "execution_checkpoint_sha256",
            "checkpoint",
            "product-job-checkpoint-v2" if web else "product-job-checkpoint-v3",
        ),
    ):
        raw = altered_hex(expected[key], "version", bad)
        mutation = f"UPDATE gmi.product_jobs SET {column}=decode('{raw}','hex'),{hash_column}=encode(sha256(decode('{raw}','hex')),'hex');"
        proof.run(
            key + "-version-pair-refused",
            mutation
            + "SET LOCAL ROLE gmi_auth_function_owner;"
            + context(current)
            + read(current),
            owner=1,
            role="postgres",
            error="P0001",
        )
    wrong = "automatic-product-v5" if web else "automatic-product-v6"
    proof.run(
        "budget-version-pair-refused",
        f"UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{{execution_budget,version}}','\"{wrong}\"');"
        + "SET LOCAL ROLE gmi_auth_function_owner;"
        + context(current)
        + read(current),
        owner=1,
        role="postgres",
        error="P0001",
    )
    bound = GamalyticPhaseBinding.bind(current.execution, current.bind(at=now))
    for key, bad in (
        (
            "policy",
            "uniform-research-policy-v8" if web else "uniform-research-policy-v9",
        ),
        ("version", "future-plan"),
    ):
        changed = deepcopy(expected)
        execution = json.loads(bytes.fromhex(changed["execution"]))
        if key == "policy":
            execution["policy"]["version"] = bad
        else:
            execution["version"] = bad
        changed["execution"] = encoded(execution).encode().hex()
        changed["execution_sha256"] = sha256(
            bytes.fromhex(changed["execution"])
        ).hexdigest()
        proof.run(
            key + "-derivation-refused",
            "SELECT gmi.derive_automatic_gamalytic_target("
            f"convert_from({bytea(changed)},'UTF8')::jsonb,'{bound.preview.operation_id}','{now.isoformat()}')",
            error="P0001",
        )
    after = proof.run("target-after", CONSERVATION, role="postgres")
    assert json.loads(before) == json.loads(after)


def comparison_current(value: Any, now: datetime) -> Inputs:
    execution = value.source.execution
    root = JointReportExport.model_validate_json(value.source.original_bytes)
    stored = StoredProductCommand(
        command=ReportJobCommand(
            report_language=None,
            identity=JointIdentityManifest(
                manifest_id=UUID(int=300),
                scope=root.descriptor.scope,
                verified_at=now,
                expires_at=now + timedelta(hours=1),
            ),
        )
    )
    return Inputs(
        execution,
        ProductExecutionContext(
            owner_user_id=execution.owner_user_id,
            attempt_id=execution.attempt_id,
            request_sha256=execution.request_sha256,
        ),
        execution.policy,
        value.source.attempt,
        ProductJobQuote.automatic(execution),
        value.checkpoint,
        stored,
        value.authorization,
    )


def comparison_cases(
    proof: Proof, web: bool
) -> tuple[Any, Inputs, GamalyticPhaseBinding]:
    now = datetime.now(UTC) - timedelta(seconds=35)
    with clocks(now):
        value = web_comparisons() if web else case()
    # The inherited B-only fixture bound its root at time zero. Give this
    # synthetic commercial-first history its phase order before seeding.
    source = value.source
    assert source.attempt.original is not None
    original = source.attempt.original.model_copy(
        update={"bound_at": now + timedelta(seconds=10)}
    )
    attempt = source.attempt.model_copy(update={"original": original})
    value = replace(value, source=replace(source, attempt=attempt))
    current = comparison_current(value, now)
    bound = GamalyticPhaseBinding.bind(
        current.execution, value.bind(now + (READY - NOW))
    )
    seed_saved(proof, value, current)
    execution = current.execution
    read_sql = (
        "SELECT gmi.read_automatic_gamalytic_comparison_input("
        f"'{execution.owner_user_id}','{execution.attempt_id}','{execution.sha256}')"
    )
    before = proof.run("comparison-before", CONSERVATION, role="postgres")
    captured = json.loads(
        proof.run("owned-comparison-capture", context(current) + read_sql, owner=1)
    )
    assert AutomaticNewsInput.capture(captured.pop("collection_input")) == value.source
    assert captured == snapshot(current)
    # Pure derivation uses fixture time, while owned binding uses database time.
    query = comparison_query(
        document(value),
        value.checkpoint.model_dump(mode="json"),
        bound.model_dump(mode="json"),
    )
    query = query.replace(READY.isoformat(), (now + (READY - NOW)).isoformat())
    raw = proof.run("independent-comparison", query, owner=1)
    assert GamalyticPhaseBinding.model_validate_json(raw) == bound
    proof.run(
        "comparison-fence-refused",
        context(current) + "SET LOCAL app.product_job_fence='2';" + read_sql,
        owner=1,
        error="P0001",
    )
    proof.run(
        "comparison-foreign-owner", context(current) + read_sql, owner=2, error="P0001"
    )
    after = proof.run("comparison-after-read", CONSERVATION, role="postgres")
    assert json.loads(before) == json.loads(after)
    for index in range(2):
        raw = proof.run(
            f"owned-binding-replay-{index}",
            context(current) + bind_sql(current, bound.model_dump(mode="json")),
            owner=1,
        )
        assert bytes.fromhex(raw) == encoded(bound.model_dump(mode="json")).encode()
    assert (
        proof.run(
            "binding-no-reservation",
            "SELECT count(*) FROM gmi.gamalytic_allowance_requests",
            role="postgres",
        )
        == "0"
    )
    return value, current, bound


def retained_reads(
    proof: Proof, value: Any, current: Inputs, comparison: GamalyticPhaseBinding
) -> None:
    execution = current.execution
    # Begin separate historical-read fixtures; binding proof above is retained.
    # No publisher or repair of a production record is asserted here.
    proof.run(
        "reset-synthetic-bindings-for-historical-read",
        "TRUNCATE gmi.gamalytic_collection_phases",
        role="postgres",
    )
    root = replace(
        current, attempt=product(execution), checkpoint=checkpoint(execution)
    )
    target = GamalyticPhaseBinding.bind(execution, root.bind(at=execution.created_at))
    results = (
        saved("target", phase_binding=target),
        saved("comparisons", phase_binding=comparison),
    )
    for result in results:
        binding = result.binding
        content = encoded(binding.model_dump(mode="json")).encode()
        result_bytes = encoded(result.model_dump(mode="json")).encode()
        proof.run(
            "seed-synthetic-terminal-result",
            "INSERT INTO gmi.gamalytic_collection_phases(owner_user_id,attempt_id,phase,operation_id,content,sha256,binding,registered_at,result_content,result_sha256,published_at) VALUES("
            + ",".join(
                literal(item)
                for item in (
                    execution.owner_user_id,
                    execution.attempt_id,
                    binding.preview.phase.phase,
                    binding.preview.operation_id,
                    content,
                    binding.sha256,
                    binding.model_dump(mode="json"),
                    binding.preview.phase.started_at,
                    result_bytes,
                    sha256(result_bytes).hexdigest(),
                    result.completed_at,
                )
            )
            + ") ON CONFLICT(owner_user_id,attempt_id,phase) DO UPDATE SET result_content=excluded.result_content,result_sha256=excluded.result_sha256,published_at=excluded.published_at",
            role="postgres",
        )
    original = value.source.attempt.original
    assert original is not None
    statement = f"SELECT gmi.read_saved_gamalytic_report('{execution.owner_user_id}','{original.report_id}')"
    strategy = f"SELECT jsonb_agg(jsonb_build_array(phase,encode(content,'hex')) ORDER BY phase) FROM gmi.read_saved_gamalytic_phases('{execution.owner_user_id}','{original.report_id}','{execution.attempt_id}','{execution.sha256}')"
    before = proof.run("saved-before", CONSERVATION, role="postgres")
    report = json.loads(proof.run("saved-report-read", statement, owner=1))
    expected = {
        result.binding.preview.phase.phase: encoded(result.model_dump(mode="json"))
        .encode()
        .hex()
        for result in results
    }
    assert report["execution_sha256"] == execution.sha256
    assert {row["phase"]: row["content"] for row in report["phases"]} == expected
    retained = json.loads(proof.run("saved-strategy-read", strategy, owner=1))
    assert len(retained) == 2
    assert dict(retained) == expected
    session = Mock()
    session.execute.return_value.scalar_one.return_value = report
    snapshot = PostgresqlCommercialReportRepository(
        session, execution.owner_user_id, lambda: None
    ).read_report(original.report_id)
    assert snapshot is not None and not snapshot.attempt.successful_report
    for channel in ("web", "pdf"):
        presented = snapshot.present(
            value.source.original_bytes,
            channel=channel,
            now=datetime.now(UTC),
            check=lambda: None,
        )
        assert all(row.state == "saved" for row in presented.phases)
    for label, query in (("report", statement), ("strategy", strategy)):
        proof.run(label + "-foreign-owner", query, owner=2, error="P0001")
        proof.run(
            label + "-authentication",
            "SET LOCAL test.authentication='deny';" + query,
            owner=1,
            error="P0001",
        )
    # A terminal phase at/after the immutable product deadline is invalid,
    # including expiry outcomes whose own phase deadline has already elapsed.
    late = results[1].model_dump(mode="json")
    late.update(
        version="gamalytic-phase-result-v3",
        completed_at=execution.deadline_at.isoformat().replace("+00:00", "Z"),
    )
    payload = encoded(late).encode()
    mutation = (
        "UPDATE gmi.gamalytic_collection_phases SET result_content="
        + literal(payload)
        + ",result_sha256='"
        + sha256(payload).hexdigest()
        + "',published_at="
        + literal(execution.deadline_at)
        + " WHERE phase='commercial_comparisons';"
    )
    for label, query in (("report", statement), ("strategy", strategy)):
        proof.run(
            label + "-past-original-product-deadline",
            mutation + "SET LOCAL ROLE gmi_auth_function_owner;" + query,
            owner=1,
            role="postgres",
            error="P0001",
        )
        proof.run(
            label + "-missing-stored-budget",
            "UPDATE gmi.daily_product_attempts SET state=state-'execution_budget';"
            + "SET LOCAL ROLE gmi_auth_function_owner;"
            + query,
            owner=1,
            role="postgres",
            error="P0001",
        )
        # Saved reads do not grant execution and do not require a live job.
        proof.run(
            label + "-after-lease-and-admission-ended",
            "UPDATE gmi.uniform_research_control SET enabled=false;"
            "UPDATE gmi.product_jobs SET lease_expires_at=claimed_at+interval '1 second';"
            "SET LOCAL ROLE gmi_auth_function_owner;" + query + ";ROLLBACK;",
            owner=1,
            role="postgres",
        )
    after_read = proof.run("saved-after", CONSERVATION, role="postgres")
    assert json.loads(before) == json.loads(after_read)


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    bodies = definitions(proof)
    for web in (False, True):
        target_cases(proof, web)
        reset_fixture(proof, "reset-live-target-fixture")
        expired_cases(proof, web)
        reset_fixture(proof, "reset-expired-target-fixture")
        value, current, comparison = comparison_cases(proof, web)
        retained_reads(proof, value, current, comparison)
        reset_fixture(proof, "reset-synthetic-saved-only")
    # Exact deployed body/privilege readback, not just adapter string inspection.
    for signature, body in bodies:
        declared = re.search(r"AS \$(\w+)\$(.*?)\$\1\$;", body, re.DOTALL)
        assert declared is not None
        readback = proof.run(
            "catalog-private-readback",
            "SELECT jsonb_build_object('body',p.prosrc,'public',EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,acldefault('f',p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE')) FROM pg_proc p WHERE p.oid="
            f"'gmi.{signature}'::regprocedure",
            role="postgres",
        )
        actual = json.loads(readback)
        assert actual["public"] is False and actual["runtime"] is False
        assert actual["body"] == declared.group(2)
    return {
        "status": "passed",
        "versions": ["v6", "v7"],
        "private_definitions": len(bodies),
        "calls": proof.calls,
        "limitations": "Synthetic parent/auth/fee and saved-result rows; no full worker, live provider, migration or production acceptance.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "calls"}))


if __name__ == "__main__":
    main()
