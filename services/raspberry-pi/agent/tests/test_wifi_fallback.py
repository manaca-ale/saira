"""Wi-Fi reserva da Pi (teste em casa, 03/12/2026): lógica pura de decisão."""
import wifi_fallback as wf


def _cfg(**over):
    base = dict(connection="casa-wifi", down_after_s=600.0, up_after_s=300.0, retry_s=120.0)
    base.update(over)
    return wf.FbConfig(**base)


def test_waits_down_after_then_turns_wifi_on():
    cfg, st = _cfg(), wf.FbState()
    assert wf.decide(cfg, st, True, 0.0) is None
    assert wf.decide(cfg, st, False, 10.0) is None        # caiu agora
    assert st.eth_down_since == 10.0
    assert wf.decide(cfg, st, False, 500.0) is None       # < 10 min: espera
    assert wf.decide(cfg, st, False, 611.0) == "wifi_on"


def test_short_blip_resets_counter():
    cfg, st = _cfg(), wf.FbState()
    wf.decide(cfg, st, False, 0.0)
    wf.decide(cfg, st, True, 300.0)                       # voltou antes de 10 min
    assert wf.decide(cfg, st, False, 400.0) is None
    assert wf.decide(cfg, st, False, 900.0) is None       # só 500 s desde a nova queda
    assert wf.decide(cfg, st, False, 1001.0) == "wifi_on"


def test_failed_activation_retries_spaced():
    cfg, st = _cfg(), wf.FbState()
    wf.decide(cfg, st, False, 0.0)
    assert wf.decide(cfg, st, False, 600.0) == "wifi_on"
    wf.record(cfg, st, "wifi_on", False, 600.0, "rede não encontrada")
    assert st.wifi_active is False
    assert wf.decide(cfg, st, False, 660.0) is None        # dentro do retry
    assert wf.decide(cfg, st, False, 721.0) == "wifi_on"


def test_turns_wifi_off_only_after_up_after():
    cfg, st = _cfg(), wf.FbState()
    wf.decide(cfg, st, False, 0.0)
    wf.decide(cfg, st, False, 600.0)
    wf.record(cfg, st, "wifi_on", True, 600.0)
    assert st.wifi_active and st.activations == 1
    assert wf.decide(cfg, st, False, 700.0) is None        # já ligado: nada
    assert wf.decide(cfg, st, True, 1000.0) is None        # voltou agora
    assert wf.decide(cfg, st, False, 1100.0) is None       # oscilou: zera
    assert wf.decide(cfg, st, True, 1200.0) is None
    assert wf.decide(cfg, st, True, 1499.0) is None
    assert wf.decide(cfg, st, True, 1500.0) == "wifi_off"
    wf.record(cfg, st, "wifi_off", True, 1500.0)
    assert st.wifi_active is False
    assert st.wifi_seconds_total == 900.0


def test_history_is_capped():
    cfg, st = _cfg(), wf.FbState()
    for i in range(80):
        wf.record(cfg, st, "wifi_on", False, float(i))
    assert len(st.history) == 50


def test_state_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    st = wf.FbState(wifi_active=True, activations=3)
    wf.save_state(p, st)
    back = wf.load_state(p)
    assert back.wifi_active is True and back.activations == 3


def test_config_from_env(monkeypatch):
    monkeypatch.setenv("FALLBACK_CONNECTION", "casa-wifi")
    monkeypatch.setenv("FALLBACK_DOWN_AFTER_S", "60")
    monkeypatch.setenv("DEVICE_TOKEN", "t")
    cfg = wf.FbConfig.from_env()
    assert cfg.connection == "casa-wifi" and cfg.down_after_s == 60.0 and cfg.device_token == "t"
