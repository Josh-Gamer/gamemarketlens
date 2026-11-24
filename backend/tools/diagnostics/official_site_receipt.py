"""Prepare a policy input from independently reviewed site and transport evidence.

This operator tool reads local attestations. It cannot fetch a site, grant page
rights, activate a policy or establish the authenticity of its input files.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

from game_market_intel.research_reports.official_site_observation import (
    CheckedPage as CheckedPage,
)
from game_market_intel.research_reports.official_site_observation import (
    LicensedSite as LicensedSite,
)
from game_market_intel.research_reports.official_site_observation import (
    ReviewedGamePage as ReviewedGamePage,
)
from game_market_intel.research_reports.official_site_observation import (
    SavedCheckContext as SavedCheckContext,
)
from game_market_intel.research_reports.official_site_observation import (
    issue as issue,
)
from game_market_intel.research_reports.official_site_observation import (
    issue_saved as issue_saved,
)
from game_market_intel.research_reports.official_site_verification import (
    DeclaredGameSite as DeclaredGameSite,
)
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteReceipt,
    VerifiedOfficialSite,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformOfficialWebPolicy,
)


def read_input(path: Path, maximum: int = 65_536) -> bytes:
    with path.open("rb") as handle:
        data = handle.read(maximum + 1)
    if not 0 < len(data) <= maximum:
        raise ValueError("Site verification input exceeds its bound.")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--declaration", type=Path)
    mode.add_argument("--saved-context", type=Path)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--web-policy", type=Path)
    for name in ("subject", "transport", "license", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--valid-until", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    subject = ReviewedGamePage.model_validate_json(read_input(args.subject))
    page = CheckedPage.model_validate_json(read_input(args.transport))
    grant = LicensedSite.model_validate_json(read_input(args.license))
    now = datetime.now(UTC)
    result: RequestSiteReceipt | VerifiedOfficialSite
    if args.saved_context is not None:
        if args.original is None or args.web_policy is not None:
            parser.error("--saved-context requires --original and its bound policy")
        result = issue_saved(
            SavedCheckContext.model_validate_json(
                read_input(args.saved_context, 1_048_576)
            ),
            read_input(args.original, 1_048_576),
            subject,
            page,
            grant,
            now=now,
            valid_until=args.valid_until,
        )
    else:
        if args.web_policy is None or args.original is not None:
            parser.error("--declaration requires --web-policy and excludes --original")
        result = issue(
            DeclaredGameSite.model_validate_json(read_input(args.declaration)),
            subject,
            page,
            grant,
            UniformOfficialWebPolicy.model_validate_json(read_input(args.web_policy)),
            now=now,
            valid_until=args.valid_until,
        )
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(result.model_dump_json(indent=2) + "\n")


if __name__ == "__main__":
    main()
