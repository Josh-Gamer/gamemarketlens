"""Isolated SC30 preparation, rollback and exact ACL review; no live target."""

from __future__ import annotations

import json

from sqlalchemy import text

from game_market_intel.storage.postgresql.administration_notification_catalog import (
    admit_notification_catalog,
    notification_snapshot,
)
from game_market_intel.storage.postgresql.daily_product_completion_catalog import (
    COMPLETION_SHA256,
    completion_snapshot,
)
from game_market_intel.storage.postgresql.daily_product_completion_schema import (
    SIGNATURE,
)
from game_market_intel.storage.postgresql.daily_product_completion_upgrade import (
    install,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data


def prepare(admin, migration, output, *, capture):
    before = snapshot_data(admin)
    with admin.connect() as c:
        predecessor = notification_snapshot(c)
    with migration.connect() as c:
        tx = c.begin()
        install(c)
        tx.rollback()
        admit_notification_catalog(c)
    assert snapshot_data(admin) == before
    with migration.connect() as c:
        if capture:
            with c.begin():
                install(c)
        else:
            pg._run_alembic(c, "upgrade", "r1bc0061")
    after = snapshot_data(admin)
    # Only Alembic's revision changes in the real upgrade; no business data does.
    assert {k: v for k, v in after.items() if k != "alembic_version"} == {
        k: v for k, v in before.items() if k != "alembic_version"
    }
    with admin.connect() as c:
        snapshot = completion_snapshot(c)
        assert snapshot["relations"] == predecessor["relations"]
        assert snapshot["triggers"] == predecessor["triggers"]
        grants = c.execute(
            text(
                "SELECT r.rolname,has_function_privilege(r.oid,"
                "CAST(:signature AS regprocedure),'EXECUTE') "
                "FROM pg_roles r WHERE r.rolname=ANY(:roles) ORDER BY r.rolname"
            ),
            {
                "signature": "gmi." + SIGNATURE,
                "roles": [
                    "gmi_authenticated_runtime",
                    "gmi_operator_runtime",
                    "gmi_administration_runtime",
                    "gmi_password_receiver_runtime",
                    "gmi_password_revalidation_runtime",
                ],
            },
        ).all()
        assert dict(grants) == {
            "gmi_authenticated_runtime": True,
            "gmi_operator_runtime": False,
            "gmi_administration_runtime": False,
            "gmi_password_receiver_runtime": False,
            "gmi_password_revalidation_runtime": False,
        }, grants
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM pg_proc p,aclexplode(p.proacl) a "
                    "WHERE p.oid=CAST(:signature AS regprocedure) AND a.grantee=0"
                ),
                {"signature": "gmi." + SIGNATURE},
            )
            == 0
        )
    fingerprint = catalog_fingerprint(snapshot)
    if not capture:
        assert fingerprint == COMPLETION_SHA256
    result = {
        "scope": "preparation only" if capture else "actual migration and rollback",
        "fingerprint": fingerprint,
        "counts": {
            k: len(v) for k, v in snapshot["catalog"].items() if isinstance(v, list)
        },
        "business_data_unchanged": True,
        "rollback": True,
        "exact_runtime_acl": True,
        "live_provider_calls": 0,
    }
    (output / "completion-catalog.json").write_text(
        json.dumps({"result": result, "snapshot": snapshot}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result), flush=True)
