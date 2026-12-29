"""add secure case handovers

Revision ID: 8a1b2c3d4e5f
Revises: 43dae75d2737
Create Date: 2026-12-29
"""

from alembic import op
import sqlalchemy as sa

revision = "8a1b2c3d4e5f"
down_revision = "43dae75d2737"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "case_handovers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=False),
        sa.Column("receiver_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["case_id"],
            ["investigation_cases.id"],
            name=op.f("fk_case_handovers_case_id_investigation_cases"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"],
            ["users.id"],
            name=op.f("fk_case_handovers_sender_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["receiver_id"],
            ["users.id"],
            name=op.f("fk_case_handovers_receiver_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_handovers")),
        sa.UniqueConstraint(
            "token_hash",
            name=op.f("uq_case_handovers_token_hash"),
        ),
    )

    op.create_index(
        op.f("ix_case_handovers_case_id"),
        "case_handovers",
        ["case_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f("ix_case_handovers_case_id"),
        table_name="case_handovers",
    )
    op.drop_table("case_handovers")