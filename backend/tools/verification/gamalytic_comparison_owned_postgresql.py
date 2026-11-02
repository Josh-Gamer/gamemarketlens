"""Networkless owned comparison proof; no provider, production or migration.

Actual lease, capture, B reader, derivation, phase and quota functions run against
synthetic saved row projections. Password/fee prerequisites are explicit stubs.
Full predecessor constraints, runtime dispatch and adoption remain separate.
"""

# Fixed synthetic SQL is intentionally readable.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch
from uuid import UUID

from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.joint_contract import JointIdentityManifest
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_comparison_owned as owned,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_comparison_schema as derive,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_input_schema as capture,
)
from game_market_intel.storage.postgresql import automatic_news_input_schema as news
from game_market_intel.storage.postgresql import news_binding_values as values
from game_market_intel.storage.postgresql import news_competition_identity as identities
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded, identity
from tools.verification.gamalytic_comparison_postgresql import document
from tools.verification.gamalytic_input_postgresql import binary, context, seed
from tools.verification.gamalytic_target_postgresql import (
    CONSERVATION,
    bytea,
    install_target,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import Case, case, failed_discovery
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import Inputs
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_comparisons import (
        Case,
        case,
        failed_discovery,
    )
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import Inputs
    from tests.unit.test_strategy_core import NOW

# These are projection tables for the actual B snapshot query, not a replacement
# schema or proof of publication through the complete B runtime.
TABLES = {
    "automatic_reports": "owner_user_id uuid,report_id text,lifecycle_state text,report_family text",
    "automatic_report_artifacts": "owner_user_id uuid,report_id text,artifact_kind text,content bytea,sha256 text",
    "automatic_collection_targets": "owner_user_id uuid,attempt_id uuid,run_id uuid,content bytea,sha256 text,binding jsonb",
    "automatic_strategy_originals": "owner_user_id uuid,attempt_id uuid,run_id uuid,content bytea,sha256 text,binding jsonb",
    "automatic_collection_candidates": "owner_user_id uuid,run_id uuid,parent_sha256 text,content bytea,sha256 text,binding jsonb,prior_receipts jsonb,discovery_sha256 text,discovery_bytes_sha256 text",
    "automatic_collection_discovery": "owner_user_id uuid,run_id uuid,content bytea,sha256 text,retention_until timestamptz",
    "competition_collection_runs": "owner_user_id uuid,run_id uuid,product_attempt_id uuid,product_request_sha256 text,report_id text,original_sha256 text,state text,binding_sha256 text,plan jsonb,collection_receipts jsonb,created_at timestamptz,updated_at timestamptz,deadline_at timestamptz,closed_at timestamptz,bundle_sha256 text",
    "competition_collection_artifacts": "owner_user_id uuid,run_id uuid,content bytea,sha256 text,retention_until timestamptz",
    "competition_collection_inputs": "owner_user_id uuid,run_id uuid,report_id text,original_sha256 text",
}


def install(proof: Proof, *, prepared: bool = False) -> None:
    if not prepared:
        install_target(proof)
    ddl = (
        ";".join(
            f"CREATE TABLE gmi.{name}({columns})" for name, columns in TABLES.items()
        )
        + ";"
    )
    proof.run(
        "comparison-owned-definitions",
        ddl
        + news.READ
        + values.IDENTITY
        + identities.VALIDATE
        + derive.DERIVE
        + owned.READ
        + owned.BIND
        + owned.RESERVE,
        role="postgres",
    )
    statements: list[str] = []
    for table in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"CREATE POLICY owned ON gmi.{table} TO gmi_auth_function_owner "
                "USING(owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid)",
                f"GRANT SELECT ON gmi.{table} TO gmi_auth_function_owner",
            )
        )
    for signature in (
        news.SIGNATURE,
        values.IDENTITY_SIGNATURE,
        identities.SIGNATURE,
        derive.SIGNATURE,
        *owned.FUNCTION_SIGNATURES,
    ):
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
            )
        )
    proof.run("comparison-private-ownership", ";".join(statements), role="postgres")


def fixture(
    owner: int, now: datetime, policy_hash: str, *, empty: bool = False
) -> tuple[Case, Inputs, GamalyticPhaseBinding]:
    # Move only synthetic fixture clocks; SQL always uses the real database clock.
    module = sys.modules["tests.unit.test_automatic_gamalytic_comparisons"]
    policy_factory = module.commercial_policy

    def policy(maximum: int) -> UniformResearchPolicy:
        value = policy_factory(maximum).model_dump()
        value["gamalytic"]["supplier_allowance_sha256"] = policy_hash
        return UniformResearchPolicy.model_validate(value)

    with ExitStack() as stack:
        for name, imported in tuple(sys.modules.items()):
            if not name.startswith("tests.unit."):
                continue
            for field in ("NOW", "READY"):
                stamp = getattr(imported, field, None)
                if isinstance(stamp, datetime):
                    stack.enter_context(
                        patch.object(imported, field, stamp + (now - NOW))
                    )
        stack.enter_context(patch.object(module, "commercial_policy", policy))
        value = case(owner=owner)
        if empty:
            value = failed_discovery(value)
        phase = GamalyticPhaseBinding.bind(
            value.source.execution, value.bind(now + timedelta(seconds=31))
        )
        plan = value.source.execution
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
        current = Inputs(
            plan,
            module.context(owner),
            plan.policy,
            value.source.attempt,
            ProductJobQuote.automatic(plan),
            value.checkpoint,
            stored,
            value.authorization,
        )
        return value, current, phase


def literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bytes):
        return binary(value.hex())
    if isinstance(value, (dict, list)):
        content = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        return f"convert_from({binary(content.encode().hex())},'UTF8')::jsonb"
    return "'" + str(value).replace("'", "''") + "'"


def seed_saved(proof: Proof, value: Case, current: Inputs) -> None:
    seed(proof, current)
    seed_saved_evidence(proof, value)


def seed_saved_evidence(
    proof: Proof, value: Case, *, include_root: bool = True
) -> None:
    """Synthetic B rows only; callers separately own request and root publication."""
    data = document(value)
    source = value.source
    assert (
        source.attempt.original
        and source.candidate
        and source.collection
        and source.bundle
    )
    owner = str(source.execution.owner_user_id)
    request = str(source.execution.attempt_id)
    run = str(source.run_id)
    report = source.attempt.original.report_id
    root_hash = source.attempt.original.content_sha256
    receipt = source.collection.model_dump(mode="json")
    rows = {
        "automatic_reports": (owner, report, "active", "joint_game_evidence"),
        "automatic_report_artifacts": (
            owner,
            report,
            "json",
            source.original_bytes,
            root_hash,
        ),
        "automatic_collection_targets": (
            owner,
            request,
            run,
            bytes.fromhex(data["target"]),
            source.target.sha256,
            source.target.model_dump(mode="json"),
        ),
        "automatic_collection_candidates": (
            owner,
            run,
            source.target.sha256,
            bytes.fromhex(data["candidate"]),
            source.candidate.sha256,
            source.candidate.model_dump(mode="json"),
            data["prior_receipts"],
            source.candidate.discovery_sha256,
            sha256(bytes.fromhex(data["discovery"])).hexdigest()
            if source.discovery
            else None,
        ),
        "competition_collection_runs": (
            owner,
            run,
            request,
            source.execution.request_sha256,
            report,
            root_hash,
            "collected",
            source.candidate.sha256,
            receipt["plan"],
            receipt["collection_receipts"],
            receipt["created_at"],
            receipt["updated_at"],
            receipt["deadline_at"],
            receipt["closed_at"],
            source.bundle.sha256,
        ),
        "competition_collection_artifacts": (
            owner,
            run,
            bytes.fromhex(data["bundle"]),
            source.bundle.sha256,
            None,
        ),
        "competition_collection_inputs": (owner, run, report, root_hash),
    }
    if source.discovery:
        raw = bytes.fromhex(data["discovery"])
        rows["automatic_collection_discovery"] = (
            owner,
            run,
            raw,
            sha256(raw).hexdigest(),
            None,
        )
    commands = [
        f"INSERT INTO gmi.{table}("
        + ",".join(column.split()[0] for column in TABLES[table].split(","))
        + ") VALUES("
        + ",".join(literal(v) for v in row)
        + ")"
        for table, row in rows.items()
        if include_root
        or table not in {"automatic_reports", "automatic_report_artifacts"}
    ]
    proof.run(f"seed-saved-{owner}", ";".join(commands), role="postgres")


def bind_sql(current: Inputs, phase: dict[str, Any]) -> str:
    return "SELECT encode(gmi.bind_automatic_gamalytic_comparisons(" + (
        f"'{current.execution.owner_user_id}','{current.execution.attempt_id}',{bytea(phase)}),'hex')"
    )


def reserve_sql(current: Inputs, phase: dict[str, Any], operation: str) -> str:
    return "SELECT gmi.reserve_automatic_gamalytic_comparison(" + (
        f"'{current.execution.owner_user_id}','{current.execution.attempt_id}',{bytea(phase)},'{operation}')"
    )


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    return verify_owned(proof)


def verify_owned(proof: Proof) -> dict[str, Any]:
    """Run against the prepared private fixture, without reinstalling it."""
    policy_hash = proof.configure(1, True, 2)
    now = datetime.now(UTC) - timedelta(seconds=35)
    fixtures = tuple(
        fixture(owner, now, policy_hash, empty=owner == 1) for owner in (1, 2, 3)
    )
    for value, current, _phase in fixtures:
        seed_saved(proof, value, current)
    before = proof.run("owned-state-before", CONSERVATION, role="postgres")
    b_query = (
        "SELECT jsonb_build_object("
        + ",".join(
            f"'{table}',(SELECT jsonb_agg(to_jsonb(t) ORDER BY owner_user_id) FROM gmi.{table} t)"
            for table in TABLES
        )
        + ")"
    )
    saved_before = proof.run("saved-B-before", b_query, role="postgres")
    for value, current, phase in fixtures:
        plan = current.execution
        captured = json.loads(
            proof.run(
                "owned-comparison-input",
                context(current)
                + f"SELECT gmi.read_automatic_gamalytic_comparison_input('{plan.owner_user_id}','{plan.attempt_id}','{plan.sha256}')",
                owner=plan.owner_user_id.int,
            )
        )
        collection_input = captured.pop("collection_input")
        assert captured == snapshot(current)
        assert AutomaticNewsInput.capture(collection_input) == value.source
        bound = proof.run(
            "bind-without-reserving",
            context(current) + bind_sql(current, phase.model_dump(mode="json")),
            owner=plan.owner_user_id.int,
        )
        assert bound == encoded(phase.model_dump(mode="json")).encode().hex()
    counts = proof.run(
        "binding-has-no-quota",
        "SELECT count(*) FROM gmi.gamalytic_allowance_requests",
        role="postgres",
    )
    assert counts == "0"
    _value, normal, phase = fixtures[1]
    payload = phase.model_dump(mode="json")
    command = context(normal) + reserve_sql(
        normal, payload, str(phase.calls[0].operation_id)
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        race = list(
            pool.map(
                lambda index: proof.run(
                    f"same-comparison-race-{index}", command, owner=2
                ),
                range(2),
            )
        )
    assert race[0] == race[1]
    first = GamalyticCollectionRecord.model_validate_json(race[0])
    assert first.revision == 1 and first.receipt.state == "reserved"
    assert first.allowance.state == "reserved"
    assert (
        proof.run(
            "one-call-only",
            "SELECT count(*) FROM gmi.gamalytic_allowance_requests",
            role="postgres",
        )
        == "1"
    )
    dispatched = GamalyticCollectionRecord.model_validate_json(
        proof.run(
            "synthetic-dispatch-no-provider",
            f"SELECT gmi.gamalytic_collection_command_internal('{first.binding.owner_user_id}','{first.binding.operation_id}',"
            f"'{first.binding.sha256}',{first.revision},'dispatch',NULL)",
            owner=2,
        )
    )
    assert (
        dispatched.receipt.state == "dispatched"
        and dispatched.allowance.state == "dispatched"
    )
    replay = GamalyticCollectionRecord.model_validate_json(
        proof.run("unknown-dispatch-replay", command, owner=2)
    )
    assert replay == dispatched
    for index, call in enumerate(phase.calls[1:], 1):
        result = GamalyticCollectionRecord.model_validate_json(
            proof.run(
                f"next-comparison-{index}",
                context(normal) + reserve_sql(normal, payload, str(call.operation_id)),
                owner=2,
            )
        )
        assert result.binding == call
        assert result.allowance.state == ("reserved" if index == 1 else "denied")
        assert result.receipt.state == ("reserved" if index == 1 else "released")
        if index == 2:
            assert (
                result.receipt.outcome
                and result.receipt.outcome.kind == "allowance_omission"
            )
    _value, other, other_phase = fixtures[2]
    denied = GamalyticCollectionRecord.model_validate_json(
        proof.run(
            "shared-cap-other-owner",
            context(other)
            + reserve_sql(
                other,
                other_phase.model_dump(mode="json"),
                str(other_phase.calls[0].operation_id),
            ),
            owner=3,
        )
    )
    assert denied.allowance.state == "denied"
    _value, empty, empty_phase = fixtures[0]
    assert not empty_phase.calls
    proof.run(
        "empty-cannot-invent-call",
        context(empty)
        + reserve_sql(empty, empty_phase.model_dump(mode="json"), identity(990)),
        owner=1,
        error="P0001",
    )
    for label, path, changed in (
        (
            "identity",
            ("preview", "subjects", 0, "collection", "identity_sha256"),
            "f" * 64,
        ),
        (
            "supplier-id",
            ("preview", "subjects", 0, "collection", "request", "steam_app_id"),
            9876,
        ),
        (
            "permission",
            (
                "preview",
                "subjects",
                0,
                "collection",
                "permission",
                "authorization_reference",
            ),
            "borrowed",
        ),
        ("parent-bundle", ("preview", "bundle_sha256"), "b" * 64),
        ("request", ("request_sha256",), "b" * 64),
        ("owner", ("owner_user_id",), identity(3)),
    ):
        modified = deepcopy(payload)
        target: Any = modified
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = changed
        proof.run(
            "reject-" + label,
            context(normal) + bind_sql(normal, modified),
            owner=2,
            error="P0001",
        )
    for label, mutation in (
        ("worker", f"SET LOCAL app.product_job_worker='{identity(501)}';"),
        ("fence", "SET LOCAL app.product_job_fence='2';"),
        ("session", f"SET LOCAL app.password_session_id='{identity(401)}';"),
        ("fee-protection", "SET LOCAL test.fees='deny';"),
        ("authentication", "SET LOCAL test.authentication='deny';"),
    ):
        proof.run(
            "reject-" + label,
            context(normal)
            + mutation
            + reserve_sql(normal, payload, str(phase.calls[0].operation_id)),
            owner=2,
            error="P0001",
        )
    return finish(proof, fixtures, before, saved_before, b_query, command)


def finish(
    proof: Proof,
    fixtures: tuple[tuple[Case, Inputs, GamalyticPhaseBinding], ...],
    before: str,
    saved_before: str,
    b_query: str,
    command: str,
) -> dict[str, Any]:
    _value, normal, phase = fixtures[1]
    for label, mutation in (
        (
            "cancelled",
            "UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp()",
        ),
        (
            "lease-expired",
            "UPDATE gmi.product_jobs SET lease_expires_at=claimed_at+interval '1 millisecond'",
        ),
        (
            "session-expired",
            "UPDATE gmi.product_jobs SET session_deadline=clock_timestamp()-interval '1 second'",
        ),
        (
            "session-too-short",
            "UPDATE gmi.product_jobs SET session_deadline=clock_timestamp()+interval '10 seconds'",
        ),
        ("policy-disabled", "UPDATE gmi.uniform_research_control SET enabled=false"),
        ("root-deleted", "UPDATE gmi.automatic_reports SET lifecycle_state='deleted'"),
        (
            "root-bytes",
            "UPDATE gmi.automatic_report_artifacts SET content=decode('7b7d','hex')",
        ),
        ("missing-B-input", "DELETE FROM gmi.competition_collection_inputs"),
        (
            "unfinished-B",
            "UPDATE gmi.competition_collection_runs SET state='collecting'",
        ),
        (
            "B-binding",
            "UPDATE gmi.competition_collection_runs SET binding_sha256=repeat('0',64)",
        ),
        (
            "B-retention",
            "UPDATE gmi.competition_collection_artifacts SET retention_until=clock_timestamp()-interval '1 second'",
        ),
        (
            "checkpoint-hash",
            "UPDATE gmi.product_jobs SET execution_checkpoint_sha256=repeat('0',64)",
        ),
        (
            "later-stage-dispatched",
            "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{stages,2,state}','\"claimed\"'::jsonb)",
        ),
    ):
        proof.run(
            "reject-" + label,
            f"SET LOCAL app.current_user_id='{identity(2)}';"
            + mutation
            + ";"
            + command,
            role="postgres",
            error="23514" if label == "checkpoint-hash" else "P0001",
        )
        if label == "checkpoint-hash":
            assert "product_job_checkpoint_bytes" in proof.calls[-1]["stderr"]
    proof.run("cross-owner", command, owner=3, error="P0001")
    proof.run(
        "runtime-ungranted",
        command,
        owner=2,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "comparison-cannot-use-target-entry",
        context(normal)
        + (
            f"SELECT gmi.read_automatic_gamalytic_input('{identity(2)}','{normal.execution.attempt_id}','{normal.execution.sha256}')"
        ),
        owner=2,
        error="P0001",
    )
    for literal_phase in ("NULL", "'news'"):
        proof.run(
            "unknown-phase-rejected",
            context(normal)
            + (
                f"SELECT gmi.capture_automatic_gamalytic_input('{identity(2)}','{normal.execution.attempt_id}','{normal.execution.sha256}',{literal_phase})"
            ),
            owner=2,
            error="P0001",
        )
    changed = phase.model_dump(mode="json")
    changed["preview"]["operation_id"] = identity(991)
    proof.run(
        "phase-id-cannot-replace-inventory",
        context(normal) + bind_sql(normal, changed),
        owner=2,
        error="P0001",
    )
    assert proof.run("owned-state-after", CONSERVATION, role="postgres") == before
    assert proof.run("saved-B-after", b_query, role="postgres") == saved_before
    audit = json.loads(
        proof.run(
            "journal-quota-independent-readback",
            """
        SELECT jsonb_build_object(
            'phases',(SELECT count(*) FROM gmi.gamalytic_collection_phases),
            'journal',(SELECT jsonb_agg(jsonb_build_object('version','gamalytic-collection-record-v1',
                'binding',r.binding,'revision',r.revision,'receipt',r.receipt,
                'snapshot',r.snapshot,'allowance',to_jsonb(q)) ORDER BY r.operation_id)
                FROM gmi.gamalytic_collection_records r JOIN gmi.gamalytic_allowance_requests q USING(operation_id)),
            'quota',(SELECT jsonb_agg(to_jsonb(q) ORDER BY operation_id) FROM gmi.gamalytic_allowance_requests q))
        """,
            role="postgres",
        )
    )
    assert audit["phases"] == 3
    records = [
        GamalyticCollectionRecord.model_validate_json(encoded(row))
        for row in audit["journal"]
    ]
    assert len(records) == len(audit["quota"]) == 4
    assert sorted(r.receipt.state for r in records) == [
        "dispatched",
        "released",
        "released",
        "reserved",
    ]
    assert sorted(r.allowance.state for r in records) == [
        "denied",
        "denied",
        "dispatched",
        "reserved",
    ]
    for row in records:
        quota = next(
            q
            for q in audit["quota"]
            if q["operation_id"] == str(row.binding.operation_id)
        )
        assert type(row.allowance).model_validate_json(encoded(quota)) == row.allowance
    catalog = {}
    for signature, definition, tag in (
        (capture.CAPTURE_SIGNATURE, capture.CAPTURE, "$gamalytic_input_capture$"),
        (capture.SIGNATURE, capture.TARGET, "$gamalytic_input_read$"),
        (owned.READ_SIGNATURE, owned.READ, "$gamalytic_comparison_read$"),
        (owned.BIND_SIGNATURE, owned.BIND, "$gamalytic_comparison_bind$"),
        (owned.RESERVE_SIGNATURE, owned.RESERVE, "$gamalytic_comparison_reserve$"),
    ):
        observed = json.loads(
            proof.run(
                "independent-function-readback",
                f"""
            SELECT jsonb_build_object('body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
                'definer',prosecdef,'owner',pg_get_userbyid(proowner),'config',proconfig,
                'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
                'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
            FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure
            """,
                role="postgres",
            )
        )
        assert observed == dict(
            body_sha256=sha256(definition.split(tag)[1].encode()).hexdigest(),
            definer=True,
            owner="gmi_auth_function_owner",
            config=["search_path=pg_catalog, gmi, pg_temp"],
            runtime_execute=False,
            public_execute=False,
        )
        catalog[signature] = observed
    return dict(
        status="passed",
        operations=len(proof.calls),
        unchanged_jobs_plans_attempts=3,
        input_sha256=sha256(before.encode()).hexdigest(),
        saved_B_sha256=sha256(saved_before.encode()).hexdigest(),
        journal_states=[r.receipt.state for r in records],
        catalog=catalog,
        synthetic_prerequisites=["password", "daily_fee_guard", "B_row_projections"],
        dispatch_migration_or_production_acceptance=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(
        json.dumps({"summary": result, "calls": proof.calls}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
