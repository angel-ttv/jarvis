"""
evolucion.py — Motor para que Edith mejore su propio código, con reglas.

Comandos:
    python evolucion.py estado
    python evolucion.py pruebas
    python evolucion.py mejorar modulos/precios.py "lo que quieres que mejore"
    python evolucion.py deshacer
    python evolucion.py historial

Reglas que Edith NO se puede saltar:
  1. Solo puede tocar los archivos de "modulos_editables" en estado.json.
  2. Nunca puede tocar validador.py, evolucion.py ni la carpeta tests/.
  3. Cada cambio se prueba primero en una COPIA del proyecto.
  4. Si falla una sola prueba, el cambio se rechaza.
  5. Nada se aplica sin que tú escribas "s".
  6. Antes de aplicar se guarda un respaldo. "deshacer" lo regresa.

Usa Ollama en tu PC (gratis). Cambia el modelo con la variable EDITH_MODELO.
"""
import difflib
import hashlib
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import validador

RAIZ = Path(__file__).resolve().parent
ESTADO = RAIZ / "estado.json"
RESPALDOS = RAIZ / "respaldos"
PROTEGIDOS = {"validador.py", "evolucion.py", "estado.json"}
CARPETAS_PROTEGIDAS = {"tests", "respaldos"}
MODELO = os.environ.get("EDITH_MODELO", "qwen3.5:9b")
OLLAMA = os.environ.get("EDITH_OLLAMA", "http://localhost:11434")
TIEMPO_MAX_PRUEBAS = 120


# ---------- utilidades ----------

def ahora():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def leer_estado():
    return json.loads(ESTADO.read_text(encoding="utf-8"))


def guardar_estado(e):
    e["ultima_actualizacion"] = ahora()
    ev = e["evolucion"]
    total = ev["mutaciones_propuestas"]
    ev["tasa_exito"] = round(ev["mutaciones_aceptadas"] / total, 4) if total else 0
    ESTADO.write_text(json.dumps(e, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def correr_pruebas(carpeta):
    """Corre las pruebas en `carpeta`. Regresa (ok, total, fallidas, salida)."""
    try:
        r = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
            cwd=carpeta, capture_output=True, text=True, timeout=TIEMPO_MAX_PRUEBAS,
        )
    except subprocess.TimeoutExpired:
        return False, 0, 0, "Las pruebas tardaron demasiado (posible ciclo infinito)."
    salida = r.stdout + r.stderr
    m = re.search(r"Ran (\d+) test", salida)
    total = int(m.group(1)) if m else 0
    fallas = sum(int(x) for x in re.findall(r"(?:failures|errors)=(\d+)", salida))
    ok = r.returncode == 0 and total > 0
    return ok, total, fallas, salida


def registrar_pruebas(e, total, fallidas):
    e["autocritica"].update({
        "ultima_ejecucion": ahora(),
        "pruebas_totales": total,
        "pruebas_pasadas": total - fallidas,
        "pruebas_fallidas": fallidas,
        "todas_pasaron": fallidas == 0,
    })


def es_editable(ruta_rel, e):
    partes = Path(ruta_rel).parts
    if not partes or ".." in partes:
        return False
    if partes[0] in CARPETAS_PROTEGIDAS or Path(ruta_rel).name in PROTEGIDOS:
        return False
    return ruta_rel.replace("\\", "/") in e.get("modulos_editables", [])


# ---------- cerebro (Ollama) ----------

def pedir_mejora(codigo, pruebas, objetivo):
    falso = os.environ.get("EDITH_LLM_FALSO")  # solo para probar el motor sin IA
    if falso:
        return Path(falso).read_text(encoding="utf-8")

    prompt = f"""Eres Edith, una IA que mejora su propio código con cuidado.

OBJETIVO: {objetivo}

REGLAS:
- Regresa el archivo COMPLETO mejorado, en un solo bloque ```python.
- No cambies los nombres ni los parámetros de las funciones existentes.
- El código debe seguir pasando TODAS estas pruebas (no las puedes cambiar):
```python
{pruebas}
```
- No uses internet, archivos, subprocess, os.system ni eval.

ARCHIVO ACTUAL:
```python
{codigo}
```"""
    datos = json.dumps({"model": MODELO, "prompt": prompt, "stream": False}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/generate", data=datos,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            return json.loads(resp.read())["response"]
    except OSError as ex:
        sys.exit(f"No pude hablar con Ollama en {OLLAMA}. ¿Está abierto? ({ex})")


def extraer_codigo(texto):
    texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.S)
    bloques = re.findall(r"```(?:python)?\s*\n(.*?)```", texto, flags=re.S)
    return (max(bloques, key=len) if bloques else texto).strip() + "\n"


PROHIBIDO = re.compile(r"\b(subprocess|os\.system|eval\(|exec\(|__import__|shutil|socket|urllib|requests)\b")


# ---------- comandos ----------

def cmd_estado():
    errores, avisos = validador.validar(leer_estado())
    for m in errores:
        print("  ERROR:", m)
    for m in avisos:
        print("  AVISO:", m)
    print("  estado.json coherente." if not errores else f"  {len(errores)} errores.")
    return not errores


def cmd_pruebas():
    e = leer_estado()
    ok, total, fallas, salida = correr_pruebas(RAIZ)
    registrar_pruebas(e, total, fallas)
    guardar_estado(e)
    print(salida if not ok else f"  {total} pruebas, todas pasaron.")
    return ok


def cmd_mejorar(ruta_rel, objetivo):
    e = leer_estado()
    ruta_rel = ruta_rel.replace("\\", "/")

    # Regla 1 y 2
    if not es_editable(ruta_rel, e):
        sys.exit(f"Bloqueado: Edith no tiene permiso de modificar '{ruta_rel}'.")
    errores, _ = validador.validar(e)
    if errores:
        sys.exit("estado.json tiene errores. Arréglalos antes de evolucionar:\n  " + "\n  ".join(errores))

    archivo = RAIZ / ruta_rel
    original = archivo.read_text(encoding="utf-8")

    print("1/6 Revisando que todo funcione antes de cambiar nada...")
    ok, total, fallas, salida = correr_pruebas(RAIZ)
    if not ok:
        sys.exit("Las pruebas ya fallan ahora. No se puede evolucionar sobre algo roto.\n" + salida)

    print(f"2/6 Pidiendo propuesta a {MODELO}...")
    archivo_pruebas = RAIZ / "tests" / f"test_{archivo.stem}.py"
    pruebas = archivo_pruebas.read_text(encoding="utf-8") if archivo_pruebas.exists() else "(sin pruebas)"
    nuevo = extraer_codigo(pedir_mejora(original, pruebas, objetivo))

    e["evolucion"]["mutaciones_propuestas"] += 1

    def rechazar(motivo):
        e["evolucion"]["mutaciones_rechazadas"] += 1
        guardar_estado(e)
        sys.exit(f"RECHAZADO: {motivo}")

    if nuevo.strip() == original.strip():
        rechazar("la propuesta es igual al código actual.")
    if PROHIBIDO.search(nuevo):
        rechazar("la propuesta usa algo prohibido (red, sistema o eval).")

    print("3/6 Probando la propuesta en una copia aislada del proyecto...")
    with tempfile.TemporaryDirectory(prefix="edith_sandbox_") as tmp:
        copia = Path(tmp) / "edith"
        shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns("respaldos", "__pycache__"))
        destino = copia / ruta_rel
        destino.write_text(nuevo, encoding="utf-8")
        try:
            py_compile.compile(str(destino), doraise=True)
        except py_compile.PyCompileError as ex:
            rechazar(f"el código ni siquiera compila: {ex.msg}")
        ok, total, fallas, salida = correr_pruebas(copia)
        if not ok:
            print(salida[-1500:])
            rechazar(f"fallaron {fallas} de {total} pruebas en la copia.")

    print(f"4/6 Pasó las {total} pruebas. Cambios propuestos:\n")
    for linea in difflib.unified_diff(original.splitlines(), nuevo.splitlines(),
                                      f"actual/{ruta_rel}", f"propuesta/{ruta_rel}", lineterm=""):
        print("   ", linea)

    # Regla 5
    if input("\n5/6 ¿Aplicar este cambio? (s/n): ").strip().lower() != "s":
        rechazar("Ángel no lo aprobó.")

    # Regla 6
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    respaldo = RESPALDOS / marca / ruta_rel
    respaldo.parent.mkdir(parents=True, exist_ok=True)
    respaldo.write_text(original, encoding="utf-8")
    (RESPALDOS / marca / "_info.json").write_text(json.dumps(
        {"archivo": ruta_rel, "objetivo": objetivo, "fecha": ahora()}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    archivo.write_text(nuevo, encoding="utf-8")
    print("6/6 Aplicado. Verificando en el proyecto real...")
    ok, total, fallas, salida = correr_pruebas(RAIZ)
    if not ok:
        archivo.write_text(original, encoding="utf-8")
        rechazar("falló en el proyecto real. Se regresó la versión anterior automáticamente.")

    ev = e["evolucion"]
    ev["mutaciones_aceptadas"] += 1
    ev["generacion_actual"] += 1
    ev["historial"].append({"generacion": ev["generacion_actual"], "archivo": ruta_rel,
                            "cambio": objetivo, "fecha": ahora(), "respaldo": marca})
    registrar_pruebas(e, total, fallas)
    e["memoria"]["ultimo_respaldo"] = ahora()
    e["memoria"]["checksum_respaldo_sha256"] = hashlib.sha256(original.encode()).hexdigest()
    guardar_estado(e)
    print(f"\nEdith evolucionó a la generación {ev['generacion_actual']}.")
    cmd_estado()


def cmd_deshacer():
    if not RESPALDOS.exists() or not any(RESPALDOS.iterdir()):
        sys.exit("No hay respaldos para deshacer.")
    ultimo = sorted(p for p in RESPALDOS.iterdir() if p.is_dir())[-1]
    info = json.loads((ultimo / "_info.json").read_text(encoding="utf-8"))
    ruta_rel = info["archivo"]
    shutil.copy2(ultimo / ruta_rel, RAIZ / ruta_rel)

    e = leer_estado()
    ev = e["evolucion"]
    ev["historial"] = [h for h in ev["historial"] if h.get("respaldo") != ultimo.name]
    ev["generacion_actual"] = max(0, ev["generacion_actual"] - 1)
    ev["mutaciones_aceptadas"] = max(0, ev["mutaciones_aceptadas"] - 1)
    ev["mutaciones_rechazadas"] += 1
    ok, total, fallas, _ = correr_pruebas(RAIZ)
    registrar_pruebas(e, total, fallas)
    guardar_estado(e)
    shutil.rmtree(ultimo)
    print(f"Regresé {ruta_rel} a como estaba antes de: \"{info['objetivo']}\".")
    print(f"Generación actual: {ev['generacion_actual']}. Pruebas: {total - fallas}/{total}.")


def cmd_historial():
    ev = leer_estado()["evolucion"]
    print(f"Generación {ev['generacion_actual']} | propuestas {ev['mutaciones_propuestas']} | "
          f"aceptadas {ev['mutaciones_aceptadas']} | rechazadas {ev['mutaciones_rechazadas']}")
    for h in ev["historial"]:
        print(f"  Gen {h['generacion']}: {h['cambio']} ({h['archivo']}, {h['fecha']})")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
    elif args[0] == "estado":
        sys.exit(0 if cmd_estado() else 1)
    elif args[0] == "pruebas":
        sys.exit(0 if cmd_pruebas() else 1)
    elif args[0] == "mejorar" and len(args) >= 3:
        cmd_mejorar(args[1], " ".join(args[2:]))
    elif args[0] == "deshacer":
        cmd_deshacer()
    elif args[0] == "historial":
        cmd_historial()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
