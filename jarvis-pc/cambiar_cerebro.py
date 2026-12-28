"""Pone en Jarvis el cerebro grande (1B) que bajaste de Google Cloud.
Guarda el de ahora como respaldo_335M.npz por si quieres regresar."""
import os
import shutil
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CEREBRO = AQUI / "cerebro"
ACTUAL = CEREBRO / "jarvis_v0.npz"
RESPALDO = CEREBRO / "respaldo_335M.npz"
GB = 1024 ** 3


def buscar():
    lugares = [Path.home() / "Downloads", Path.home() / "Descargas", AQUI]
    hay = [p for d in lugares if d.exists() for p in d.glob("*.npz")
           if p.stat().st_size > 1.5 * GB]
    return max(hay, key=lambda p: p.stat().st_mtime) if hay else None


if len(sys.argv) > 1 and sys.argv[1] == "regresar":
    if not RESPALDO.exists():
        sys.exit("No hay respaldo del cerebro chico.")
    grande = CEREBRO / "jarvis_1B.npz"
    shutil.move(ACTUAL, grande)
    shutil.move(RESPALDO, ACTUAL)
    sys.exit("Listo: Jarvis regresó al cerebro de 335M. El grande quedó en cerebro\\jarvis_1B.npz")

nuevo = buscar()
if not nuevo:
    sys.exit("No encontré el cerebro grande en Descargas (un .npz de mas de 1.5 GB). "
             "Bájalo de Google Cloud primero.")
print(f"Encontré {nuevo.name} ({nuevo.stat().st_size / GB:.1f} GB). Revisando que esté completo...")
try:
    with zipfile.ZipFile(nuevo) as z:
        malo = z.testzip()
    if malo:
        raise ValueError(malo)
except Exception as e:
    sys.exit(f"El archivo está dañado o incompleto ({e}). Bájalo otra vez.")
if ACTUAL.exists() and not RESPALDO.exists():
    shutil.move(ACTUAL, RESPALDO)
    print("Guardé el cerebro de ahora como respaldo_335M.npz")
shutil.move(str(nuevo), ACTUAL)
print("Listo, señor: Jarvis ya tiene el cerebro grande. Abra \"2 ABRIR JARVIS\".")
