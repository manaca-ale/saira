#!/usr/bin/env python3
"""Registro de saúde da Pi: uma linha JSON por rodada em /var/log/saira/health.jsonl.

Criado para o teste de um mês da pi-cam-001 em casa (03/12/2026). A telemetria que
o agente manda no keepalive mostra o lado do agente; este registro mostra o resto
e fica NA PI, então sobrevive a uma queda de rede longa (foi assim que a placa
"morreu" em campo sem deixar rastro no servidor):

  * rede: internet pela porta do roteador, saída padrão (eth0 ou Wi-Fi reserva),
    idade do handshake do WireGuard, VPN, roteador e câmera respondendo;
  * energia e placa: throttled (subtensão), temperatura, carga, memória, disco,
    boot_id e eventos de subtensão do kernel desde a rodada anterior;
  * serviços: agente, buffer RTSP, watchdog de WAN, Wi-Fi reserva;
  * produção: frame mais recente do buffer, uploads OK/falhos e avisos do log do
    agente desde a rodada anterior; reboots do roteador feitos pelo watchdog.

Rodado por saira-health.timer (oneshot, root). As funções parse_* são puras.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from wan_watchdog import _load_env_file, iface_has_internet, ping  # noqa: E402

OUT = Path(os.environ.get("HEALTH_FILE", "/var/log/saira/health.jsonl"))
STATE = Path(os.environ.get("HEALTH_STATE", "/var/lib/saira/health-state.json"))
AGENT_LOG = Path(os.environ.get("AGENT_LOG", "/var/log/saira/agent.log"))
MAX_BYTES = int(os.environ.get("HEALTH_MAX_BYTES", str(20 * 1024 * 1024)))
SERVICES = ("saira-agent", "saira-rtsp-buffer", "saira-wan-watchdog", "saira-wifi-fallback", "wg-quick@wg0")

_RE_UPLOAD_OK = re.compile(r"Upload OK |Batch OK |Clipe \S+ enviado|Clip enviado|Bulk upload \d+ frames HTTP 200")
_RE_UPLOAD_FAIL = re.compile(r"Upload falhou|Upload HTTP \d|Batch upload falhou|Batch HTTP \d|"
                             r"Upload do clipe \S+ falhou|Bulk upload falhou|Upload ao vivo (falhou|HTTP)")


# ------------------------------------------------------------- puras
def parse_throttled(out: str) -> Optional[dict]:
    """'throttled=0x50005' -> hex e flags (agora e desde o boot)."""
    m = re.search(r"0x[0-9a-fA-F]+", out or "")
    if not m:
        return None
    v = int(m.group(0), 16)
    return {
        "hex": m.group(0),
        "undervoltage_now": bool(v & 0x1),
        "throttled_now": bool(v & 0x4),
        "undervoltage_since_boot": bool(v & 0x10000),
        "throttled_since_boot": bool(v & 0x40000),
    }


def parse_default_iface(ip_route_out: str) -> Optional[str]:
    """Interface da rota padrão de menor métrica em `ip route show default`."""
    best = None
    for line in (ip_route_out or "").splitlines():
        if not line.startswith("default"):
            continue
        dev = re.search(r"\bdev (\S+)", line)
        met = re.search(r"\bmetric (\d+)", line)
        if not dev:
            continue
        metric = int(met.group(1)) if met else 0
        if best is None or metric < best[0]:
            best = (metric, dev.group(1))
    return best[1] if best else None


def parse_wg_handshake_age(out: str, now: float) -> Optional[float]:
    """`wg show wg0 latest-handshakes` -> segundos desde o handshake mais recente."""
    stamps = []
    for line in (out or "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[-1].isdigit() and int(parts[-1]) > 0:
            stamps.append(int(parts[-1]))
    return round(now - max(stamps), 1) if stamps else None


def count_agent_log(text: str) -> dict:
    """Conta uploads OK/falhos e WARNING/ERROR num trecho do log do agente."""
    c = {"upload_ok": 0, "upload_fail": 0, "warnings": 0, "errors": 0}
    for line in (text or "").splitlines():
        if _RE_UPLOAD_OK.search(line):
            c["upload_ok"] += 1
        elif _RE_UPLOAD_FAIL.search(line):
            c["upload_fail"] += 1
        if " WARNING " in line:
            c["warnings"] += 1
        elif " ERROR " in line or " CRITICAL " in line:
            c["errors"] += 1
    return c


def read_new_log(path: Path, offset: int, inode: Optional[int], max_bytes: int = 4 * 1024 * 1024) -> tuple:
    """Lê o que entrou no log desde `offset`. Rotação (inode mudou ou arquivo
    encolheu) recomeça do zero. Devolve (texto, novo_offset, inode)."""
    try:
        st = path.stat()
    except OSError:
        return "", 0, None
    if inode != st.st_ino or st.st_size < offset:
        offset = 0
    start = max(offset, st.st_size - max_bytes)
    with path.open("rb") as f:
        f.seek(start)
        data = f.read(st.st_size - start)
    return data.decode("utf-8", errors="replace"), st.st_size, st.st_ino


def host_of(url: str, default: str) -> str:
    try:
        return urlparse(url).hostname or default
    except ValueError:
        return default


# --------------------------------------------------------------- I/O
def _run(cmd: list, timeout_s: int = 10) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
        return r.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _read(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _ipv4(iface: str) -> Optional[str]:
    m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", _run(["ip", "-4", "addr", "show", iface]))
    return m.group(1) if m else None


def _rotate(path: Path) -> None:
    try:
        if path.exists() and path.stat().st_size > MAX_BYTES:
            path.replace(path.with_suffix(path.suffix + ".1"))
    except OSError:
        pass


def collect(now: float, state: dict) -> dict:
    wan_iface = os.environ.get("WAN_IFACE", "eth0") or "eth0"
    ping_hosts = tuple(h.strip() for h in os.environ.get("WAN_IFACE_PING_HOSTS", "1.1.1.1,8.8.8.8").split(",") if h.strip())
    # HTTP também: o 4G do Tenda bloqueia ICMP (04/12/2026), então só ping dava "sem internet" falso.
    http_urls = tuple(u.strip() for u in os.environ.get(
        "WAN_HTTP_PROBES",
        "http://connectivitycheck.gstatic.com/generate_204,http://www.msftconnecttest.com/connecttest.txt",
    ).split(",") if u.strip())
    router = host_of(os.environ.get("ROUTER_URL", "http://192.168.0.1"), "192.168.0.1")
    camera = host_of(os.environ.get("IP_CAM_URL", "http://192.168.0.130/"), "192.168.0.130")
    vpn = os.environ.get("VPN_PEER", "10.8.0.1")

    rec: dict = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)), "at": round(now, 1)}
    rec["boot_id"] = _read("/proc/sys/kernel/random/boot_id")
    try:
        rec["uptime_s"] = int(float(_read("/proc/uptime").split()[0]))
    except (IndexError, ValueError):
        rec["uptime_s"] = None
    rec["throttled"] = parse_throttled(_run(["vcgencmd", "get_throttled"]))
    t = _read("/sys/class/thermal/thermal_zone0/temp")
    rec["temp_c"] = round(int(t) / 1000, 1) if t.isdigit() else None
    try:
        rec["load1"] = round(os.getloadavg()[0], 2)
    except OSError:
        rec["load1"] = None
    mem = dict(re.findall(r"^(\w+):\s+(\d+)", _read("/proc/meminfo"), re.M))
    rec["mem_avail_mb"] = int(mem["MemAvailable"]) // 1024 if "MemAvailable" in mem else None
    try:
        s = os.statvfs("/")
        rec["disk_free_mb"] = s.f_bavail * s.f_frsize // (1024 * 1024)
    except OSError:
        rec["disk_free_mb"] = None

    rec["default_iface"] = parse_default_iface(_run(["ip", "route", "show", "default"]))
    rec["eth_carrier"] = _read(f"/sys/class/net/{wan_iface}/carrier") == "1"
    rec["eth_ip"] = _ipv4(wan_iface)
    rec["eth_internet"] = iface_has_internet(wan_iface, ping_hosts, http_urls)
    rec["wlan_ip"] = _ipv4("wlan0")
    fb = _json(Path("/var/lib/saira/wifi-fallback.json"))
    rec["wifi_fallback"] = {k: fb.get(k) for k in ("wifi_active", "activations", "wifi_seconds_total")} if fb else None
    rec["wg_handshake_age_s"] = parse_wg_handshake_age(_run(["wg", "show", "wg0", "latest-handshakes"]), now)
    rec["vpn_ok"] = ping(vpn)
    rec["router_ok"] = ping(router)
    rec["camera_ok"] = ping(camera)

    rec["services"] = {s: (_run(["systemctl", "is-active", s]).strip() or "unknown") for s in SERVICES}
    try:
        rec["latest_jpg_age_s"] = round(now - Path("/dev/shm/saira/latest.jpg").stat().st_mtime, 1)
    except OSError:
        rec["latest_jpg_age_s"] = None
    try:
        rec["spool_frames"] = sum(1 for _ in Path("/var/spool/saira/frames").glob("*.jpg"))
    except OSError:
        rec["spool_frames"] = None

    text, off, ino = read_new_log(AGENT_LOG, int(state.get("log_offset", 0)), state.get("log_inode"))
    rec["agent_log"] = count_agent_log(text)
    state["log_offset"], state["log_inode"] = off, ino

    since = state.get("last_at")
    if since:
        kern = _run(["journalctl", "-k", "--no-pager", "-q", "--since", f"@{int(since)}"], timeout_s=20)
        rec["undervoltage_events"] = kern.count("Undervoltage detected")
    else:
        rec["undervoltage_events"] = None
    ww = _json(Path("/var/lib/saira/wan-watchdog.json"))
    rec["router_reboots_total"] = ww.get("total_reboots")
    rec["wan_down_since"] = ww.get("down_since")
    state["last_at"] = now
    return rec


def main() -> int:
    _load_env_file(Path("/etc/saira/wan-watchdog.env"))
    _load_env_file(Path("/etc/saira/wifi-fallback.env"))
    _load_env_file(Path("/opt/saira/agent/.env"))
    state = _json(STATE)
    rec = collect(time.time(), state)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    _rotate(OUT)
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
