"""SC23 drift rejection under rollback; no application or provider requests."""

from sqlalchemy import text

from game_market_intel.storage.postgresql.source_schedule_catalog import (
    admit_source_schedule_catalog,
)
from tools.verification.native_identity_pg import snapshot_data


def verify(admin):
    before = snapshot_data(admin)
    mutations = (
        (
            "direct_table_read",
            "GRANT SELECT ON gmi.source_turns TO gmi_authenticated_runtime",
        ),
        (
            "public_helper",
            "GRANT EXECUTE ON FUNCTION "
            "gmi.source_parent_deadline(uuid,uuid,text) TO PUBLIC",
        ),
        ("rls_disabled", "ALTER TABLE gmi.source_turns DISABLE ROW LEVEL SECURITY"),
        ("extra_column", "ALTER TABLE gmi.source_turns ADD COLUMN unexpected integer"),
        (
            "helper_path",
            "ALTER FUNCTION gmi.source_provider_unknown(uuid,text,uuid) "
            "SET search_path=pg_catalog",
        ),
    )
    passed = []
    for name, statement in mutations:
        with admin.connect() as c:
            transaction = c.begin()
            admit_source_schedule_catalog(c)
            c.execute(text(statement))
            try:
                admit_source_schedule_catalog(c)
            except ValueError as error:
                assert str(error) == "Source schedule catalog is incompatible."
            else:
                raise AssertionError("Source catalog drift was admitted: " + name)
            transaction.rollback()
            admit_source_schedule_catalog(c)
        assert snapshot_data(admin) == before
        passed.append(name)
    return passed
