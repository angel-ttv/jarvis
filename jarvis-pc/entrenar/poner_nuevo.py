"""Pone en esta PC lo que salió de Colab, lo examina y mide su velocidad.

Busca en Descargas:  jarvis-rapido*.gguf, jarvis-fuerte*.gguf  y  jarvis_platica_enero*.npz
No borra nada: el cerebro anterior se queda con otro nombre.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from calificador import examinar, tabla  # noqa: E402

CEREBRO = AQUI.parent / "cerebro"
DESCARGAS = Path(os.environ.get("JARVIS_DESCARGAS", Path.home() / "Downloads"))
OLLAMA = os.environ.get("JARVIS_OLLAMA", "http://localhost:11434")
SISTEMA = ("Eres Jarvis, el asistente personal que creó Ángel. Hablas español de México, de usted, "
           "con respuestas cortas y claras. Si no sabes algo o no puedes saberlo, lo dices y no "
           "inventas.")
RECETA = '''FROM {gguf}
SYSTEM """{sistema}"""
PARAMETER temperature 0.4
PARAMETER num_ctx 2048
PARAMETER num_predict 200
'''


def ultimo(patron):
    hay = [p for d in (DESCARGAS, CEREBRO.parent) if d.exists() for p in d.glob(patron)
           if not list(d.glob(p.name + "*.crdownload"))]
    return max(hay, key=lambda p: p.stat().st_mtime) if hay else None


def acomodar(origen, destino):
    if destino.exists():
        os.replace(destino, destino.with_name(
            f"{destino.stem}_anterior_{time.strftime('%m%d_%H%M')}{destino.suffix}"))
    shutil.move(str(origen), destino)
    print(f"Guardado: cerebro\\{destino.name}")


def ollama():
    return shutil.which("ollama") or str(Path(os.environ.get("LOCALAPPDATA", ""))
                                         / "Programs" / "Ollama" / "ollama.exe")


def probar(nombre, base=None):
    """Lo mete a Ollama, le hace el examen y mide cuánto tarda en esta PC."""
    gguf = CEREBRO / f"jarvis-{nombre}.gguf"
    receta = CEREBRO / f"jarvis-{nombre}.receta"
    receta.write_text(RECETA.format(gguf=base or gguf.as_posix(), sistema=SISTEMA), encoding="utf-8")
    subprocess.run([ollama(), "create", f"jarvis-{nombre}", "-f", str(receta)], check=True)
    tiempos = []

    def contestar(p):
        t = time.time()
        r = urllib.request.Request(OLLAMA + "/api/chat", json.dumps({
            "model": f"jarvis-{nombre}", "stream": False, "think": False, "options": {"temperature": 0},
            "messages": [{"role": "user", "content": p}]}).encode(),
            {"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=600) as x:
            d = json.loads(x.read())
        tiempos.append((time.time() - t, d.get("eval_count", 0), d.get("eval_duration", 1) / 1e9))
        return d["message"]["content"].strip()

    print(f"\nExaminando a jarvis-{nombre} en esta PC...", flush=True)
    r = examinar(contestar)
    r["segundos"] = sorted(t[0] for t in tiempos)[len(tiempos) // 2]
    r["por_segundo"] = sum(t[1] for t in tiempos) / max(sum(t[2] for t in tiempos), 1e-6)
    (CEREBRO / "lecciones" / f"examen_pc_{nombre}.json").write_text(
        json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def main():
    npz = ultimo("jarvis_platica_enero*.npz")
    if npz:
        acomodar(npz, CEREBRO / "jarvis_platica.npz")
    resultados = {}
    for nombre in ("rapido", "fuerte"):
        nuevo = ultimo(f"jarvis-{nombre}*.gguf")
        if nuevo:
            acomodar(nuevo, CEREBRO / f"jarvis-{nombre}.gguf")
        if (CEREBRO / f"jarvis-{nombre}.gguf").exists():
            resultados[f"jarvis-{nombre}"] = probar(nombre)
    if not resultados:
        raise SystemExit("No encontré nada en Descargas. Baja de tu Drive jarvis-rapido.gguf "
                         "o jarvis-fuerte.gguf y vuelve a abrir esto.")
    print("\n" + tabla(resultados))
    for n, r in resultados.items():
        print(f"{n}: contesta en {r['segundos']:.1f} segundos (lo normal), "
              f"{r['por_segundo']:.0f} pedazos por segundo.")


if __name__ == "__main__":
    main()
