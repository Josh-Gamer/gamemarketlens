"""Restricted competition collection/queue component on fresh local PostgreSQL."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from tools.verification.competition_deadline_cases import verify as verify_deadlines
from tools.verification.competition_model_cases import verify as verify_models
from tools.verification.competition_publication_cases import (
    verify as verify_publication,
)
from tools.verification.competition_registration_cases import (
    verify as verify_registration,
)
from tools.verification.competition_saved_cases import verify as verify_saved
from tools.verification.competition_store_cases import verify
from tools.verification.competition_store_fixture import prepare
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--deadlines", action="store_true")
    mode.add_argument("--publication", action="store_true")
    mode.add_argument("--models", action="store_true")
    mode.add_argument("--saved", action="store_true")
    mode.add_argument("--product", action="store_true")
    mode.add_argument("--orchestration", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.competition_store_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--deadlines"] if args.deadlines else []),
                *(["--publication"] if args.publication else []),
                *(["--models"] if args.models else []),
                *(["--saved"] if args.saved else []),
                *(["--product"] if args.product else []),
                *(["--orchestration"] if args.orchestration else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        prepared = prepare(
            resources,
            args.output,
            register=args.publication or args.models,
            publication_sources=args.publication or args.saved or args.orchestration,
            successor=args.saved,
            product=args.product or args.orchestration,
        )
        if args.orchestration:
            from tools.verification.competition_product_cases import verify as product

            cases = product(resources, prepared[:6], orchestration_ids=prepared[6])
        elif args.product:
            from tools.verification.competition_product_cases import verify as product

            cases = verify_deadlines(resources, prepared, migrated=True)
            cases += product(resources, prepared)
        elif args.deadlines:
            cases = verify_deadlines(resources, prepared)
        elif args.publication:
            cases = verify_publication(resources, prepared)
        elif args.models:
            cases = verify_models(resources, prepared)
        elif args.saved:
            cases = verify_saved(resources, prepared)
        else:
            registration_cases = verify_registration(resources, prepared)
            cases = registration_cases + verify(resources, prepared)
        result = dict(
            component=(
                "competition-product-orchestration"
                if args.orchestration
                else "competition-product-admission"
                if args.product
                else "competition-product-deadline"
                if args.deadlines
                else "competition-source-publication"
                if args.publication
                else "competition-source-model-binding"
                if args.models
                else "competition-python-saved-product-completion"
                if args.saved
                else "competition-source-registration-command-and-scheduler"
            ),
            predecessor="gml-security-v30-bound-completion",
            postgresql=180006,
            cases=cases,
            passed=len(cases),
            candidate_rollback=True,
            finite_catalog_registration_tested=not (
                args.deadlines
                or args.publication
                or args.models
                or args.saved
                or args.product
                or args.orchestration
            ),
            finite_product_deadline_tested=args.deadlines or args.product,
            source_publication_tested=args.publication,
            source_model_binding_tested=args.models,
            python_saved_completion_tested=args.saved,
            full_product_admission_tested=args.product or args.orchestration,
            product_orchestration_tested=args.orchestration,
            production_adoption=False,
            live_provider_calls=0,
        )
        (args.output / "component-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
