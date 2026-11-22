"""Compare application and PostgreSQL source selection on synthetic saved roots."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.official_site_record import STEAM_SITE_LOCATOR
from game_market_intel.research_reports.official_web_identity import (
    select_official_web_hosts,
    select_saved_official_sites,
)
from game_market_intel.storage.postgresql import official_site_search
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.official_web_identity_postgresql import definitions

if TYPE_CHECKING:
    from test_automatic_official_web_search import original
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_official_web_search import original
    from tests.unit.test_strategy_core import NOW

MODE = "'\"selected-game-official-sites-v2\"'::jsonb"
ROOT = Path(__file__).resolve().parents[3] / "frontend/src/test/joint-root.json"


def query(raw: bytes, now: datetime, mode: str = MODE) -> str:
    return (
        "SELECT COALESCE(gmi.derive_selected_site_search("
        f"decode('{raw.hex()}','hex'),'{now.isoformat()}',{mode}),'null'::jsonb)"
    )


def compare(
    proof: Proof, name: str, raw: bytes, now: datetime, *, legacy: bool = False
) -> None:
    saved = JointReportExport.model_validate_json(raw)
    if legacy:
        projection = saved.wikidata_projection
        assert projection is not None
        source = next(
            row for row in saved.report.source_records if row.stream == "wikidata"
        )
        selection = select_official_web_hosts(
            saved.descriptor.scope, source, projection, now=now
        )
    else:
        selection = select_saved_official_sites(saved, now=now)
    observed = json.loads(proof.run(name, query(raw, now, "NULL" if legacy else MODE)))
    expected = selection.request.model_dump(mode="json") if selection.request else None
    assert observed == expected, (name, observed, expected)


def saved_root(steam: bool, igdb: tuple[str, ...]) -> dict[str, Any]:
    value: dict[str, Any] = json.loads(ROOT.read_bytes())
    sites = []
    for source in value["report"]["source_records"]:
        stream = source["stream"]
        if stream == "steam_store" and steam:
            links = [(STEAM_SITE_LOCATOR, "https://studio.example.com/steam")]
        elif stream == "igdb" and igdb:
            links = [(f"/websites/{i}/url", url) for i, url in enumerate(igdb)]
        else:
            continue
        sites.append(
            {
                "stream": stream,
                "source_id": source["source_id"],
                "provider_source_id": source["provider_source_id"],
                "values": [{"locator": locator, "url": url} for locator, url in links],
            }
        )
    if sites:
        value["official_site_records"] = sites
    return value


def run(proof: Proof) -> None:
    proof.check_container()
    proof.run(
        "isolated-no-login-owner",
        "CREATE ROLE gmi_auth_function_owner NOLOGIN;"
        "CREATE SCHEMA gmi AUTHORIZATION gmi_auth_function_owner;",
        role="postgres",
    )
    entries = (
        *definitions(),
        (official_site_search.SIGNATURE, official_site_search.DEFINITION),
    )
    proof.run(
        "install-private-selection-functions",
        "".join(body for _, body in entries)
        + "".join(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in entries
        ),
    )
    igdb_urls = tuple(f"https://site{i}.example.org/page" for i in range(7))
    when = JointReportExport.model_validate_json(ROOT.read_bytes()).report.generated_at
    for name, steam, urls in (
        ("neither-declared", False, ()),
        ("steam-without-other-host", True, ()),
        ("igdb-without-other-host", False, igdb_urls),
        (
            "deduplicated-host-retains-both-sources",
            True,
            ("https://studio.example.com/igdb",),
        ),
        ("six-host-bound", True, igdb_urls),
    ):
        value = saved_root(steam, urls)
        compare(proof, name, json.dumps(value).encode(), when)
    mixed = saved_root(True, igdb_urls)
    raw = json.dumps(mixed).encode()
    earlier = next(
        s.retrieved_at
        for s in JointReportExport.model_validate_json(raw).report.source_records
        if s.stream == "igdb"
    )
    compare(proof, "future-Steam-skipped-IGDB-available", raw, earlier)
    compare(proof, "all-retention-expired", raw, when + timedelta(days=10))
    wiki = original(("https://wiki.example.org/page",))
    compare(proof, "Wikidata-only", wiki, NOW)
    compare(proof, "legacy-policy-hash-unchanged", wiki, NOW, legacy=True)
    compare(
        proof, "legacy-policy-ignores-additional-source-fields", raw, when, legacy=True
    )

    for name, path, replacement in (
        ("wrong-game", ("official_site_records", 0, "provider_source_id"), "9999"),
        ("wrong-source", ("official_site_records", 0, "source_id"), "src-000000000000"),
        ("unverified-Steam-input", ("descriptor", "steam_supplement"), {}),
        (
            "inherited-game",
            ("descriptor", "scope", "edition_base"),
            {"inherited_streams": ["igdb"]},
        ),
        ("no-provider-receipt", ("outcomes", 0, "observed_response_count"), 0),
        (
            "foreign-locator",
            ("official_site_records", 0, "values", 0, "locator"),
            "/summary",
        ),
        (
            "repeated-locator",
            ("official_site_records", 0, "values", 1, "locator"),
            "/websites/0/url",
        ),
        (
            "unsafe-url",
            ("official_site_records", 0, "values", 0, "url"),
            "http://site0.example.org",
        ),
        (
            "duplicate-stream",
            ("official_site_records", 1),
            mixed["official_site_records"][0],
        ),
    ):
        invalid = deepcopy(mixed)
        item: Any = invalid
        for key in path[:-1]:
            item = item[key]
        item[path[-1]] = replacement
        proof.run(name, query(json.dumps(invalid).encode(), when), error="P0001")
    proof.run(
        "unrecognized-frozen-mode", query(raw, when, "'null'::jsonb"), error="P0001"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("A fresh evidence file is required.")
    proof = Proof(args.container, args.output)
    run(proof)
    args.output.write_text(
        json.dumps({"status": "passed", "calls": proof.calls}, indent=2),
        encoding="utf-8",
    )
    print(f"PostgreSQL saved-site proof passed ({len(proof.calls)} checks).")


if __name__ == "__main__":
    main()
