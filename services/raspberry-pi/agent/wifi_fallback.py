#!/usr/bin/env python3
"""Wi-Fi reserva da Pi: sobe um perfil Wi-Fi do NetworkManager quando a internet
do roteador (porta cabeada) some, e o derruba quando ela volta.

Motivação (03/12/2026): teste de um mês da pi-cam-001 em casa, montada igual ao
campo (Tenda 4G + câmera na eth0). Se o 4G cair, a Pi ainda precisa falar com o
servidor para o teste continuar sendo observado; a reserva é o Wi-Fi de casa.

Regras:
  * a internet é sondada SÓ pela porta do roteador (ping -I / curl --interface),
    então o Wi-Fi ligado não mascara a queda do 4G (o wan_watchdog, com
    WAN_IFACE, continua reiniciando o Tenda normalmente);
  * liga o Wi-Fi após DOWN_AFTER_S contínuos sem internet na porta e desliga
    após UP_AFTER_S contínuos com ela de volta (histerese: oscilação curta não
    fica ligando e desligando o rádio);
  * o perfil (FALLBACK_CONNECTION) é criado à parte, com autoconnect=no, métrica
    alta na sub-rede (a rede de casa e a do Tenda são ambas 192.168.0.0/24) e uma
    rota padrão estática de métrica baixa: com ele ativo, só a saída para a
    internet muda; câmera e roteador continuam pela eth0.

Sem o arquivo /etc/saira/wifi-fallback.env (ou com FALLBACK_CONNECTION vazio) o
serviço só registra e não mexe em nada: em campo ele fica desligado.

A decisão (decide()) é pura e testável; I/O fica nas bordas.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from wan_watchdog import _load_env_file, iface_has_internet, post_status  # noqa: E402

log = logging.getLogger("wifi-fallback")


@dataclass(frozen=True)
class FbConfig:
    connection: str = ""
    wan_iface: str = "eth0"
    check_interval_s: float = 30.0
    down_after_s: float = 600.0
    up_after_s: float = 300.0
    retry_s: float = 120.0
    ping_hosts: tuple = ("1.1.1.1", "8.8.8.8")
    http_probe_urls: tuple = ("http://connectivitycheck.gstatic.com/generate_204",)
    state_file: Path = Path("/var/lib/saira/wifi-fallback.json")
    events_file: Path = Path("/var/log/saira/wifi-fallback.jsonl")
    ec2_base: str = ""
    device_id: str = "pi-cam-001"
    device_token: str = ""

    @staticmethod
    def from_env() -> "FbConfig":
        def _tuple(name: str, default: str) -> tuple:
            return tuple(x.strip() for x in os.environ.get(name, default).split(",") if x.strip())

        return FbConfig(
            connection=os.environ.get("FALLBACK_CONNECTION", "").strip(),
            wan_iface=os.environ.get("WAN_IFACE", "eth0").strip() or "eth0",
            check_interval_s=float(os.environ.get("FALLBACK_CHECK_INTERVAL_S", "30")),
            down_after_s=float(os.environ.get("FALLBACK_DOWN_AFTER_S", "600")),
            up_after_s=float(os.environ.get("FALLBACK_UP_AFTER_S", "300")),
            retry_s=float(os.environ.get("FALLBACK_RETRY_S", "120")),
            ping_hosts=_tuple("WAN_IFACE_PING_HOSTS", "1.1.1.1,8.8.8.8"),
            http_probe_urls=_tuple("FALLBACK_HTTP_PROBES", "http://connectivitycheck.gstatic.com/generate_204"),
            state_file=Path(os.environ.get("FALLBACK_STATE_FILE", "/var/lib/saira/wifi-fallback.json")),
            events_file=Path(os.environ.get("FALLBACK_EVENTS_FILE", "/var/log/saira/wifi-fallback.jsonl")),
            ec2_base=os.environ.get("EC2_BASE", "").rstrip("/"),
            device_id=os.environ.get("DEVICE_ID", "pi-cam-001"),
            device_token=os.environ.get("DEVICE_TOKEN", "").strip(),
        )


@dataclass
class FbState:
    eth_down_since: Optional[float] = None
    eth_up_since: Optional[float] = None
    wifi_active: bool = False
    last_attempt_at: Optional[float] = None
    activations: int = 0
    wifi_seconds_total: float = 0.0
    wifi_on_since: Optional[float] = None
    history: list = field(default_factory=list)

    def to_json(self) -> dict:
        return dict(self.__dict__)

    @staticmethod
    def from_json(d: dict) -> "FbState":
        s = FbState()
        for k, v in d.items():
            if hasattr(s, k):
                setattr(s, k, v)
        return s


def decide(cfg: FbConfig, st: FbState, eth_up: bool, now: float) -> Optional[str]:
    """'wifi_on', 'wifi_off' ou None. Atualiza os marcadores de tempo em `st`."""
    if eth_up:
        st.eth_down_since = None
        if st.eth_up_since is None:
            st.eth_up_since = now
        if st.wifi_active and now - st.eth_up_since >= cfg.up_after_s:
            return "wifi_off"
        return None
    st.eth_up_since = None
    if st.eth_down_since is None:
        st.eth_down_since = now
    if st.wifi_active or now - st.eth_down_since < cfg.down_after_s:
        return None
    if st.last_attempt_at is not None and now - st.last_attempt_at < cfg.retry_s:
        return None
    return "wifi_on"


def record(cfg: FbConfig, st: FbState, action: str, ok: bool, now: float, detail: str = "") -> None:
    """Aplica o resultado de uma ação ao estado (puro, exceto pelo relógio dado)."""
    if action == "wifi_on":
        st.last_attempt_at = now
        if ok:
            st.wifi_active = True
            st.activations += 1
            st.wifi_on_since = now
    elif action == "wifi_off" and ok:
        st.wifi_active = False
        if st.wifi_on_since is not None:
            st.wifi_seconds_total += max(0.0, now - st.wifi_on_since)
        st.wifi_on_since = None
        st.last_attempt_at = None
    st.history = (st.history + [{"at": now, "action": action, "ok": ok, "detail": detail[:200]}])[-50:]


# ------------------------------------------------------------------ I/O
def _nmcli(*args: str, timeout_s: int = 60) -> tuple:
    try:
        r = subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=timeout_s)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)


def connection_active(name: str) -> bool:
    ok, out = _nmcli("-t", "-f", "NAME", "connection", "show", "--active", timeout_s=15)
    return ok and name in out.splitlines()


def wifi_on(cfg: FbConfig) -> tuple:
    _nmcli("radio", "wifi", "on", timeout_s=15)
    time.sleep(5)  # o rádio precisa de alguns segundos para varrer as redes
    return _nmcli("connection", "up", cfg.connection, timeout_s=90)


def wifi_off(cfg: FbConfig) -> tuple:
    ok, out = _nmcli("connection", "down", cfg.connection, timeout_s=30)
    if not ok and "not an active connection" in out.lower():
        ok = True
    _nmcli("radio", "wifi", "off", timeout_s=15)
    return ok, out


def append_event(path: Path, event: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError as exc:
        log.warning("não consegui gravar evento em %s: %s", path, exc)


def load_state(path: Path) -> FbState:
    try:
        return FbState.from_json(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return FbState()


def save_state(path: Path, st: FbState) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(st.to_json(), ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        log.warning("não consegui salvar estado em %s: %s", path, exc)


def main() -> int:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(message)s")
    _load_env_file(Path(os.environ.get("WIFI_FALLBACK_ENV", "/etc/saira/wifi-fallback.env")))
    _load_env_file(Path("/opt/saira/agent/.env"))  # EC2_BASE / DEVICE_ID do agente
    cfg = FbConfig.from_env()
    if not cfg.connection:
        log.warning("FALLBACK_CONNECTION vazio: Wi-Fi reserva desligado (nada a fazer)")
        while True:
            time.sleep(3600)
    st = load_state(cfg.state_file)
    st.wifi_active = connection_active(cfg.connection)  # a verdade é o NM, não o arquivo
    if not st.wifi_active:
        st.wifi_on_since = None
    log.info("wifi-fallback iniciado: perfil=%s porta=%s liga após %.0fs sem internet, "
             "desliga após %.0fs com ela de volta (Wi-Fi agora: %s)",
             cfg.connection, cfg.wan_iface, cfg.down_after_s, cfg.up_after_s,
             "ligado" if st.wifi_active else "desligado")
    was_up: Optional[bool] = None
    while True:
        now = time.time()
        up = iface_has_internet(cfg.wan_iface, cfg.ping_hosts, cfg.http_probe_urls)
        if up != was_up:
            log.warning("internet pela %s: %s", cfg.wan_iface, "SIM" if up else "NÃO")
            append_event(cfg.events_file, {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "at": now,
                                           "event": "eth_up" if up else "eth_down"})
            was_up = up
        action = decide(cfg, st, up, now)
        if action:
            ok, detail = wifi_on(cfg) if action == "wifi_on" else wifi_off(cfg)
            record(cfg, st, action, ok, time.time(), detail)
            log.critical("%s %s: %s", action, "OK" if ok else "FALHOU", detail[:300])
            append_event(cfg.events_file, {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "at": time.time(),
                                           "event": action, "ok": ok, "detail": detail[:300]})
            if ok:
                post_status(cfg, f"wifi_fallback: {'Wi-Fi reserva LIGADO (sem internet pelo roteador)' if action == 'wifi_on' else 'Wi-Fi reserva desligado (roteador voltou)'}")
        save_state(cfg.state_file, st)
        time.sleep(cfg.check_interval_s)


if __name__ == "__main__":
    sys.exit(main())
