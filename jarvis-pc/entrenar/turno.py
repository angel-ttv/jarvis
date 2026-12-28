"""Jarvis va primero: los trabajos de fondo que usan a Qwen le ceden la PC.

Cuando Ángel le escribe a Jarvis se toca el archivo  cerebro/platicando.txt.
Los agentes y las lecciones:
  - esperan a que la plática lleve 90 segundos callada, y
  - si ya estaban a media respuesta, la cortan y la repiten después.
"""
import http.client
import json
import os
import socket
import threading
import time
import urllib.error
import urllib.parse

SENAL = os.environ.get("JARVIS_SENAL", os.path.join(
    os.path.expanduser("~"), "jarvis-335M", "cerebro", "platicando.txt"))
CALMA = float(os.environ.get("JARVIS_CALMA", "90"))


def avisar():
    """La llama Jarvis cada vez que le hablan."""
    try:
        with open(SENAL, "w") as f:
            f.write(str(time.time()))
    except OSError:
        pass


def ultima():
    try:
        return os.path.getmtime(SENAL)
    except OSError:
        return 0.0


def platicando():
    # abs: si el reloj de la PC se mueve, no se queda esperando para siempre.
    return abs(time.time() - ultima()) < CALMA


def pedir(url, cuerpo, espera=1500):
    """POST a Ollama que se corta si Ángel empieza a platicar, y luego se repite."""
    u = urllib.parse.urlsplit(url)
    datos = json.dumps(cuerpo).encode()
    while True:
        while platicando():
            time.sleep(1)
        antes = ultima()
        con = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=espera)
        caja = {}

        def llamar():
            try:
                con.request("POST", u.path, datos, {"Content-Type": "application/json"})
                r = con.getresponse()
                caja["estado"], caja["texto"] = r.status, r.read()
            except Exception as e:                    # noqa: BLE001
                caja["error"] = e

        hilo = threading.Thread(target=llamar, daemon=True)
        hilo.start()
        cortado = False
        while hilo.is_alive():
            hilo.join(0.3)
            if hilo.is_alive() and ultima() != antes and con.sock:
                cortado = True
                try:
                    con.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                hilo.join(5)
                break
        try:
            con.close()
        except OSError:
            pass
        if cortado and "texto" not in caja:
            continue
        if "error" in caja:
            raise caja["error"] if isinstance(caja["error"], OSError) else OSError(
                repr(caja["error"]))
        if caja["estado"] != 200:
            raise urllib.error.HTTPError(url, caja["estado"], caja["texto"][:200].decode(
                "utf-8", "replace"), None, None)
        return json.loads(caja["texto"])
