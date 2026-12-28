"""El encargado de la oficina: ve quién trabaja de verdad y levanta al que se cae.

    OFICINA.bat      (o  .venv\\Scripts\\python.exe -m oficina.encargado)

Reglas:
- Solo dice "trabajando" si lo ve en el proceso o en su registro. No inventa.
- KING, Jarvis y el bot de trading se quedan prendidos; si se caen, los vuelve
  a prender (cada vez espera más, para no quedarse en un ciclo de fallas).
- Qwen es uno solo: primero KING, luego las clases de Jarvis.
- Con un directo o un juego abierto, descansan los que usan mucha PC.
- El bot de trading solo se prende si su config dice MODO = "simulado".
- KRION no se prende solo: salir en vivo lo decide Ángel.
- Solo se abre en esta PC (127.0.0.1) o en los celulares de Ángel (celular.py).
"""

from __future__ import annotations

import csv
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from business.investigacion import TEMAS, Investigador
from business.modulos import Modulos
from core import modo
from oficina import celular, maestra, proyectos
from oficina.diario import SECCIONES, Diario, DiarioError

WIN = os.name == "nt"
PUERTO = int(os.environ.get("OFICINA_PUERTO", "8770"))
CASA = Path(os.environ.get("OFICINA_CASA", Path.home()))
KING = Path(os.environ.get("OFICINA_KING", Path(__file__).resolve().parent.parent))
JARVIS = CASA / "jarvis-335M"
TRADING = CASA / "Desktop" / "bot-trading-v2"
KRION = CASA / "V TUBER" / "as-bot"
EDITOR = CASA / "nivara-editor"
BUZON = EDITOR / "por_editar"
DATOS = KING / "data" / "oficina.json"
LOGS = KING / "logs"
SIN_VENTANA = 0x08000000 if WIN else 0  # CREATE_NO_WINDOW
BAJA = 0x00004000 if WIN else 0         # prioridad baja
ESPERAS = (10, 30, 120, 600, 3600)      # segundos entre intentos
CADA = float(os.environ.get("OFICINA_CADA", "10"))
VIDEO = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv"}
CLASES_POR_TURNO = 10
RECREO = 10 * 60


# ------------------------------------------------------------------ mirar la PC
def procesos():
    """[(pid, nombre, comando)] de todo lo que está corriendo."""
    if not WIN:
        lista = []
        for p in Path("/proc").iterdir():
            if p.name.isdigit():
                try:
                    cmd = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode()
                    lista.append((int(p.name), cmd.split(" ")[0].split("/")[-1], cmd))
                except OSError:
                    pass
        return lista
    ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
          "Get-CimInstance Win32_Process | Select-Object ProcessId,Name,CommandLine"
          " | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                       timeout=60, creationflags=SIN_VENTANA)
    datos = json.loads(r.stdout.decode("utf-8", "replace"))
    return [(d["ProcessId"], (d["Name"] or "").lower(), d["CommandLine"] or "") for d in datos]


def puerto_abierto(puerto):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def cola(ruta, lineas=40):
    """Últimas líneas de un registro, venga en UTF-8 o en el formato de Windows."""
    try:
        with open(ruta, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 16000))
            crudo = f.read().splitlines()[-lineas:]
    except OSError:
        return []
    salida = []
    for l in crudo:
        try:
            salida.append(l.decode("utf-8").rstrip())
        except UnicodeDecodeError:
            salida.append(l.decode("cp1252", "replace").rstrip())
    return [l for l in salida if l]


def edad(ruta):
    """Segundos desde el último cambio (infinito si no existe)."""
    try:
        return time.time() - Path(ruta).stat().st_mtime
    except OSError:
        return float("inf")


def hora(t):
    return datetime.fromtimestamp(t).strftime("%H:%M")


def leer_json(ruta, falta):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return falta


# ------------------------------------------------------------------ trabajadores
class Trabajador:
    ident = nombre = puesto = ""
    fijo = False          # se queda prendido siempre
    pausable = True
    log = None

    def __init__(self, of):
        self.of = of
        self.proc = None
        self.pids = []
        self.intentos = 0
        self.proximo = 0.0
        self.desde = 0.0
        self.arranco_yo = False

    # cada uno dice cómo se reconoce y cómo se prende
    def es_mio(self, pid, nombre, cmd):
        return False

    def falta(self):
        """Motivo por el que no se puede prender, o None."""
        return None

    def comando(self):
        raise NotImplementedError

    def ver(self):
        """(estado, qué hace). estado: trabajando, atento, descanso, prendiendo,
        caido, pausado, falta."""
        raise NotImplementedError

    def vivo(self):
        return bool(self.pids) or (self.proc is not None and self.proc.poll() is None)

    def prender(self):
        cmd, cwd, extra = self.comando()
        env = {k: v for k, v in os.environ.items() if k != "__PYVENV_LAUNCHER__"}
        env.update(PYTHONUTF8="1", PYTHONUNBUFFERED="1", **extra)
        LOGS.mkdir(parents=True, exist_ok=True)
        with open(self.log, "ab") as f:
            self.proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=f, stderr=f,
                                         stdin=subprocess.DEVNULL,
                                         creationflags=SIN_VENTANA | BAJA)
        self.desde = time.time()
        self.arranco_yo = True

    def parar(self):
        pids = set(self.pids)
        if self.proc is not None and self.proc.poll() is None:
            pids.add(self.proc.pid)
        for pid in pids:
            if WIN:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                               creationflags=SIN_VENTANA)
            else:
                try:
                    os.kill(pid, 9)
                except OSError:
                    pass
        if self.proc is not None:
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                pass
        self.pids = []

    def cuidar(self):
        """Mantiene prendido al que es fijo."""
        if self.vivo():
            if self.arranco_yo and time.time() - self.desde > 600:
                self.intentos = 0
            return
        if self.arranco_yo and self.proc is not None:
            espera = ESPERAS[min(self.intentos, len(ESPERAS) - 1)]
            self.intentos += 1
            self.proximo = time.time() + espera
            self.proc = None
            self.of.anotar(f"{self.nombre} se apagó. Lo vuelvo a prender a las "
                           f"{hora(self.proximo)}.", "mal")
            if self.intentos == 3 and self.of.diario.agregar(
                    f"{self.nombre} se cayó 3 veces seguidas. Encuentra por qué y cómo se arregla.", "ti",
                    origen=f"caida-{self.ident}", datos="\n".join(cola(self.log, 25))):
                self.of.anotar(f"Le pedí a TI que revise a {self.nombre}.")
        if time.time() < self.proximo or self.falta():
            return
        try:
            self.prender()
            self.of.anotar(f"Prendí a {self.nombre}.")
        except OSError as e:
            self.intentos += 1
            self.proximo = time.time() + ESPERAS[min(self.intentos, len(ESPERAS) - 1)]
            self.of.anotar(f"No pude prender a {self.nombre}: {e}", "mal")

    def apagado(self):
        falta = self.falta()
        if falta:
            return "falta", falta
        if self.proximo > time.time():
            return "caido", f"Se cayó. Lo prendo otra vez a las {hora(self.proximo)}."
        return "prendiendo", "Prendiendo…"


def _pitonizado(nombre):
    return nombre.startswith("py")


class King(Trabajador):
    ident, nombre, puesto, fijo = "king", "KING", "Investiga y vende", True
    log = LOGS / "autonomo.log"

    def es_mio(self, pid, nombre, cmd):
        return _pitonizado(nombre) and "core.autonomo" in cmd

    def comando(self):
        return [sys.executable, "-u", "-m", "core.autonomo"], KING, {}

    def investigando(self):
        """El tema que tiene en las manos ahorita, o None."""
        if not self.vivo():
            return None
        for l in reversed(cola(self.log, 12)):
            if "Reporte guardado" in l or "PC ocupada" in l or "autónomo" in l:
                return None
            if "[Investigar] listo" in l or re.search(r"\[Investigar\] (No sal|La nota|\S.*fall)", l):
                return "Juntando lo que encontró en el plan"
            if re.search(r"\[Investigar\] \d{4}-", l):
                notas = Investigador(None, None).notas()
                if notas:
                    clave = max(notas, key=lambda k: notas[k].get("intento", ""))
                    return next((p for c, p, _ in TEMAS if c == clave), "Investigando")
                return "Escogiendo tema"
        return None

    def ver(self):
        if not self.vivo():
            return self.apagado()
        tema = self.investigando()
        if tema:
            return "trabajando", tema
        lineas = cola(self.log, 6)
        ultima = lineas[-1] if lineas else ""
        if "PC ocupada" in ultima:
            return "descanso", "Hay un directo o un juego abierto. Sigue al rato."
        if "=== Ciclo" in ultima or (ultima.startswith("[") and edad(self.log) < 900):
            return "trabajando", "Haciendo su ronda del día"
        if edad(self.log) < 4 * 3600 + 900:
            falta = 4 * 3600 - edad(self.log)
            return "atento", ("Por empezar" if falta <= 0 or "autónomo" in ultima else
                              f"Terminó su tema. El siguiente, a las {hora(time.time() + falta)}")
        return "atento", "Prendido, sin novedades"


class Jarvis(Trabajador):
    ident, nombre, puesto, fijo = "jarvis", "Jarvis", "Tu asistente", True
    log = LOGS / "oficina_jarvis.log"
    listo_desde = None
    web = "http://localhost:5000"

    def es_mio(self, pid, nombre, cmd):
        return _pitonizado(nombre) and "jarvis-335M" in cmd and "arranque.py" in cmd

    def _py(self):
        return JARVIS / ("venv/Scripts/python.exe" if WIN else "venv/bin/python")

    def falta(self):
        if not self._py().exists():
            return "Falta instalarlo: abre 1 INSTALAR JARVIS"
        if not (JARVIS / "cerebro" / "jarvis_v0.npz").exists():
            return "No encuentro su cerebro"
        return None

    def comando(self):
        return ([str(self._py()), str(JARVIS / "arranque.py")], JARVIS / "mileen",
                {"JARVIS_CARPETA": str(JARVIS / "cerebro"), "JARVIS_HOST": "127.0.0.1", "PORT": "5000"})

    def vivo(self):
        return super().vivo() or self.of.puertos.get(5000, False)

    def ver(self):
        if not self.vivo():
            return self.apagado()
        if not self.of.puertos.get(5000):
            self.listo_desde = None
            return "prendiendo", "Cargando su cerebro…"
        self.listo_desde = self.listo_desde or time.time()
        # lo que escribe al arrancar no es trabajo: solo cuenta lo de después
        if edad(self.log) < min(45, time.time() - self.listo_desde - 20):
            return "trabajando", "Contestando"
        return "atento", "Listo para platicar contigo"


class Escuela(Trabajador):
    ident, nombre, puesto = "escuela", "Maestra", "Le da clases a Jarvis"
    log = LOGS / "oficina_clases.log"

    def es_mio(self, pid, nombre, cmd):
        return _pitonizado(nombre) and "escuela.py" in cmd

    def falta(self):
        if not self.of.jarvis.vivo() and self.of.jarvis.falta():
            return "Primero hay que instalar a Jarvis"
        if not (JARVIS / "escuela.py").exists():
            return "No encuentro escuela.py"
        if not self.of.puertos.get(11434):
            return "Ollama está apagado (ahí vive Qwen)"
        return None

    def comando(self):
        return ([str(self.of.jarvis._py()), str(JARVIS / "escuela.py"), str(CLASES_POR_TURNO)], JARVIS, {})

    def turno(self):
        """Motivo para no dar clase ahorita, o None."""
        if self.of.krion.vivo():
            return "KRION está en vivo. Las clases siguen después."
        if self.of.pesado:
            return "Hay un directo, un juego o una edición. Siguen después."
        if self.of.king.investigando():
            return "KING está usando a Qwen. Siguen cuando termine."
        if self.of.equipo.ocupado():
            return "Primero van los pendientes del diario."
        return None

    def cuidar(self):
        if self.vivo():
            if self.turno():
                self.parar()
                self.proc = None
                self.of.anotar("Pausé las clases de Jarvis: otro necesita la PC.")
            return
        if self.proc is not None:
            bien = self.proc.returncode == 0
            self.proc = None
            self.intentos = 0 if bien else self.intentos + 1
            self.proximo = time.time() + (RECREO if bien else
                                          ESPERAS[min(self.intentos + 1, len(ESPERAS) - 1)])
            self.of.anotar("Terminó una tanda de clases." if bien else
                           "Las clases se cortaron. Mira su registro.", "" if bien else "mal")
        if time.time() < self.proximo or self.falta() or self.turno():
            return
        try:
            self.prender()
            self.of.anotar(f"Empezaron {CLASES_POR_TURNO} clases para Jarvis.")
        except OSError as e:
            self.proximo = time.time() + 600
            self.of.anotar(f"No pude empezar las clases: {e}", "mal")

    def ver(self):
        if self.vivo():
            for l in reversed(cola(self.log, 12)):
                m = re.match(r"\[(\d+)/(\d+)\] (.+)", l)
                if m:
                    return "trabajando", f"Clase {m[1]} de {m[2]}: {m[3]}"
            return "trabajando", "Preparando la primera clase"
        falta = self.falta()
        if falta:
            return "falta", falta
        if self.turno():
            return "descanso", self.turno()
        if self.intentos:
            return "caido", f"La última tanda falló. Reintenta a las {hora(self.proximo)}."
        return "descanso", f"Recreo. La siguiente tanda, a las {hora(max(self.proximo, time.time()))}"


class Equipo(Trabajador):
    """Los agentes del diario. Trabajan de uno en uno porque Qwen es uno solo."""

    ident, nombre, puesto = "equipo", "Los agentes del diario", "Hacen lo que anotas"
    log = LOGS / "oficina_agentes.log"
    leido = 0

    def __init__(self, of):
        super().__init__(of)
        self.leido = self.log.stat().st_size if self.log.exists() else 0

    def es_mio(self, pid, nombre, cmd):
        return _pitonizado(nombre) and "oficina.agentes" in cmd

    def falta(self):
        return None if self.of.puertos.get(11434) else "Ollama está apagado (ahí vive Qwen)"

    def espera(self):
        if self.of.krion.vivo() or self.of.pesado:
            return "Hay un directo, un juego o una edición. Sigo después."
        if self.of.king.investigando():
            return "KING está usando a Qwen. Sigo cuando termine."
        return None

    def ocupado(self):
        return self.ident not in self.of.datos["pausados"] and (
            self.vivo() or (time.time() >= self.proximo and self.of.diario.siguiente() is not None))

    def comando(self):
        return [sys.executable, "-u", "-m", "oficina.agentes", str(self.of.diario.siguiente())], KING, {}

    def _avisos(self):
        """Pasa a la bitácora lo que los agentes van diciendo."""
        try:
            with open(self.log, "rb") as f:
                f.seek(self.leido)
                datos = f.read()
        except OSError:
            return
        fin = datos.rfind(b"\n") + 1
        self.leido += fin
        for l in datos[:fin].decode("utf-8", "replace").splitlines():
            if l.startswith("[Agente nuevo] "):
                n, s, e = (l[15:].split("|", 2) + ["", ""])[:3]
                self.of.anotar(f"Llegó {n} a {s}. Sabe: {e}", "bien")
            elif l.startswith("[Entregado] "):
                n, _, que = (l[12:].split("|", 2) + ["", ""])[:3]
                self.of.anotar(f"{n} terminó: {que}", "bien")
            elif l.startswith("[Descartado] "):
                self.of.anotar(f"Se tiró un trabajo que salió mal: {l.split(': ', 1)[-1][:140]}")
            elif l.startswith("[Falló] "):
                self.of.anotar(f"Un pendiente falló: {l[8:][:140]}", "mal")

    def cuidar(self):
        self._avisos()
        if self.vivo():
            return
        if self.proc is not None:
            bien = self.proc.returncode == 0
            self.proc = None
            self.proximo = 0.0 if bien else time.time() + 60
        self.of.diario.se_corto()  # si quedó uno a medias, regresa a la fila
        if time.time() < self.proximo or self.falta() or self.espera():
            return
        if not self.of.diario.siguiente() and not self.of.diario.proponer():
            return
        self.prender()

    def ver(self):
        if self.vivo():
            t = next((t for t in self.of.diario.lista() if t["estado"] == "haciendo"), None)
            return "trabajando", t["texto"] if t else "Tomando el siguiente pendiente"
        if self.falta():
            return "falta", self.falta()
        if self.of.diario.siguiente() and self.espera():
            return "descanso", self.espera()
        return "atento", "Agarrando el siguiente trabajo"


class Trading(Trabajador):
    ident, nombre, puesto, fijo = "trading", "Trading", "Practica con dinero falso", True
    log = LOGS / "oficina_trading.log"

    def es_mio(self, pid, nombre, cmd):
        return _pitonizado(nombre) and ("bot-trading" in cmd or
                                        re.search(r"(^|\s)\"?main\.py\"?\s*$", cmd) is not None)

    def falta(self):
        try:
            texto = (TRADING / "config.py").read_text(encoding="utf-8")
        except OSError:
            return "No encuentro la carpeta bot-trading-v2"
        if re.findall(r"^MODO\s*=\s*[\"'](\w+)[\"']", texto, re.M)[-1:] != ["simulado"]:
            return "No lo prendo: su config ya no dice dinero falso"
        return None

    def comando(self):
        python = shutil.which("py") or shutil.which("python") or sys.executable
        return [python, str(TRADING / "main.py")], TRADING, {}

    def ver(self):
        if not self.vivo():
            return self.apagado()
        cuenta = leer_json(TRADING / "estado.json", {}).get("simulado", {})
        abiertas = list(cuenta.get("posiciones", {}))
        texto = (f"Tiene {len(abiertas)} compras de práctica: " + ", ".join(
            a.replace("USDT", "") for a in abiertas[:4])) if abiertas else \
            "Vigila 15 monedas. Sin compras todavía"
        ult = cola(self.log, 3)
        if ult and "Error" in ult[-1] and edad(self.log) < 120:
            return "caido", "Prendido, pero le está fallando la conexión"
        return "trabajando", texto


class Krion(Trabajador):
    ident, nombre, puesto, pausable = "krion", "KRION", "Tu VTuber en TikTok", False
    log = KRION / "registro.txt"
    web = "http://localhost:3000/panel.html"

    def vivo(self):
        return self.of.puertos.get(3000, False)

    def cuidar(self):
        pass

    def ver(self):
        if self.vivo():
            return ("trabajando", "En la puerta del club, atendiendo el live") if edad(self.log) < 180 \
                else ("atento", "Prendido, sin nadie en la fila")
        return "descanso", "Duerme. Tú lo prendes con INICIAR.bat cuando hagas live"


class Editor(Trabajador):
    ident, nombre, puesto = "editor", "Editor", "Edita tus gameplays"
    log = LOGS / "oficina_editor.log"

    def __init__(self, of):
        super().__init__(of)
        self.tamanos = {}
        self.video = None

    def es_mio(self, pid, nombre, cmd):
        return _pitonizado(nombre) and "editor_video.py" in cmd

    def falta(self):
        return None if (EDITOR / "editor_video.py").exists() else "No encuentro nivara-editor"

    def en_fila(self):
        fallas = self.of.datos.setdefault("fallas_editor", {})
        if not BUZON.is_dir():
            return []
        return [v for v in sorted(BUZON.iterdir())
                if v.suffix.lower() in VIDEO and fallas.get(v.name, 0) < 2
                and not (BUZON / f"{v.stem}_editado" / "tiktok" / "clips.json").exists()]

    def comando(self):
        python = shutil.which("python") or shutil.which("py") or sys.executable
        return ([python, "-u", str(EDITOR / "editor_video.py"), str(self.video), "--modo", "gameplay",
                 "--stickers", str(EDITOR / "stickers"), "--sonidos", str(EDITOR / "sonidos")], EDITOR, {})

    def cuidar(self):
        if self.vivo():
            return
        if self.proc is not None:
            if self.proc.returncode == 0:
                self.of.anotar(f"El Editor terminó {self.video.name}.", "bien")
            else:
                f = self.of.datos.setdefault("fallas_editor", {})
                f[self.video.name] = f.get(self.video.name, 0) + 1
                self.of.guardar()
                self.of.anotar(f"Al Editor le falló {self.video.name}.", "mal")
            self.proc = None
        if self.falta() or self.of.pesado or self.of.krion.vivo():
            return
        try:
            BUZON.mkdir(exist_ok=True)
        except OSError:
            return
        for v in self.en_fila():
            tam = v.stat().st_size
            if self.tamanos.get(v.name) != tam:  # todavía se está copiando
                self.tamanos[v.name] = tam
                continue
            self.video = v
            self.prender()
            self.of.anotar(f"El Editor empezó {v.name}.")
            return

    def ver(self):
        if self.falta():
            return "falta", self.falta()
        fila = len(self.en_fila())
        if self.vivo():
            ult = [l for l in cola(self.log, 8) if l.startswith("[")]
            paso = re.sub(r"^\[[\d:]+\]\s*", "", ult[-1])[:90] if ult else "Abriendo el video"
            return "trabajando", (f"{self.video.name}: {paso}" if self.video else paso)
        if fila and (self.of.pesado or self.of.krion.vivo()):
            return "descanso", f"{fila} en la fila. Empieza cuando acabe el directo o el juego"
        if fila:
            return "atento", f"{fila} en la fila. Ya casi empieza"
        return "atento", "Sin videos. Ponle uno en su carpeta por_editar"


class Nube(Trabajador):
    ident, nombre, puesto, pausable = "tono", "Toño y Brayan", "Un capítulo diario", False

    def cuidar(self):
        pass

    def ver(self):
        return "nube", "Claude lo hace en la nube a las 6:00 am. Desde aquí no lo puedo ver"


class Medidor:
    """Tokens de hoy, sumados de los registros que el programa deja en la PC.
    Lee solo lo nuevo de cada archivo. No lee ni guarda lo que se platicó."""

    def __init__(self, carpeta, sacar):
        self.carpeta, self.sacar = carpeta, sacar
        self.dia, self.pos, self.cuenta, self.ultimo, self.cuota = None, {}, {}, 0.0, None

    def leer(self):
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        if self.dia != hoy:
            self.dia, self.pos, self.cuenta = hoy, {}, {}
        if not self.carpeta.is_dir():
            return
        for f in self.carpeta.rglob("*.jsonl"):
            try:
                st = f.stat()
                self.ultimo = max(self.ultimo, st.st_mtime)
                if st.st_mtime < hoy or st.st_size <= self.pos.get(f, 0):
                    continue
                with open(f, "rb") as h:
                    h.seek(self.pos.get(f, 0))
                    datos = h.read()
            except OSError:
                continue
            fin = datos.rfind(b"\n") + 1  # la última línea puede ir a medias
            self.pos[f] = self.pos.get(f, 0) + fin
            for linea in datos[:fin].splitlines():
                try:
                    d = json.loads(linea)
                    cuando = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
                    if cuando >= hoy:
                        self.sacar(self, f, d)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue

    def total(self):
        return sum(self.cuenta.values())


def tokens_claude(m, archivo, d):
    msg = d.get("message") or {}
    u = msg.get("usage")
    if u:  # la misma respuesta viene en varias líneas: se cuenta una vez
        m.cuenta[msg.get("id") or d.get("uuid")] = sum(
            int(u.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens"))


def tokens_codex(m, archivo, d):
    p = d.get("payload") or {}
    if p.get("type") != "token_count":
        return
    u = (p.get("info") or {}).get("last_token_usage")
    if u:
        m.cuenta[(archivo, d["timestamp"])] = (int(u.get("input_tokens") or 0)
                                               - int(u.get("cached_input_tokens") or 0)
                                               + int(u.get("output_tokens") or 0))
    # Codex sí anota cuánto llevas de tu límite; Claude Code no.
    usos = [v for v in (p.get("rate_limits") or {}).values()
            if isinstance(v, dict) and v.get("used_percent") is not None]
    if usos:
        m.cuota = max(float(v["used_percent"]) for v in usos)


class Programador(Trabajador):
    pausable = False
    programa = ""

    def cuidar(self):
        pass

    def es_mio(self, pid, nombre, cmd):
        return nombre in (self.programa, self.programa + ".exe") or (
            nombre.startswith("node") and self.paquete in cmd)

    def ver(self):
        m = self.medidor
        m.leer()
        if not m.ultimo:
            return "descanso", "No tiene sesiones en esta PC"
        n = m.total()
        cuanto = f"{n / 1e6:.1f} M" if n >= 1e6 else f"{n / 1e3:.0f} mil" if n >= 1000 else str(n)
        texto = f"{cuanto} tokens hoy" if n else "Sin tokens hoy"
        if m.cuota is not None:
            texto += f". Lleva {m.cuota:.0f}% de su límite"
        hace = time.time() - m.ultimo
        if hace < 120:
            return "trabajando", texto
        if self.pids:
            return "atento", f"{texto}. Abierto, espera que le pidas algo"
        return "descanso", f"{texto}. Última vez: " + datetime.fromtimestamp(m.ultimo).strftime(
            "%H:%M" if hace < 72000 else "%d/%m")


class ClaudeCode(Programador):
    ident, nombre, puesto, programa, paquete = ("claude", "Claude Code", "Programa contigo", "claude",
                                                "claude-code")

    def __init__(self, of):
        super().__init__(of)
        self.medidor = Medidor(CASA / ".claude" / "projects", tokens_claude)


class Codex(Programador):
    ident, nombre, puesto, programa, paquete = "codex", "Codex", "Programa contigo", "codex", "codex"

    def __init__(self, of):
        super().__init__(of)
        self.medidor = Medidor(CASA / ".codex" / "sessions", tokens_codex)


# ------------------------------------------------------------------ la oficina
class Oficina:
    def __init__(self):
        self.datos = leer_json(DATOS, {})
        self.datos.setdefault("pausados", [])
        self.eventos = deque(maxlen=60)
        self.puertos = {}
        self.pesado = None
        self.candado = threading.RLock()
        self.foto = {}
        self.fin = threading.Event()
        self.cerrando = False
        self.ya = threading.Event()
        self.ollama_intento = 0.0
        self.king, self.jarvis = King(self), Jarvis(self)
        self.krion = Krion(self)
        self.diario = Diario()
        proyectos.preparar()
        self.equipo = Equipo(self)
        self.gente = [self.king, self.jarvis, self.equipo, Escuela(self), Trading(self),
                      self.krion, Editor(self), Nube(self), ClaudeCode(self), Codex(self)]

    def guardar(self):
        DATOS.parent.mkdir(parents=True, exist_ok=True)
        tmp = DATOS.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.datos, ensure_ascii=False), encoding="utf-8")
        tmp.replace(DATOS)

    def anotar(self, texto, tipo=""):
        self.eventos.appendleft({"hora": datetime.now().strftime("%H:%M"), "texto": texto, "tipo": tipo})

    def quien(self, ident):
        return next((t for t in self.gente if t.ident == ident), None)

    def _ollama(self):
        if self.puertos[11434] or time.time() < self.ollama_intento:
            return
        self.ollama_intento = time.time() + 300
        exe = shutil.which("ollama") or os.path.join(
            os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")
        if os.path.exists(exe):
            subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, creationflags=SIN_VENTANA | BAJA)
            self.anotar("Prendí Ollama (ahí vive Qwen).")

    def ronda(self):
        lista = procesos()
        with self.candado:
            if self.cerrando:  # que no vuelva a prender a los que está apagando
                return
            self.puertos = {p: puerto_abierto(p) for p in (3000, 5000, 11434)}
            nombres = {n for _, n, _ in lista}
            self.pesado = next((p for p in modo.PROGRAMAS_PESADOS if p in nombres), None)
            for t in self.gente:
                t.pids = [pid for pid, n, c in lista if t.es_mio(pid, n, c)]
            self._ollama()
            for t in self.gente:
                if t.ident in self.datos["pausados"]:
                    continue
                try:
                    t.cuidar()
                except Exception as e:  # noqa: BLE001 - uno no tumba a los demás
                    self.anotar(f"Problema con {t.nombre}: {type(e).__name__}: {e}", "mal")
            self.foto = self._foto()

    def _foto(self):
        gente = []
        for t in self.gente:
            if t.ident in self.datos["pausados"]:
                estado, que = "pausado", "Lo pausaste tú"
            else:
                try:
                    estado, que = t.ver()
                except Exception as e:  # noqa: BLE001
                    estado, que = "caido", f"No pude ver su estado: {type(e).__name__}"
            gente.append({"id": t.ident, "nombre": t.nombre, "puesto": t.puesto, "estado": estado,
                          "que": que, "pausable": t.pausable, "web": getattr(t, "web", None),
                          "carpeta": t.ident in CARPETAS})
        return {"secciones": self.secciones(gente), "proyectos": self.proyectos(gente), "diario": self.diario.lista(),
                "gente": gente, "eventos": list(self.eventos)[:30], "numeros": self.numeros(),
                "tuyos": self.tuyos(), "hora": time.time()}

    def secciones(self, gente):
        """Quién se sienta en cada cuarto y qué está haciendo de verdad."""
        g = {x["id"]: x for x in gente}

        def de(ident, **otro):
            return {**{k: g[ident][k] for k in ("id", "nombre", "puesto", "estado", "que")},
                    "proceso": ident, **otro}

        king, equipo = g["king"], g["equipo"]
        planeando = king["estado"] == "trabajando" and king["que"].startswith("Juntando")
        vende = not modo.investigando()

        def de_king(ident, nombre, puesto, activo, espera):
            estado = king["estado"] if activo else ("atento" if vende and king["estado"] in
                                                    ("trabajando", "atento") else "descanso")
            return {"id": ident, "nombre": nombre, "puesto": puesto, "estado": estado,
                    "que": king["que"] if activo else espera, "proceso": "king"}

        dia = modo.vende_desde()
        hasta = f"Empieza el {dia.day}/{dia.month}, cuando KING vende" if dia and not vende else \
            "Entra cuando KING hace su plan del día"
        fijos = {
            "king": [de("king"),
                     de_king("k-inv", "Investigador", "Busca y lee", not planeando, hasta),
                     de_king("k-est", "Estratega", "Arma el plan", planeando,
                             "Espera las notas del Investigador" if not vende else hasta),
                     de_king("k-des", "Desarrollador", "Qué hay que construir", False, hasta),
                     de_king("k-fin", "Finanzas", "Revisa los números", False, hasta)],
            "jarvis": [de("jarvis"), de("king", id="j-king"), de("krion", nombre="AS-BOT (KRION)"),
                       {"id": "edith", "nombre": "Edith", "puesto": "WhatsApp del taller", "estado": "nube",
                        "que": "Vive en la nube. Desde esta PC no la puedo ver", "proceso": None},
                       de("escuela")],
            "marketing": [de("editor"), de("tono")],
            "programadores": [de("claude"), de("codex")],
            "finanzas": [de("trading")],
        }
        haciendo = {t["agente"]: t for t in self.diario.lista() if t["estado"] == "haciendo"}
        salida = []
        for clave, (nombre, que_hace, _) in SECCIONES.items():
            lista = fijos.get(clave, [])
            for a in self.diario.agentes(clave):
                t = haciendo.get(a["id"])
                if t and equipo["estado"] == "trabajando":
                    estado, que = "trabajando", f"{t['paso'] or 'Empezando'}: {t['texto']}"
                elif equipo["estado"] in ("pausado", "falta"):
                    estado, que = "pausado", equipo["que"]
                else:
                    estado = "atento"
                    que = f"Lleva {a['hechas']} entregas" if a["hechas"] else "Libre. Anota algo para su sección"
                lista.append({"id": f"a{a['id']}", "nombre": a["nombre"], "puesto": a["especialidad"],
                              "estado": estado, "que": que, "proceso": "equipo", "nuevo": bool(a["solo"])})
            salida.append({"id": clave, "nombre": nombre, "que_hace": que_hace, "gente": lista})
        return salida

    def proyectos(self, gente):
        """Los pisos de arriba: un cuarto por proyecto con su equipo de cuatro."""
        equipo = next(x for x in gente if x["id"] == "equipo")
        tareas = self.diario.lista()
        haciendo = {t["agente"]: t for t in tareas if t["estado"] == "haciendo"}
        todos, salida = self.diario.agentes(proyecto="*"), []
        for p in proyectos.LISTA:
            lista = []
            for a in todos:
                if a["proyecto"] != p.clave:
                    continue
                t = haciendo.get(a["id"])
                if t and equipo["estado"] == "trabajando":
                    estado, que = "trabajando", f"{t['paso'] or 'Empezando'}: {t['texto']}"
                elif equipo["estado"] in ("pausado", "falta"):
                    estado, que = "pausado", equipo["que"]
                else:
                    estado, que = "atento", f"Lleva {a['hechas']} entregas" if a["hechas"] else "Espera su turno: Qwen piensa con uno a la vez"
                lista.append({"id": f"a{a['id']}", "nombre": a["nombre"], "puesto": SECCIONES[a["seccion"]][0],
                              "estado": estado, "que": que, "proceso": "equipo", "seccion": a["seccion"]})
            salida.append({"id": p.clave, "nombre": p.nombre, "que_hace": p.que, "piso": p.piso,
                           "avance": p.estado, "gente": lista, "papeles": proyectos.papeles(p.clave)})
        return salida

    def del_diario(self, que, n, texto="", seccion=None, proyecto=None):
        """Órdenes del diario. Lanza DiarioError con un mensaje para Ángel."""
        if que == "agregar":
            self.diario.agregar(texto, seccion, proyecto=proyecto)
            self.anotar(f"Anotaste: {' '.join(texto.split())[:80]}")
        elif que == "aprobar":
            self.diario.aprobar(n)
        elif que == "repetir":
            self.diario.repetir(n, texto)
        elif que == "borrar":
            self.diario.borrar(n)
        else:
            raise DiarioError("No conozco esa orden.")
        with self.candado:
            self.foto = self._foto()
        self.ya.set()

    def numeros(self):
        inv = Investigador(None, None)
        try:
            texto = (JARVIS / "cerebro" / "lecciones" / "agentes.txt").read_text(encoding="utf-8")
            lecciones = texto.count("Tú: ")
        except OSError:
            lecciones = 0
        cuenta = leer_json(TRADING / "estado.json", {}).get("simulado", {})
        cerradas = 0
        try:
            with open(TRADING / "historial_simulado.csv", encoding="utf-8-sig") as f:
                cerradas = sum(1 for _ in csv.DictReader(f))
        except OSError:
            pass
        m = Modulos()
        filas = m.tiendas.listar()
        dia = modo.vende_desde()
        t = next((t for t in self.diario.lista() if t["estado"] == "haciendo"), None)
        p = proyectos.PROYECTOS.get(t["proyecto"]) if t else None
        ahorita = t and {"quien": t["quien"], "paso": t["paso"], "donde": p.nombre if p else "Áreas",
                         "piso": p.piso if p else 1, "id": p.clave if p else t["seccion"]}
        return {"hoy": self.diario.hoy(), "ahorita": ahorita if self.equipo.vivo() else None,
                "temas": len(inv.buenas()), "temas_total": len(TEMAS), "lecciones": lecciones,
                "compras": len(cuenta.get("posiciones", {})) + cerradas,
                "tiendas": len(filas), "cobrado": str(m.tiendas.cobrado()),
                "vende": dia.isoformat() if dia and modo.investigando() else None}

    def tuyos(self):
        """Lo que solo Ángel puede hacer."""
        m = Modulos()
        lista = []
        if not m.tiendas.listar():
            lista.append("Anotar la primera tienda en negocios.bat")
        for f in m.listar():
            if f["estado"] == "prendido":
                lista += m.pendientes(f["clave"])
        listos = sum(t["estado"] == "revisar" for t in self.diario.lista())
        if listos:
            lista.insert(0, f"Revisar {listos} entrega{'s' if listos > 1 else ''} del diario")
        lista += [f"{t.nombre}: {t.falta()}" for t in self.gente
                  if t.ident not in self.datos["pausados"] and t.falta()]
        return lista[:8]

    def accion(self, que, ident):
        with self.candado:
            t = self.quien(ident)
            if que == "pausar" and t and t.pausable:
                if ident not in self.datos["pausados"]:
                    self.datos["pausados"].append(ident)
                    self.guardar()
                t.parar()
                t.proc = None
                self.anotar(f"Pausaste a {t.nombre}.")
                if t is self.equipo:
                    self.diario.se_corto()
            elif que == "seguir" and t and t.pausable:
                self.datos["pausados"] = [i for i in self.datos["pausados"] if i != ident]
                self.guardar()
                t.intentos, t.proximo = 0, 0.0
                self.anotar(f"{t.nombre} regresa a trabajar.")
            elif que == "sobre":
                from oficina.agentes import SOBRE

                ruta = KING / "data" / "SOBRE_NIVARA.md"
                if not ruta.exists():
                    ruta.write_text(SOBRE, encoding="utf-8")
                if WIN:
                    subprocess.Popen(["notepad", str(ruta)])
            elif que == "carpeta" and ident in CARPETAS:
                ruta = CARPETAS[ident]
                ruta.mkdir(parents=True, exist_ok=True)
                if WIN:
                    os.startfile(ruta)  # noqa: S606 - rutas fijas de esta lista
            elif que == "cerrar":
                self.cerrando = True
                for x in self.gente:
                    if x.pausable:
                        x.parar()
                threading.Timer(1, self.fin.set).start()
            else:
                return False
            self.foto = self._foto()
        self.ya.set()
        return True

    def registro(self, ident):
        t = self.quien(ident)
        return cola(t.log, 25) if t and t.log else []

    def trabajar(self):
        if WIN:
            import ctypes
            # que Windows no se duerma mientras la oficina está abierta (la pantalla sí se puede apagar)
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        while not self.fin.is_set():
            try:
                self.ronda()
            except Exception as e:  # noqa: BLE001 - el encargado nunca se cae
                self.anotar(f"No pude dar la ronda: {type(e).__name__}: {e}", "mal")
            self.ya.wait(CADA)
            self.ya.clear()


CARPETAS = {"king": KING / "data" / "investigacion", "editor": BUZON,
            "escuela": JARVIS / "cerebro" / "lecciones", "trading": TRADING,
            "equipo": KING / "data" / "trabajos"}


# ------------------------------------------------------------------ la página
def servidor(of, puerto=PUERTO):
    clave = secrets.token_urlsafe(24)
    aqui = Path(__file__).parent

    def pagina(nombre):
        return (aqui / nombre).read_text(encoding="utf-8").replace("__CLAVE__", clave).replace(
            "__PISOS__", json.dumps({n: [p.clave for p in proyectos.LISTA if p.piso == n] for n in (2, 3)})
        ).encode("utf-8")

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _de_aqui(self):
            return self.headers.get("Host", "") in (f"127.0.0.1:{puerto}", f"localhost:{puerto}")

        def _pasa(self):
            """Deja pasar a esta PC, o a un celular de Ángel que ya puso la clave."""
            self.path = self.path.partition("?")[0]
            if self._de_aqui() and "Tailscale-User-Login" not in self.headers:
                return True
            quien = celular.usuario(self.headers)
            if not quien:
                self._dar(403, {"error": "La oficina es privada."})
            elif self.path == "/entrar" and self.command == "GET":
                self._a_la_oficina()  # recargó la página de la contraseña
            elif self.path == "/entrar":  # aunque ya haya entrado antes
                from urllib.parse import parse_qs

                largo = min(int(self.headers.get("Content-Length") or 0), 1000)
                d = parse_qs(self.rfile.read(largo).decode("utf-8", "replace"))
                if celular.con_llave(self.headers):
                    self._a_la_oficina()
                    return False
                bien, mensaje = celular.entrar(quien, (d.get("clave") or [""])[0])
                if bien:
                    of.anotar("Entraste desde el celular.")
                    # Lax: con Strict no llega al abrir el link desde otra app
                    self._a_la_oficina(f"{celular.GALLETA}={celular.llave()}; Path=/; Max-Age=7776000; "
                                       "Secure; HttpOnly; SameSite=Lax")
                else:
                    self._dar(401, celular.pagina_entrar(mensaje).encode("utf-8"), "text/html; charset=utf-8")
            elif celular.con_llave(self.headers) or (self.command, self.path) == ("GET", "/manifest.json"):
                return True
            elif self.command == "GET" and self.path == "/":
                self._dar(200, celular.pagina_entrar().encode("utf-8"), "text/html; charset=utf-8")
            else:
                self._dar(401, {"error": "Falta la contraseña."})
            return False

        def _a_la_oficina(self, galleta=None):
            self.send_response(303)
            self.send_header("Location", "/")
            if galleta:
                self.send_header("Set-Cookie", galleta)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _dar(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
            if not isinstance(cuerpo, bytes):
                cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_GET(self):
            if not self._pasa():
                return
            if self.path == "/manifest.json":
                return self._dar(200, celular.MANIFIESTO)
            if self.path == "/celular" and self._de_aqui():
                return self._dar(200, celular.pagina_celular().encode("utf-8"), "text/html; charset=utf-8")
            if self.path == "/deepseek":
                return self._dar(200, maestra.pagina(JARVIS / "cerebro", clave).encode("utf-8"),
                                 "text/html; charset=utf-8")
            if self.path == "/qrcode.js":
                return self._dar(200, (aqui / "qrcode.js").read_bytes(), "text/javascript; charset=utf-8")
            if self.path in ("/", "/simple"):
                return self._dar(200, pagina("edificio.html" if self.path == "/" else "oficina.html"),
                                 "text/html; charset=utf-8")
            if self.path == "/three.module.min.js":
                return self._dar(200, (aqui / "three.module.min.js").read_bytes(), "text/javascript")
            if re.fullmatch(r"/trabajo/\d{1,9}", self.path):
                return self._dar(200, {"texto": of.diario.entrega(self.path.rsplit("/", 1)[1])})
            m = re.fullmatch(r"/(libreta|ficha)/([a-z]{2,20})", self.path)
            if m:
                return self._dar(200, {"texto": getattr(proyectos, m[1])(m[2])}
                                 if m[2] in proyectos.PROYECTOS else {"texto": ""})
            m = re.fullmatch(r"/papel/([a-z]{2,20})/([^/]{1,200})", self.path)
            if m:
                from urllib.parse import unquote

                return self._dar(200, {"texto": proyectos.papel(m[1], unquote(m[2]))})
            if self.path == "/api":
                return self._dar(200, of.foto)
            if self.path.startswith("/registro/"):
                return self._dar(200, {"lineas": of.registro(self.path.rsplit("/", 1)[1])})
            self._dar(404, {"error": "no existe"})

        def do_POST(self):
            # la clave solo la tiene esta página: otra web no puede mandar órdenes
            if not self._pasa():
                return
            if not secrets.compare_digest(self.headers.get("X-Oficina", ""), clave):
                return self._dar(403, {"error": "no autorizado"})
            que, _, ident = self.path.strip("/").partition("/")
            if que in celular.NO_DESDE_CEL and not self._de_aqui():
                return self._dar(403, {"ok": False, "error": "Eso solo se puede en la PC."})
            if que == "diario":
                orden, _, n = ident.partition("/")
                try:
                    largo = min(int(self.headers.get("Content-Length") or 0), 10000)
                    d = json.loads(self.rfile.read(largo) or b"{}")
                    of.del_diario(orden, int(n or 0), str(d.get("texto") or ""), d.get("seccion") or None,
                                  d.get("proyecto") or None)
                except DiarioError as e:
                    return self._dar(400, {"ok": False, "error": str(e)})
                except (ValueError, AttributeError):
                    return self._dar(400, {"ok": False, "error": "No entendí la orden."})
                return self._dar(200, {"ok": True})
            if que == "deepseek":  # la clave se guarda en la PC y no se anota en ningún lado
                try:
                    largo = min(int(self.headers.get("Content-Length") or 0), 2000)
                    bien, mensaje = maestra.guardar(JARVIS / "cerebro",
                                                    json.loads(self.rfile.read(largo) or b"{}").get("texto"))
                except (ValueError, AttributeError, OSError):
                    bien, mensaje = False, "No se pudo guardar. Inténtalo otra vez."
                return self._dar(200 if bien else 400, {"ok": bien, "mensaje": mensaje})
            if que == "nota":
                try:
                    largo = min(int(self.headers.get("Content-Length") or 0), 10000)
                    proyectos.anotar(ident, "Ángel: " + str(json.loads(self.rfile.read(largo) or b"{}")["texto"]))
                except (ValueError, KeyError, TypeError):
                    return self._dar(400, {"ok": False, "error": "Escribe la nota primero."})
                return self._dar(200, {"ok": True})
            ok = of.accion(que, ident)
            self._dar(200 if ok else 400, {"ok": ok})

    class S(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = not WIN

    return S(("127.0.0.1", puerto), H)


def main():
    url = f"http://localhost:{PUERTO}"
    if puerto_abierto(PUERTO):
        print("La oficina ya está abierta:", url)
        webbrowser.open(url)
        return
    of = Oficina()
    of.anotar("Se abrió la oficina.")
    s = servidor(of)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    print(f"Oficina abierta en {url}\nDeja esta ventana abierta (la puedes minimizar).")
    if "--sin-navegador" not in sys.argv:
        webbrowser.open(url)
    try:
        of.trabajar()
    except KeyboardInterrupt:
        pass
    s.shutdown()


if __name__ == "__main__":
    main()
