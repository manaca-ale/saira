"""etiqueta do meio de transporte e fila do alerta em detections

Revision ID: w4x5y6z7a8b9
Revises: v3w4x5y6z7a8
Create Date: 2026-12-05

O detail (funil A, prompt g3) passa a responder, na mesma chamada do veredito, como
chegou quem interage com a pilha. O worker grava a resposta e a fila do alerta:

- transport: motor_vehicle | cart | bicycle | on_foot | none.
- alert_queue: 'principal' (veículo motorizado ou carrinho/carroça) ou 'secundaria'
  (o resto). Só ordena a lista do operador; nenhum alerta é escondido.

Nullable e sem backfill: alertas antigos e alertas gravados com a etiqueta desligada
(GEMINI_DETAIL_TRANSPORT_LABEL=false, o padrão) ficam NULL e aparecem como hoje.
O worker grava por UPDATE depois do INSERT, então a ordem de implantação não importa:
sem esta migração o alerta é gravado sem etiqueta.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "w4x5y6z7a8b9"
down_revision: Union[str, None] = "v3w4x5y6z7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("detections", sa.Column("transport", sa.String(16), nullable=True))
    op.add_column("detections", sa.Column("alert_queue", sa.String(12), nullable=True))
    op.create_index("ix_detections_alert_queue", "detections", ["alert_queue"])


def downgrade() -> None:
    op.drop_index("ix_detections_alert_queue", table_name="detections")
    op.drop_column("detections", "alert_queue")
    op.drop_column("detections", "transport")
