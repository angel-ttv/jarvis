"""Prende a Jarvis y abre su pagina. Solo se ve en esta PC."""
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser

AQUI = os.path.dirname(os.path.abspath(__file__))
PUERTO = 5000


def abierto():
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", PUERTO)) == 0


def esperar():
    while not abierto():
        time.sleep(1)
    webbrowser.open(f"http://localhost:{PUERTO}")


if abierto():
    raise SystemExit(f"Ya hay un programa usando el puerto {PUERTO}. Si es "
                     f"Jarvis, abre http://localhost:{PUERTO}")
print("Prendiendo a Jarvis (tarda un poco en cargar)...")
print("Para apagarlo: cierra esta ventana.\n", flush=True)
threading.Thread(target=esperar, daemon=True).start()
entorno = dict(os.environ, JARVIS_CARPETA=os.path.join(AQUI, "cerebro"),
               JARVIS_HOST="127.0.0.1", PORT=str(PUERTO), PYTHONUTF8="1",
               PYTHONUNBUFFERED="1")
sys.exit(subprocess.run([sys.executable, os.path.join(AQUI, "arranque.py")], env=entorno,
                        cwd=os.path.join(AQUI, "mileen")).returncode)
