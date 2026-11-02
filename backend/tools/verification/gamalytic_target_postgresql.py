"""Networkless owned target derivation/registration and quota proof.

Uses actual first-phase read, lease, phase registry and commercial quota/journal
definitions. Password and daily-fee prerequisites remain the input proof's
explicit synthetic stubs. No provider dispatch, migration or runtime acceptance.
"""

# Reviewed fixed SQL uses synthetic rows only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_target_schema as sql,
)
from game_market_intel.storage.postgresql import gamalytic_allowance_schema as allowance
from game_market_intel.storage.postgresql import gamalytic_collection_schema as journal
from game_market_intel.storage.postgresql import gamalytic_phase_schema as phase
from game_market_intel.storage.postgresql import news_binding_values as values
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded, identity
from tools.verification.gamalytic_input_postgresql import (
    context,
    install,
    seed,
    shift,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import Inputs, changed_scope, inputs
    from test_commercial_product_phases import commercial_policy
    from test_edition_inherited_report import admission as inherited_admission
    from test_joint_game_evidence import scope
    from test_joint_neutral_identity import neutral_scope
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import Inputs, changed_scope, inputs
    from tests.unit.test_commercial_product_phases import commercial_policy
    from tests.unit.test_edition_inherited_report import (
        admission as inherited_admission,
    )
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_joint_neutral_identity import neutral_scope
    from tests.unit.test_strategy_core import NOW


def bytea(value: dict[str, Any]) -> str:
    return f"decode('{encoded(value).encode().hex()}','hex')"


def install_target(proof: Proof) -> None:
    install(proof)
    proof.run(
        "target-private-functions",
        values.CANONICAL
        + values.TIME
        + allowance.DDL
        + allowance.CONFIGURE
        + allowance.RESERVE
        + allowance.COMMAND
        + journal.DDL
        + journal.READ
        + journal.REGISTER
        + journal.COMMAND
        + phase.DDL
        + phase.VALIDATE
        + phase.READ
        + phase.REGISTER
        + phase.REGISTER_CALL
        + sql.DERIVE
        + sql.BIND
        + sql.RESERVE,
        role="postgres",
    )
    signatures = (
        values.CANONICAL_SIGNATURE,
        values.TIME_SIGNATURE,
        *allowance.FUNCTION_SIGNATURES,
        *journal.FUNCTION_SIGNATURES,
        *phase.FUNCTION_SIGNATURES,
        *sql.FUNCTION_SIGNATURES,
    )
    statements = [
        *allowance.security_statements(),
        *journal.security_statements(),
        *phase.security_statements(),
    ]
    for signature in signatures:
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
            )
        )
    statements.append(f"INSERT INTO gmi.users VALUES('{identity(3)}')")
    proof.run("target-private-ownership", ";".join(statements), role="postgres")


def build(
    policy: UniformResearchPolicy, at: datetime, owner: int, *, empty: bool = False
) -> Inputs:
    selected = scope(("igdb", "steam_store"), at=at)
    if empty:
        selected = JointScope.model_validate(
            {
                **selected.model_dump(),
                "bindings": tuple(
                    b for b in selected.bindings if b.stream != "steam_store"
                ),
            }
        )
    with patch("tests.unit.test_automatic_gamalytic_target.NOW", at):
        return inputs(selected, policy=policy, owner=owner, request=100 + owner)


def binding(case: Inputs, at: datetime) -> GamalyticPhaseBinding:
    return GamalyticPhaseBinding.bind(case.execution, case.bind(at=at))


def reserve(case: Inputs, content: dict[str, Any]) -> str:
    return (
        f"SELECT gmi.reserve_automatic_gamalytic_target('{case.context.owner_user_id}',"
        f"'{case.context.attempt_id}',{bytea(content)})"
    )


def derived(proof: Proof, case: Inputs, at: datetime, label: str) -> None:
    expected = binding(case, at)
    raw = proof.run(
        label,
        "SELECT gmi.derive_automatic_gamalytic_target("
        f"convert_from({bytea(snapshot(case))},'UTF8')::jsonb,"
        f"'{expected.preview.operation_id}','{at.isoformat()}')",
    )
    assert GamalyticPhaseBinding.model_validate_json(raw) == expected
    assert json.loads(raw) == expected.model_dump(mode="json")


def parity(proof: Proof) -> None:
    if TYPE_CHECKING:
        from test_gamalytic_catalog_identity import BAD_CHAINS, catalog_scope
    else:
        from tests.unit.test_gamalytic_catalog_identity import BAD_CHAINS, catalog_scope

    for kind in ("unknown", "base_game", "remake", "remaster", "port"):
        derived(
            proof,
            inputs(changed_scope(catalog_scope(), "igdb", game_type=kind)),
            NOW,
            "parity-catalog-" + kind,
        )
    for index, (stream, changes) in enumerate(BAD_CHAINS):
        derived(
            proof,
            inputs(changed_scope(catalog_scope(), stream, **changes)),
            NOW,
            "parity-invalid-catalog-" + str(index),
        )
    for translated in (False, True):
        derived(
            proof, inputs(translate=translated), NOW, f"parity-translation-{translated}"
        )
    for label, selected in (
        ("steam-native", neutral_scope("Steam")),
        ("inherited-base", inherited_admission().scope),
        (
            "selected-edition",
            changed_scope(
                scope(at=NOW), "igdb", game_type="version", edition="selected_edition"
            ),
        ),
        ("non-game", changed_scope(scope(at=NOW), "igdb", game_type="dlc")),
        (
            "unqualified-steam",
            changed_scope(scope(at=NOW), "steam_store", game_type="unknown"),
        ),
    ):
        derived(proof, inputs(selected), NOW, "parity-" + label)
    selected = scope(("igdb",), at=NOW)
    selected = JointScope.model_validate(
        {
            **selected.model_dump(),
            "bindings": tuple(
                b for b in selected.bindings if b.stream != "steam_store"
            ),
        }
    )
    derived(proof, inputs(selected), NOW, "parity-missing-steam")
    derived(
        proof,
        inputs(policy=commercial_policy(0, without_collection=True)),
        NOW,
        "parity-independent-gamalytic-permission",
    )
    case = inputs()
    document = snapshot(case)
    for label, path, replacement in (
        ("revoked", ("command", "identity", "revoked"), True),
        (
            "unknown-canonical",
            ("command", "identity", "scope", "research_object", "canonical_source"),
            "unknown",
        ),
        (
            "selected-hash",
            ("command", "identity", "scope", "research_object", "title"),
            "Changed title",
        ),
        (
            "manifest-expired",
            ("command", "identity", "expires_at"),
            (NOW + timedelta(seconds=1)).isoformat(),
        ),
    ):
        modified = deepcopy(document)
        command = json.loads(bytes.fromhex(modified["command"]))
        target = command
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = replacement
        content = encoded(command).encode()
        modified["command"] = content.hex()
        modified["command_sha256"] = sha256(content).hexdigest()
        proof.run(
            "derive-reject-" + label,
            "SELECT gmi.derive_automatic_gamalytic_target("
            f"convert_from({bytea(modified)},'UTF8')::jsonb,"
            f"'{binding(case, NOW).preview.operation_id}','{NOW.isoformat()}')",
            error="P0001",
        )


CONSERVATION = """SELECT jsonb_build_object(
    'jobs',(SELECT jsonb_agg(to_jsonb(j) ORDER BY owner_user_id) FROM gmi.product_jobs j),
    'plans',(SELECT jsonb_agg(to_jsonb(e) ORDER BY owner_user_id) FROM gmi.automatic_research_plans e),
    'attempts',(SELECT jsonb_agg(to_jsonb(a) ORDER BY owner_user_id) FROM gmi.daily_product_attempts a))"""


def verify_owned(proof: Proof, policy_hash: str) -> dict[str, Any]:
    now = datetime.now(UTC) - timedelta(seconds=1)
    policy_data = shift(commercial_policy().model_dump(), now - NOW)
    policy_data["gamalytic"]["supplier_allowance_sha256"] = policy_hash
    policy = UniformResearchPolicy.model_validate(policy_data)
    cases = (
        build(policy, now, 1),
        build(policy, now, 2, empty=True),
        build(policy, now, 3),
    )
    for case in cases:
        seed(proof, case)
    before = proof.run("owned-input-before", CONSERVATION, role="postgres")
    normal, empty, over = cases
    value = binding(normal, now).model_dump(mode="json")
    command = context(normal) + reserve(normal, value)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                lambda index: proof.run(f"same-call-race-{index}", command, owner=1),
                range(2),
            )
        )
    assert results[0] == results[1]
    record = GamalyticCollectionRecord.model_validate_json(results[0])
    assert record.revision == 1 and record.receipt.state == "reserved"
    assert record.allowance.state == "reserved"
    assert (
        proof.run(
            "identity-omission-no-reservation",
            context(empty)
            + reserve(empty, binding(empty, now).model_dump(mode="json")),
            owner=2,
        )
        == ""
    )
    raw = proof.run(
        "quota-exhausted-source-omission",
        context(over) + reserve(over, binding(over, now).model_dump(mode="json")),
        owner=3,
    )
    denied = GamalyticCollectionRecord.model_validate_json(raw)
    assert denied.receipt.state == "released" and denied.allowance.state == "denied"
    assert denied.receipt.outcome is not None
    assert denied.receipt.outcome.kind == "allowance_omission"
    for label, path, change in (
        ("owner", ("owner_user_id",), identity(2)),
        ("request", ("request_sha256",), "b" * 64),
        ("policy", ("policy_sha256",), "e" * 64),
        ("identity", ("preview", "identity_sha256"), "f" * 64),
        ("command", ("preview", "command_sha256"), "f" * 64),
        ("purchase", ("preview", "purchase_option_not_measured"), True),
        ("app", ("preview", "collection", "request", "steam_app_id"), 987),
        (
            "permission",
            ("preview", "collection", "permission", "authorization_reference"),
            "borrowed",
        ),
        ("allowance", ("preview", "collection", "supplier_allowance_sha256"), "e" * 64),
        (
            "renew-clock",
            ("preview", "phase", "deadline_at"),
            (now + timedelta(seconds=151)).isoformat(),
        ),
    ):
        modified = deepcopy(value)
        target = modified
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = change
        proof.run(
            "owned-reject-" + label,
            context(normal) + reserve(normal, modified),
            owner=1,
            error="P0001",
        )
    changed = deepcopy(value)
    changed["preview"]["operation_id"] = identity(999)
    changed["preview"]["collection"]["operation_id"] = identity(999)
    proof.run(
        "opaque-id-cannot-reset-inventory",
        context(normal) + reserve(normal, changed),
        owner=1,
        error="P0001",
    )
    for label, mutation in (
        ("fence", "SET LOCAL app.product_job_fence='2';"),
        ("authentication", "SET LOCAL test.authentication='deny';"),
        ("fee-guard", "SET LOCAL test.fees='deny';"),
    ):
        proof.run(
            label + "-no-reservation",
            context(normal) + mutation + reserve(normal, value),
            owner=1,
            error="P0001",
        )
    # A still-current session can be too short for the original phase.
    deadline = now + timedelta(seconds=100)
    short = (
        "UPDATE gmi.product_jobs SET session_deadline="
        + f"'{deadline.isoformat()}' "
        + f"WHERE owner_user_id='{identity(1)}';"
        + "SET LOCAL ROLE gmi_auth_function_owner;"
        + context(normal)
        + f"SET LOCAL app.password_deadline='{deadline.isoformat()}';"
        + reserve(normal, value)
    )
    proof.run(
        "short-session-cannot-register", short, owner=1, role="postgres", error="P0001"
    )
    for role, owner in (
        ("gmi_auth_function_owner", 2),
        ("gmi_authenticated_runtime", 1),
    ):
        proof.run(
            "no-cross-owner-or-runtime-grant-" + str(owner),
            command,
            owner=owner,
            role=role,
            error="P0001" if owner == 2 else "42501",
        )
    after = proof.run("owned-input-after", CONSERVATION, role="postgres")
    assert json.loads(before) == json.loads(after)
    readback = json.loads(
        proof.run(
            "independent-commercial-readback",
            """SELECT jsonb_build_object(
        'phases',(SELECT count(*) FROM gmi.gamalytic_collection_phases),
        'records',(SELECT count(*) FROM gmi.gamalytic_collection_records),
        'events',(SELECT count(*) FROM gmi.gamalytic_collection_events),
        'reserved',(SELECT count(*) FROM gmi.gamalytic_allowance_requests WHERE state='reserved'),
        'denied',(SELECT count(*) FROM gmi.gamalytic_allowance_requests WHERE state='denied'),
        'dispatched',(SELECT count(*) FROM gmi.gamalytic_allowance_requests WHERE dispatched_at IS NOT NULL),
        'results',(SELECT count(*) FROM gmi.daily_product_attempts WHERE state->'result'<>'null'::jsonb),
        'runtime_execute',has_function_privilege('gmi_authenticated_runtime',
            'gmi.reserve_automatic_gamalytic_target(uuid,uuid,bytea)','EXECUTE'))""",
            role="postgres",
        )
    )
    assert readback == {
        "phases": 3,
        "records": 2,
        "events": 2,
        "reserved": 1,
        "denied": 1,
        "dispatched": 0,
        "results": 0,
        "runtime_execute": False,
    }
    catalog = {}
    for signature, source, delimiter in (
        (sql.DERIVE_SIGNATURE, sql.DERIVE, "$gamalytic_target_derive$"),
        (sql.BIND_SIGNATURE, sql.BIND, "$gamalytic_target_bind$"),
        (sql.RESERVE_SIGNATURE, sql.RESERVE, "$gamalytic_target_reserve$"),
    ):
        actual = proof.run(
            "body-" + signature.split("(")[0],
            f"SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex') FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure",
            role="postgres",
        )
        assert actual == sha256(source.split(delimiter)[1].encode()).hexdigest()
        catalog[signature] = actual
    return {
        "input_sha256": sha256(before.encode()).hexdigest(),
        "unchanged_jobs_plans_attempts": [3, 3, 3],
        "commercial": readback,
        "catalog": catalog,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    proof.check_container()
    install_target(proof)
    policy_hash = proof.configure(1, True, 1)
    parity(proof)
    result = verify_owned(proof, policy_hash)
    summary = {
        "status": "passed",
        "operations": len(proof.calls),
        **result,
        "synthetic_prerequisites": ["password", "daily_fee_guard"],
        "dispatch_or_migration_acceptance": False,
    }
    args.output.write_text(
        json.dumps({"summary": summary, "calls": proof.calls}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
