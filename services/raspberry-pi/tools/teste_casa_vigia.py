#!/usr/bin/env python3
"""Vigia do teste de um mês da pi-cam-001 em casa (início 03/12/2026).

Roda no servidor (saira-prod), pelo cron do ubuntu, a cada 10 min:

  * guarda a telemetria que a Pi manda no keepalive ao esp32-server de TESTE
    (uploads/pi-cam-001/.health.json) em ~/pi-teste/health-server.jsonl, para o
    relatório ter a série completa mesmo que a Pi perca o próprio registro;
  * se a Pi passar de ALERT_AFTER_S (1 h) sem keepalive, manda UM e-mail de
    alerta; quando ela volta, manda um e-mail de "voltou" com a duração;
  * uma vez por dia (primeira rodada depois de DAILY_HOUR_LOCAL), grava em
    ~/pi-teste/diario.jsonl quantos quadros, eventos e clipes chegaram no dia
    anterior e apaga do disco o que o TESTE gravou há mais de RETENTION_DAYS
    (só arquivos de TEST_START em diante; dados antigos da pasta ficam).

E-mail pela API do Resend com a chave do .env do ambiente de teste (lida em
tempo de execução; nunca no repositório). As funções decide_* são puras.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Optional

TZ = dt.timezone(dt.timedelta(hours=-3))
DEVICE = os.environ.get("DEVICE_ID", "pi-cam-001")
UPLOADS_HOST = Path(os.environ.get("UPLOADS_HOST", "/home/ubuntu/saira-test/esp32-server/uploads"))
CONTAINER = os.environ.get("RECEIVER_CONTAINER", "saira-esp32-test-esp32-receiver-1")
WORK = Path(os.environ.get("VIGIA_DIR", str(Path.home() / "pi-teste")))
ENV_FILE = Path(os.environ.get("RESEND_ENV_FILE", "/home/ubuntu/saira-test/services/.env"))
MAIL_TO = os.environ.get("VIGIA_MAIL_TO", "")
ALERT_AFTER_S = float(os.environ.get("ALERT_AFTER_S", "3600"))
BACK_AFTER_S = float(os.environ.get("BACK_AFTER_S", "900"))
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "3"))
TEST_START = os.environ.get("TEST_START", "2026-12-03")
DAILY_HOUR_LOCAL = int(os.environ.get("DAILY_HOUR_LOCAL", "6"))


# ------------------------------------------------------------- puras
def decide_alert(state: dict, last_seen: Optional[float], now: float,
                 alert_after_s: float = ALERT_AFTER_S, back_after_s: float = BACK_AFTER_S) -> Optional[str]:
    """'alert' (sumiu), 'back' (voltou depois de um alerta) ou None."""
    age = None if last_seen is None else now - last_seen
    if not state.get("alert_open"):
        if age is None or age >= alert_after_s:
            return "alert"
        return None
    if age is not None and age < back_after_s:
        return "back"
    return None


def decide_daily(state: dict, now_local: dt.datetime, hour: int = DAILY_HOUR_LOCAL) -> Optional[str]:
    """Data (YYYY-MM-DD) do dia a resumir, uma vez por dia depois de `hour`."""
    if now_local.hour < hour:
        return None
    day = (now_local.date() - dt.timedelta(days=1)).isoformat()
    return None if state.get("last_daily") == day else day


def summarize_files(lines: list, device: str = DEVICE) -> dict:
    """Linhas 'tamanho caminho' (find -printf) -> contagens do dia."""
    s = {"frames": 0, "frames_mb": 0.0, "clips": 0, "clips_mb": 0.0, "event_manifests": 0, "other": 0}
    for line in lines:
        size_s, _, path = line.strip().partition(" ")
        if not path:
            continue
        try:
            mb = int(size_s) / 1_048_576
        except ValueError:
            continue
        if path.endswith(".mp4"):
            s["clips"] += 1
            s["clips_mb"] += mb
        elif path.endswith(".jpg"):
            s["frames"] += 1
            s["frames_mb"] += mb
        elif f"/{device}/events/" in path:
            s["event_manifests"] += 1
        else:
            s["other"] += 1
    s["frames_mb"] = round(s["frames_mb"], 1)
    s["clips_mb"] = round(s["clips_mb"], 1)
    return s


def fmt_age(seconds: Optional[float]) -> str:
    if seconds is None:
        return "nunca"
    m = int(seconds // 60)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


# --------------------------------------------------------------- I/O
def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _append(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _env_value(name: str) -> str:
    try:
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def send_mail(subject: str, text: str, html: str) -> bool:
    key = _env_value("RESEND_API_KEY")
    sender = _env_value("EMAIL_FROM") or "saira@pagamentos.manaca.tech"
    if not key or not MAIL_TO:
        print("sem RESEND_API_KEY ou VIGIA_MAIL_TO: e-mail não enviado", flush=True)
        return False
    body = json.dumps({"from": f"SAÍRA teste da Pi <{sender}>", "to": [MAIL_TO],
                       "subject": subject, "text": text, "html": html}).encode("utf-8")
    req = urllib.request.Request("https://api.resend.com/emails", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {key}",
                                          "Content-Type": "application/json",
                                          "User-Agent": "saira-teste-casa-vigia"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return 200 <= r.status < 300
    except Exception as exc:  # noqa: BLE001
        print(f"falha ao enviar e-mail: {exc}", flush=True)
        return False


def _docker_find(args: list) -> list:
    r = subprocess.run(["docker", "exec", CONTAINER, "find", f"/app/uploads/{DEVICE}",
                        f"/app/uploads/videos/{DEVICE}", "-type", "f", *args],
                       capture_output=True, text=True, timeout=300)
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def read_health() -> dict:
    return _load(UPLOADS_HOST / DEVICE / ".health.json")


def parse_received_at(h: dict) -> Optional[float]:
    try:
        return dt.datetime.fromisoformat(h["received_at"]).timestamp()
    except (KeyError, ValueError, TypeError):
        return None


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    state_p = WORK / "vigia-state.json"
    st = _load(state_p)
    now = time.time()
    now_local = dt.datetime.fromtimestamp(now, TZ)

    h = read_health()
    seen = parse_received_at(h)
    if h and seen and seen != st.get("last_health_at"):
        _append(WORK / "health-server.jsonl", h)
        st["last_health_at"] = seen

    action = decide_alert(st, seen, now)
    stamp = now_local.strftime("%d/%m %H:%M")
    if action == "alert":
        age = None if seen is None else now - seen
        txt = (f"A {DEVICE} está sem dar sinal ao servidor de teste há {fmt_age(age)} ({stamp}).\n"
               f"Último sinal: {h.get('received_at', 'nenhum')}. Última internet/câmera conhecidas: "
               f"camera_ok={h.get('camera_ok')} throttled={h.get('throttled')}.\n"
               "Se ela voltar, chega outro e-mail. O registro completo fica na Pi em /var/log/saira/health.jsonl.")
        html = "<p>" + txt.replace("\n", "<br>") + "</p>"
        if send_mail(f"[SAÍRA teste] {DEVICE} sem sinal há {fmt_age(age)}", txt, html):
            st["alert_open"] = True
            st["alert_at"] = now
            st["alert_last_seen"] = seen
    elif action == "back":
        down = (seen or now) - (st.get("alert_last_seen") or st.get("alert_at") or now)
        txt = (f"A {DEVICE} voltou a dar sinal ({stamp}). Ficou fora cerca de {fmt_age(down)}.\n"
               f"uptime={h.get('uptime_s')} s (se for baixo, ela reiniciou), throttled={h.get('throttled')}.")
        html = "<p>" + txt.replace("\n", "<br>") + "</p>"
        if send_mail(f"[SAÍRA teste] {DEVICE} voltou (fora ~{fmt_age(down)})", txt, html):
            st["alert_open"] = False
            _append(WORK / "quedas.jsonl", {"alert_at": st.get("alert_at"), "last_seen_before": st.get("alert_last_seen"),
                                            "back_at": seen, "down_s": round(down)})

    day = decide_daily(st, now_local)
    if day:
        d0 = dt.datetime.fromisoformat(day).replace(tzinfo=TZ)
        a, b = int(d0.timestamp()), int((d0 + dt.timedelta(days=1)).timestamp())
        lines = _docker_find(["-newermt", f"@{a}", "!", "-newermt", f"@{b}", "-printf", "%s %p\n"])
        summary = {"day": day, **summarize_files(lines)}
        start = dt.datetime.fromisoformat(TEST_START).replace(tzinfo=TZ)
        cut = now - RETENTION_DAYS * 86400
        if cut > start.timestamp():
            removed = _docker_find(["-newermt", f"@{int(start.timestamp())}", "!", "-newermt", f"@{int(cut)}",
                                    "-print", "-delete"])
            summary["removed_files"] = len(removed)
        _append(WORK / "diario.jsonl", summary)
        st["last_daily"] = day

    _save(state_p, st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
