from __future__ import annotations

import ast
import hashlib
from io import StringIO
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from alembic import command

BACKEND_ROOT = Path(__file__).resolve().parents[2]
VERSIONS = BACKEND_ROOT / "alembic" / "versions"
MIGRATION = VERSIONS / "g16v0011_add_own_session_inventory_and_revocation.py"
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
    "g16i0004_remove_dormant_invitation_surface.py": (
        "f3c970d66ef81886ba44c6f8a4e512ea531b3db110a4c46bf0d0eec1c755fff7"
    ),
    "g16j0005_add_oidc_attempt_and_security_audit_foundation.py": (
        "f68774fe70ae0c3035af90806a6c3570ff84eb67607475b01cbb7c7b1f2e4c8f"
    ),
    "g16l0006_add_verified_activation_and_first_session.py": (
        "d98c6f206dbede7cfdb122842cf7f5f60b481e53e812c3f5af8ba63c2ebc7564"
    ),
    "g16n0007_add_existing_binding_sign_in_and_repeat_session.py": (
        "92740dd7386e2662ac7f7e17b27a9766bb7d92d350b6d0e17a9da214bd9f00f8"
    ),
    "g16p0008_add_stable_session_eviction.py": (
        "b24f9719d32fd3a79fbc453cbc225256d8baa9b7f2964fc599997562990d896c"
    ),
    "g16r0009_add_current_session_touch_and_revocation.py": (
        "784694d9a59a721ea0d6d708b47d8ec2afc3942b39a17aa44a922dca73aa272d"
    ),
    "g16t0010_add_application_session_rotation.py": (
        "6379f6ee0872766089be3cfa3a871827a2b03deb9bdeec5ff2949063405591f1"
    ),
}


def _source() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def _offline_sql(direction: str) -> str:
    output = StringIO()
    config = Config(str(BACKEND_ROOT / "alembic.ini"), output_buffer=output)
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    if direction == "upgrade":
        command.upgrade(config, "g16t0010:g16v0011", sql=True)
    else:
        command.downgrade(config, "g16v0011:g16t0010", sql=True)
    return output.getvalue()


def test_revision_identity_graph_and_predecessor_hashes_are_exact() -> None:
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
        "revision": "g16v0011",
        "down_revision": "g16t0010",
        "branch_labels": None,
        "depends_on": None,
    }
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    script = ScriptDirectory.from_config(config)
    assert tuple(script.get_heads()) == ("r6rp0220",)
    assert tuple(script.get_bases()) == ("g16b0001",)
    assert [revision.revision for revision in script.walk_revisions()] == [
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
    assert {
        name: hashlib.sha256((VERSIONS / name).read_bytes()).hexdigest()
        for name in HISTORICAL_HASHES
    } == HISTORICAL_HASHES


def test_structural_policy_role_provider_and_historical_delta_is_zero() -> None:
    source = _source()
    upper = source.upper()
    for token in (
        "CREATE TABLE",
        "DROP TABLE",
        "ADD COLUMN",
        "DROP COLUMN",
        "CREATE INDEX",
        "DROP INDEX",
        "CREATE POLICY",
        "DROP POLICY",
        "ALTER POLICY",
        "CREATE ROLE",
        "ALTER ROLE",
        "DROP ROLE",
        "CREATE OR REPLACE FUNCTION",
        "IF EXISTS",
        "IF NOT EXISTS",
        "CASCADE",
        "EXECUTE FORMAT",
        "EXECUTE IMMEDIATE",
    ):
        assert token not in upper
    assert "DROP CONSTRAINT ck_security_audit_events_provider" not in source
    assert "ADD CONSTRAINT ck_security_audit_events_provider" not in source
    assert "provider_alias = ''auth0''::text" in source


def test_exact_function_signatures_results_hardening_and_executes_are_literal() -> None:
    source = _source()
    for name in (
        "revoke_one_other_own_application_session",
        "revoke_all_application_sessions",
    ):
        assert source.count(f"CREATE FUNCTION gmi.{name}(") == 1
        assert source.count(f"DROP FUNCTION gmi.{name}(") == 1
        assert f"REVOKE EXECUTE ON FUNCTION gmi.{name}(" in source
        assert f"GRANT EXECUTE ON FUNCTION gmi.{name}(" in source
    for token in (
        "p_expected_user_id uuid",
        "p_current_session_id uuid",
        "p_current_session_token_hash bytea",
        "p_target_session_id uuid",
        "p_user_session_set_lock_key bigint",
        "p_observed_at timestamptz",
        "p_session_revoked_event_id uuid",
        "p_all_sessions_revoked_event_id uuid",
        "p_correlation_id uuid",
        "revocation_reason text",
        "revoked_count integer",
    ):
        assert token in source
    assert source.count("LANGUAGE plpgsql") == 2
    assert source.count("VOLATILE") == 2
    assert source.count("PARALLEL UNSAFE") == 2
    assert source.count("\nSTRICT\nSECURITY DEFINER\n") == 2
    assert source.count("SET search_path = pg_catalog, gmi, pg_temp") == 2
    assert source.count(") FROM PUBLIC;") == 2
    assert source.count(") TO gmi_auth_runtime;") == 2


def test_owner_safe_lock_order_mutation_and_audit_are_exact() -> None:
    source = _source()
    revoke_one = source.split(
        "CREATE FUNCTION gmi.revoke_one_other_own_application_session(", 1
    )[1].split("CREATE FUNCTION gmi.revoke_all_application_sessions(", 1)[0]
    positions = [
        revoke_one.index("FROM gmi.users AS candidate"),
        revoke_one.index("pg_advisory_xact_lock(p_user_session_set_lock_key)"),
        revoke_one.index("FROM gmi.application_sessions AS candidate"),
        revoke_one.index("WHERE candidate.session_id = p_target_session_id"),
        revoke_one.index("pg_advisory_xact_lock(event_lock_key)"),
        revoke_one.index("UPDATE gmi.application_sessions AS session_row"),
        revoke_one.index("INSERT INTO gmi.security_audit_events"),
    ]
    assert positions == sorted(positions)
    assert "AND candidate.user_id = p_expected_user_id" in revoke_one
    assert "revocation_reason = 'user_revoked_session'" in revoke_one
    assert "'session_revoked', 'succeeded', 'user_revoked_session'" in revoke_one
    target_lookup = revoke_one.split(
        "WHERE candidate.session_id = p_target_session_id", 1
    )[1].split("IF target_session.session_id IS NULL", 1)[0]
    assert "AND candidate.user_id = p_expected_user_id" in target_lookup
    assert "AND candidate.session_id <> p_current_session_id" in target_lookup
    assert "FOR UPDATE" in target_lookup

    revoke_all = source.split(
        "CREATE FUNCTION gmi.revoke_all_application_sessions(", 1
    )[1].split("DO $g16v_upgrade_final_state$", 1)[0]
    positions = [
        revoke_all.index("FROM gmi.users AS candidate"),
        revoke_all.index("pg_advisory_xact_lock(p_user_session_set_lock_key)"),
        revoke_all.index("FROM gmi.application_sessions AS candidate"),
        revoke_all.index("UPDATE gmi.application_sessions AS session_row"),
        revoke_all.index("INSERT INTO gmi.security_audit_events"),
    ]
    assert positions == sorted(positions)
    assert "revocation_reason = 'user_revoked_all_sessions'" in revoke_all
    assert "'all_sessions_revoked', 'succeeded', 'user_revoked_all_sessions'" in (
        revoke_all
    )
    assert "DELETE FROM gmi.application_sessions" not in source
    assert "SKIP LOCKED" not in source


def test_exact_grant_constraints_inventory_and_downgrade_guards() -> None:
    source = _source()
    for name in (
        "ck_security_audit_events_name",
        "ck_security_audit_events_reason",
        "ck_security_audit_events_intent",
        "ck_security_audit_events_attempt",
        "ck_security_audit_events_subject_links",
    ):
        assert source.count(f"DROP CONSTRAINT {name} RESTRICT") == 2
        assert source.count(f"ADD CONSTRAINT {name}") == 2
    for token in (
        "REVOKE SELECT ON TABLE gmi.application_sessions",
        "REVOKE UPDATE (",
        "GRANT SELECT (",
        "session_id, user_id, created_at, last_seen_at,",
        "absolute_expires_at, revoked_at, safe_client_metadata",
        "safe_select_count <> 8",
        "authenticated_update_count <> 0",
        "'gmi_authenticated_runtime', 'gmi.application_sessions', 'SELECT'",
        "table_count <> 6",
        "column_count <> 69",
        "index_count <> 31",
        "policy_count <> 25",
        "function_count <> 13",
        "auth_runtime_execute_count <> 11",
    ):
        assert token in source
    downgrade = source[source.index("def downgrade") :]
    for token in (
        "WHERE event_name = 'all_sessions_revoked'",
        "reason_code = 'user_revoked_session'",
        "revocation_reason IN (",
        "dependency_present",
        "DROP FUNCTION gmi.revoke_one_other_own_application_session(",
        "DROP FUNCTION gmi.revoke_all_application_sessions(",
        ") RESTRICT;",
        "GRANT SELECT ON TABLE gmi.application_sessions",
        "GRANT UPDATE (",
    ):
        assert token in downgrade
    assert "DELETE FROM" not in downgrade
    assert "TRUNCATE" not in downgrade


def test_upgrade_and_downgrade_locks_are_exact_and_lexical() -> None:
    source = _source()
    locks = (
        "LOCK TABLE gmi.application_sessions IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.security_audit_events IN ACCESS EXCLUSIVE MODE;",
        "LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE;",
    )
    assert all(source.count(lock) == 2 for lock in locks)
    first_positions = tuple(source.index(lock) for lock in locks)
    assert first_positions == tuple(sorted(first_positions))


def test_offline_upgrade_and_downgrade_are_exactly_bounded() -> None:
    upgrade_sql = _offline_sql("upgrade")
    downgrade_sql = _offline_sql("downgrade")
    assert "-- Running upgrade g16t0010 -> g16v0011" in upgrade_sql
    assert (
        "CREATE FUNCTION gmi.revoke_one_other_own_application_session(" in upgrade_sql
    )
    assert "CREATE FUNCTION gmi.revoke_all_application_sessions(" in upgrade_sql
    assert "-- Running downgrade g16v0011 -> g16t0010" in downgrade_sql
    assert "DROP FUNCTION gmi.revoke_one_other_own_application_session(" in (
        downgrade_sql
    )
    assert "DROP FUNCTION gmi.revoke_all_application_sessions(" in downgrade_sql
