"""Networkless independent saved-host/URL derivation, not runtime admission.

Uses a fresh labelled PostgreSQL fixture and synthetic saved reports. No provider
or model call, request registration, fee mutation or production grant is proved.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.official_web_identity import (
    select_official_web_hosts,
)
from game_market_intel.sources.official_web_request import web_host, web_url
from game_market_intel.storage.postgresql import news_binding_values as canonical
from game_market_intel.storage.postgresql import news_canonical_concurrency
from game_market_intel.storage.postgresql import official_web_identity_values as sql
from tools.verification.commercial_admission_postgresql import value_sql
from tools.verification.gamalytic_allowance_postgresql import Proof

if TYPE_CHECKING:
    from test_automatic_official_web_search import original
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_official_web_search import original
    from tests.unit.test_strategy_core import NOW

URLS = (
    "https://studio.example.com/game",
    "HTTPS://studio.example.com/game",
    "https://Studio.example.com/game",
    "https://studio.example.com:443/game",
    "https://studio.example.com./game",
    "https://user@studio.example.com/game",
    "http://studio.example.com/game",
    "https://studio.example.com/#section",
    "https://studio.example.com/#",
    "https://studio.example.com/##",
    "https://studio.example.com/?token=synthetic",
    "https://studio.example.com/?token=",
    "https://studio.example.com/?token==",
    "https://studio.example.com/?token",
    "https://studio.example.com/?to%6ben=synthetic",
    "https://studio.example.com/?KEY=synthetic",
    "https://studio.example.com/?%E2%84%AAey=synthetic",
    "https://studio.example.com/?%C5%BFecret=synthetic",
    "https://studio.example.com/?token+=synthetic",
    "https://studio.example.com/?%FFkey=synthetic",
    "https://studio.example.com/?lang=zh-CN&code=synthetic",
    "https://studio.example.com/?lang=zh-CN",
    "https://studio.example.com/%00",
    "https://studio.example.com/%20",
    "https://studio.example.com/%7F",
    "https://studio.example.com/%C2%80",
    "https://studio.example.com/%5C",
    "https://studio.example.com/%22",
    "https://studio.example.com/%2520",
    "https://studio.example.com/%E4%B8%AD%E6%96%87",
    "https://studio.example.com/中文",
    "https://studio.example.com/%EF%BF%BD",
    "https://studio.example.com/%FF",
    "https://localhost.localdomain/game",
    "https://127.0.0.1/game",
    "https://[::1]/game",
    "https://studio.local/game",
    "https://studio.internal/game",
    "https://studio.onion/game",
    "https://studio.invalid/game",
    "https://studio.localhost/game",
    "https://sub.studio.example.com/game",
    "https://studio.example.com/" + "x" * 2048,
)


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        (
            canonical.CANONICAL_SIGNATURE,
            news_canonical_concurrency.canonical(canonical.CANONICAL),
        ),
        *sql.FUNCTIONS,
    )


def expected_host(url: str) -> str | None:
    try:
        host = web_host(urlsplit(url).hostname or "")
        web_url(url, (host,))
        return host
    except ValueError:
        return None


def host_parity(proof: Proof) -> int:
    expected = [expected_host(url) for url in URLS]
    observed = json.loads(
        proof.run(
            "exact-url-host-and-private-query-parity",
            "SELECT jsonb_agg(gmi.official_web_host_from_url(v#>>'{}') ORDER BY ord) "
            "FROM jsonb_array_elements("
            + value_sql(URLS)
            + ") WITH ORDINALITY AS r(v,ord)",
        )
    )
    assert len(observed) == len(expected)
    assert observed == expected, [
        (index, URLS[index], actual, wanted)
        for index, (actual, wanted) in enumerate(zip(observed, expected, strict=True))
        if actual != wanted
    ]
    return len(expected)


def search_parity(proof: Proof) -> int:
    examples = (
        ("https://studio.example.com/game",),
        ("https://studio.example.com/game", "https://studio.example.com/other"),
        tuple(f"https://official{i}.example.com/" for i in range(9)),
        URLS[:12],
        URLS[12:17],
        URLS[25:30],
        (),
        ("https://127.0.0.1/",),
    )
    for index, urls in enumerate(examples):
        raw = original(urls)
        saved = JointReportExport.model_validate_json(raw)
        projection = saved.wikidata_projection
        assert projection is not None
        source = next(
            row for row in saved.report.source_records if row.stream == "wikidata"
        )
        selected = select_official_web_hosts(
            saved.descriptor.scope, source, projection, now=NOW
        )
        observed = json.loads(
            proof.run(
                f"saved-root-selection-{index}",
                "SELECT COALESCE(gmi.derive_official_web_search("
                + f"decode('{raw.hex()}','hex'),'{NOW.isoformat()}'),'null'::jsonb)",
            )
        )
        assert observed == (
            selected.request.model_dump(mode="json") if selected.request else None
        ), index
    return len(examples)


def refusals(proof: Proof) -> dict[str, int]:
    base = json.loads(original(("https://studio.example.com/game",)))
    invalid = []
    for field, replacement in (
        ("content_sha256", "e" * 64),
        ("provider_source_id", "Q999"),
        ("canonical_url", "https://www.wikidata.org/wiki/Q999"),
        ("retrieved_at", "2099-01-01T00:00:00Z"),
    ):
        value = deepcopy(base)
        value["report"]["source_records"][0][field] = replacement
        invalid.append(value)
    for key, setting in (
        ("storage", False),
        ("retention_until", NOW.isoformat()),
    ):
        value = deepcopy(base)
        value["descriptor"]["scope"]["use_versions"][0][key] = setting
        invalid.append(value)
    value = deepcopy(base)
    value["report"]["source_records"].append(value["report"]["source_records"][0])
    invalid.append(value)
    for index, value in enumerate(invalid):
        raw = json.dumps(value, ensure_ascii=False).encode()
        proof.run(
            f"reject-metadata-custody-{index}",
            "SELECT gmi.derive_official_web_search("
            + f"decode('{raw.hex()}','hex'),'{NOW.isoformat()}')",
            error="P0001",
        )
    value = deepcopy(base)
    value["descriptor"]["scope"]["edition_base"] = {"inherited_streams": ["wikidata"]}
    raw = json.dumps(value).encode()
    observed = proof.run(
        "inherited-base-is-not-target-authority",
        "SELECT gmi.derive_official_web_search("
        + f"decode('{raw.hex()}','hex'),'{NOW.isoformat()}') IS NULL",
    )
    assert observed == "t"
    return dict(custody_refusals=len(invalid), inherited_base_omission=1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Fresh evidence path required.")
    proof = Proof(args.container, args.output)
    proof.check_container()
    proof.run(
        "isolated-no-login-parent",
        "CREATE ROLE gmi_auth_function_owner NOLOGIN;"
        "CREATE SCHEMA gmi AUTHORIZATION gmi_auth_function_owner;",
        role="postgres",
    )
    proof.run(
        "independent-saved-host-definitions",
        "".join(body for _, body in definitions())
        + "".join(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in definitions()
        ),
    )
    result: dict[str, Any] = {
        "url_cases": host_parity(proof),
        "saved_search_parity": search_parity(proof),
    }
    result.update(refusals(proof))
    result["calls"] = len(proof.calls)
    result["definition_hashes"] = {
        signature: hashlib.sha256(body.encode()).hexdigest()
        for signature, body in definitions()
    }
    args.output.write_text(
        json.dumps(
            {"status": "passed", "summary": result, "calls": proof.calls}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
