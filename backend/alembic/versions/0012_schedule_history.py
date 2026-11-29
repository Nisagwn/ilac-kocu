"""Preserve schedule history and add private daily notes."""

import sqlalchemy as sa

from alembic import op

revision = "0012_schedule_history"
down_revision = "0011_weekly_summaries"


def upgrade() -> None:
    op.create_table(
        "daily_notes",
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
    )
    op.add_column("medication_schedules", sa.Column("ended_at", sa.DateTime(), nullable=True))
    op.add_column("medication_schedules", sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()))

    # Eski sürüm kapanış tarihini tutmuyordu. Son kayıtlı günü koru ve bu tarihten
    # sonra yeni doz varsayma. Kayıtsız, pasif ilaçlarda plan geçmişi bilinmiyor.
    end_date = (
        "date(MAX(d.scheduled_date), '+1 day')" if op.get_context().dialect.name == "sqlite"
        else "MAX(d.scheduled_date) + 1"
    )
    op.execute(f"""
        UPDATE medication_schedules AS s
        SET ended_at = COALESCE(
            (SELECT {end_date} FROM dose_logs AS d WHERE d.schedule_id = s.id), s.start_date
        )
        WHERE EXISTS (
            SELECT 1 FROM medications AS m WHERE m.id = s.medication_id AND m.active = false
        )
    """)


def downgrade() -> None:
    op.drop_column("medication_schedules", "is_current")
    op.drop_column("medication_schedules", "ended_at")
    op.drop_table("daily_notes")
