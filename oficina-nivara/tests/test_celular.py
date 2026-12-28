"""La oficina en el celular: solo aparatos de Ángel y con contraseña."""

import http.client
import re
import threading
from types import SimpleNamespace

import pytest

from oficina import celular
from oficina import encargado as e
from oficina.diario import Diario

TS = {"Host": "pc.cola.ts.net:8443", "Tailscale-User-Login": "angel@x"}


@pytest.fixture
def pedir(tmp_path, monkeypatch):
    for n in ("JARVIS", "TRADING", "KRION", "EDITOR", "BUZON", "LOGS"):
        monkeypatch.setattr(e, n, tmp_path / n)
        (tmp_path / n).mkdir()
    monkeypatch.setattr(e, "DATOS", tmp_path / "of.json")
    monkeypatch.setattr(e, "Diario", lambda: Diario(tmp_path / "d.sqlite3"))
    monkeypatch.setattr(celular, "settings", SimpleNamespace(DATA_DIR=tmp_path))
    celular._malos.clear()
    s = e.servidor(e.Oficina(), 18771)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def f(metodo, ruta, h=None, cuerpo=None):
        c = http.client.HTTPConnection("127.0.0.1", 18771)
        c.request(metodo, ruta, cuerpo, h or {})
        r = c.getresponse()
        return r.status, r.read().decode("utf-8", "replace"), dict(r.getheaders())
    yield f
    s.shutdown()
    s.server_close()


def test_desconocidos_no_entran(pedir):
    for h in ({"Host": "pc.cola.ts.net:8443"}, {"Host": "malo.com", "Tailscale-User-Login": "x"},
              {"Host": "malo.com"}, {"Host": "localhost:18771", "Tailscale-User-Login": "x"}):
        for ruta in ("/", "/api", "/celular", "/registro/king"):
            assert pedir("GET", ruta, h)[0] == 403
        assert pedir("POST", "/pausar/king", h)[0] == 403


def test_pide_clave_y_no_ensena_nada(pedir):
    s, t, _ = pedir("GET", "/", TS)
    assert s == 200 and "contraseña" in t and "CLAVE=" not in t
    assert pedir("GET", "/api", TS)[0] == 401
    assert pedir("POST", "/diario/agregar", TS, "{}")[0] == 401


def test_entra_con_la_clave(pedir):
    s, _, h = pedir("POST", "/entrar", TS, "clave=" + celular.clave())
    assert s == 303 and all(x in h["Set-Cookie"] for x in ("Secure", "HttpOnly", "SameSite=Lax"))
    dentro = {**TS, "Cookie": h["Set-Cookie"].split(";")[0]}
    s, t, _ = pedir("GET", "/", dentro)
    clave = re.search(r'CLAVE="([^"]+)"', t)[1]
    assert pedir("GET", "/api", dentro)[0] == 200
    orden = {**dentro, "X-Oficina": clave}
    assert pedir("POST", "/diario/agregar", orden, '{"texto": "algo desde el cel"}')[0] == 200
    assert pedir("POST", "/diario/agregar", dentro, '{"texto": "sin la clave de la página"}')[0] == 403
    for solo_pc in ("/cerrar/", "/sobre/", "/carpeta/king"):
        assert pedir("POST", solo_pc, orden)[0] == 403
    assert celular.clave() not in pedir("GET", "/celular", dentro)[1]


def test_se_bloquea_a_los_cinco_intentos(pedir):
    for _ in range(5):
        assert "no es la contraseña" in pedir("POST", "/entrar", TS, "clave=mala")[1]
    assert "10 minutos" in pedir("POST", "/entrar", TS, "clave=" + celular.clave())[1]


@pytest.mark.parametrize("salida,falta,abrir", [
    ('{"BackendState":"NeedsLogin","AuthURL":"https://login.tailscale.com/a/1"}', "cuenta", True),
    ('{"BackendState":"Stopped"}', "apagado", False), ("nada", "no contesta", False)])
def test_dice_que_falta(monkeypatch, salida, falta, abrir):
    monkeypatch.setattr(celular, "programa", lambda: "ts")
    monkeypatch.setattr(celular, "_correr", lambda *a, **k: (0, salida))
    r = celular.prender(8770)
    assert falta in r["falta"] and bool(r["abrir"]) is abrir


def test_prende_el_link(monkeypatch):
    prendido = []

    def correr(*a, **k):
        if a[0] == "status":
            return 0, '{"BackendState":"Running","Self":{"DNSName":"pc.cola.ts.net."},"Peer":{"a":{"OS":"android"}}}'
        if a[:2] == ("serve", "status"):
            return 0, "https://pc.cola.ts.net:8443" if prendido else "No serve config"
        prendido.append(a)
        return 0, ""
    monkeypatch.setattr(celular, "programa", lambda: "ts")
    monkeypatch.setattr(celular, "_correr", correr)
    r = celular.prender(8770)
    assert (r["link"], r["celulares"]) == ("https://pc.cola.ts.net:8443/", 1)
    assert prendido == [("serve", "--bg", "--https=8443", "http://127.0.0.1:8770")]


def test_volver_a_entrar_no_da_error(pedir):
    """Salir y volver, o picar «Entrar» dos veces, regresa a la oficina."""
    galleta = pedir("POST", "/entrar", TS, "clave=" + celular.clave())[2]["Set-Cookie"].split(";")[0]
    dentro = {**TS, "Cookie": galleta}
    for metodo, h in (("POST", dentro), ("GET", dentro), ("GET", TS)):
        s, _, r = pedir(metodo, "/entrar", h, "clave=" + celular.clave() if metodo == "POST" else None)
        assert (s, r["Location"]) == (303, "/")
