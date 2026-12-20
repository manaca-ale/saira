"""Motivo da rejeição em lista (frente saira-fp-reducao, dez/2026).

Ao rejeitar um alerta, o operador pode escolher o motivo numa lista curta
(conteiner | catador | sem_descarte | coleta_oficial | outro). Decisão do Alexandre em
19/12/2026. No histórico da pi-cam, a maior parte das rejeições da fila principal é
descarte dentro do contêiner, e isso só aparecia no comentário livre.

O que estes testes seguram:
  - o motivo é opcional: rejeitar sem motivo continua funcionando como antes;
  - só os valores da lista entram, e só junto com Rejeitado;
  - reclassificar troca ou apaga o motivo (não sobra motivo em alerta confirmado);
  - a API devolve o campo, e linha antiga vem com None;
  - a migração entra no fim da cadeia, com uma cabeça só.
"""
import re
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.endpoints.detections import classify_detection, update_detection
from app.core.timezone import now_brazil
from app.models.detection import Detection, DetectionStatus
from app.schemas.detection import (
    DetectionClassify, DetectionResponse, DetectionUpdate, RejectionReason,
)
from tests.conftest import FakeUser

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"
REASONS = ["conteiner", "catador", "sem_descarte", "coleta_oficial", "outro"]


def _detection(**extra):
    base = dict(
        id=uuid.uuid4(), camera_id=1, timestamp=now_brazil(), logradouro="Rua do Sol",
        bairro="Boa Vista", rpa="3", latitude=-8.05, longitude=-34.87, waste_type="Entulho",
        material_type=None, volume_m3=None, offenders=None, status=DetectionStatus.PENDENTE,
        image_url=None, confidence_score=None, classified_at=None, classified_by=None,
        validity_comment=None, rejection_reason=None, event_ref=None, video_status=None,
        gate_fg_px=None, gate_delta_px=None, gate_config_version=None, transport=None,
        alert_queue=None, created_at=now_brazil(), updated_at=now_brazil(),
    )
    base.update(extra)
    return SimpleNamespace(**base)


def _db_with(detection):
    result = MagicMock()
    result.scalar_one_or_none.return_value = detection
    db = MagicMock()
    db.execute = AsyncMock(return_value=result)
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db


async def _classify(detection, **payload):
    db = _db_with(detection)
    out = await classify_detection(
        detection_id=detection.id, classify_data=DetectionClassify(**payload),
        db=db, current_user=FakeUser(id=7),
    )
    db.commit.assert_awaited_once()
    return out


# --- contrato do pedido --------------------------------------------------------------
def test_reason_list_is_the_agreed_one():
    assert [r.value for r in RejectionReason] == REASONS


@pytest.mark.parametrize("reason", REASONS)
def test_every_reason_is_accepted_with_rejeitado(reason):
    data = DetectionClassify(status="Rejeitado", rejection_reason=reason)
    assert data.rejection_reason.value == reason


def test_reason_is_optional():
    assert DetectionClassify(status="Rejeitado").rejection_reason is None
    assert DetectionClassify(status="Rejeitado", rejection_reason=None).rejection_reason is None


def test_unknown_reason_is_refused():
    with pytest.raises(ValidationError):
        DetectionClassify(status="Rejeitado", rejection_reason="latao")


@pytest.mark.parametrize("status", ["Confirmado", "Indeterminado"])
def test_reason_only_goes_with_rejeitado(status):
    with pytest.raises(ValidationError, match="só vale com status Rejeitado"):
        DetectionClassify(status=status, rejection_reason="catador")


# --- endpoint /classify ----------------------------------------------------------------
async def test_reject_with_reason_stores_it():
    det = _detection()
    out = await _classify(det, status="Rejeitado", rejection_reason="conteiner",
                          validity_comment="descarte regular")
    assert out.status == DetectionStatus.REJEITADO
    assert out.rejection_reason == "conteiner"  # texto simples, não o Enum
    assert isinstance(out.rejection_reason, str) and not isinstance(out.rejection_reason, RejectionReason)
    assert out.validity_comment == "descarte regular"
    assert out.classified_by == 7 and out.classified_at is not None


async def test_reject_without_reason_keeps_working_as_before():
    det = _detection()
    out = await _classify(det, status="Rejeitado", validity_comment="pedestre com sacola")
    assert out.status == DetectionStatus.REJEITADO
    assert out.rejection_reason is None
    assert out.validity_comment == "pedestre com sacola"


async def test_reclassifying_to_confirmado_clears_the_reason():
    det = _detection(status=DetectionStatus.REJEITADO, rejection_reason="catador")
    out = await _classify(det, status="Confirmado")
    assert out.status == DetectionStatus.CONFIRMADO
    assert out.rejection_reason is None


async def test_rejecting_again_replaces_the_reason():
    det = _detection(status=DetectionStatus.REJEITADO, rejection_reason="catador")
    out = await _classify(det, status="Rejeitado", rejection_reason="coleta_oficial")
    assert out.rejection_reason == "coleta_oficial"
    # rejeitar de novo sem marcar motivo apaga o anterior: vale a última decisão
    out = await _classify(det, status="Rejeitado")
    assert out.rejection_reason is None


async def test_classify_unknown_detection_is_404():
    db = _db_with(None)
    with pytest.raises(HTTPException) as err:
        await classify_detection(
            detection_id=uuid.uuid4(),
            classify_data=DetectionClassify(status="Rejeitado", rejection_reason="outro"),
            db=db, current_user=FakeUser(),
        )
    assert err.value.status_code == 404


# --- pela rota HTTP (validação do FastAPI) -----------------------------------------------
async def _post_classify(client, detection, body):
    ac, mock_db = client
    result = MagicMock()
    result.scalar_one_or_none.return_value = detection
    mock_db.execute.return_value = result
    return await ac.post(f"/api/v1/detections/{detection.id}/classify", json=body)


async def test_http_reject_with_reason_returns_it(client):
    det = _detection()
    resp = await _post_classify(client, det, {"status": "Rejeitado", "rejection_reason": "conteiner"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "Rejeitado" and body["rejection_reason"] == "conteiner"


async def test_http_old_client_without_the_field_still_rejects(client):
    det = _detection()
    resp = await _post_classify(client, det, {"status": "Rejeitado", "validity_comment": "gato"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["rejection_reason"] is None


@pytest.mark.parametrize("body", [
    {"status": "Rejeitado", "rejection_reason": "latao"},
    {"status": "Confirmado", "rejection_reason": "catador"},
    {"status": "Indeterminado", "rejection_reason": "outro"},
])
async def test_http_bad_reason_is_422_and_nothing_is_saved(client, body):
    det = _detection()
    resp = await _post_classify(client, det, body)
    assert resp.status_code == 422
    assert det.status == DetectionStatus.PENDENTE and det.rejection_reason is None
    client[1].commit.assert_not_awaited()


# --- PATCH do administrador --------------------------------------------------------------
async def _patch(detection, **payload):
    admin = FakeUser()
    admin.cargo = "Administrador"
    db = _db_with(detection)
    return await update_detection(
        detection_id=detection.id, detection_update=DetectionUpdate(**payload),
        db=db, current_user=admin,
    )


async def test_admin_status_change_away_from_rejeitado_clears_the_reason():
    det = _detection(status=DetectionStatus.REJEITADO, rejection_reason="conteiner")
    out = await _patch(det, status="Pendente")
    assert out.rejection_reason is None


async def test_admin_patch_keeping_rejeitado_keeps_the_reason():
    det = _detection(status=DetectionStatus.REJEITADO, rejection_reason="conteiner")
    out = await _patch(det, status="Rejeitado", waste_type="Poda")
    assert out.rejection_reason == "conteiner"


async def test_admin_edit_without_status_keeps_the_reason():
    det = _detection(status=DetectionStatus.REJEITADO, rejection_reason="conteiner")
    out = await _patch(det, waste_type="Poda")
    assert out.waste_type == "Poda"
    assert out.rejection_reason == "conteiner"


# --- contrato da resposta ----------------------------------------------------------------
def test_api_returns_the_reason():
    det = _detection(status="Rejeitado", rejection_reason="sem_descarte")
    assert DetectionResponse.model_validate(det).model_dump()["rejection_reason"] == "sem_descarte"


def test_old_row_comes_with_none():
    det = _detection(status="Rejeitado")
    del det.rejection_reason  # objeto sem o atributo novo (linha antiga)
    assert DetectionResponse.model_validate(det).model_dump()["rejection_reason"] is None


def test_model_has_a_nullable_column_that_fits_every_reason():
    col = Detection.__table__.c.rejection_reason
    assert col.nullable
    assert col.type.length >= max(len(r) for r in REASONS)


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
    assert heads == ["x5y6z7a8b9c0"], f"cabeças: {heads}"
    assert revisions["x5y6z7a8b9c0"] == "w4x5y6z7a8b9"
    text = next(VERSIONS.glob("x5y6z7a8b9c0_*.py")).read_text(encoding="utf-8")
    for needed in ('sa.Column("rejection_reason", sa.String(24), nullable=True)',
                   'op.drop_column("detections", "rejection_reason")'):
        assert needed in text
