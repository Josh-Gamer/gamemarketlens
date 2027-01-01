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
MIGRATION = VERSIONS / "g16g0003_add_account_rls_and_preauth_resolvers.py"

POLICIES = (
    "rls_users_authenticated_select_own",
    "rls_users_preauth_function_select",
    "rls_external_identities_authenticated_select_own",
    "rls_external_identities_authenticated_update_own",
    "rls_external_identities_preauth_function_select",
    "rls_invitations_preauth_function_select",
    "rls_application_sessions_authenticated_select_own",
    "rls_application_sessions_authenticated_update_own",
    "rls_application_sessions_preauth_function_select",
)
FUNCTION_SIGNATURES = (
    "gmi.preauth_resolve_external_identity(text, text)",
    "gmi.preauth_resolve_invitation(bytea)",
    "gmi.preauth_resolve_application_session(bytea)",
)
ROLES = (
    "gmi_schema_owner",
    "gmi_authenticated_runtime",
    "gmi_preauth_runtime",
    "gmi_preauth_function_owner",
    "gmi_operator_runtime",
    "gmi_operator_function_owner",
)


def _source() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def _offline_sql(direction: str) -> str:
    output = StringIO()
    config = Config(str(BACKEND_ROOT / "alembic.ini"), output_buffer=output)
    if direction == "upgrade":
        command.upgrade(config, "g16g0003", sql=True)
    else:
        command.downgrade(config, "g16g0003:g16c0002", sql=True)
    return output.getvalue()


def test_g16g_revision_is_immutable_below_the_g16i_linear_head() -> None:
    source = _source()
    tree = ast.parse(source)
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
        "revision": "g16g0003",
        "down_revision": "g16c0002",
        "branch_labels": None,
        "depends_on": None,
    }

    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    script = ScriptDirectory.from_config(config)
    revisions = list(script.walk_revisions())
    assert script.get_heads() == ["r6rp0220"]
    assert {revision.revision for revision in revisions} == {
        "g16b0001",
        "g16c0002",
        "g16g0003",
        "g16i0004",
        "g16j0005",
        "g16l0006",
        "g16n0007",
        "g16p0008",
        "g16r0009",
        "g16t0010",
        "g16v0011",
        "g17ai0012",
        "g17aj0013",
        "g18m0014",
        "r4ad0015",
        "r4it0016",
        "r5ps0017",
        "r1lm0018",
        "r4oc0019",
        "r4jg0020",
        "r5su0021",
        "r5ir0022",
        "r5pc0023",
        "r5pt0024",
        "r5ae0025",
        "r5ri0026",
        "r5na0027",
        "r6sc0028",
        "r4tr0029",
        "r4pa0030",
        "r5ic0031",
        "r4ni0032",
        "r4wb0033",
        "r6nv0034",
        "r6pv0035",
        "r7dr0036",
        "r8da0037",
        "r9rt0038",
        "r10jr0039",
        "r11tp0040",
        "r12lv0041",
        "r6vc0042",
        "r4sr0043",
        "r4mr0044",
        "r4ri0046",
        "r4fq0047",
        "r6vs0048",
        "r4fr0049",
        "r1ci0050",
        "r1ar0051",
        "r1dp0052",
        "r4qw0053",
        "r6ss0054",
        "r5ir0055",
        "r5si0056",
        "r6am0057",
        "r6cp0058",
        "r4ar0059",
        "r6an0060",
        "r1bc0061",
        "r6bc0062",
        "r6hr0072",
        "r6wr0080",
        "r6hk0120",
        "r6it0165",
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
        "r6wa0079",
        "r6ew0078",
        "r6gc0077",
        "r6po0076",
        "r6af0075",
        "r6np0074",
        "r6da0073",
        "r6mc0071",
        "r6pq0070",
        "r6sv0069",
        "r6st0068",
        "r6pe0067",
        "r5or0066",
        "r6rc0065",
        "r6ar0064",
        "r6bp0063",
        "r4me0045",
    }
    assert len(revisions) == 219

    expected_hashes = {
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
    for filename, expected_hash in expected_hashes.items():
        assert hashlib.sha256((VERSIONS / filename).read_bytes()).hexdigest() == (
            expected_hash
        )


def test_exact_roles_policies_functions_and_rls_enable_force_are_present() -> None:
    source = _source()
    for role in ROLES:
        assert role in source
    for policy in POLICIES:
        assert source.count(f"CREATE POLICY {policy}") == 1
        assert source.count(f"DROP POLICY {policy}") == 1
    assert source.count("CREATE POLICY ") == 9
    assert source.count("FOR UPDATE TO gmi_authenticated_runtime") == 2
    assert source.count("FOR SELECT TO gmi_authenticated_runtime") == 3
    assert source.count("FOR SELECT TO gmi_preauth_function_owner") == 4
    assert "FOR INSERT" not in source
    assert "FOR DELETE" not in source
    assert "TO PUBLIC\nUSING" not in source

    for signature in FUNCTION_SIGNATURES:
        assert source.count(signature) >= 3
    assert source.count("CREATE FUNCTION gmi.preauth_resolve_") == 3
    assert source.count("LANGUAGE SQL") == 3
    assert source.count("\nSTABLE\nSTRICT\nSECURITY DEFINER") == 3
    assert source.count("SET search_path = pg_catalog, gmi, pg_temp") == 3

    for table in (
        "users",
        "external_identities",
        "invitations",
        "application_sessions",
    ):
        assert source.count(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY") == 1
        assert source.count(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY") == 1
        assert source.count(f"ALTER TABLE gmi.{table} NO FORCE ROW LEVEL SECURITY") == 1
        assert source.count(f"ALTER TABLE gmi.{table} DISABLE ROW LEVEL SECURITY") == 1


def test_exact_schema_table_column_and_function_grants_are_frozen() -> None:
    source = _source()
    assert "GRANT SELECT, INSERT, UPDATE, DELETE" in source
    assert "ON TABLE public.gmi_alembic_version" in source
    assert "GRANT USAGE ON SCHEMA gmi TO" in source
    assert "GRANT USAGE, CREATE ON SCHEMA gmi TO" in source
    assert "GRANT SELECT ON TABLE gmi.users TO gmi_authenticated_runtime" in source
    assert "GRANT SELECT (user_id, role, status, updated_at, deleted_at)" in source
    assert "UPDATE (normalized_email, email_verified, last_seen_at)" in source
    assert "GRANT SELECT (external_identity_id, user_id, issuer, subject)" in source
    assert "invitation_id, invited_email, token_hash, created_at, expires_at" in source
    assert "session_token_hash, last_seen_at, idle_expires_at, revoked_at" in source
    assert source.count("TO gmi_preauth_runtime;") == 3
    assert "ALL TABLES" not in source
    assert "ALL FUNCTIONS" not in source
    assert "WITH GRANT OPTION" not in source
    assert "GRANT CREATE ON SCHEMA gmi TO gmi_authenticated_runtime" not in source
    assert "GRANT CREATE ON SCHEMA gmi TO gmi_preauth_runtime" not in source
    assert "GRANT CREATE ON SCHEMA gmi TO gmi_operator_runtime" not in source


def test_migration_has_no_role_provisioning_broad_ownership_or_secret_material() -> (
    None
):
    source = _source()
    forbidden_patterns = (
        r"\bCREATE\s+ROLE\b",
        r"\bALTER\s+ROLE\b",
        r"\bDROP\s+ROLE\b",
        r"\bREASSIGN\s+OWNED\b",
        r"\bDROP\s+OWNED\b",
        r"\bCASCADE\b",
        r"\bPASSWORD\b",
        r"postgresql\+psycopg://",
        r"gmi_g16g_(?:admin|migration|authenticated|preauth|operator)",
    )
    for pattern in forbidden_patterns:
        assert re.search(pattern, source, re.IGNORECASE) is None
    assert "BYPASSRLS" not in source
    assert "row_security = off" not in source
    assert "REASSIGN OWNED" not in source


def test_upgrade_and_asymmetric_downgrade_role_lifecycles_are_exact() -> None:
    source = _source()
    upgrade, downgrade = source.split("def downgrade()", maxsplit=1)
    assert upgrade.rstrip().endswith('_execute("SET LOCAL ROLE NONE")')
    assert "SET ROLE " not in upgrade.replace("SET LOCAL ROLE ", "")
    assert "SET LOCAL ROLE NONE" not in downgrade
    assert "SET LOCAL ROLE gmi_preauth_function_owner" in downgrade
    assert "SET LOCAL ROLE gmi_schema_owner" in downgrade

    execute_revoke = downgrade.index("REVOKE EXECUTE ON FUNCTION")
    function_drop = downgrade.index("DROP FUNCTION")
    grant_revoke = downgrade.index("REVOKE ALL PRIVILEGES ON TABLE")
    policy_drop = downgrade.index("DROP POLICY")
    no_force = downgrade.index("NO FORCE ROW LEVEL SECURITY")
    disable = downgrade.index("DISABLE ROW LEVEL SECURITY")
    assert execute_revoke < function_drop < grant_revoke < policy_drop < no_force
    assert no_force < disable
    assert "REVOKE SELECT, INSERT, UPDATE, DELETE" not in downgrade
    assert "public.gmi_alembic_version" not in downgrade


def test_offline_upgrade_and_downgrade_sql_emit_expected_security_ddl_only() -> None:
    upgrade_sql = _offline_sql("upgrade")
    downgrade_sql = _offline_sql("downgrade")

    assert "-- Running upgrade g16c0002 -> g16g0003" in upgrade_sql
    assert "CREATE POLICY rls_users_authenticated_select_own" in upgrade_sql
    assert "CREATE FUNCTION gmi.preauth_resolve_external_identity" in upgrade_sql
    assert "ALTER TABLE gmi.application_sessions FORCE ROW LEVEL SECURITY" in (
        upgrade_sql
    )
    assert "SET LOCAL ROLE NONE" in upgrade_sql
    assert "-- Running downgrade g16g0003 -> g16c0002" in downgrade_sql
    assert "DROP FUNCTION gmi.preauth_resolve_external_identity(text, text)" in (
        downgrade_sql
    )
    assert "SET LOCAL ROLE NONE" not in downgrade_sql

    combined = upgrade_sql + downgrade_sql
    for pattern in (
        r"\bCREATE\s+ROLE\b",
        r"\bALTER\s+ROLE\b",
        r"\bDROP\s+ROLE\b",
        r"\bREASSIGN\s+OWNED\b",
        r"\bDROP\s+OWNED\b",
        r"\bCASCADE\b",
    ):
        assert re.search(pattern, combined, re.IGNORECASE) is None
