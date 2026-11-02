"""Native receipt custody/refusal and restart proof; no provider or money writes."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from gamalytic_allowance_postgresql import Proof
from official_web_collection_postgresql import (
    bootstrap,
    byte_sql,
    command_sql,
    initial,
    parse,
    register_sql,
)

from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import (
    WEB_SEARCH_BYTES,
    OfficialWebSearch,
)
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import (
    WebObservation,
    WebResponseObservation,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical


def read(proof: Proof) -> list[dict[str, Any]]:
    raw = proof.run(
        "independent-bytes",
        "SELECT encode(content,'hex') FROM gmi.official_web_collection_records "
        "ORDER BY owner_user_id",
        role="postgres",
    )
    records = []
    for line in raw.splitlines():
        row = parse(line)
        assert row.money is None and row.credits is None and row.actual_usd_nano is None
        assert row.held_credits == 1 and row.held_usd_nano == 100
        records.append(
            dict(
                owner=str(row.binding.owner_user_id),
                state=row.state,
                has_snapshot=row.snapshot is not None,
                failure=row.failure,
                sha256=sha256(canonical(row)).hexdigest(),
                observation=row.observation.model_dump(mode="json")
                if row.observation
                else None,
                actual_money=None,
                credits=None,
                held_money=100,
                held_credits="1",
            )
        )
    assert len(records) == 3
    return records


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    bootstrap(proof)
    for number in (1, 2, 3):
        value = initial(number)
        assert parse(proof.run("register", register_sql(value), owner=number)) == value
        sent = value.dispatch(datetime.now(UTC))
        assert (
            parse(
                proof.run(
                    "dispatch", command_sql(value, "dispatch", sent), owner=number
                )
            )
            == sent
        )
        request = value.binding.request
        assert isinstance(request, OfficialWebSearch)
        raw = json.dumps(
            dict(
                query=request.query,
                results=[] if number != 2 else "bad-shape",
                request_id=f"synthetic-{number}",
                usage=dict(credits=0 if number == 2 else 1),
            )
        ).encode()
        receipt = observe_web_response(raw, WEB_SEARCH_BYTES)
        legacy = WebObservation(
            status_code=200, received_bytes=len(raw), body_complete=True, elapsed_ms=1
        )
        observation = (
            legacy
            if number == 3
            else WebResponseObservation(**legacy.model_dump(), receipt=receipt)
        )
        observed = sent.observe(observation, datetime.now(UTC))
        if number == 1:
            base = observed.model_dump(mode="json")
            changes = [
                ("version", None),
                ("version", "future"),
                ("body_complete", False),
                ("status_code", 503),
                ("received_bytes", 1),
                ("receipt.request_id_status", "reported-bad"),
                ("receipt.request_id", None),
                ("receipt.request_id", "bad value"),
                ("receipt.response_bytes", 1),
                ("receipt.response_sha256", "bad"),
                ("receipt.usage.cost_settled", True),
                ("receipt.usage.reported_credits", None),
                ("receipt.usage.reported_credits", "1001"),
            ]
            for name, bad in changes:
                mutated = json.loads(json.dumps(base))
                target = mutated["observation"]
                parts = name.split(".")
                for part in parts[:-1]:
                    target = target[part]
                target[parts[-1]] = bad
                content = json.dumps(
                    mutated, sort_keys=True, separators=(",", ":")
                ).encode()
                proof.run(
                    "reject-" + name,
                    "SELECT gmi.validate_official_web_journal_internal("
                    f"convert_from({byte_sql(content)},'UTF8')::jsonb)",
                    owner=number,
                    error="P0001",
                )
            proof.run(
                "wrong-owner",
                command_sql(sent, "observe", observed),
                owner=2,
                error="P0001",
            )
        assert (
            parse(
                proof.run(
                    "observe", command_sql(sent, "observe", observed), owner=number
                )
            )
            == observed
        )
        if number == 2:
            finished = observed.fail("web_response_invalid", datetime.now(UTC))
            action = "fail"
        else:
            snapshot = project_web_search(raw, request, datetime.now(UTC))
            finished = observed.project(snapshot, datetime.now(UTC))
            action = "project"
            if number == 1:
                bad = finished.model_dump(mode="json")
                bad["snapshot"]["response_sha256"] = "f" * 64
                proof.run(
                    "reject-cross-response",
                    command_sql(observed, action, bad),
                    owner=number,
                    error="P0001",
                )
        assert (
            parse(
                proof.run(action, command_sql(observed, action, finished), owner=number)
            )
            == finished
        )
        proof.run(
            "duplicate-dispatch",
            command_sql(value, "dispatch", sent),
            owner=number,
            error="P0001",
        )
    records = read(proof)
    assert records[0]["has_snapshot"] and not records[1]["has_snapshot"]
    assert "receipt" not in records[2]["observation"]
    audit = proof.run(
        "audit-count",
        "SELECT count(*) FROM gmi.official_web_collection_events",
        role="postgres",
    )
    assert audit == "12"
    return dict(records=records, audit_count=12, unknown_preserved=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--readback-only", action="store_true")
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        result = dict(records=read(proof)) if args.readback_only else verify(proof)
    except BaseException as exc:
        args.output.write_text(
            json.dumps(
                dict(
                    status="failed",
                    error=type(exc).__name__,
                    detail=str(exc),
                    calls=proof.calls,
                ),
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(dict(status="passed", calls=proof.calls, **result), indent=2),
        encoding="utf-8",
    )
    print(
        json.dumps(
            dict(
                status="passed",
                operations=len(proof.calls),
                records=len(result["records"]),
            )
        )
    )


if __name__ == "__main__":
    main()
