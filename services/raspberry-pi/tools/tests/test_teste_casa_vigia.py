"""Vigia do teste da pi-cam-001 em casa (03/12/2026): funções puras."""
import datetime as dt
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "teste_casa_vigia", Path(__file__).resolve().parent.parent / "teste_casa_vigia.py")
v = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v)


def test_alert_once_after_one_hour_then_back():
    st = {}
    assert v.decide_alert(st, 1000.0, 1000.0 + 3599) is None
    assert v.decide_alert(st, 1000.0, 1000.0 + 3600) == "alert"
    st["alert_open"] = True
    assert v.decide_alert(st, 1000.0, 1000.0 + 9000) is None      # não repete
    assert v.decide_alert(st, 20000.0, 20000.0 + 1000) is None    # sinal velho demais p/ "voltou"
    assert v.decide_alert(st, 20000.0, 20000.0 + 60) == "back"


def test_alert_when_never_seen():
    assert v.decide_alert({}, None, 5.0) == "alert"
    assert v.decide_alert({"alert_open": True}, None, 5.0) is None


def test_daily_once_after_hour():
    tz = v.TZ
    st = {}
    assert v.decide_daily(st, dt.datetime(2026, 12, 5, 5, 59, tzinfo=tz), hour=6) is None
    assert v.decide_daily(st, dt.datetime(2026, 12, 5, 6, 0, tzinfo=tz), hour=6) == "2026-12-04"
    st["last_daily"] = "2026-12-04"
    assert v.decide_daily(st, dt.datetime(2026, 12, 5, 23, 0, tzinfo=tz), hour=6) is None


def test_summarize_files():
    lines = [
        "1048576 /app/uploads/pi-cam-001/2026/12/04/a.jpg",
        "524288 /app/uploads/pi-cam-001/2026/12/04/b.jpg",
        "3145728 /app/uploads/videos/pi-cam-001/evt-1.mp4",
        "200 /app/uploads/pi-cam-001/events/ev1.json",
        "10 /app/uploads/pi-cam-001/logs/x.log",
        "lixo",
    ]
    s = v.summarize_files(lines, device="pi-cam-001")
    assert s == {"frames": 2, "frames_mb": 1.5, "clips": 1, "clips_mb": 3.0, "event_manifests": 1, "other": 1}


def test_fmt_age():
    assert v.fmt_age(None) == "nunca"
    assert v.fmt_age(59 * 60) == "59 min"
    assert v.fmt_age(3 * 3600 + 5 * 60) == "3 h 05 min"
