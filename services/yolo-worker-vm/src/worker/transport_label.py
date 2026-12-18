# -*- coding: utf-8 -*-
"""Etiqueta do meio de transporte no detail g3 (frente saira-fp-reducao, dez/2026).

O detail g3 passa a responder, NA MESMA chamada, como chegou quem interage com a pilha.
O campo não muda o veredito: só ordena os alertas em duas filas para o operador.

  fila principal  = veículo motorizado ou carrinho/carroça
  fila secundária = a pé, bicicleta ou ninguém interagindo

Medido no histórico da pi-cam-001 (campanha 54): na fila principal a assertividade
projetada vai de ~37% para 53% a 82%; o campo é estável entre leituras (37/39) e custa
+US$ 0,00005 por evento. A instrução e o jeito de acrescentar o campo ao schema são os
mesmos da rodada medida (variante "só transporte"); as três perguntas de rastreio do
material ficaram de fora de propósito, porque deixam o veredito mais rigoroso e somem
confirmadas.

Regras deste módulo:
  - nada aqui pode derrubar um alerta: resposta sem o campo ou com valor fora da lista
    vira etiqueta ausente (None), nunca erro;
  - modo etiqueta: a fila ordena, não esconde nem filtra.
"""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Optional

TRANSPORT_VALUES = ("motor_vehicle", "cart", "bicycle", "on_foot", "none")
MAIN_QUEUE_TRANSPORTS = frozenset({"motor_vehicle", "cart"})
QUEUE_MAIN = "principal"
QUEUE_SECONDARY = "secundaria"

# Texto exatamente igual ao da rodada medida. Mudar o texto pede medir de novo.
TRANSPORT_INSTRUCTION = (
    "Additionally, and independently of your verdict, report one observation. "
    "transport: how the person who interacts with the pile arrived: motor_vehicle (car, van, truck, motorcycle "
    "or motor tricycle that stops at the pile), cart (hand cart, wheelbarrow, wagon, trailer, shopping cart), "
    "bicycle, on_foot, or none if nobody interacts with the pile. "
    "Keep the original dumping criteria for the verdict."
)


def with_transport(system_prompt: str, schema: dict) -> tuple[str, dict]:
    """Prompt e schema do detail com o campo `transport` (obrigatório, enum fechado)."""
    schema = deepcopy(schema)
    schema.setdefault("properties", {})["transport"] = {
        "type": "string", "enum": list(TRANSPORT_VALUES)}
    required = schema.setdefault("required", [])
    if "transport" not in required:
        required.append("transport")
    return system_prompt + "\n\n" + TRANSPORT_INSTRUCTION, schema


def parse_transport(raw_json: Optional[str]) -> Optional[str]:
    """Valor de `transport` na resposta do modelo; None se faltar ou vier fora da lista."""
    try:
        value = json.loads(raw_json or "").get("transport")
    except (ValueError, AttributeError):
        return None
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    return value if value in TRANSPORT_VALUES else None


def queue_for(transport: Optional[str]) -> Optional[str]:
    """Fila do alerta. Sem etiqueta (None) não há fila: o alerta aparece como hoje."""
    if transport is None:
        return None
    return QUEUE_MAIN if transport in MAIN_QUEUE_TRANSPORTS else QUEUE_SECONDARY
