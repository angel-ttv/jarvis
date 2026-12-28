"""Saludo de JARVIS al abrir la pagina, con lo mas importante del dia."""
import time

import control_pc
import informes
import maestro
import ventas_pos


def saludo():
    h = time.localtime().tm_hour
    partes = ["Buenos días, señor." if 5 <= h < 12 else
              "Buenas tardes, señor." if 12 <= h < 19 else "Buenas noches, señor."]
    if not control_pc.es_de_esta_pc():
        return partes[0] + " ¿En qué le ayudo?"
    try:
        d = informes.juntar()
        pos = ventas_pos.resumen_corto()
        if pos:
            with ventas_pos._db() as c:
                tareas = ventas_pos.pendientes(c)
            partes.append(f"KING lleva el punto de venta: {pos.split(': ', 1)[1].split(' · ')[0]}.")
            if tareas:
                partes.append(f"Hoy toca: {tareas[0]}"
                              + (f", y {len(tareas) - 1} cosas más." if len(tareas) > 1 else "."))
        elif d["hay_king"] and not d["activo"]:
            partes.append("KING sigue apagado. Dígame «anota la tienda…» para ponerlo a trabajar.")
        if d["hay_king"] and not d["ingresos"] and not ventas_pos.total_cobrado():
            partes.append("Las ventas siguen en cero; por fortuna, no pueden bajar más.")
    except Exception as e:
        print(f"saludo: {e!r}", flush=True)
    _, (bien, total) = maestro.avance(7)
    if total >= 5:
        partes.append(f"Esta semana contesté bien yo solo el {round(100 * bien / total)} % "
                      "de las veces.")
    if 1 <= h < 5:
        partes.append("Le recuerdo que dormir también es productivo.")
    partes.append("¿Por dónde empezamos?")
    return " ".join(partes)


def conectar(app):
    from flask import jsonify

    @app.get("/saludo")
    def _saludo():
        return jsonify(respuesta=saludo())
