"""Native SC49 consumer admission through real restricted logins, offline."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, cast

from game_market_intel.storage.postgresql import create_postgresql_engine
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    CONTRACT,
    REVISION,
    admit_web_wait_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.event_consumer_cases import verify as consumers
from tools.verification.event_product_install_postgresql import save
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database


def verify(resources: tuple[Any, ...], output: Path) -> None:
    _admin, _runtime, url, roles, *_rest = resources
    migration = create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def schema(_resources: object, _output: object) -> None:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", REVISION)
            admit_web_wait_catalog(connection)

    try:
        cast(Callable[..., Any], prepare)(
            resources, output / "foundation", schema_preparation=schema
        )
        cases = consumers(resources, contract=CONTRACT)
        save(output, "consumer-cases.json", cases)
        result = dict(
            status="passed",
            revision=REVISION,
            real_consumer_logins=cases,
            workflow_recovery="NOT RUN by this consumer verifier",
            provider_calls=0,
            production_changes=0,
        )
        save(output, "result.json", result)
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, root)
    args.output.mkdir(exist_ok=False)
    fixture = cast(Callable[..., AbstractContextManager[tuple[Any, ...]]], database)
    with installed_offline_cli_guards(), fixture(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()
