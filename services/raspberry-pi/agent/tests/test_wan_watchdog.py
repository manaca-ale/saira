"""Testes do watchdog de WAN (lógica pura de decisão + cliente Tenda sem rede)."""
import hashlib
import json
from pathlib import Path

import pytest

import wan_watchdog as ww


def _cfg(**over):
    base = dict(
        router_url="http://192.168.0.1", router_user="admin", router_password="x",
        check_interval_s=60.0, wan_down_reboot_s=900.0, reboot_retry_s=1800.0,
        reboot_fast_attempts=12, reboot_retry_max_s=14400.0, max_reboots_per_outage=0,
        vpn_peer="10.8.0.1", http_probe_urls=("http://p/204",),
        state_file=Path("/tmp/x.json"), ec2_base="", device_id="pi-test",
    )
    base.update(over)
    return ww.Config(**base)


def test_decide_grace_then_reboot_then_retry_spacing():
    cfg, st, day = _cfg(), ww.State(), "2026-08-23"
    t0 = 1000.0
    assert ww.decide(cfg, st, True, t0, day) is None          # saudável
    assert ww.decide(cfg, st, False, t0 + 60, day) is None    # caiu: marca down_since
    assert st.down_since == t0 + 60
    assert ww.decide(cfg, st, False, t0 + 600, day) is None   # < 15 min: blip, espera
    assert ww.decide(cfg, st, False, t0 + 60 + 901, day) == "reboot"
    ww.record_reboot(st, t0 + 60 + 901, ok=True)
    # logo depois do reboot: espera o roteador subir (retry spacing)
    assert ww.decide(cfg, st, False, t0 + 60 + 901 + 600, day) is None
    # continua morta após 30 min: insiste
    assert ww.decide(cfg, st, False, t0 + 60 + 901 + 1801, day) == "reboot"
    ww.record_reboot(st, t0 + 60 + 901 + 1801, ok=True)
    assert st.reboots_this_outage == 2 and st.total_reboots == 2


def test_retry_interval_is_flat_then_doubles_up_to_ceiling():
    cfg = _cfg(reboot_fast_attempts=3, reboot_retry_s=1800.0, reboot_retry_max_s=14400.0)
    # bloco rápido: as 3 primeiras tentativas saem no intervalo cheio
    assert [ww.retry_interval_s(cfg, n) for n in (0, 1, 2)] == [1800.0, 1800.0, 1800.0]
    # depois dobra a cada tentativa...
    assert ww.retry_interval_s(cfg, 3) == 3600.0
    assert ww.retry_interval_s(cfg, 4) == 7200.0
    assert ww.retry_interval_s(cfg, 5) == 14400.0
    # ...e satura no teto, nunca desiste
    assert ww.retry_interval_s(cfg, 20) == 14400.0


def test_decide_never_gives_up_across_day_rollover():
    """Regressão da queda 08→09/09/2026: com teto DIÁRIO o watchdog parava no meio
    da queda e ficava ~20h sem tentar. Agora a virada do dia é irrelevante."""
    cfg, st = _cfg(reboot_fast_attempts=100), ww.State()
    st.down_since = 0.0
    now = 10_000.0
    for _ in range(20):
        assert ww.decide(cfg, st, False, now, "d1") == "reboot"
        ww.record_reboot(st, now, ok=True)
        now += cfg.reboot_retry_s + 1
    assert st.reboots_this_outage == 20
    # o contador diário segue vivo como telemetria, mas não barra nada
    assert st.reboots_today == 20 and st.reboots_day == "d1"
    # e continua tentando no dia seguinte, sem depender da virada
    assert ww.decide(cfg, st, False, now, "d2") == "reboot"


def test_decide_backoff_spaces_out_after_fast_attempts():
    cfg, st = _cfg(reboot_fast_attempts=2), ww.State()
    st.down_since = 0.0
    now = 10_000.0
    for _ in range(2):  # gasta o bloco rápido
        assert ww.decide(cfg, st, False, now, "d1") == "reboot"
        ww.record_reboot(st, now, ok=True)
        now += 1801
    # 3ª tentativa agora exige 1h (não mais 30 min), contada do último reboot
    last = st.last_reboot_at
    assert ww.decide(cfg, st, False, last + 1801, "d1") is None
    assert ww.decide(cfg, st, False, last + 3601, "d1") == "reboot"


def test_decide_per_outage_cap_is_opt_in_and_resets_between_outages():
    cfg, st = _cfg(max_reboots_per_outage=2), ww.State()
    st.down_since = 0.0
    now = 10_000.0
    for _ in range(2):
        assert ww.decide(cfg, st, False, now, "d1") == "reboot"
        ww.record_reboot(st, now, ok=True)
        now += 1801
    # teto do episódio atingido -> para NESTA queda
    assert ww.decide(cfg, st, False, now + 100_000, "d1") is None
    # WAN volta e cai de novo -> episódio novo, orçamento novo
    ww.decide(cfg, st, True, now, "d1")
    st.down_since = now
    assert ww.decide(cfg, st, False, now + 100_000, "d1") == "reboot"


def test_decide_wan_up_resets_outage_and_logs_history():
    cfg, st = _cfg(), ww.State()
    st.down_since, st.reboots_this_outage = 100.0, 1
    assert ww.decide(cfg, st, True, 5000.0, "d") is None
    assert st.down_since is None and st.reboots_this_outage == 0
    assert st.history[-1]["ev"] == "wan_up" and st.history[-1]["after_reboots"] == 1


def test_state_roundtrip(tmp_path):
    st = ww.State(down_since=1.0, reboots_today=2, reboots_day="d", total_reboots=5)
    p = tmp_path / "s.json"
    ww.save_state(p, st)
    back = ww.load_state(p)
    assert back.reboots_today == 2 and back.total_reboots == 5 and back.down_since == 1.0
    assert ww.load_state(tmp_path / "missing.json").total_reboots == 0


class _FakeResp:
    def __init__(self, payload):
        self._p = json.dumps(payload).encode()
        self.status = 200

    def read(self):
        return self._p

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_tenda_client_login_md5_and_reboot_payload(monkeypatch):
    seen = []
    r = ww.TendaRouter("http://r", "admin", "s3cret")

    def fake_open(req, timeout=0):
        seen.append((req.full_url, req.get_method(), req.data))
        return _FakeResp({"errCode": 0})

    monkeypatch.setattr(r.opener, "open", fake_open)
    assert r.login() is True
    # o browser carimba a sessão antes do Auth: login.html + Usernum + Auth
    assert [u for u, _, _ in seen] == ["http://r/login.html", "http://r/login/Usernum",
                                        "http://r/login/Auth"]
    url, method, body = seen[2]
    assert url == "http://r/login/Auth" and method == "POST"
    assert json.loads(body) == {"username": "admin",
                                "password": hashlib.md5(b"s3cret").hexdigest()}
    r.reboot()
    url, method, body = seen[3]
    assert url == "http://r/goform/setModules"
    assert json.loads(body) == {"reboot": {"action": "reboot"}}


def test_reboot_router_treats_dropped_connection_as_success(monkeypatch):
    cfg = _cfg()
    monkeypatch.setattr(ww.TendaRouter, "reachable", lambda self: True)
    monkeypatch.setattr(ww.TendaRouter, "login", lambda self: True)

    def boom(self):
        raise ConnectionResetError("reset")

    monkeypatch.setattr(ww.TendaRouter, "reboot", boom)
    ok, detail = ww.reboot_router(cfg)
    assert ok is True and "conexão encerrada" in detail


def test_reboot_router_fails_when_unreachable_or_bad_login(monkeypatch):
    cfg = _cfg()
    monkeypatch.setattr(ww.TendaRouter, "reachable", lambda self: False)
    assert ww.reboot_router(cfg)[0] is False
    monkeypatch.setattr(ww.TendaRouter, "reachable", lambda self: True)
    monkeypatch.setattr(ww.TendaRouter, "login", lambda self: False)
    ok, detail = ww.reboot_router(cfg)
    assert ok is False and "login" in detail


# --- WAN_IFACE (teste em casa com Wi-Fi reserva, 03/12/2026) -------------------
def test_wan_iface_ignores_vpn_and_binds_probes(monkeypatch):
    """Com WAN_IFACE, a VPN de pé (por outra saída, ex.: Wi-Fi reserva) NÃO pode
    contar como internet do roteador; as sondas saem presas à interface."""
    calls = []

    def fake_ping(host, timeout_s=3, iface=""):
        calls.append((host, iface))
        return host == "10.8.0.1"  # só a VPN responde (pelo Wi-Fi)

    monkeypatch.setattr(ww, "ping", fake_ping)
    monkeypatch.setattr(ww, "http_ok_iface", lambda url, iface, timeout_s=8: False)
    monkeypatch.setattr(ww, "http_ok", lambda url, timeout_s=8: True)  # pela rota padrão
    cfg = _cfg(wan_iface="eth0", iface_ping_hosts=("1.1.1.1", "8.8.8.8"))
    assert ww.wan_is_up(cfg) is False
    assert calls == [("1.1.1.1", "eth0"), ("8.8.8.8", "eth0")]


def test_wan_iface_up_when_bound_ping_answers(monkeypatch):
    monkeypatch.setattr(ww, "ping", lambda host, timeout_s=3, iface="": iface == "eth0" and host == "8.8.8.8")
    monkeypatch.setattr(ww, "http_ok_iface", lambda url, iface, timeout_s=8: False)
    assert ww.wan_is_up(_cfg(wan_iface="eth0")) is True


def test_without_wan_iface_keeps_vpn_probe(monkeypatch):
    monkeypatch.setattr(ww, "ping", lambda host, timeout_s=3, iface="": host == "10.8.0.1" and iface == "")
    monkeypatch.setattr(ww, "http_ok", lambda url, timeout_s=8: False)
    assert ww.wan_is_up(_cfg()) is True


def test_config_reads_wan_iface(monkeypatch):
    monkeypatch.setenv("WAN_IFACE", "eth0")
    monkeypatch.setenv("WAN_IFACE_PING_HOSTS", "9.9.9.9, 1.0.0.1")
    cfg = ww.Config.from_env()
    assert cfg.wan_iface == "eth0" and cfg.iface_ping_hosts == ("9.9.9.9", "1.0.0.1")


def test_post_status_sends_device_token(monkeypatch):
    """Bug de 03/12/2026: o POST /status do watchdog ia sem X-Device-Token; com
    EDGE_AUTH_REQUIRED no esp32-server ele volta 401 e o aviso some calado."""
    sent = {}

    class _Resp:
        def read(self):
            return b"Received"

    def fake_urlopen(req, timeout=10):
        sent["url"] = req.full_url
        sent["token"] = req.get_header("X-device-token")
        return _Resp()

    monkeypatch.setattr(ww.urllib.request, "urlopen", fake_urlopen)
    ww.post_status(_cfg(ec2_base="http://10.8.0.1:5002", device_token="tok-123"), "teste")
    assert sent["url"] == "http://10.8.0.1:5002/status"
    assert sent["token"] == "tok-123"


def test_config_reads_device_token(monkeypatch):
    monkeypatch.setenv("DEVICE_TOKEN", " abc ")
    assert ww.Config.from_env().device_token == "abc"
