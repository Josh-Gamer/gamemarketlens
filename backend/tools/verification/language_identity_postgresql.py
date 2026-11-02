"""Networkless PostgreSQL proof of language identity custody, not admission.

Uses synthetic saved B inputs and the existing task SQL runner. No production
credentials, provider/model calls, schema adoption or full-worker claim.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql import language_collection_rules as language
from game_market_intel.storage.postgresql import news_competition_identity as previous
from game_market_intel.storage.postgresql.news_binding_values import CANONICAL
from tests.unit.test_automatic_language_profile import language_document
from tests.unit.test_automatic_news_inputs import document
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded


def statement(plan: dict[str, Any], bundle: dict[str, Any]) -> str:
    values = [
        "convert_from(decode('"
        + encoded(value).encode().hex()
        + "','hex'),'UTF8')::jsonb"
        for value in (plan, bundle)
    ]
    return "SELECT gmi.validate_competition_news_identities(" + ",".join(values) + ")"


def rehash(row: dict[str, Any]) -> None:
    row["content_sha256"] = fingerprint(
        {
            "request_sha256": row["use"]["request_sha256"],
            "identity_sha256": row["identity_sha256"],
            "coverage": row["coverage"],
        }
    )


def verify(proof: Proof) -> list[str]:
    inspected = proof.docker("inspect", proof.container)
    assert inspected.returncode == 0
    actual = json.loads(inspected.stdout)[0]
    assert actual["Config"]["Labels"]["gml.task"] == "c-language-custody"
    assert actual["Config"]["Image"] == "postgres:18.6"
    assert actual["State"]["Running"]
    assert actual["HostConfig"]["NetworkMode"] == "none"
    assert not actual["HostConfig"]["PortBindings"]
    assert actual["HostConfig"]["NanoCpus"] == 1_000_000_000
    assert actual["HostConfig"]["Memory"] == 512 * 1024 * 1024
    proof.run(
        "bootstrap",
        "CREATE SCHEMA gmi;" + CANONICAL + language.identities(previous.VALIDATE),
        role="postgres",
    )
    current = AutomaticNewsInput.capture(language_document())
    old = AutomaticNewsInput.capture(document())
    assert current.bundle is not None and current.collection is not None
    assert old.bundle is not None and old.collection is not None
    plan = current.collection.plan.model_dump(mode="json")
    bundle = current.bundle.model_dump(mode="json")
    old_plan = old.collection.plan.model_dump(mode="json")
    old_bundle = old.bundle.model_dump(mode="json")
    proof.run("exact-language", statement(plan, bundle), role="postgres")
    proof.run("unchanged-news", statement(old_plan, old_bundle), role="postgres")
    for version in (2, 3, 5, 6):
        prior_plan = {**old_plan, "version": f"strategic-competition-plan-v{version}"}
        prior_bundle = {**old_bundle, "schema_version": "strategy_evidence_v2"}
        del prior_bundle["news_identities"]
        proof.run(
            f"legacy-{version}", statement(prior_plan, prior_bundle), role="postgres"
        )
    missing = AutomaticNewsInput.capture(language_document(missing=True))
    assert missing.bundle is not None
    proof.run(
        "optional-field-absent",
        statement(plan, missing.bundle.model_dump(mode="json")),
        role="postgres",
    )
    empty = {
        **bundle,
        "discovery": None,
        "decisions": [],
        "profiles": [],
        "news_identities": [],
        "language_profiles": [],
    }
    proof.run("no-retained-profiles", statement(plan, empty), role="postgres")

    cases = (
        "missing",
        "null",
        "duplicate",
        "foreign-game",
        "identity-hash",
        "query-hash",
        "content-hash",
        "purpose",
        "old-plan",
        "old-bundle",
        "request-version",
        "request-extra",
        "row-extra",
        "coverage-time",
        "coverage-game",
        "scope",
        "absence",
        "state",
        "rows-shape",
        "count",
        "too-many",
        "too-large",
        "legacy-smuggle",
        "coverage-extra",
    )
    for name in cases:
        p, d = deepcopy(plan), deepcopy(bundle)
        row = d["language_profiles"][0]
        coverage = row["coverage"]
        if name == "missing":
            del d["language_profiles"]
        elif name == "null":
            d["language_profiles"] = None
        elif name == "duplicate":
            d["language_profiles"][1] = deepcopy(row)
        elif name == "foreign-game":
            row["request"]["igdb_id"] = 2147483647
        elif name == "identity-hash":
            row["identity_sha256"] = "0" * 64
        elif name == "query-hash":
            row["use"]["request_sha256"] = "0" * 64
        elif name == "content-hash":
            row["content_sha256"] = "0" * 64
        elif name == "purpose":
            row["use"]["profile_use"]["display"] = False
        elif name == "old-plan":
            p["version"] = old_plan["version"]
        elif name == "old-bundle":
            d["schema_version"] = old_bundle["schema_version"]
        elif name == "request-version":
            row["request"]["version"] = "unknown"
        elif name == "request-extra":
            row["request"]["extra"] = True
        elif name == "row-extra":
            row["extra"] = True
        elif name == "coverage-time":
            coverage["retrieved_at"] = "2020-01-01T00:00:00Z"
        elif name == "coverage-game":
            coverage["igdb_id"] = 2147483647
        elif name == "scope":
            coverage["scope"] = "all_platforms"
        elif name == "absence":
            coverage["absence"] = "unsupported"
        elif name == "state":
            coverage["state"] = "partial"
        elif name == "rows-shape":
            coverage["rows"] = {}
        elif name == "count":
            coverage["returned_count"] = None
        elif name == "too-many":
            coverage["rows"] *= 193
            coverage["returned_count"] = 193
        elif name == "too-large":
            coverage["rows"][0]["language"]["name"] = "x" * 131072
        elif name == "legacy-smuggle":
            p = deepcopy(old_plan)
            d = {**deepcopy(old_bundle), "language_profiles": []}
        elif name == "coverage-extra":
            coverage["extra"] = True
        if name in {
            "coverage-time",
            "coverage-game",
            "scope",
            "absence",
            "state",
            "rows-shape",
            "count",
            "too-many",
            "too-large",
            "coverage-extra",
        }:
            rehash(row)  # Prove the semantic envelope, not only digest mismatch.
        proof.run(name, statement(p, d), role="postgres", error="P0001")

    # A separate connection reads actual installed definitions and repeats the
    # exact saved graph. This is graph custody, not report/accounting acceptance.
    inventory = proof.run(
        "independent-definition-readback",
        "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='gmi' AND p.proname IN "
        "('news_binding_canonical','validate_competition_news_identities')",
        role="postgres",
    )
    assert inventory == "2"
    proof.run(
        "independent-saved-graph-readback", statement(plan, bundle), role="postgres"
    )
    return [
        "exact language, missing field, empty and five historical graphs accepted",
        f"{len(cases)} tampered/version/bounds graphs refused",
        "independent installed inventory and exact graph readback passed",
        "no full product admission, publication, fees, worker or production claim",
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
