"""Require administrative verification for clinician accounts.

Revision ID: 0013_clinician_verification
Revises: 0012_schedule_history
"""
from alembic import op
import sqlalchemy as sa


revision = "0013_clinician_verification"
down_revision = "0012_schedule_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "clinicians",
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("clinicians", "is_verified")
