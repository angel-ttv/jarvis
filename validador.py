"""
validador.py — Revisa que estado.json de Edith sea coherente.

Uso:
    python validador.py              (revisa estado.json de esta carpeta)
    python validador.py otro.json    (revisa otro archivo)

Edith NO puede modificar este archivo (está protegido en evolucion.py).
Así nunca puede "arreglar" al juez para aprobarse sola.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ERRORES = []
AVISOS = []


def error(msg):
    ERRORES.append(msg)


def aviso(msg):
    AVISOS.append(msg)


def fecha(texto):
    try:
        return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def revisar_fechas(e, ahora):
    creado = fecha(e.get("creado"))
    actual = fecha(e.get("ultima_actualizacion"))
    if e.get("creado") and not creado:
        error(f"Fecha 'creado' inválida: {e.get('creado')}")
    if e.get("ultima_actualizacion") and not actual:
        error(f"Fecha 'ultima_actualizacion' inválida: {e.get('ultima_actualizacion')}")
    if creado and actual and actual < creado:
        error("La última actualización es ANTERIOR a la fecha de creación.")
    for nombre, f in (("creado", creado), ("ultima_actualizacion", actual)):
        if f and f > ahora:
            error(f"'{nombre}' está en el futuro ({f.isoformat()}).")


def revisar_neuronas(e):
    n = e.get("nucleo_neuronal", {})
    if {"neuronas_totales", "neuronas_activas", "neuronas_inactivas"} <= n.keys():
        suma = n["neuronas_activas"] + n["neuronas_inactivas"]
        if suma != n["neuronas_totales"]:
            error(f"Neuronas no cuadran: {n['neuronas_activas']} + {n['neuronas_inactivas']} = {suma}, "
                  f"pero totales dice {n['neuronas_totales']}.")


def revisar_memoria(e):
    m = e.get("memoria", {})
    if "capacidad_mb" in m and "usado_mb" in m and m["usado_mb"] > m["capacidad_mb"]:
        error(f"Memoria sobrepasada: usa {m['usado_mb']} MB de {m['capacidad_mb']} MB.")
    regs = m.get("registros")
    if isinstance(regs, dict) and "registros_totales" in m:
        suma = sum(regs.values())
        if suma != m["registros_totales"]:
            error(f"Registros de memoria no cuadran: suman {suma}, totales dice {m['registros_totales']}.")
    chk = m.get("checksum_respaldo_sha256")
    if chk is not None and not re.fullmatch(r"[0-9a-f]{64}", str(chk)):
        error(f"Checksum SHA-256 inválido: tiene {len(str(chk))} caracteres (deben ser 64 hex).")
    if m.get("ultimo_respaldo") in (None, "", "nunca"):
        aviso("La memoria no tiene respaldo.")


def revisar_evolucion(e):
    ev = e.get("evolucion", {})
    prop = ev.get("mutaciones_propuestas")
    acep = ev.get("mutaciones_aceptadas")
    rech = ev.get("mutaciones_rechazadas")
    pend = ev.get("mutaciones_pendientes", 0)
    if None not in (prop, acep, rech) and acep + rech + pend != prop:
        error(f"Mutaciones no cuadran: {acep} aceptadas + {rech} rechazadas + {pend} pendientes "
              f"= {acep + rech + pend}, pero propuestas dice {prop}.")
    tasa = ev.get("tasa_exito")
    if tasa is not None:
        if not 0 <= tasa <= 1:
            error(f"Tasa de éxito imposible: {tasa} (debe estar entre 0 y 1).")
        elif prop and acep is not None and abs(tasa - acep / prop) > 0.01:
            error(f"Tasa de éxito {tasa} no coincide con {acep}/{prop} = {acep / prop:.2f}.")
    gen = ev.get("generacion_actual")
    for h in ev.get("historial", []):
        if gen is not None and h.get("generacion", 0) > gen:
            error(f"El historial tiene la generación {h['generacion']}, pero la actual es {gen}.")


def revisar_autocritica(e):
    a = e.get("autocritica", {})
    tot, ok, mal = a.get("pruebas_totales"), a.get("pruebas_pasadas"), a.get("pruebas_fallidas")
    if None not in (tot, ok, mal) and ok + mal != tot:
        error(f"Pruebas no cuadran: {ok} + {mal} ≠ {tot}.")
    if mal is not None and "todas_pasaron" in a and a["todas_pasaron"] != (mal == 0):
        error(f"Autocrítica miente: hay {mal} pruebas fallidas y dice todas_pasaron={a['todas_pasaron']}.")
    cob = a.get("cobertura_codigo")
    if cob is not None and not 0 <= cob <= 1:
        error(f"Cobertura imposible: {cob}.")


def revisar_neurotransmisores(e):
    nt = e.get("neurotransmisores_simulados", {})
    lo, hi = nt.get("rango_valido", [0.0, 1.0])
    for k, v in nt.items():
        if k == "rango_valido":
            continue
        if not isinstance(v, (int, float)):
            error(f"Neurotransmisor '{k}' no es número: {v!r}.")
        elif not lo <= v <= hi:
            error(f"Neurotransmisor '{k}' = {v}, fuera del rango [{lo}, {hi}].")


def revisar_simulador(e):
    s = e.get("simulador", {})
    if "escenarios_activos" in s and "escenarios" in s:
        en_curso = sum(1 for x in s["escenarios"] if x.get("estado") == "en_curso")
        if en_curso != s["escenarios_activos"]:
            error(f"Simulador dice {s['escenarios_activos']} escenarios activos, pero hay {en_curso} en curso.")


def revisar_agentes(e, ahora):
    for nombre, ag in e.get("agentes", {}).items():
        lat = fecha(ag.get("ultimo_latido"))
        if ag.get("ultimo_latido") and not lat:
            error(f"Agente {nombre}: latido con fecha inválida.")
        elif lat and lat > ahora:
            error(f"Agente {nombre}: su último latido está en el futuro ({lat.isoformat()}).")


def revisar_seguridad(e):
    s = e.get("seguridad", {})
    modo = e.get("modo_operacion", "")
    if "sandbox" in modo and s.get("puede_modificar_nucleo"):
        error("PELIGRO: modo sandbox pero puede_modificar_nucleo=true. Se contradicen.")
    if s.get("requiere_aprobacion_humana") is False:
        error("PELIGRO: Edith puede aplicar cambios sin tu aprobación.")
    if s.get("puede_leer_credenciales"):
        aviso("Edith puede leer credenciales. Revisa si de verdad lo necesita.")
    if s.get("respaldo_antes_de_mutar") is False:
        error("PELIGRO: Edith puede cambiar su código sin hacer respaldo antes.")


def validar(estado, ahora=None):
    """Regresa (errores, avisos). Se puede usar desde otros scripts."""
    ERRORES.clear()
    AVISOS.clear()
    ahora = ahora or datetime.now(timezone.utc)
    for revisar in (revisar_fechas, revisar_agentes):
        revisar(estado, ahora)
    for revisar in (revisar_neuronas, revisar_memoria, revisar_evolucion, revisar_autocritica,
                    revisar_neurotransmisores, revisar_simulador, revisar_seguridad):
        revisar(estado)
    return list(ERRORES), list(AVISOS)


def main():
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("estado.json")
    try:
        estado = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"No encontré {ruta}")
        sys.exit(2)
    except json.JSONDecodeError as ex:
        print(f"{ruta} no es JSON válido: {ex}")
        sys.exit(2)

    errores, avisos = validar(estado)
    print(f"\n=== Validando {ruta.name} ===\n")
    for i, msg in enumerate(errores, 1):
        print(f"  ERROR {i}: {msg}")
    for msg in avisos:
        print(f"  AVISO: {msg}")
    if not errores:
        print("  Todo cuadra. estado.json es coherente.")
    print(f"\n  Resultado: {len(errores)} errores, {len(avisos)} avisos\n")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
