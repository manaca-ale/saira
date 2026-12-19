from pydantic import BaseModel, Field, field_serializer, field_validator, model_validator
from datetime import datetime
from typing import Optional, List
from decimal import Decimal
from uuid import UUID
from enum import Enum

from app.core.media_links import sign_media_url, strip_media_signature


class DetectionStatus(str, Enum):
    PENDENTE = "Pendente"
    CONFIRMADO = "Confirmado"
    REJEITADO = "Rejeitado"
    INDETERMINADO = "Indeterminado"


class ClassifyAction(str, Enum):
    """Statuses a user can assign via POST /detections/{id}/classify.

    PENDENTE é o estado inicial implícito — não é uma ação do usuário.
    """

    CONFIRMADO = "Confirmado"
    REJEITADO = "Rejeitado"
    INDETERMINADO = "Indeterminado"


class RejectionReason(str, Enum):
    """Por que o operador rejeitou o alerta (lista curta, opcional, só com Rejeitado).

    Serve para medir os alertas falsos por causa sem depender do comentário livre.
    Os valores são gerais, de qualquer ponto de monitoramento:
      conteiner       — houve descarte, mas dentro do contêiner ou lixeira (lugar certo)
      catador         — catador ou alguém mexendo no material, sem deixar nada
      sem_descarte    — ninguém descartou (passagem, veículo parado, engano da IA)
      coleta_oficial  — caminhão de coleta, gari ou equipe de limpeza
      outro           — nenhum dos anteriores (o comentário explica)
    """

    CONTEINER = "conteiner"
    CATADOR = "catador"
    SEM_DESCARTE = "sem_descarte"
    COLETA_OFICIAL = "coleta_oficial"
    OUTRO = "outro"


class DetectionBase(BaseModel):
    camera_id: Optional[int] = None
    timestamp: datetime
    logradouro: Optional[str] = Field(None, max_length=255)
    bairro: Optional[str] = Field(None, max_length=100)
    rpa: Optional[str] = Field(None, max_length=10)
    latitude: Decimal
    longitude: Decimal
    waste_type: Optional[str] = Field(None, max_length=100)
    material_type: Optional[str] = Field(None, max_length=100)
    volume_m3: Optional[Decimal] = None
    offenders: Optional[str] = Field(None, max_length=255)
    status: DetectionStatus = DetectionStatus.PENDENTE
    image_url: Optional[str] = Field(None, max_length=512)
    confidence_score: Optional[Decimal] = Field(None, ge=0, le=1)

    @field_validator("image_url", mode="before")
    @classmethod
    def _sem_assinatura(cls, v):
        # O painel devolve o link assinado ao trocar o quadro; o banco guarda o caminho limpo.
        return strip_media_signature(v)


class DetectionCreate(DetectionBase):
    pass


class DetectionUpdate(BaseModel):
    status: Optional[DetectionStatus] = None
    offenders: Optional[str] = Field(None, max_length=255)
    waste_type: Optional[str] = Field(None, max_length=100)
    material_type: Optional[str] = Field(None, max_length=100)
    volume_m3: Optional[Decimal] = None
    image_url: Optional[str] = Field(None, max_length=512)

    @field_validator("image_url", mode="before")
    @classmethod
    def _sem_assinatura(cls, v):
        return strip_media_signature(v)


class DetectionClassify(BaseModel):
    """Payload para POST /detections/{id}/classify.

    Permite ao usuário classificar a validade de uma ocorrência detectada.
    """

    status: ClassifyAction
    validity_comment: Optional[str] = Field(None, max_length=400)
    rejection_reason: Optional[RejectionReason] = None

    @model_validator(mode="after")
    def _motivo_so_com_rejeitado(self):
        if self.rejection_reason is not None and self.status != ClassifyAction.REJEITADO:
            raise ValueError("rejection_reason só vale com status Rejeitado")
        return self


class DetectionResponse(DetectionBase):
    id: UUID
    classified_at: Optional[datetime] = None
    classified_by: Optional[int] = None
    validity_comment: Optional[str] = None
    # Motivo da rejeição escolhido pelo operador (RejectionReason); None = não marcado.
    rejection_reason: Optional[str] = None
    event_ref: Optional[str] = None
    video_status: Optional[str] = None
    gate_fg_px: Optional[int] = None
    gate_delta_px: Optional[int] = None
    gate_config_version: Optional[str] = None
    # Etiqueta do meio de transporte e fila do alerta (principal | secundaria); None = sem etiqueta.
    transport: Optional[str] = None
    alert_queue: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

    @field_serializer("image_url")
    def _assinar_foto(self, v: Optional[str]) -> Optional[str]:
        return sign_media_url(v)


class DetectionVideoResponse(BaseModel):
    """Estado do clipe de vídeo de 2min da detecção (dispositivos event-driven).

    status:
      none        — detecção sem event_ref (dispositivo não event-driven)
      requested   — comando enviado ao dispositivo, aguardando upload
      available   — mp4 disponível em video_url
      unavailable — pedido expirou sem upload (Pi offline / clipe perdido);
                    pode ser re-requisitado
    """

    detection_id: UUID
    event_ref: Optional[str] = None
    status: str
    video_url: Optional[str] = None
    requested_at: Optional[datetime] = None

    @field_serializer("video_url")
    def _assinar_video(self, v: Optional[str]) -> Optional[str]:
        return sign_media_url(v)


class DetectionSearchItem(DetectionResponse):
    """Item de /detections/search enriquecido para a listagem do frontend.

    offender_types traz o tipo EFETIVO por detecção: rótulos manuais vencem
    os da IA quando ambos existem (mesma regra dos dashboards de infratores).
    """

    camera_name: Optional[str] = None
    camera_device_id: Optional[str] = None
    offender_types: List[str] = []


class DetectionListResponse(BaseModel):
    items: List[DetectionSearchItem]
    total: int
    skip: int
    limit: int


class DetectionFilterOptionsResponse(BaseModel):
    """Valores distintos do banco para popular os filtros do frontend.

    Retorna o domínio completo (todos os bairros/logradouros já registrados),
    independente de paginação ou de outros filtros ativos na tela.
    """

    bairros: List[str]
    logradouros: List[str]


class DetectionAnalyzedFrame(BaseModel):
    frame_name: str
    image_url: str
    is_default: bool = False

    @field_serializer("image_url")
    def _assinar_quadro(self, v: str) -> str:
        return sign_media_url(v)


class DetectionAnalyzedFramesResponse(BaseModel):
    detection_id: UUID
    selected_frame_name: Optional[str] = None
    frames: List[DetectionAnalyzedFrame]
