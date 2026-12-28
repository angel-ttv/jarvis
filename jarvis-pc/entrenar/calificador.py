"""Examen de Jarvis: 100 preguntas que NUNCA se usan para entrenarlo.

Califica con reglas fijas (sin IA): una respuesta vale si contiene alguna de
las palabras aceptadas. No distingue una respuesta elegante de una seca, y a
veces perdona de más; sirve para comparar un cerebro contra otro, no como
calificación absoluta.
"""
import json
import os
import re
import unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))


def plano(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())


def preguntas(ruta=None):
    with open(ruta or os.path.join(AQUI, "examen_100.json"), encoding="utf-8") as f:
        return json.load(f)


def correcta(respuesta, acepta, pregunta=""):
    r = plano(respuesta)[:400]
    # Repetir la pregunta no es contestar.
    if len(r) < 1 or (pregunta and r.strip("¿?¡!. ") == plano(pregunta).strip("¿?¡!. ")):
        return False
    for a in acepta:
        if re.fullmatch(r"[\d ]+", a):               # números: completos
            if re.search(rf"(?<![\d.,]){a}(?![\d]|[.,]\d)", re.sub(r"(?<=\d)[ ,](?=\d{3}\b)", "", r)):
                return True
        elif re.search(r"(?<![a-zñ])(?:" + a + ")" if a[0].isalpha() else a, r):
            return True
    return False


def examinar(contestar, avisar=print, ruta=None):
    """contestar(pregunta) -> texto. Regresa {total, por_tema, detalle}."""
    detalle, temas = [], {}
    for i, p in enumerate(preguntas(ruta), 1):
        r = contestar(p["pregunta"])
        ok = correcta(r, p["acepta"], p["pregunta"])
        b = temas.setdefault(p["tema"], [0, 0])
        b[0] += ok
        b[1] += 1
        detalle.append({**p, "respuesta": r, "bien": ok})
        if avisar and i % 20 == 0:
            avisar(f"  {i}/100 · van {sum(d['bien'] for d in detalle)} bien")
    return {"total": sum(d["bien"] for d in detalle), "por_tema": temas,
            "detalle": detalle}


def tabla(resultados):
    """{nombre: resultado} -> tabla de texto."""
    temas = list(next(iter(resultados.values()))["por_tema"])
    ancho = max(len(n) for n in resultados) + 2
    filas = [" " * ancho + "TOTAL  " + "  ".join(f"{t[:9]:>9}" for t in temas)]
    for n, r in resultados.items():
        filas.append(f"{n:<{ancho}}{r['total']:>5}  " + "  ".join(
            f"{r['por_tema'][t][0]:>5}/{r['por_tema'][t][1]:<3}" for t in temas))
    return "\n".join(filas)
