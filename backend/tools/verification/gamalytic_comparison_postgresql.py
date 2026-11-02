"""Independent PostgreSQL/Python comparison derivation, with no provider access.

Pure derivation only: synthetic saved inputs replace the later guarded capture.
This does not test owned capture, current dispatch, quota reservation, a complete
migration or production adoption. All input/output rows are conserved.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_comparison_schema as sql,
)
from game_market_intel.storage.postgresql import news_binding_values as values
from game_market_intel.storage.postgresql import news_competition_identity as identities
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import (
        READY,
        Case,
        case,
        changed_identity,
        failed_discovery,
        missing_profile,
        republish,
    )
else:
    from tests.unit.test_automatic_gamalytic_comparisons import (
        READY,
        Case,
        case,
        changed_identity,
        failed_discovery,
        missing_profile,
        republish,
    )


def json_sql(value: dict[str, Any]) -> str:
    return (
        f"convert_from(decode('{encoded(value).encode().hex()}','hex'),'UTF8')::jsonb"
    )


def document(value: Case) -> dict[str, Any]:
    saved = value.source
    assert saved.candidate and saved.collection and saved.bundle
    assert saved.prior_receipts is not None
    return dict(
        execution=encoded(saved.execution.model_dump(mode="json")).encode().hex(),
        attempt=saved.attempt.model_dump(mode="json"),
        original=saved.original_bytes.hex(),
        target=encoded(saved.target.model_dump(mode="json")).encode().hex(),
        run_id=str(saved.run_id),
        candidate=encoded(saved.candidate.model_dump(mode="json")).encode().hex(),
        prior_receipts=[r.model_dump(mode="json") for r in saved.prior_receipts],
        discovery=encoded(saved.discovery.model_dump(mode="json")).encode().hex()
        if saved.discovery
        else None,
        collection=saved.collection.model_dump(mode="json"),
        bundle=encoded(saved.bundle.model_dump(mode="json")).encode().hex(),
    )


def install(proof: Proof) -> None:
    proof.run(
        "comparison-pure-definitions",
        """
        CREATE SCHEMA gmi;
        CREATE ROLE gmi_auth_function_owner NOLOGIN;
        CREATE ROLE gmi_authenticated_runtime NOLOGIN;
        GRANT USAGE ON SCHEMA gmi TO gmi_auth_function_owner,gmi_authenticated_runtime;
        CREATE TABLE gmi.comparison_test_inputs(
            label text PRIMARY KEY, input jsonb, checkpoint jsonb, expected jsonb);
        GRANT SELECT ON gmi.comparison_test_inputs TO gmi_auth_function_owner;
        """
        + values.CANONICAL
        + values.TIME
        + values.IDENTITY
        + identities.VALIDATE
        + sql.DERIVE,
        role="postgres",
    )
    signatures = (
        values.CANONICAL_SIGNATURE,
        values.TIME_SIGNATURE,
        values.IDENTITY_SIGNATURE,
        identities.SIGNATURE,
        sql.SIGNATURE,
    )
    statements: list[str] = []
    for signature in signatures:
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
            )
        )
    proof.run("comparison-private-functions", ";".join(statements), role="postgres")


def operations(expected: dict[str, Any]) -> dict[str, str]:
    return {
        s["collection"]["request"]["subject_id"]: s["collection"]["operation_id"]
        for s in expected["preview"]["subjects"]
        if s["collection"] is not None
    }


def query(
    inputs: dict[str, Any],
    checkpoint: dict[str, Any],
    expected: dict[str, Any],
    calls: dict[str, str] | None = None,
) -> str:
    return (
        "SELECT gmi.derive_automatic_gamalytic_comparisons("
        f"{json_sql(inputs)},{json_sql(checkpoint)},"
        f"'{expected['preview']['operation_id']}',"
        f"{json_sql(operations(expected) if calls is None else calls)},"
        f"'{READY.isoformat()}')"
    )


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    return verify_inputs(proof)


def verify_inputs(proof: Proof, *, existing: bool = False) -> dict[str, Any]:
    """Reuse only independently identical snapshots after a preserved failure."""
    proof.check_container()
    variants = [
        (f"owner-{owner}-cap-{maximum}", case(maximum, owner=owner))
        for owner in (1, 2)
        for maximum in (1, 2, 3)
    ]
    variants.extend(
        (kind, changed_identity(case(), kind))
        for kind in (
            "missing",
            "ambiguous",
            "nonbase",
            "unqualified",
            "duplicate",
            "target",
        )
    )
    variants.extend(
        (
            ("profile-failure", missing_profile(case())),
            ("discovery-failure", failed_discovery(case())),
        )
    )
    normal = case()
    assert normal.source.collection and normal.source.bundle
    for state in ("transport_timeout", "transport_failure", "released"):
        rows = tuple(
            CollectionReceipt.model_validate(
                {
                    **r.model_dump(),
                    "state": state,
                    "observation": None,
                    "spent_usd_nano": None if state == "released" else 0,
                }
            )
            if r.call.stage == "history"
            else r
            for r in normal.source.collection.collection_receipts
        )
        variants.append(
            (
                f"independent-history-{state}",
                republish(normal, normal.source.bundle.model_dump(), rows),
            )
        )
    # A simulated transport records real elapsed_ms. Replay the saved snapshot,
    # not a second transport run whose elapsed observation may legitimately differ.
    if existing:
        saved_rows = json.loads(
            proof.run(
                "read-existing-synthetic-snapshots",
                "SELECT jsonb_agg(jsonb_build_object('label',label,'input',input,"
                "'checkpoint',checkpoint) ORDER BY label) "
                "FROM gmi.comparison_test_inputs",
            )
        )
        known = dict(variants)
        assert {r["label"] for r in saved_rows} == set(known)
        variants = [
            (
                r["label"],
                Case(
                    AutomaticNewsInput.capture(r["input"]),
                    ProductJobCheckpoint.model_validate_json(encoded(r["checkpoint"])),
                    known[r["label"]].authorization,
                ),
            )
            for r in saved_rows
        ]
    statements = []
    inventory_rows = []
    for label, fixture in variants:
        expected = GamalyticPhaseBinding.bind(
            fixture.source.execution, fixture.bind()
        ).model_dump(mode="json")
        checkpoint = fixture.checkpoint.model_dump(mode="json")
        inventory_rows.append(
            dict(
                label=label,
                input_hash=sha256(encoded(document(fixture)).encode()).hexdigest(),
                checkpoint_hash=sha256(encoded(checkpoint).encode()).hexdigest(),
                expected_hash=sha256(encoded(expected).encode()).hexdigest(),
            )
        )
        statements.append(
            f"INSERT INTO gmi.comparison_test_inputs VALUES('{label}',"
            f"{json_sql(document(fixture))},{json_sql(checkpoint)},"
            f"{json_sql(expected)})"
        )
    if not existing:
        proof.run(
            "comparison-synthetic-snapshots", ";".join(statements), role="postgres"
        )
    inventory_query = (
        "SELECT jsonb_agg(jsonb_build_object('label',label,'input_hash',"
        "encode(sha256(gmi.news_binding_canonical(input,0)),'hex'),"
        "'checkpoint_hash',encode(sha256(gmi.news_binding_canonical(checkpoint,0)),'hex'),"
        "'expected_hash',encode(sha256(gmi.news_binding_canonical(expected,0)),'hex'))"
        " ORDER BY label) FROM gmi.comparison_test_inputs"
    )
    before = proof.run("independent-snapshot-before", inventory_query)
    assert json.loads(before) == sorted(inventory_rows, key=lambda row: row["label"])
    for label, _ in variants:
        raw = proof.run(
            f"parity-{label}",
            "SELECT gmi.derive_automatic_gamalytic_comparisons(input,checkpoint,"
            "(expected#>>'{preview,operation_id}')::uuid,COALESCE("
            "(SELECT jsonb_object_agg(s#>>'{collection,request,subject_id}',"
            "s#>'{collection,operation_id}') FROM jsonb_array_elements("
            "expected#>'{preview,subjects}') s WHERE s->'collection'<>'null'::jsonb),"
            f"'{{}}'::jsonb),'{READY.isoformat()}') "
            f"FROM gmi.comparison_test_inputs WHERE label='{label}'",
        )
        compared = GamalyticPhaseBinding.bind(
            dict(variants)[label].source.execution, dict(variants)[label].bind()
        )
        assert GamalyticPhaseBinding.model_validate_json(raw) == compared
        assert json.loads(raw) == compared.model_dump(mode="json")

    expected = GamalyticPhaseBinding.bind(
        normal.source.execution, normal.bind()
    ).model_dump(mode="json")
    inputs = document(normal)
    cp = normal.checkpoint.model_dump(mode="json")
    for field in ("candidate", "bundle", "collection", "prior_receipts", "original"):
        altered = deepcopy(inputs)
        altered[field] = None
        proof.run(
            f"reject-missing-{field}", query(altered, cp, expected), error="P0001"
        )
    for field, value in (
        ("owner_user_id", "00000000-0000-0000-0000-000000000002"),
        ("run_id", "00000000-0000-0000-0000-000000000777"),
        ("binding_sha256", "f" * 64),
        ("bundle_sha256", "f" * 64),
        ("state", "collecting"),
        ("closed_at", None),
    ):
        altered = deepcopy(inputs)
        altered["collection"][field] = value
        proof.run(
            f"reject-collection-{field}", query(altered, cp, expected), error="P0001"
        )
    altered = deepcopy(inputs)
    altered["collection"]["collection_receipts"][-1].update(
        state="reserved", observation=None, spent_usd_nano=None
    )
    proof.run("reject-unfinished-history", query(altered, cp, expected), error="P0001")
    for field, call_value in (("request_sha256", "f" * 64), ("timeout_seconds", 7)):
        altered = deepcopy(inputs)
        altered["collection"]["collection_receipts"][4]["call"][field] = call_value
        proof.run(f"reject-call-{field}", query(altered, cp, expected), error="P0001")
    for field, observed in (("status_code", 503), ("body_complete", False)):
        altered = deepcopy(inputs)
        altered["collection"]["collection_receipts"][6]["observation"][field] = observed
        proof.run(
            f"reject-identity-{field}", query(altered, cp, expected), error="P0001"
        )
    altered = deepcopy(inputs)
    altered["prior_receipts"][0]["observation"]["received_bytes"] += 1
    proof.run("reject-prior-rewritten", query(altered, cp, expected), error="P0001")
    altered = deepcopy(inputs)
    altered["attempt"]["stages"][2]["state"] = "dispatched"
    proof.run("reject-later-dispatch", query(altered, cp, expected), error="P0001")
    for field in ("operation_id", "content_sha256"):
        changed = deepcopy(cp)
        changed["completed"][2]["reference"][field] = (
            "00000000-0000-0000-0000-000000000777"
            if field == "operation_id"
            else "f" * 64
        )
        proof.run(
            f"reject-handoff-{field}", query(inputs, changed, expected), error="P0001"
        )
    changed = deepcopy(cp)
    changed["current"]["phase"] = "news"
    proof.run("reject-wrong-phase", query(inputs, changed, expected), error="P0001")
    changed = deepcopy(cp)
    changed["current"]["deadline_at"] = READY.isoformat()
    proof.run("reject-expired", query(inputs, changed, expected), error="P0001")
    for kind in ("missing", "extra", "duplicate"):
        calls = operations(expected)
        if kind == "missing":
            calls.pop("igdb-101")
        elif kind == "extra":
            calls["igdb-999"] = "00000000-0000-0000-0000-000000000777"
        else:
            calls["igdb-102"] = calls["igdb-101"]
        proof.run(
            f"reject-operation-{kind}",
            query(inputs, cp, expected, calls),
            error="P0001",
        )
    proof.run(
        "reject-runtime-access",
        query(inputs, cp, expected),
        role="gmi_authenticated_runtime",
        error="42501",
    )
    after = proof.run("independent-snapshot-after", inventory_query)
    assert json.loads(before) == json.loads(after)
    definition = proof.run(
        "independent-function-readback",
        "SELECT jsonb_build_object('body',prosrc,'definer',prosecdef,"
        "'volatility',provolatile,'parallel',proparallel,'config',proconfig,"
        "'public_access',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0),"
        "'runtime_access',has_function_privilege('gmi_authenticated_runtime',oid,'execute'))"
        f" FROM pg_proc WHERE oid='gmi.{sql.SIGNATURE}'::regprocedure",
    )
    actual = json.loads(definition)
    body = sql.DERIVE.split("$gamalytic_comparisons_derive$")[1]
    assert actual["body"] == body
    assert actual["definer"] is False
    assert actual["volatility"] == "i" and actual["parallel"] == "s"
    assert actual["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
    assert not actual["public_access"] and not actual["runtime_access"]
    return dict(
        parity_cases=len(variants),
        conserved_snapshots=len(variants),
        conservation_sha256=sha256(
            encoded({"rows": json.loads(after)}).encode()
        ).hexdigest(),
        function_body_sha256=sha256(body.encode()).hexdigest(),
        provider_calls=0,
        model_calls=0,
        reservation_writes=0,
        limits=(
            "Pure derivation; owned capture/current dispatch/migration not verified."
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result: dict[str, Any] = {"status": "failed"}
    try:
        result = {"status": "passed", **verify(proof)}
    finally:
        result["operations"] = proof.calls
        args.output.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(
        json.dumps({key: value for key, value in result.items() if key != "operations"})
    )


if __name__ == "__main__":
    main()
