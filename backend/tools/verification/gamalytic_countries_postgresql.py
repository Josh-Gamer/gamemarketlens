"""Country snapshot/receipt SQL proof in the existing networkless fixture.

This verifies the private journal, not product admission, model quality or live
supplier entitlement. Old v1 checks remain in gamalytic_collection_postgresql.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gamalytic_allowance_postgresql import Proof
from gamalytic_collection_postgresql import (
    binding,
    bootstrap,
    command_sql,
    read_sql,
    record,
    register_sql,
)

from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.gamalytic_collection_receipt import (
    GamalyticCollectionReceipt,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.sources.gamalytic_detail import (
    GamalyticDetailSnapshot,
    project_gamalytic_detail,
)


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    bootstrap(proof)
    policy = proof.configure(1, True, 20)
    cases = [
        ("valid", {"us": 25, "cn": 0}, "available"),
        ("partial", {"us": 25, "cn": "unknown"}, "partial"),
        ("missing", None, "unavailable"),
        ("null", None, "unavailable"),
        ("empty", {}, "unavailable"),
        ("shape", [], "unavailable"),
        ("duplicate", {"us": 5, "US": 6}, "unavailable"),
        ("total", {"us": 60, "cn": 60}, "unavailable"),
        ("invalid", {"us": True}, "unavailable"),
        ("oversize", {f"a{index}": 1 for index in range(11)}, "unavailable"),
        ("withheld", {"us": 25}, "available"),
        ("legacy", {"us": 25}, None),
    ]
    saved_rows = []
    for number, (label, countries, expected_state) in enumerate(cases, 1):
        data = binding(number, policy).model_dump()
        if label != "legacy":
            data["request"]["version"] = "gamalytic-detail-request-v2"
        if label == "withheld":
            data["permission"]["model_metrics"] = False
        value = GamalyticCollectionBinding.model_validate(data)
        initial = record(
            proof.run(label + "-register", register_sql(value), owner=number)
        )
        dispatched = record(
            proof.run(
                label + "-dispatch", command_sql(initial, "dispatch"), owner=number
            )
        )
        body = {
            "steamId": "12345",
            "itemType": "game",
            "name": "Synthetic country fixture",
            "copiesSold": 0,
        }
        if label != "missing":
            body["countryData"] = countries
        raw = json.dumps(body, separators=(",", ":")).encode()
        observed = record(
            proof.run(
                label + "-observe",
                command_sql(
                    dispatched,
                    "observe",
                    {
                        "status_code": 200,
                        "received_bytes": len(raw),
                        "body_complete": True,
                        "elapsed_ms": 25,
                    },
                ),
                owner=number,
            )
        )
        projected = project_gamalytic_detail(raw, value.request, datetime.now(UTC))
        payload = projected.model_dump(mode="json")
        if label == "valid":
            invalid_cases = [
                ("missing", None),
                ("meaning", {"unit": "fraction"}),
                ("period", {"measurement_period": "last_month"}),
                ("denominator", {"sample_denominator": 100}),
                ("state", {"state": "partial"}),
                ("count", {"returned_count": None}),
                ("extra", {"raw_response": "not-retained"}),
                ("zero-as-gap", {"reason": "empty"}),
                ("duplicates", {"rows": [payload["countries"]["rows"][0]] * 2}),
                ("gap", {"omissions": [{"source_index": 3, "reason": "invalid_code"}]}),
            ]
            for suffix, changes in invalid_cases:
                invalid = json.loads(json.dumps(payload))
                if changes is None:
                    del invalid["countries"]
                else:
                    invalid["countries"].update(changes)
                proof.run(
                    "reject-" + suffix,
                    command_sql(observed, "publish", invalid),
                    owner=number,
                    error="P0001",
                )
            invalid = {**payload, "version": "gamalytic-detail-snapshot-v1"}
            proof.run(
                "reject-version-downgrade",
                command_sql(observed, "publish", invalid),
                owner=number,
                error="P0001",
            )
            unchanged = record(
                proof.run("failed-publish-unchanged", read_sql(value), owner=number)
            )
            assert unchanged == observed
        saved = record(
            proof.run(
                label + "-publish",
                command_sql(observed, "publish", payload),
                owner=number,
            )
        )
        assert saved.snapshot == projected
        assert saved.allowance == observed.allowance
        if expected_state is None:
            assert "countries" not in saved.snapshot.model_dump()
            assert "model_country_count" not in saved.receipt.outcome.model_dump()
        else:
            assert saved.snapshot.countries.state == expected_state
            expected_count = 0 if label == "withheld" else len(projected.countries.rows)
            assert saved.receipt.outcome.model_country_count == expected_count
        assert saved.receipt.dispatched_request_units == 1
        assert saved.receipt.spent_usd_nano == 0
        assert (
            record(proof.run(label + "-reopen", read_sql(value), owner=number)) == saved
        )
        assert (
            record(proof.run(label + "-replay", register_sql(value), owner=number))
            == saved
        )
        saved_rows.append(saved)
    return independent_readback(proof, saved_rows)


def independent_readback(
    proof: Proof, saved_rows: list[GamalyticCollectionRecord]
) -> dict[str, Any]:
    proof.check_container()
    raw_readback = json.loads(
        proof.run(
            "independent-country-receipt-quota-audit",
            """SELECT jsonb_build_object(
                'rows',(SELECT jsonb_agg(jsonb_build_object(
                    'snapshot',snapshot,'receipt',receipt,'revision',revision)
                    ORDER BY operation_id) FROM gmi.gamalytic_collection_records),
                'records',(SELECT count(*) FROM gmi.gamalytic_collection_records),
                'events',(SELECT count(*) FROM gmi.gamalytic_collection_events),
                'finished',(SELECT count(*) FROM gmi.gamalytic_allowance_requests
                    WHERE state='finished'),
                'unsettled',(SELECT count(*) FROM gmi.gamalytic_collection_records
                    WHERE receipt->>'state'<>'settled'),
                'spent',(SELECT sum((receipt->>'spent_usd_nano')::bigint)
                    FROM gmi.gamalytic_collection_records))""",
            role="postgres",
        )
    )
    assert len(saved_rows) == 12
    assert raw_readback["records"] == raw_readback["finished"] == len(saved_rows)
    assert raw_readback["events"] == len(saved_rows) * 4
    assert raw_readback["unsettled"] == raw_readback["spent"] == 0
    assert len(raw_readback["rows"]) == len(saved_rows)
    for independent, saved in zip(raw_readback["rows"], saved_rows, strict=True):
        assert set(independent) == {"snapshot", "receipt", "revision"}
        assert independent["revision"] == saved.revision == 4
        assert (
            GamalyticDetailSnapshot.model_validate_json(
                json.dumps(independent["snapshot"])
            )
            == saved.snapshot
        )
        # PostgreSQL uses +00:00 and Pydantic uses Z for the same UTC instant.
        # Parse the exact persisted receipt, including count/fee/custody fields.
        assert (
            GamalyticCollectionReceipt.model_validate_json(
                json.dumps(independent["receipt"])
            )
            == saved.receipt
        )
    return raw_readback


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--readback-from", type=Path)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        if args.readback_from is None:
            result = verify(proof)
        else:
            prior = json.loads(args.readback_from.read_text(encoding="utf-8"))
            assert prior["status"] == "failed" and prior["error"] == "AssertionError"
            assert (
                prior["calls"][-1]["case"] == "independent-country-receipt-quota-audit"
            )
            published = [
                record(call["stdout"])
                for call in prior["calls"]
                if call["case"].endswith("-publish") and call["exit_code"] == 0
            ]
            result = independent_readback(proof, published)
    except BaseException as exc:
        args.output.write_text(
            json.dumps(
                {
                    "status": "failed",
                    "error": type(exc).__name__,
                    "detail": str(exc),
                    "calls": proof.calls,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {"status": "passed", "calls": proof.calls, "readback": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "status": "passed",
                "sql_operations": len(proof.calls),
                "records": result["records"],
            }
        )
    )


if __name__ == "__main__":
    main()
