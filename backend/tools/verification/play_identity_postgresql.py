"""Networkless play-profile SQL custody proof; no product admission or live calls."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.igdb_multiplayer_modes import project_igdb_multiplayer
from tests.unit.test_automatic_language_profile import language_document
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.language_identity_postgresql import statement
from tools.verification.language_identity_postgresql import verify as verify_language


def rehash(row: dict[str, Any]) -> None:
    row["content_sha256"] = fingerprint(
        {
            "request_sha256": row["use"]["request_sha256"],
            "identity_sha256": row["identity_sha256"],
            "coverage": row["coverage"],
            "multiplayer": row.get("multiplayer"),
        }
    )


def verify(proof: Proof) -> list[str]:
    checks = verify_language(proof)
    current = AutomaticNewsInput.capture(language_document(play=True))
    assert current.collection is not None and current.bundle is not None
    plan = current.collection.plan.model_dump(mode="json")
    bundle = current.bundle.model_dump(mode="json")
    assert plan["version"] == "strategic-competition-plan-v9"
    assert bundle["schema_version"] == "strategy_evidence_v7"
    proof.run("play-exact", statement(plan, bundle), role="postgres")

    first = bundle["language_profiles"][0]
    game = first["coverage"]["igdb_id"]
    at = datetime.fromisoformat(first["coverage"]["retrieved_at"])
    good = {
        "id": game,
        "game": game,
        "platform": {"id": 6, "name": "PC"},
        "offlinecoop": True,
        "offlinecoopmax": 2,
    }
    valid = {
        "absent": {},
        "null": {"multiplayer_modes": None},
        "empty": {"multiplayer_modes": []},
        "invalid-field": {"multiplayer_modes": {}},
        "over-bound": {"multiplayer_modes": [good] * 65},
        "no-valid-rows": {"multiplayer_modes": [False]},
        "partial": {"multiplayer_modes": [False, good]},
        "zero-and-unknown": {
            "multiplayer_modes": [
                {
                    "id": game,
                    "game": game,
                    "platform": None,
                    "onlinecoop": False,
                    "onlinecoopmax": 0,
                }
            ]
        },
        "max-rows": {
            "multiplayer_modes": [{**good, "id": 1000 + i} for i in range(64)]
        },
    }
    for name, raw in valid.items():
        saved = deepcopy(bundle)
        row = saved["language_profiles"][0]
        row["multiplayer"] = project_igdb_multiplayer(raw, game, at).model_dump(
            mode="json"
        )
        rehash(row)
        proof.run("play-valid-" + name, statement(plan, saved), role="postgres")

    # Recompute each digest, so envelope/type checks cannot pass only because
    # the mutated graph happens to retain an old checksum.
    mutations: tuple[tuple[str, tuple[str | int, ...], Any], ...] = (
        ("null-envelope", (), None),
        ("wrong-version", ("version",), "unknown"),
        ("foreign-game", ("igdb_id",), game + 9000),
        ("foreign-time", ("retrieved_at",), "2020-01-01T00:00:00Z"),
        ("scope", ("scope",), "all_platforms"),
        ("completeness", ("completeness",), "all_modes"),
        ("absence", ("absence",), "single_player"),
        ("zero", ("zero_ceiling",), "zero_players"),
        ("state", ("state",), "unsupported"),
        ("partial-no-gap", ("state",), "partial"),
        ("reason-on-available", ("reason",), "empty"),
        ("rows-shape", ("rows",), {}),
        ("omissions-shape", ("omissions",), {}),
        ("count-null", ("returned_count",), None),
        ("count-string", ("returned_count",), "1"),
        ("count-boolean", ("returned_count",), True),
        ("count-negative", ("returned_count",), -1),
        ("count-too-large", ("returned_count",), 65),
        ("row-null", ("rows", 0), None),
        ("row-game", ("rows", 0, "game"), game + 1),
        ("row-id-string", ("rows", 0, "id"), "invalid"),
        ("row-id-boolean", ("rows", 0, "id"), True),
        ("row-id-too-large", ("rows", 0, "id"), 2147483648),
        ("features-shape", ("rows", 0, "features"), []),
        ("boolean-number", ("rows", 0, "features", "offlinecoop"), 1),
        ("ceiling-string", ("rows", 0, "features", "offlinemax"), "invalid"),
        ("ceiling-boolean", ("rows", 0, "features", "offlinemax"), True),
        ("ceiling-negative", ("rows", 0, "features", "offlinemax"), -1),
        ("ceiling-fraction", ("rows", 0, "features", "offlinemax"), 1.5),
        ("ceiling-too-large", ("rows", 0, "features", "offlinemax"), 2147483648),
        ("platform-shape", ("rows", 0, "platform"), []),
        ("platform-id-string", ("rows", 0, "platform", "id"), "invalid"),
        ("platform-id-too-large", ("rows", 0, "platform", "id"), 2147483648),
        ("platform-name-type", ("rows", 0, "platform", "name"), 7),
        ("platform-name-long", ("rows", 0, "platform", "name"), "x" * 97),
        ("source-index-string", ("rows", 0, "source_index"), "invalid"),
        ("source-index-large", ("rows", 0, "source_index"), 64),
        ("source-index-gap", ("rows", 0, "source_index"), 1),
        ("extra-envelope", ("extra",), True),
        ("extra-row", ("rows", 0, "extra"), True),
        ("extra-feature", ("rows", 0, "features", "extra"), True),
        ("extra-platform", ("rows", 0, "platform", "extra"), True),
    )
    for name, path, value in mutations:
        saved = deepcopy(bundle)
        row = saved["language_profiles"][0]
        if path:
            target = row["multiplayer"]
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
        else:
            row["multiplayer"] = value
        rehash(row)
        proof.run(
            "play-reject-" + name,
            statement(plan, saved),
            role="postgres",
            error="P0001",
        )

    for name in (
        "missing",
        "hash",
        "request-downgrade",
        "plan-downgrade",
        "bundle-downgrade",
        "duplicate-id",
        "duplicate-position",
        "unknown-omission",
        "missing-position",
        "unavailable-count",
    ):
        p, saved = deepcopy(plan), deepcopy(bundle)
        row = saved["language_profiles"][0]
        play = row["multiplayer"]
        if name == "missing":
            del row["multiplayer"]
        elif name == "hash":
            row["content_sha256"] = "0" * 64
        elif name == "request-downgrade":
            row["request"]["version"] = "igdb-language-profile-request-v1"
        elif name == "plan-downgrade":
            p["version"] = "strategic-competition-plan-v8"
        elif name == "bundle-downgrade":
            saved["schema_version"] = "strategy_evidence_v6"
        elif name in {"duplicate-id", "duplicate-position"}:
            other = deepcopy(play["rows"][0])
            other["source_index"] = 1 if name == "duplicate-id" else 0
            other["id"] += 1 if name == "duplicate-position" else 0
            play["rows"].append(other)
            play["returned_count"] = 2
        elif name == "unknown-omission":
            play.update(
                state="partial",
                returned_count=2,
                omissions=[{"source_index": 1, "reason": "invented"}],
            )
        elif name == "missing-position":
            del play["rows"][0]["source_index"]
        else:
            play.update(state="unavailable", rows=[], reason="empty", returned_count=1)
        if name != "hash":
            rehash(row)
        proof.run(
            "play-reject-" + name,
            statement(p, saved),
            role="postgres",
            error="P0001",
        )

    proof.run("play-independent-readback", statement(plan, bundle), role="postgres")
    count = proof.run(
        "play-independent-functions",
        "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='gmi'",
        role="postgres",
    )
    assert count == "2", count
    return checks + [
        f"v9 exact and {len(valid)} optional outcomes accepted",
        f"{len(mutations) + 10} rehashed or version/hash mutations refused",
        "v1/legacy custody unchanged; exactly two existing functions",
        "independent v9 graph readback; no full admission or production claim",
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        checks = verify(proof)
    except BaseException as error:
        args.output.write_text(
            json.dumps(
                {
                    "status": "failed",
                    "error": type(error).__name__,
                    "calls": proof.calls,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {"status": "passed", "checks": checks, "calls": proof.calls}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "operations": len(proof.calls)}))


if __name__ == "__main__":
    main()
