"""motivo da rejeição em detections

Revision ID: x5y6z7a8b9c0
Revises: w4x5y6z7a8b9
Create Date: 2026-12-19

Ao rejeitar um alerta, o operador pode escolher o motivo numa lista curta, no lugar de
depender do comentário livre (decisão do Alexandre em 19/12/2026):

- rejection_reason: conteiner | catador | sem_descarte | coleta_oficial | outro.

Nullable e sem backfill: rejeições antigas e rejeições sem motivo marcado ficam NULL.
O campo é opcional na API (POST /detections/{id}/classify), então a ordem de implantação
entre backend e tela não importa.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "x5y6z7a8b9c0"
down_revision: Union[str, None] = "w4x5y6z7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("detections", sa.Column("rejection_reason", sa.String(24), nullable=True))


def downgrade() -> None:
    op.drop_column("detections", "rejection_reason")
