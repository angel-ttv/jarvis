"""La oficina: no inventa estados, no prende trading real y reparte turnos."""

import time

import pytest

from oficina import encargado as e
from oficina.diario import Diario


@pytest.fixture
def of(tmp_path, monkeypatch):
    for n in ("JARVIS", "TRADING", "KRION", "EDITOR", "BUZON", "LOGS"):
        monkeypatch.setattr(e, n, tmp_path / n)
        (tmp_path / n).mkdir()
    monkeypatch.setattr(e, "DATOS", tmp_path / "of.json")
    monkeypatch.setattr(e, "Diario", lambda: Diario(tmp_path / "d.sqlite3"))
    return e.Oficina()


@pytest.mark.parametrize("modo,ok", [('MODO = "simulado"', True),
                                     ('MODO = "binance"', False),
                                     ('MODO = "simulado"\nMODO = "binance"', False),
                                     ("", False)])
def test_trading_solo_con_dinero_falso(of, modo, ok):
    (e.TRADING / "config.py").write_text(modo, encoding="utf-8")
    assert (of.quien("trading").falta() is None) is ok


def test_reconoce_solo_a_los_suyos(of):
    t = of.quien("trading")
    assert t.es_mio(1, "python.exe", "py main.py")
    assert t.es_mio(1, "py.exe", r"C:\Windows\py.exe C:\x\bot-trading-v2\main.py")
    assert not t.es_mio(1, "chrome.exe", "main.py")
    assert not t.es_mio(1, "python.exe", "python main.py --otro")
    assert of.king.es_mio(1, "python.exe", "python -u -m core.autonomo")


def test_clases_esperan_a_king_y_al_live(of, monkeypatch):
    escuela = of.quien("escuela")
    assert escuela.turno() is None
    of.puertos = {3000: True}
    assert "KRION" in escuela.turno()
    of.puertos, of.pesado = {}, "gta5.exe"
    assert "directo" in escuela.turno()
    of.pesado = None
    monkeypatch.setattr(of.king, "investigando", lambda: "algo")
    assert "KING" in escuela.turno()


def test_editor_espera_a_que_termine_de_copiarse(of, monkeypatch):
    editor, prendidos = of.quien("editor"), []
    (e.EDITOR / "editor_video.py").write_text("")
    monkeypatch.setattr(editor, "prender", lambda: prendidos.append(1))
    v = e.BUZON / "a.mp4"
    v.write_bytes(b"1")
    editor.cuidar()
    v.write_bytes(b"123")
    editor.cuidar()
    assert prendidos == []
    editor.cuidar()
    assert prendidos == [1]


def test_pausado_no_se_prende_y_se_acuerda(of):
    assert of.accion("pausar", "king")
    assert not of.accion("pausar", "krion") and not of.accion("borrar", "king")
    assert "king" in e.Oficina().datos["pausados"]
    of.foto = of._foto()
    assert of.foto["gente"][0]["estado"] == "pausado"


def test_caidas_seguidas_esperan_mas(of, monkeypatch):
    k = of.king

    class Muerto:
        returncode, pid = 1, 0

        def poll(self):
            return 1
    monkeypatch.setattr(k, "prender", lambda: None)
    esperas = []
    for _ in range(4):
        k.proc, k.arranco_yo, antes = Muerto(), True, time.time()
        k.cuidar()
        esperas.append(round(k.proximo - antes))
        k.proximo = 0
    assert esperas == [10, 30, 120, 600]


def test_tokens_de_hoy_sin_contar_doble(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone

    hoy = datetime.now(timezone.utc)
    ts = hoy.isoformat().replace("+00:00", "Z")
    viejo = (hoy - timedelta(days=2)).isoformat()
    f = tmp_path / "p" / "s.jsonl"
    f.parent.mkdir()

    def linea(i, t, n):
        return json.dumps({"timestamp": t, "message": {"id": i, "usage": {
            "input_tokens": 10, "output_tokens": n, "cache_read_input_tokens": 9999}}}) + "\n"
    f.write_text(linea("a", ts, 5) + linea("a", ts, 90) + linea("b", viejo, 7)
                 + "basura\n" + '{"timestamp": "a med')
    m = e.Medidor(tmp_path, e.tokens_claude)
    m.leer()
    assert m.total() == 100
    with open(f, "a") as h:
        h.write('ias"}\n' + linea("c", ts, 40))
    m.leer()
    assert m.total() == 150

    g = tmp_path / "x" / "r.jsonl"
    g.parent.mkdir()
    g.write_text(json.dumps({"timestamp": ts, "payload": {
        "type": "token_count", "info": {"last_token_usage": {
            "input_tokens": 100, "cached_input_tokens": 60, "output_tokens": 5}},
        "rate_limits": {"primary": {"used_percent": 12.0}, "plan": "x"}}}) + "\n")
    m = e.Medidor(g.parent, e.tokens_codex)
    m.leer()
    assert (m.total(), m.cuota) == (45, 12.0)


def test_botones_solo_desde_la_pagina(of):
    import re
    import threading
    import urllib.error
    import urllib.request

    s = e.servidor(of, 18770)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:18770"

    def orden(clave):
        r = urllib.request.Request(base + "/pausar/king", method="POST", headers={"X-Oficina": clave})
        return urllib.request.urlopen(r).status
    try:
        with pytest.raises(urllib.error.HTTPError):
            orden("mala")
        assert of.datos["pausados"] == []
        html = urllib.request.urlopen(base).read().decode()
        assert orden(re.search(r'CLAVE="([^"]+)"', html)[1]) == 200
        assert of.datos["pausados"] == ["king"]
    finally:
        s.shutdown()
        s.server_close()
