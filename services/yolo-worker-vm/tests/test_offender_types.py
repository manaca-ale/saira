"""Unit tests for normalize_offender_types (taxonomia de tipo de descarte).

Contexto: em prod o banco tinha 1152 Pessoa / 355 Outro e ZERO Carroça, apesar
de carroça ser evento conhecido no Arruda. A causa era o lookup sem strip de
acento — "carroça" nunca casava com a chave "carroca" e caía no descarte
silencioso. Estes testes travam o comportamento corrigido.
"""
from __future__ import annotations

import json
import logging

import pytest

from worker.detector_gemini import add_transport_vehicle, normalize_offender_types


def test_accented_tokens_map_correctly():
    """O bug original: acento fazia o token ser descartado em silêncio."""
    assert normalize_offender_types(["carroça"]) == ["Carroca"]
    assert normalize_offender_types(["caminhão"]) == ["Caminhao"]
    assert normalize_offender_types(["ônibus"]) == ["Carro"]


def test_truck_is_its_own_category():
    """Caminhão deixou de colapsar em Carro (enum ganhou Caminhao)."""
    assert normalize_offender_types(["caminhao"]) == ["Caminhao"]
    assert normalize_offender_types(["truck"]) == ["Caminhao"]
    assert normalize_offender_types(["carro"]) == ["Carro"]


def test_extended_vocabulary():
    assert normalize_offender_types(["wheelbarrow"]) == ["Carroca"]
    assert normalize_offender_types(["handcart"]) == ["Carroca"]
    assert normalize_offender_types(["van"]) == ["Carro"]
    assert normalize_offender_types(["pedestrian"]) == ["Pessoa"]
    assert normalize_offender_types(["bicicleta"]) == ["Outro"]


def test_case_and_whitespace_insensitive():
    assert normalize_offender_types(["  CARROÇA  "]) == ["Carroca"]


def test_dedupes_preserving_order():
    assert normalize_offender_types(["pessoa", "person", "carro"]) == ["Pessoa", "Carro"]


def test_empty_input():
    assert normalize_offender_types(None) == []
    assert normalize_offender_types([]) == []


def test_unmapped_token_is_dropped_but_logged(caplog):
    """Token fora do mapa não pode virar lacuna invisível na taxonomia."""
    with caplog.at_level(logging.INFO, logger="worker.detector_gemini"):
        assert normalize_offender_types(["pessoa", "hovercraft"]) == ["Pessoa"]

    events = [
        json.loads(r.message)
        for r in caplog.records
        if r.message.startswith("{") and "offender_type_unmapped" in r.message
    ]
    assert events and events[0]["tokens"] == ["hovercraft"]


def test_no_log_when_all_tokens_map(caplog):
    with caplog.at_level(logging.INFO, logger="worker.detector_gemini"):
        normalize_offender_types(["pessoa", "carroça"])
    assert "offender_type_unmapped" not in caplog.text


# --- token genérico de veículo (teste de 18/12/2026, câmera simulada) --------------------
# Textos e tokens reais das respostas: os três alertas saíram só como "Pessoa".
@pytest.mark.parametrize("token,resumo,esperado", [
    ("motor_vehicle", "Uma caminhonete prata está estacionada ao lado da pilha de lixo. Um homem desce "
                      "da caçamba/veículo e retira sacos brancos.", "Carro"),
    ("motorist", "No primeiro frame, um carro prata puxando reboque vermelho com carga para na área.", "Carro"),
    ("motor_vehicle", "Caminhao bau manobra e estaciona de re junto a pilha de residuos.", "Caminhao"),
])
def test_generic_vehicle_token_takes_the_type_from_the_same_answer(token, resumo, esperado, caplog):
    with caplog.at_level(logging.INFO, logger="worker.detector_gemini"):
        assert normalize_offender_types(["person", token], None, resumo) == ["Pessoa", esperado]
    assert "offender_type_unmapped" not in caplog.text


def test_vehicle_model_wins_over_the_summary():
    assert normalize_offender_types(["motor_vehicle"], "Caminhão", "Um carro passa ao fundo.") == ["Caminhao"]


def test_generic_vehicle_without_any_clue_is_a_car():
    assert normalize_offender_types(["motor-vehicle"], None, "Descarte na pilha.") == ["Carro"]
    assert normalize_offender_types(["veículo"]) == ["Carro"]


def test_specific_vehicle_is_not_doubled_by_the_generic_one():
    assert normalize_offender_types(["truck", "motor_vehicle"], None, "carro") == ["Caminhao"]


def test_summary_alone_never_creates_a_vehicle():
    """Carro citado no resumo pode ser só trânsito: sem token de veículo, o tipo não muda."""
    assert normalize_offender_types(["person"], None, "Um carro preto passa pelo local.") == ["Pessoa"]


# --- coerência com a etiqueta de transporte ----------------------------------------------
def test_cart_label_adds_the_cart():
    assert add_transport_vehicle(["Pessoa"], "cart") == ["Pessoa", "Carroca"]
    assert add_transport_vehicle(["Pessoa", "Carroca"], "cart") == ["Pessoa", "Carroca"]


def test_motor_vehicle_label_adds_a_vehicle_only_when_missing():
    assert add_transport_vehicle(["Pessoa"], "motor_vehicle", None, "Caminhão de mudança") == ["Pessoa", "Caminhao"]
    assert add_transport_vehicle(["Moto"], "motor_vehicle", None, "carro") == ["Moto"]


@pytest.mark.parametrize("transport", ["on_foot", "bicycle", "none", None])
def test_other_labels_change_nothing(transport):
    assert add_transport_vehicle(["Pessoa"], transport, None, "carro") == ["Pessoa"]
