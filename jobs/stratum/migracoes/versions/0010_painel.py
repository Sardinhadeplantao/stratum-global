"""Painel de Mercado: tabela do snapshot calculado (decisão 0019).

As séries do painel vivem nas tabelas existentes `serie`/`observacao`
(ids `painel_*`, grupo "painel"); só o snapshot precisa de tabela nova.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

Id = sa.BigInteger().with_variant(sa.Integer, "sqlite")


def upgrade() -> None:
    op.create_table(
        "painel_snapshot",
        sa.Column("id", Id, primary_key=True, autoincrement=True),
        sa.Column("ref_date", sa.Date, nullable=False),
        sa.Column("gerado_em", sa.DateTime, nullable=False),
        sa.Column("payload", sa.Text, nullable=False),
        sa.Column("rodada_id", Id, sa.ForeignKey("rodada.id")),
    )
    op.create_index("ix_painel_snapshot_ref", "painel_snapshot",
                    ["ref_date", "gerado_em"])


def downgrade() -> None:
    raise NotImplementedError("Nada é reescrito: corrija com uma migração nova.")
