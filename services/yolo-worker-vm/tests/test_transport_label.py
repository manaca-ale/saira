"""Etiqueta do meio de transporte no detail g3 (frente saira-fp-reducao, dez/2026).

Com GEMINI_DETAIL_TRANSPORT_LABEL ligada, o detail g3 responde também `transport` na
mesma chamada e o alerta ganha a fila (principal = veículo motorizado ou carrinho;
secundária = o resto). É etiqueta: ordena, não muda o veredito e não esconde alerta.

O que estes testes seguram:
  - desligada (padrão), a chamada do detail é a de hoje: mesmo prompt, mesmo schema,
    nenhum UPDATE novo;
  - ligada, o texto e o schema enviados são os da rodada medida no histórico;
  - só vale com o prompt g3;
  - a etiqueta nunca derruba um alerta: campo ausente ou inválido vira "sem etiqueta";
  - detecção coalescida só é promovida para a fila principal, nunca rebaixada.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from worker import _prompts_g3, config, db
from worker import detector_gemini as dg
from worker import main as main_mod
from worker import transport_label as tl
from worker.models import GeminiUsage
from worker.schemas_gemini import GeminiInfractionReport

_REPORT = {
    "infraction_confirmed": True,
    "confidence_0_100": 90,
    "evidence_summary": "caminhonete para e descarrega entulho",
    "offender_detected": True,
}


@pytest.fixture
def call(monkeypatch, tmp_path):
    """Roda analyze_with_gemini com o modelo trocado por uma resposta fixa."""
    seen: dict = {"answer": dict(_REPORT)}

    def fake_call_model(image_paths, system_prompt, user_prompt, model_name, response_schema,
                        max_output_tokens=None, **kwargs):
        seen["system"] = system_prompt
        seen["schema"] = response_schema
        return SimpleNamespace(text=json.dumps(seen["answer"]), usage_metadata=None)

    monkeypatch.setattr(dg, "_call_model", fake_call_model)
    monkeypatch.setattr(dg, "_sanitize_report", lambda report, allowed_frame_names: report)
    frame = tmp_path / "2026-12-05_10-00-00-000000-000.jpg"
    frame.write_bytes(b"\xff\xd8\xff\xe0jpeg")

    def run(**kwargs):
        return dg.analyze_with_gemini(image_paths=[frame], request_id="t", **kwargs)

    seen["run"] = run
    return seen


# --- regra da fila --------------------------------------------------------------------
@pytest.mark.parametrize("transport,queue", [
    ("motor_vehicle", "principal"),
    ("cart", "principal"),
    ("bicycle", "secundaria"),
    ("on_foot", "secundaria"),
    ("none", "secundaria"),
    (None, None),
])
def test_queue_rule(transport, queue):
    assert tl.queue_for(transport) == queue


@pytest.mark.parametrize("raw,expected", [
    ('{"transport": "cart"}', "cart"),
    ('{"transport": " Motor_Vehicle "}', "motor_vehicle"),
    ('{"transport": "helicopter"}', None),   # fora da lista
    ('{"transport": null}', None),
    ('{"transport": 3}', None),
    ('{"infraction_confirmed": true}', None),  # campo ausente
    ("[1, 2]", None),
    ("not json", None),
    ("", None),
    (None, None),
])
def test_parse_transport_never_raises(raw, expected):
    assert tl.parse_transport(raw) == expected


def test_instruction_is_the_measured_text():
    """O texto medido no histórico (rodadas t1/at1 de 28/11/2026). Mudou o texto, mede de novo."""
    assert tl.TRANSPORT_INSTRUCTION == (
        "Additionally, and independently of your verdict, report one observation. "
        "transport: how the person who interacts with the pile arrived: motor_vehicle (car, van, truck, "
        "motorcycle or motor tricycle that stops at the pile), cart (hand cart, wheelbarrow, wagon, "
        "trailer, shopping cart), bicycle, on_foot, or none if nobody interacts with the pile. "
        "Keep the original dumping criteria for the verdict."
    )
    # só o transporte: as perguntas de rastreio do material ficaram de fora (somem confirmadas)
    for left_out in ("carried_in", "taken_away", "left_behind"):
        assert left_out not in tl.TRANSPORT_INSTRUCTION


# --- o que vai para o modelo ----------------------------------------------------------
def test_off_by_default_the_g3_call_is_unchanged(call):
    res = call["run"](prompt_version="g3")
    assert call["system"] == _prompts_g3.G3_DETAIL_PROMPT
    assert call["schema"] == GeminiInfractionReport.model_json_schema()
    assert "transport" not in call["schema"]["properties"]
    assert res.transport is None


def test_on_adds_the_instruction_and_the_field_to_the_same_call(call):
    call["answer"]["transport"] = "motor_vehicle"
    res = call["run"](prompt_version="g3", transport_label=True)
    assert call["system"] == _prompts_g3.G3_DETAIL_PROMPT + "\n\n" + tl.TRANSPORT_INSTRUCTION
    base = GeminiInfractionReport.model_json_schema()
    assert call["schema"]["properties"]["transport"] == {
        "type": "string", "enum": ["motor_vehicle", "cart", "bicycle", "on_foot", "none"]}
    assert call["schema"]["required"] == base["required"] + ["transport"]
    # o resto do schema é o de sempre, e o original não foi alterado no lugar
    assert {k: v for k, v in call["schema"]["properties"].items() if k != "transport"} == base["properties"]
    assert "transport" not in GeminiInfractionReport.model_json_schema()["properties"]
    assert res.transport == "motor_vehicle"
    assert res.report.infraction_confirmed is True


@pytest.mark.parametrize("version", ["current", "v2", "v3"])
def test_on_is_ignored_outside_the_g3_prompt(call, version):
    call["answer"]["transport"] = "cart"
    res = call["run"](prompt_version=version, transport_label=True)
    assert tl.TRANSPORT_INSTRUCTION not in call["system"]
    assert "transport" not in call["schema"]["properties"]
    assert res.transport is None


@pytest.mark.parametrize("answer", [{}, {"transport": "spaceship"}, {"transport": None}])
def test_missing_or_invalid_label_keeps_the_verdict(call, answer):
    """A etiqueta nunca derruba o alerta: sem campo válido, veredito igual e etiqueta None."""
    call["answer"].update(answer)
    res = call["run"](prompt_version="g3", transport_label=True)
    assert res.report.infraction_confirmed is True
    assert res.report.confidence_0_100 == 90
    assert res.transport is None


# --- fiação no worker (main._process_with_gemini) -------------------------------------
def _camera() -> SimpleNamespace:
    return SimpleNamespace(id=1, name="cam-1", logradouro="Rua A", bairro="B", rpa="1",
                           latitude=None, longitude=None)


def _wire(monkeypatch, tmp_path: Path, *, flag: bool, detail_prompt: str, transport,
          disposal: bool = True, extra: dict | None = None):
    seen: dict = {"detail_kwargs": None, "updates": [], "recorded": 0, "rows": []}
    report = GeminiInfractionReport(**{**_REPORT, "infraction_confirmed": disposal, **(extra or {})})

    def fake_detail(**kwargs):
        seen["detail_kwargs"] = kwargs
        return SimpleNamespace(
            report=report, usage=GeminiUsage(input_tokens=1, output_tokens=1, total_tokens=2),
            latency_ms=1, model="gemini-3.8-flash", transport=transport)

    def fake_record(**kwargs):
        seen["recorded"] += 1
        seen["rows"] = kwargs["offender_rows"]
        return "det-1"

    monkeypatch.setattr(config, "GEMINI_DRY_RUN", False, raising=False)
    monkeypatch.setattr(config, "GEMINI_PROMPT_VERSION", "current", raising=False)
    monkeypatch.setattr(config, "GEMINI_DETAIL_PROMPT_VERSION", detail_prompt, raising=False)
    monkeypatch.setattr(config, "GEMINI_DETAIL_TRANSPORT_LABEL", flag, raising=False)
    monkeypatch.setattr(main_mod, "analyze_with_gemini", fake_detail)
    monkeypatch.setattr(main_mod, "_record_detection", fake_record)
    monkeypatch.setattr(main_mod, "_persist_detection_summary", lambda **kwargs: None)
    monkeypatch.setattr(main_mod, "_log_gemini_call", lambda **kwargs: None)
    monkeypatch.setattr(main_mod, "update_detection_transport",
                        lambda *args: seen["updates"].append(args))
    jpg = tmp_path / "2026-12-05_10-00-00.jpg"
    jpg.write_bytes(b"jpg")
    seen["out"] = main_mod._process_with_gemini(
        jpg=jpg, device_id="pi-cam-001", camera=_camera(), sequence_paths=[jpg], persist=True)
    return seen


def test_flag_off_calls_the_detail_as_before_and_writes_nothing(monkeypatch, tmp_path):
    seen = _wire(monkeypatch, tmp_path, flag=False, detail_prompt="g3", transport="cart")
    assert "transport_label" not in seen["detail_kwargs"]
    assert seen["updates"] == []
    disposal, payload = seen["out"]
    assert disposal is True and seen["recorded"] == 1
    assert payload["transport"] is None and payload["alert_queue"] is None


@pytest.mark.parametrize("transport,queue", [("motor_vehicle", "principal"), ("on_foot", "secundaria")])
def test_flag_on_labels_the_alert_without_touching_the_verdict(monkeypatch, tmp_path, transport, queue):
    seen = _wire(monkeypatch, tmp_path, flag=True, detail_prompt="g3", transport=transport)
    assert seen["detail_kwargs"]["transport_label"] is True
    disposal, payload = seen["out"]
    # a fila secundária também vira alerta: modo etiqueta, nada é escondido
    assert disposal is True and seen["recorded"] == 1
    assert seen["updates"] == [("det-1", transport, queue)]
    assert payload["transport"] == transport and payload["alert_queue"] == queue


def test_flag_on_without_the_g3_detail_does_nothing(monkeypatch, tmp_path):
    seen = _wire(monkeypatch, tmp_path, flag=True, detail_prompt="", transport="cart")
    assert "transport_label" not in seen["detail_kwargs"]
    assert seen["updates"] == []


def test_flag_on_with_no_label_still_records_the_alert(monkeypatch, tmp_path):
    seen = _wire(monkeypatch, tmp_path, flag=True, detail_prompt="g3", transport=None)
    disposal, payload = seen["out"]
    assert disposal is True and seen["recorded"] == 1
    assert seen["updates"] == []
    assert payload["alert_queue"] is None


def test_flag_on_and_no_disposal_writes_nothing(monkeypatch, tmp_path):
    seen = _wire(monkeypatch, tmp_path, flag=True, detail_prompt="g3", transport="cart",
                 disposal=False)
    disposal, payload = seen["out"]
    assert disposal is False and seen["recorded"] == 0
    assert seen["updates"] == []
    assert payload["transport"] == "cart"  # fica no log/auditoria da janela


# --- tipo de descarte coerente com a fila ----------------------------------------------
_PESSOA = {"offender_detected": True, "offender_types": ["person"], "volume_m3": 1.5,
           "evidence_summary": "Caminhão baú encosta de ré e homens descarregam sobre a pilha."}


def test_alert_by_vehicle_records_the_vehicle_and_counts_the_volume_once(monkeypatch, tmp_path):
    seen = _wire(monkeypatch, tmp_path, flag=True, detail_prompt="g3", transport="motor_vehicle", extra=_PESSOA)
    assert [r.offender_type for r in seen["rows"]] == ["Pessoa", "Caminhao"]
    assert [None if v is None else float(v) for v in (r.estimated_volume_m3 for r in seen["rows"])] == [1.5, None]
    assert seen["out"][1]["offender_types"] == ["Pessoa", "Caminhao"]


def test_flag_off_keeps_the_types_of_today(monkeypatch, tmp_path):
    seen = _wire(monkeypatch, tmp_path, flag=False, detail_prompt="g3", transport="motor_vehicle", extra=_PESSOA)
    assert [r.offender_type for r in seen["rows"]] == ["Pessoa"]


def test_no_disposal_does_not_invent_an_offender(monkeypatch, tmp_path):
    seen = _wire(monkeypatch, tmp_path, flag=True, detail_prompt="g3", transport="cart", disposal=False,
                 extra={"offender_detected": False, "offender_types": None})
    assert seen["out"][1]["offender_types"] == []


# --- gravação (db.update_detection_transport) ------------------------------------------
class _Conn:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.executed: list = []
        self.committed = self.rolled_back = False

    def cursor(self):
        conn = self

        class _Cur:
            def execute(self, sql, params):
                if conn.fail:
                    raise RuntimeError('column "transport" of relation "detections" does not exist')
                conn.executed.append((" ".join(sql.split()), params))

            def close(self):
                pass

        return _Cur()

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


def test_update_only_promotes_a_coalesced_detection(monkeypatch):
    conn = _Conn()
    monkeypatch.setattr(db, "_get_conn", lambda: conn)
    monkeypatch.setattr(db, "_put_conn", lambda c: None)
    db.update_detection_transport("det-1", "cart", "principal")
    sql, params = conn.executed[0]
    assert sql == (
        "UPDATE detections SET transport = %s, alert_queue = %s, updated_at = NOW() "
        "WHERE id = %s AND (alert_queue IS NULL OR (alert_queue <> 'principal' AND %s = 'principal'))"
    )
    assert params == ("cart", "principal", "det-1", "principal")
    assert conn.committed


def test_update_is_a_noop_without_a_label(monkeypatch):
    monkeypatch.setattr(db, "_get_conn", lambda: pytest.fail("não deveria abrir conexão"))
    db.update_detection_transport("det-1", None, None)
    db.update_detection_transport("", "cart", "principal")


def test_update_failure_never_raises(monkeypatch):
    """Worker implantado antes da migração: a coluna não existe, o alerta segue sem etiqueta."""
    conn = _Conn(fail=True)
    monkeypatch.setattr(db, "_get_conn", lambda: conn)
    monkeypatch.setattr(db, "_put_conn", lambda c: None)
    db.update_detection_transport("det-1", "cart", "principal")
    assert conn.rolled_back and not conn.committed
