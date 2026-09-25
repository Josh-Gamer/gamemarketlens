"""Upgrade/custody checks for the token pacing correction on the owned fixture."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.password_capacity_transition import (
    expand_password_revalidation,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
    password_catalog_snapshot,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    TOKEN_PACING_CATALOG_SHA256,
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg


def migrate_and_verify(admin, runtime, url, roles, receiver, checker, output, discover):
    with admin.connect() as connection:
        before = password_catalog_snapshot(connection, revision="r5pc0023")
        policy = connection.scalar(
            text("SELECT row_to_json(p) FROM gmi.password_revalidation_policy p")
        )
        budget = connection.scalar(
            text(
                "SELECT json_agg(b ORDER BY day) "
                "FROM gmi.password_revalidation_budget b"
            )
        )
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r5pt0024")
    finally:
        migration.dispose()
    with admin.connect() as connection:
        after = password_catalog_snapshot(connection, revision="r5pt0024")
        assert policy == connection.scalar(
            text("SELECT row_to_json(p) FROM gmi.password_revalidation_policy p")
        )
        assert budget == connection.scalar(
            text(
                "SELECT json_agg(b ORDER BY day) "
                "FROM gmi.password_revalidation_budget b"
            )
        )
    assert before["triggers"] == after["triggers"]
    for key in before["catalog"]:
        if key != "functions":
            assert before["catalog"][key] == after["catalog"][key], key
    old_functions = {f["name"]: f for f in before["catalog"]["functions"]}
    changed = []
    for function in after["catalog"]["functions"]:
        previous = old_functions[function["name"]]
        if previous != function:
            changed.append(function["name"])
            assert {k: v for k, v in previous.items() if k != "prosrc"} == {
                k: v for k, v in function.items() if k != "prosrc"
            }
    assert sorted(changed) == [
        "adopt_password_revalidation",
        "expand_password_revalidation",
        "permit_password_revalidation",
    ]
    digest = catalog_fingerprint(after)
    (output / "token-pacing-catalog.json").write_text(
        json.dumps(after, indent=2) + "\n", encoding="utf-8"
    )
    print("TOKEN PACING CATALOG: " + digest, flush=True)
    print(
        "PASS: migration_changes_only_three_bodies_preserves_policy_usage_acl",
        flush=True,
    )
    if discover:
        return
    assert digest == TOKEN_PACING_CATALOG_SHA256
    for category, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("pre_auth", runtime.pre_auth_engine),
        ("auth", runtime.auth_engine),
    ):
        assert admit_application_database(engine, category) == "r5pt0024"
    admit_password_receiver(receiver)
    admit_revalidation_principal(checker)
    from uuid import UUID

    with Session(runtime.operator_engine) as session:
        expand_password_revalidation(
            session,
            request_id=UUID(policy["request_id"]),
            expected_request_id=UUID(policy["previous_request_id"]),
        )
        session.commit()
    with admin.connect() as connection:
        final_budget = connection.scalar(
            text(
                "SELECT json_agg(b ORDER BY day) "
                "FROM gmi.password_revalidation_budget b"
            )
        )
        assert budget == final_budget
    print(
        "PASS: three_runtime_receiver_checker_catalog_and_operator_replay", flush=True
    )
