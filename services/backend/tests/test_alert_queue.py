"""Fila do alerta pela etiqueta do meio de transporte (frente saira-fp-reducao, dez/2026).

O worker grava em cada alerta `transport` (como chegou quem mexe na pilha) e `alert_queue`
('principal' = veículo motorizado ou carrinho; 'secundaria' = o resto). Decisão do
Alexandre em 04/12/2026: modo etiqueta, ou seja, a fila ORDENA e nada é escondido.

O que estes testes seguram:
  - sem pedir nada, a listagem é a de hoje (mesma ordem, nenhum filtro por fila);
  - sort_by=alert_queue põe a fila principal em cima e, dentro da fila, o mais recente;
  - o filtro por fila só existe quando o operador pede;
  - a API devolve os dois campos, e alerta sem etiqueta vem com None;
  - a migração entra no fim da cadeia, com uma cabeça só.
"""
import re
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy.dialects import postgresql

from app.api.v1.endpoints.detections import search_detections
from app.core.timezone import now_brazil
from app.models.detection import Detection
from app.schemas.detection import DetectionSearchItem
from tests.conftest import FakeUser

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"


async def _search(**params):
    """Chama o endpoint com o banco trocado; devolve (resposta, SQLs executados)."""
    count = MagicMock()
    count.scalar_one.return_value = 0
    rows = MagicMock()
    rows.all.return_value = []
    db = MagicMock()
    db.execute = AsyncMock(side_effect=[count, rows])
    kwargs = dict(
        skip=0, limit=10, rpa=None, status_filter=None, start_date=None, end_date=None,
        bairro=None, logradouro=None, waste_type=None, has_offender=None,
        has_manual_offender=None, camera_id=None, volume_min=None, volume_max=None,
        alert_queue=None, sort_by=None, sort_order="desc",
    )
    kwargs.update(params)
    resp = await search_detections(db=db, current_user=FakeUser(), **kwargs)
    sqls = [
        " ".join(str(c.args[0].compile(dialect=postgresql.asyncpg.dialect(),
                                       compile_kwargs={"literal_binds": True})).split())
        for c in db.execute.await_args_list
    ]
    return resp, sqls


def _order_by(sql: str) -> str:
    return re.split(r"\sLIMIT\s", re.split(r"\sORDER BY\s", sql, maxsplit=1)[1], maxsplit=1)[0]


# --- padrão: a lista de hoje ---------------------------------------------------------
async def test_default_listing_is_unchanged():
    _, (count_sql, list_sql) = await _search()
    assert _order_by(list_sql) == "detections.timestamp DESC"
    assert " WHERE " not in count_sql and " WHERE " not in list_sql


async def test_other_sort_fields_keep_working():
    _, (_, list_sql) = await _search(sort_by="bairro", sort_order="asc")
    assert _order_by(list_sql) == "detections.bairro ASC"


# --- ordenar pela fila -----------------------------------------------------------------
async def test_sort_by_queue_puts_the_main_queue_first_then_newest():
    _, (count_sql, list_sql) = await _search(sort_by="alert_queue")
    assert _order_by(list_sql) == (
        "CASE WHEN (detections.alert_queue = 'principal') THEN 2 "
        "WHEN (detections.alert_queue = 'secundaria') THEN 1 ELSE 0 END DESC, "
        "detections.timestamp DESC"
    )
    # ordenar não filtra: a secundária e os sem etiqueta continuam na lista
    assert " WHERE " not in count_sql and " WHERE " not in list_sql


async def test_sort_by_queue_ascending_flips_only_the_queue():
    _, (_, list_sql) = await _search(sort_by="alert_queue", sort_order="asc")
    order = _order_by(list_sql)
    assert order.endswith("END ASC, detections.timestamp DESC")


# --- filtrar pela fila (só a pedido) -----------------------------------------------------
async def test_filter_by_main_queue():
    _, (count_sql, list_sql) = await _search(alert_queue="principal")
    for sql in (count_sql, list_sql):
        assert "detections.alert_queue IN ('principal')" in sql


async def test_filter_secondary_plus_unlabeled():
    _, (count_sql, _) = await _search(alert_queue="secundaria, sem_fila")
    assert "detections.alert_queue IN ('secundaria')" in count_sql
    assert "detections.alert_queue IS NULL" in count_sql
    assert " OR " in count_sql


async def test_unknown_queue_value_returns_an_empty_page_without_querying():
    resp, sqls = await _search(alert_queue="urgente")
    assert resp.total == 0 and resp.items == []
    assert sqls == []


# --- contrato da API ---------------------------------------------------------------------
def _detection(**extra):
    base = dict(
        id=uuid.uuid4(), camera_id=1, timestamp=now_brazil(), logradouro="Rua do Sol",
        bairro="Boa Vista", rpa="3", latitude=-8.05, longitude=-34.87, waste_type="Entulho",
        material_type=None, volume_m3=None, offenders=None, status="Pendente", image_url=None,
        confidence_score=None, classified_at=None, classified_by=None, validity_comment=None,
        event_ref=None, video_status=None, gate_fg_px=None, gate_delta_px=None,
        gate_config_version=None, created_at=now_brazil(), updated_at=now_brazil(),
    )
    base.update(extra)
    return SimpleNamespace(**base)


def test_api_returns_the_label_and_the_queue():
    item = DetectionSearchItem.model_validate(_detection(transport="cart", alert_queue="principal"))
    data = item.model_dump()
    assert data["transport"] == "cart"
    assert data["alert_queue"] == "principal"


def test_unlabeled_alert_comes_with_none():
    # objeto sem os atributos novos (linha antiga): a API responde None, não erro
    data = DetectionSearchItem.model_validate(_detection()).model_dump()
    assert data["transport"] is None
    assert data["alert_queue"] is None


def test_model_has_nullable_columns():
    cols = Detection.__table__.c
    assert cols.transport.nullable and cols.alert_queue.nullable
    assert cols.transport.type.length == 16 and cols.alert_queue.type.length == 12
    assert cols.alert_queue.index


# --- migração ----------------------------------------------------------------------------
def test_migration_is_the_single_head_of_the_chain():
    revisions, parents = {}, set()
    for path in VERSIONS.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        rev = re.search(r"^revision(?::[^=]*)?=\s*['\"]([^'\"]+)['\"]", text, re.M).group(1)
        down = re.search(r"^down_revision(?::[^=]*)?=\s*['\"]([^'\"]+)['\"]", text, re.M)
        revisions[rev] = down.group(1) if down else None
        if down:
            parents.add(down.group(1))
    heads = sorted(set(revisions) - parents)
    # uma cabeça só; qual é a cabeça, quem diz é o teste da migração mais nova
    assert len(heads) == 1, f"cabeças: {heads}"
    assert revisions["w4x5y6z7a8b9"] == "v3w4x5y6z7a8"
    text = next(VERSIONS.glob("w4x5y6z7a8b9_*.py")).read_text(encoding="utf-8")
    for needed in ('sa.Column("transport", sa.String(16), nullable=True)',
                   'sa.Column("alert_queue", sa.String(12), nullable=True)',
                   'op.drop_column("detections", "transport")',
                   'op.drop_column("detections", "alert_queue")'):
        assert needed in text
