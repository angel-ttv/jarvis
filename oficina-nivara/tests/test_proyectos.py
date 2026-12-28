"""Un equipo por proyecto, una libreta compartida y papeles que no se inventan."""

import json
from types import SimpleNamespace

import pytest

from oficina import diario as D
from oficina import proyectos as P
from oficina.agentes import Oficio
from oficina.diario import EQUIPO, Diario
from tests.test_diario import BIEN, Buscador, Qwen

TEXTO = "Punto de venta para tu tienda, el primer mes es gratis. " * 3


@pytest.fixture
def d(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "settings", SimpleNamespace(DATA_DIR=tmp_path))
    P.preparar()
    return Diario(tmp_path / "d.sqlite3")


def test_cada_proyecto_tiene_sus_cuatro(d):
    Diario(d.ruta)  # abrir otra vez no los duplica
    todos = d.agentes(proyecto="*")
    assert len(todos) == 10 + 4 * len(P.LISTA) and len({a["nombre"] for a in todos}) == len(todos)
    for p in P.LISTA:
        assert [a["seccion"] for a in d.agentes(proyecto=p.clave)] == list(EQUIPO)
    assert len(d.agentes()) == 10
    assert max(sum(p.piso == n for p in P.LISTA) for n in (2, 3)) <= 10


def test_se_turnan_uno_al_dia_y_esperan_a_angel(d, monkeypatch):
    dia = ["2027-01-01"]
    monkeypatch.setattr(D, "ahora", lambda: dia[0] + "T10:00:00")
    vistos = []
    while (n := d.mejorar()):
        vistos.append(d.tarea(n))
        d.cambiar(n, estado="revisar")
    assert [t["proyecto"] for t in vistos] == [p.clave for p in P.LISTA]
    assert len({t["seccion"] for t in vistos}) == 5
    dia[0] = "2027-01-02"
    otra = d.tarea(d.mejorar())
    assert otra["proyecto"] == "nivara" and otra["seccion"] != vistos[0]["seccion"]
    d.cambiar(otra["id"], estado="revisar")
    dia[0] = "2027-01-03"  # ya tiene dos sin revisar: espera
    assert d.tarea(d.mejorar())["proyecto"] == "pos"


def test_la_mejora_usa_la_libreta_y_la_comparte(d):
    P.anotar("pos", "Ángel: la clienta dice que no se ve el total")
    n = d.agregar("Mejorar Punto de venta: algo", "marketing", "mejora:pos:x", proyecto="pos")
    q = Qwen(json.dumps({"idea": "Un post del mes gratis para tiendas", "buscar": []}), TEXTO, BIEN)
    Oficio(d, q, Buscador(), d.ruta.parent / "s.md", log=lambda *_: None).hacer(n)
    assert all("no se ve el total" in k["user_prompt"] for k in q.pedidos[:2])
    t = d.lista()[0]
    assert t["texto"] == "Punto de venta: Un post del mes gratis para tiendas" and t["estado"] == "revisar"
    assert f"{t['quien']} (Marketing) propuso: Punto de venta: Un post del mes gratis para tiendas" in P.libreta("pos")
    d.repetir(n, "más corto")
    q = Qwen(TEXTO, BIEN)  # corrige la misma idea, no busca otra
    Oficio(d, q, Buscador(), d.ruta.parent / "s.md", log=lambda *_: None).hacer(n)
    assert "más corto" in q.pedidos[0]["user_prompt"]
    d.borrar(n)
    assert "Ángel descartó, no repetir" in P.libreta("pos")


def test_papeles(d):
    assert len(P.papeles("nivara")) == 11 and P.papeles("sargazo") == []
    for p in P.LISTA:
        for n in P.papeles(p.clave):
            t = P.papel(p.clave, n)
            assert "{{" not in t and "None" not in t and "INAI" not in t
    t = P.papel("pos", "Términos y condiciones")
    assert "5 días naturales" in t and "[FALTA: domicilio]" in t
    (P.settings.DATA_DIR / "empresa.json").write_text('{"domicilio": "Calle 1"}', encoding="utf-8")
    assert "Calle 1" in P.papel("pos", "Aviso de privacidad")
    assert P.papel("pos", "../FICHA") == "" and P.papel("nada", "x") == ""
    ruta = P.raiz() / "pos" / "FICHA.md"
    ruta.write_text("mía", encoding="utf-8")
    P.preparar()
    assert P.ficha("pos") == "mía"


HALLAZGOS = """HALLAZGOS
- El sistema POS Lite para tiendas de abarrotes cuesta $149 al mes [1]
- El sistema POS Lite para tiendas de abarrotes cuesta $999 al mes [1]
- Los clientes prefieren sistemas espaciales con tecnología japonesa avanzada [1]
- El sistema POS Lite incluye inventario para tiendas
QUÉ HACER
- Poner el precio en la primera pantalla"""


class Paginas(Buscador):
    def buscar(self, q, limite=3):
        from tools.busqueda import Resultado
        assert "abarrotes" in q
        return [Resultado("POS", "https://a.mx", "El sistema POS Lite para tiendas de abarrotes cuesta $149 al mes")]

    def leer_pagina(self, url, n):
        return "y trae inventario"


class Nada(Buscador):
    def buscar(self, q, limite=3):
        return []


def oficio(d, q, b):
    return Oficio(d, q, b, d.ruta.parent / "s.md", log=lambda *_: None)


def test_la_investigacion_solo_guarda_lo_que_viene_en_la_fuente(d):
    n = d.agregar("Investigar precios", "ventas", "investiga:pos:0", proyecto="pos")
    oficio(d, Qwen(HALLAZGOS), Paginas()).hacer(n)
    e = d.entrega(n)
    assert "$149" in e and "$999" not in e and "japonesa" not in e and "https://a.mx" in e
    assert d.tarea(n)["estado"] == "hecho" and "investigó precios de la competencia" in P.libreta("pos")
    assert "Investigación - Precios de la competencia" in P.papeles("pos")


def test_sin_resultados_no_inventa_y_descansa(d):
    for _ in range(2):
        n = d.investigar()
        assert oficio(d, Qwen(), Nada()).hacer(n) is False  # ni le pregunta a Qwen
    assert not d.lista() and d.investigar() is None
    assert d.mejorar()


def test_siempre_hay_algo_que_hacer_y_se_alterna(d):
    tipos = []
    for _ in range(60):
        n = d.proponer()
        tipos.append(d.tarea(n)["origen"].split(":")[0])
        d.cambiar(n, estado="hecho" if tipos[-1] == "investiga" else "revisar")
    assert tipos[:4] == ["investiga", "mejora"] * 2 and tipos[-1] == "investiga"
    assert d.hoy() == {"investigaron": 42, "propusieron": 18, "descartadas": 0}


def test_se_tira_lo_inventado(d):
    n = d.agregar("Mejorar Punto de venta: x", "ventas", "mejora:pos:x", proyecto="pos")
    malo = "Con el punto de venta pagas $1 al mes para siempre y te regalamos la impresora de tickets. " * 2
    oficio(d, Qwen('{"idea": "Oferta para tiendas"}', malo, malo), Buscador()).hacer(n)
    assert d.tarea(n)["estado"] == "descartada" and not d.lista() and "$1" not in P.libreta("pos")
    f = P.ficha("pos")
    assert not Oficio.inventos("Cuesta $149 al mes. Mira https://nivara-punto-de-venta.netlify.app/demo/", f)
    assert "librerías" in Oficio.inventos('<script src="https://cdn.jsdelivr.net/x">', f)
    assert Oficio.inventos("La empresa no está constituida", f)
    assert "SOLO PARA ÁNGEL" in f and "SOLO PARA ÁNGEL" not in P.contexto("pos") and "$299" not in P.contexto("pos")
