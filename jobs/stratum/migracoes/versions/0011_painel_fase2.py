"""Painel de Mercado Fase 2: coleta bruta de fontes não-seriais.

COT (CFTC), LIQN (MCP), ICI, listas de constituintes e caches do EDGAR
não são séries (data, valor): são documentos coletados. Ficam em
`painel_coleta_bruta`, append-only como o resto (regra 2): cada coleta
grava o documento com a data de referência da fonte; o snapshot lê o
mais recente por fonte. Nada é reescrito — revisão é linha nova.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

Id = sa.BigInteger().with_variant(sa.Integer, "sqlite")


def upgrade() -> None:
    op.create_table(
        "painel_coleta_bruta",
        sa.Column("id", Id, primary_key=True, autoincrement=True),
        sa.Column("fonte", sa.Text, nullable=False),       # cftc_cot, liqn, ici, constituintes_sp, edgar_ndx...
        sa.Column("referencia", sa.Date),                  # data a que o documento se refere (ex.: terça do COT)
        sa.Column("coletado_em", sa.DateTime, nullable=False),
        sa.Column("payload", sa.Text, nullable=False),     # JSON do documento
        sa.Column("rodada_id", Id, sa.ForeignKey("rodada.id")),
    )
    op.create_index("ix_painel_coleta_bruta_fonte", "painel_coleta_bruta",
                    ["fonte", "coletado_em"])


def downgrade() -> None:
    raise NotImplementedError("Nada é reescrito: corrija com uma migração nova.")
