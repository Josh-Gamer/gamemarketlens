"""Phase 6G R4: additive professional critic report family.

Revision ID: r4oc0019; sole predecessor: r1lm0018.
Only two report CHECK constraints change. No rows, grants, functions or policies.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "r4oc0019"
down_revision: str | Sequence[str] | None = "r1lm0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Frozen migration literals, independent of mutable runtime contracts.
OLD_PAIRS = (
    ("research_report_igdb_game_profile_run", "igdb_game_profile"),
    ("research_report_wikidata_game_profile_run", "wikidata_game_profile"),
    ("research_report_igdb_wikidata_game_profile_run", "igdb_wikidata_game_profile"),
    ("research_report_igdb_steam_store_profile_run", "igdb_steam_store_profile"),
    (
        "research_report_igdb_steam_store_browser_page_run",
        "igdb_steam_store_browser_profile",
    ),
    (
        "research_report_igdb_steam_store_player_feedback_run",
        "igdb_steam_player_feedback",
    ),
    (
        "research_report_igdb_steam_store_player_feedback_browser_page_run",
        "igdb_steam_player_feedback_browser",
    ),
    ("research_report_igdb_itad_price_snapshot_run", "igdb_itad_price_snapshot"),
)
NEW_PAIR = (
    "research_report_igdb_opencritic_critic_evidence_run",
    "igdb_opencritic_critic_evidence",
)
OLD_OPERATION = " OR ".join(
    f"(operation = '{operation}' AND report_family = '{family}')"
    for operation, family in OLD_PAIRS
)
NEW_OPERATION = OLD_OPERATION + (
    f" OR (operation = '{NEW_PAIR[0]}' AND report_family = '{NEW_PAIR[1]}')"
)
BASE = (
    "public_schema_version = 'automatic_research_report_v1' "
    "AND report_contract_version = 'general_game_report_v1' AND ("
    "(operation = 'research_report_igdb_wikidata_game_profile_run' "
    "AND outer_schema_version IS NOT NULL "
    "AND outer_schema_version = 'selected_igdb_wikidata_research_report_v1') "
    "OR (operation = 'research_report_igdb_itad_price_snapshot_run' "
    "AND outer_schema_version IS NOT NULL "
    "AND outer_schema_version = 'selected_igdb_itad_price_snapshot_v1' "
    "AND metadata_version = 2 AND lineage_version = 2) "
)
OLD_PUBLIC = BASE + (
    "OR (operation NOT IN ('research_report_igdb_wikidata_game_profile_run', "
    "'research_report_igdb_itad_price_snapshot_run') "
    "AND outer_schema_version IS NULL))"
)
NEW_PUBLIC = BASE + (
    "OR (operation = 'research_report_igdb_opencritic_critic_evidence_run' "
    "AND outer_schema_version IS NOT NULL "
    "AND outer_schema_version = 'selected_igdb_opencritic_critic_evidence_v1' "
    "AND metadata_version = 2 AND lineage_version = 2) "
    "OR (operation NOT IN ('research_report_igdb_wikidata_game_profile_run', "
    "'research_report_igdb_itad_price_snapshot_run', "
    "'research_report_igdb_opencritic_critic_evidence_run') "
    "AND outer_schema_version IS NULL))"
)


def _guard(expected: str) -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(f"""
        DO $r4oc_guard$ BEGIN
            IF (SELECT count(*) FROM public.gmi_alembic_version) <> 1
               OR (SELECT version_num FROM public.gmi_alembic_version) <> '{expected}'
               OR NOT EXISTS (
                   SELECT 1 FROM pg_catalog.pg_class c
                   JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                   WHERE n.nspname='gmi' AND c.relname='automatic_reports'
                     AND c.relkind='r' AND c.relrowsecurity AND c.relforcerowsecurity
                     AND pg_catalog.pg_get_userbyid(c.relowner)='gmi_schema_owner'
               )
            THEN RAISE EXCEPTION 'Critic migration authority rejected.'; END IF;
        END $r4oc_guard$;
        LOCK TABLE gmi.automatic_reports IN ACCESS EXCLUSIVE MODE;
    """)


def _replace(operation: str, public: str) -> None:
    for name, expression in (
        ("ck_automatic_reports_operation_family", operation),
        ("ck_automatic_reports_public_contract", public),
    ):
        op.execute(f"ALTER TABLE gmi.automatic_reports DROP CONSTRAINT {name}")
        op.execute(
            f"ALTER TABLE gmi.automatic_reports ADD CONSTRAINT {name} "
            f"CHECK ({expression})"
        )


def upgrade() -> None:
    _guard("r1lm0018")
    _replace(NEW_OPERATION, NEW_PUBLIC)


def downgrade() -> None:
    _guard("r4oc0019")
    # Validation scans every row, including retired reports hidden by RLS.
    op.execute(
        "ALTER TABLE gmi.automatic_reports ADD CONSTRAINT "
        f"ck_r4oc_downgrade_old_families CHECK ({OLD_OPERATION})"
    )
    _replace(OLD_OPERATION, OLD_PUBLIC)
    op.execute(
        "ALTER TABLE gmi.automatic_reports DROP CONSTRAINT "
        "ck_r4oc_downgrade_old_families"
    )
