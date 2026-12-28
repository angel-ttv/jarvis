"""Mide en ESTA PC qué tan rápido y qué tan bien contestan dos cerebros abiertos.

Baja (una sola vez, 2.1 GB en total) las bases Qwen3.5 de 0.8B y de 2B, licencia
Apache 2.0, y les hace el mismo examen de 100 preguntas. Mientras mide, las
lecciones y los agentes esperan.
"""
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poner_nuevo as pn  # noqa: E402
import turno  # noqa: E402
from calificador import tabla  # noqa: E402

BASES = {"rapido": "hf.co/unsloth/Qwen3.5-0.8B-GGUF:Q8_0",
         "fuerte": "hf.co/unsloth/Qwen3.5-2B-GGUF:Q4_K_M"}


def main():
    exe = pn.ollama()
    for b in BASES.values():
        print(f"\nBajando {b} ...", flush=True)
        subprocess.run([exe, "pull", b], check=True)

    def apartar():
        while True:
            turno.avisar()
            time.sleep(20)
    threading.Thread(target=apartar, daemon=True).start()
    time.sleep(5)
    r = {f"jarvis-{n}": pn.probar(n, b) for n, b in BASES.items()}
    print("\n" + tabla(r))
    for n, x in r.items():
        print(f"{n}: contesta en {x['segundos']:.1f} segundos (lo normal), "
              f"{x['por_segundo']:.0f} pedazos por segundo.")


if __name__ == "__main__":
    main()
