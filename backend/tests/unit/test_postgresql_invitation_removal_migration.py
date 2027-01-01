from __future__ import annotations

import ast
import hashlib
import re
from io import StringIO
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from alembic import command

BACKEND_ROOT = Path(__file__).resolve().parents[2]
VERSIONS = BACKEND_ROOT / "alembic" / "versions"
MIGRATION = VERSIONS / "g16i0004_remove_dormant_invitation_surface.py"

HISTORICAL_HASHES = {
    "g16b0001_create_gmi_schema.py": (
        "980e7dff6a79e0387393003ea2e29bc014fc13d8c00e808ac28a8a86d563c26a"
    ),
    "g16c0002_create_account_identity_invitation_session_foundation.py": (
        "c6bf5a620df0dce866a6d39321ec2fcf8cb070f3448a9e122ed3c78ae21ad804"
    ),
    "g16g0003_add_account_rls_and_preauth_resolvers.py": (
        "27fc90541ac6e1335348b0e83c215ba57fbc0e95d04984d9bceb92941096c1b8"
    ),
}


def _source() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def _offline_sql(direction: str) -> str:
    output = StringIO()
    config = Config(str(BACKEND_ROOT / "alembic.ini"), output_buffer=output)
    if direction == "upgrade":
        command.upgrade(config, "g16g0003:g16i0004", sql=True)
    else:
        command.downgrade(config, "g16i0004:g16g0003", sql=True)
    return output.getvalue()


def test_g16i_is_the_single_linear_head_and_history_is_immutable() -> None:
    tree = ast.parse(_source())
    assignments = {
        node.target.id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.value is not None
        and node.target.id
        in {"revision", "down_revision", "branch_labels", "depends_on"}
    }
    assert assignments == {
        "revision": "g16i0004",
        "down_revision": "g16g0003",
        "branch_labels": None,
        "depends_on": None,
    }

    script = ScriptDirectory.from_config(Config(str(BACKEND_ROOT / "alembic.ini")))
    revisions = list(script.walk_revisions())
    assert script.get_heads() == ["r6rp0220"]
    assert [revision.revision for revision in revisions] == [
        "r6rp0220",
        "r6ex0219",
        "r6su0218",
        "r6tw0217",
        "r6el0216",
        "r6tn0215",
        "r6pz0214",
        "r6rt0213",
        "r6re0212",
        "r6sr0211",
        "r6sz0210",
        "r6nz0209",
        "r6fz0208",
        "r6ov0207",
        "r6rp0206",
        "r6sf0205",
        "r6pa0204",
        "r6pn0203",
        "r6pb0202",
        "r6pi0201",
        "r6pr0200",
        "r6pe0199",
        "r6pc0198",
        "r6rp0197",
        "r6ct0196",
        "r6op0195",
        "r6cp0194",
        "r6ip0193",
        "r6fs0192",
        "r6th0191",
        "r6sr0190",
        "r6or0189",
        "r6sx0188",
        "r6rg0187",
        "r6dr0186",
        "r6cy0185",
        "r6cr0184",
        "r6or0183",
        "r6sl0182",
        "r6lr0181",
        "r6sp0180",
        "r6cd0179",
        "r6sr0178",
        "r6ko0177",
        "r6rt0176",
        "r6it0175",
        "r6rv0174",
        "r6rr0173",
        "r6rc0172",
        "r6dr0171",
        "r6ac0170",
        "r6st0169",
        "r6sr0168",
        "r6cc0167",
        "r6sc0166",
        "r6it0165",
        "r6pd0164",
        "r6pi0163",
        "r6po0162",
        "r6so0161",
        "r6pt0160",
        "r6al0159",
        "r6sp0158",
        "r6cp0157",
        "r6ce0156",
        "r6rr0155",
        "r6vr0154",
        "r6rc0153",
        "r6ra0152",
        "r6rd0151",
        "r6rh0150",
        "r6pd0149",
        "r6es0148",
        "r6af0147",
        "r6be0146",
        "r6lf0145",
        "r6qf0144",
        "r6fc0143",
        "r6fs0142",
        "r6vp0141",
        "r6re0140",
        "r6sf0139",
        "r6ar0138",
        "r6fe0137",
        "r6rf0136",
        "r6rd0135",
        "r6sf0134",
        "r6vr0133",
        "r6vq0132",
        "r6pf0131",
        "r6rd0130",
        "r6sv0129",
        "r6cg0128",
        "r6re0127",
        "r6tr0126",
        "r6sf0125",
        "r6tf0124",
        "r6rb0123",
        "r6lr0122",
        "r6lf0121",
        "r6hk0120",
        "r6fg0119",
        "r6cg0118",
        "r6sg0117",
        "r6rr0116",
        "r6rf0115",
        "r6sq0114",
        "r6pr0113",
        "r6er0112",
        "r6cf0111",
        "r6uw0110",
        "r6ob0109",
        "r6fp0108",
        "r6qf0107",
        "r6pr0106",
        "r6qp0105",
        "r6qr0104",
        "r6md0103",
        "r6of0102",
        "r6vo0101",
        "r6rr0100",
        "r6hs0099",
        "r6ds0098",
        "r6ei0097",
        "r6sb0096",
        "r6sr0095",
        "r6eo0094",
        "r6ef0093",
        "r6oa0092",
        "r6os0091",
        "r4mf0089",
        "r6sr0088",
        "r6pr0087",
        "r6rw0086",
        "r6cr0085",
        "r6es0084",
        "r6sd0083",
        "r6nr0082",
        "r6wv0081",
        "r6wr0080",
        "r6wa0079",
        "r6ew0078",
        "r6gc0077",
        "r6po0076",
        "r6af0075",
        "r6np0074",
        "r6da0073",
        "r6hr0072",
        "r6mc0071",
        "r6pq0070",
        "r6sv0069",
        "r6st0068",
        "r6pe0067",
        "r5or0066",
        "r6rc0065",
        "r6ar0064",
        "r6bp0063",
        "r6bc0062",
        "r1bc0061",
        "r6an0060",
        "r4ar0059",
        "r6cp0058",
        "r6am0057",
        "r5si0056",
        "r5ir0055",
        "r6ss0054",
        "r4qw0053",
        "r1dp0052",
        "r1ar0051",
        "r1ci0050",
        "r4fr0049",
        "r6vs0048",
        "r4fq0047",
        "r4ri0046",
        "r4me0045",
        "r4mr0044",
        "r4sr0043",
        "r6vc0042",
        "r12lv0041",
        "r11tp0040",
        "r10jr0039",
        "r9rt0038",
        "r8da0037",
        "r7dr0036",
        "r6pv0035",
        "r6nv0034",
        "r4wb0033",
        "r4ni0032",
        "r5ic0031",
        "r4pa0030",
        "r4tr0029",
        "r6sc0028",
        "r5na0027",
        "r5ri0026",
        "r5ae0025",
        "r5pt0024",
        "r5pc0023",
        "r5ir0022",
        "r5su0021",
        "r4jg0020",
        "r4oc0019",
        "r1lm0018",
        "r5ps0017",
        "r4it0016",
        "r4ad0015",
        "g18m0014",
        "g17aj0013",
        "g17ai0012",
        "g16v0011",
        "g16t0010",
        "g16r0009",
        "g16p0008",
        "g16n0007",
        "g16l0006",
        "g16j0005",
        "g16i0004",
        "g16g0003",
        "g16c0002",
        "g16b0001",
    ]
    for filename, expected_hash in HISTORICAL_HASHES.items():
        assert hashlib.sha256((VERSIONS / filename).read_bytes()).hexdigest() == (
            expected_hash
        )


def test_upgrade_is_empty_only_locked_transactional_and_dependency_strict() -> None:
    upgrade, _ = _source().split("def downgrade()", maxsplit=1)
    assert "LOCK TABLE gmi.invitations IN ACCESS EXCLUSIVE MODE" in upgrade
    no_force = upgrade.index("ALTER TABLE gmi.invitations NO FORCE ROW LEVEL SECURITY")
    row_probe = upgrade.index("SELECT EXISTS (SELECT 1 FROM gmi.invitations)")
    force = upgrade.index("ALTER TABLE gmi.invitations FORCE ROW LEVEL SECURITY")
    function_drop = upgrade.index(
        "DROP FUNCTION gmi.preauth_resolve_invitation(bytea) RESTRICT"
    )
    policy_drop = upgrade.index("DROP POLICY rls_invitations_preauth_function_select")
    table_drop = upgrade.index("DROP TABLE gmi.invitations RESTRICT")
    assert no_force < row_probe < force < function_drop < policy_drop < table_drop
    assert "IF invitation_row_present THEN" in upgrade
    assert "REVOKE EXECUTE ON FUNCTION" in upgrade
    assert "REVOKE ALL PRIVILEGES ON TABLE gmi.invitations" in upgrade
    assert "REVOKE ALL PRIVILEGES (" in upgrade


def test_upgrade_catalog_array_checks_are_null_safe() -> None:
    upgrade, _ = _source().split("def downgrade()", maxsplit=1)
    assert "array_agg(policy.polroles::text))[1]::oid[]" in upgrade
    assert "cardinality(invitation_policy_roles) IS DISTINCT FROM 1" in upgrade
    assert "array_agg(proc.proconfig::text))[1]::text[]" in upgrade
    assert "invitation_function_config IS DISTINCT FROM" in upgrade


def test_migration_forbids_cascade_if_exists_and_unbounded_shortcuts() -> None:
    source = _source()
    for pattern in (
        r"\bCASCADE\b",
        r"\bIF\s+EXISTS\b",
        r"\bCREATE\s+ROLE\b",
        r"\bALTER\s+ROLE\b",
        r"\bDROP\s+ROLE\b",
        r"\bREASSIGN\s+OWNED\b",
        r"\bDROP\s+OWNED\b",
        r"\bPASSWORD\b",
        r"postgresql\+psycopg://",
    ):
        assert re.search(pattern, source, re.IGNORECASE) is None
    assert "BYPASSRLS" not in source
    assert "row_security = off" not in source


def test_downgrade_recreates_the_exact_g16g_invitation_surface() -> None:
    _, downgrade = _source().split("def downgrade()", maxsplit=1)
    assert "CREATE TABLE gmi.invitations" in downgrade
    assert "CONSTRAINT pk_invitations PRIMARY KEY" in downgrade
    assert "CONSTRAINT uq_invitations_token_hash UNIQUE" in downgrade
    assert "fk_invitations_consumed_by_user_id_users" in downgrade
    for index_name in (
        "ix_invitations_consumed_by_user_id",
        "ix_invitations_expires_at",
        "ix_invitations_invited_email",
    ):
        assert f"CREATE INDEX {index_name}" in downgrade
    assert "GRANT SELECT (" in downgrade
    assert "TO gmi_preauth_function_owner" in downgrade
    assert "CREATE POLICY rls_invitations_preauth_function_select" in downgrade
    assert "ALTER TABLE gmi.invitations ENABLE ROW LEVEL SECURITY" in downgrade
    assert "ALTER TABLE gmi.invitations FORCE ROW LEVEL SECURITY" in downgrade
    assert "CREATE FUNCTION gmi.preauth_resolve_invitation" in downgrade
    assert "SECURITY DEFINER" in downgrade
    assert "SET search_path = pg_catalog, gmi, pg_temp" in downgrade
    assert "REVOKE ALL PRIVILEGES ON FUNCTION" in downgrade
    assert "GRANT EXECUTE ON FUNCTION" in downgrade


def test_offline_sql_is_bounded_to_the_g16i_revision() -> None:
    upgrade_sql = _offline_sql("upgrade")
    downgrade_sql = _offline_sql("downgrade")
    assert "-- Running upgrade g16g0003 -> g16i0004" in upgrade_sql
    assert "DROP FUNCTION gmi.preauth_resolve_invitation(bytea) RESTRICT" in (
        upgrade_sql
    )
    assert "DROP TABLE gmi.invitations RESTRICT" in upgrade_sql
    assert "-- Running downgrade g16i0004 -> g16g0003" in downgrade_sql
    assert "CREATE TABLE gmi.invitations" in downgrade_sql
    assert "CREATE FUNCTION gmi.preauth_resolve_invitation" in downgrade_sql
