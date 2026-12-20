"""Registro de saúde da Pi (teste em casa, 03/12/2026): funções puras."""
import saira_health as sh


def test_parse_throttled_flags():
    r = sh.parse_throttled("throttled=0x50005")
    assert r["hex"] == "0x50005"
    assert r["undervoltage_now"] and r["throttled_now"]
    assert r["undervoltage_since_boot"] and r["throttled_since_boot"]
    ok = sh.parse_throttled("throttled=0x0")
    assert not any(v for k, v in ok.items() if k != "hex")
    assert sh.parse_throttled("") is None


def test_parse_default_iface_picks_lowest_metric():
    out = (
        "default via 192.168.0.1 dev eth0 proto dhcp src 192.168.0.125 metric 100\n"
        "default via 192.168.0.1 dev wlan0 proto static metric 50\n"
        "default via 10.0.0.1 dev usb0 metric 700\n"
    )
    assert sh.parse_default_iface(out) == "wlan0"
    assert sh.parse_default_iface("default via 192.168.0.1 dev eth0 proto dhcp metric 100") == "eth0"
    assert sh.parse_default_iface("") is None


def test_parse_wg_handshake_age():
    out = "W35S6c8Fabc=\t1796300000\nOTHER=\t0\n"
    assert sh.parse_wg_handshake_age(out, 1796300030.0) == 30.0
    assert sh.parse_wg_handshake_age("X=\t0\n", 1.0) is None


def test_count_agent_log():
    text = "\n".join([
        "2026-12-03 22:00:00,000 INFO [upload] saira-agent: Batch OK ev1: 10 frames (state=end)",
        "2026-12-03 22:00:01,000 INFO [upload] saira-agent: Upload OK 123.jpg (100 bytes, 10ms, backlog=0)",
        "2026-12-03 22:00:02,000 WARNING [upload] saira-agent: Batch upload falhou (3 frames, ev2): timeout — caindo p/ spool",
        "2026-12-03 22:00:03,000 WARNING [upload] saira-agent: Upload HTTP 401 (124.jpg)",
        "2026-12-03 22:00:04,000 INFO [clip] saira-agent: Clipe ev1 enviado (3.2 MB) HTTP 200",
        "2026-12-03 22:00:05,000 ERROR [capture] saira-agent: algo quebrou",
    ])
    assert sh.count_agent_log(text) == {"upload_ok": 3, "upload_fail": 2, "warnings": 2, "errors": 1}


def test_read_new_log_incremental_and_rotation(tmp_path):
    p = tmp_path / "agent.log"
    p.write_bytes(b"a\nb\n")  # bytes: no Windows o write_text grava \r\n
    text, off, ino = sh.read_new_log(p, 0, None)
    assert text == "a\nb\n" and off == 4
    with p.open("ab") as f:
        f.write(b"c\n")
    text, off2, ino2 = sh.read_new_log(p, off, ino)
    assert text == "c\n" and off2 == 6
    p.write_bytes(b"z\n")  # rotacionou (encolheu)
    text, _, _ = sh.read_new_log(p, off2, ino2)
    assert text == "z\n"
    assert sh.read_new_log(tmp_path / "nao-existe.log", 10, 1) == ("", 0, None)


def test_host_of():
    assert sh.host_of("http://192.168.0.130/cgi-bin/snapshot.cgi?channel=1", "x") == "192.168.0.130"
    assert sh.host_of("", "192.168.0.1") == "192.168.0.1"


def test_eth_internet_uses_http_probes_too(monkeypatch, tmp_path):
    """Bug de 04/12/2026: no 4G do Tenda o ICMP é bloqueado (ping 100% perdido) e o
    HTTP pela eth0 responde 204. O registro só pingava e marcou eth_internet=False
    em todas as 207 amostras da primeira noite. Tem de usar as sondas HTTP também."""
    seen = {}

    def fake_iface_has_internet(iface, ping_hosts, http_urls=()):
        seen["urls"] = tuple(http_urls)
        return bool(http_urls)  # só o HTTP responde, como no 4G

    monkeypatch.setattr(sh, "iface_has_internet", fake_iface_has_internet)
    monkeypatch.setattr(sh, "ping", lambda *a, **k: False)
    monkeypatch.setattr(sh, "_run", lambda *a, **k: "")
    monkeypatch.setattr(sh, "AGENT_LOG", tmp_path / "agent.log")
    monkeypatch.setattr(sh.os, "getloadavg", lambda: (0.0, 0.0, 0.0), raising=False)

    class _Stat:
        f_bavail, f_frsize = 0, 4096

    monkeypatch.setattr(sh.os, "statvfs", lambda p: _Stat(), raising=False)
    monkeypatch.delenv("WAN_HTTP_PROBES", raising=False)
    rec = sh.collect(1000.0, {})
    assert seen["urls"], "sondas HTTP não foram passadas"
    assert rec["eth_internet"] is True
