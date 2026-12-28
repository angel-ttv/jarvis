"""Cierra SOLO la oficina y la vuelve a abrir (para que tome cambios).

KING, Jarvis y las lecciones siguen prendidos: son programas aparte.
"""

import re
import subprocess
import sys
import time

from oficina.encargado import KING, PUERTO, puerto_abierto


def quien():
    t = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True).stdout.decode("utf-8", "replace")
    m = re.search(rf"127\.0\.0\.1:{PUERTO}\s+\S+:0\s+\S+\s+(\d+)", t)
    return int(m[1]) if m else None


def main():
    pid = quien()
    if pid:
        nombre = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                                capture_output=True).stdout.decode("utf-8", "replace")
        if "python" not in nombre.lower():
            sys.exit(f"El puerto {PUERTO} lo usa otro programa; no lo toco: {nombre.strip()}")
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
        for _ in range(20):
            if not puerto_abierto(PUERTO):
                break
            time.sleep(0.5)
    subprocess.Popen(["cmd", "/c", "start", "Oficina Nivara", "/min", str(KING / "OFICINA.bat"),
                      "--sin-navegador"], cwd=str(KING))
    for _ in range(60):
        if puerto_abierto(PUERTO):
            print("La oficina ya abrió con los cambios. Esta ventana se cierra sola.")
            return
        time.sleep(1)
    sys.exit("La oficina no abrió. Abre OFICINA.bat y mira qué dice.")


if __name__ == "__main__":
    main()
