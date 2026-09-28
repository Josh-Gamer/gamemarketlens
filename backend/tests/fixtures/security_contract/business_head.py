"""Offline-only business successor; never included in production version locations."""

from alembic import op

revision = "test_business_head"
down_revision = "r6sc0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(
        "COMMENT ON TABLE gmi.saved_report_visual_admissions "
        "IS 'Offline business migration probe'"
    )


def downgrade() -> None:
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("COMMENT ON TABLE gmi.saved_report_visual_admissions IS NULL")
