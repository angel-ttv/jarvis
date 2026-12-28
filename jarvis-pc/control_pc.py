"""Las manos de Jarvis en esta PC (Windows).

Jarvis entiende ordenes con reglas fijas, no con su cerebro: asi nunca hace
algo que no este en esta lista.
  - Solo obedece a quien usa la pagina EN esta PC (localhost).
  - No borra archivos, no corre comandos y no abre terminales.
  - Apagar y reiniciar piden confirmacion y se pueden cancelar.
"""
import ctypes
import difflib
import os
import re
import subprocess
import time
import unicodedata
import urllib.parse
import webbrowser

SITIOS = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "whatsapp": "https://web.whatsapp.com", "tiktok": "https://www.tiktok.com",
    "facebook": "https://www.facebook.com", "instagram": "https://www.instagram.com",
    "linkedin": "https://www.linkedin.com", "gmail": "https://mail.google.com",
    "correo": "https://mail.google.com", "drive": "https://drive.google.com",
    "github": "https://github.com", "claude": "https://claude.ai",
    "chatgpt": "https://chatgpt.com", "netflix": "https://www.netflix.com",
}
PROGRAMAS = {
    "chrome": "chrome", "google chrome": "chrome", "edge": "msedge",
    "calculadora": "calc", "bloc de notas": "notepad", "paint": "mspaint",
    "explorador": "explorer", "explorador de archivos": "explorer",
    "mis archivos": "explorer", "configuracion": "ms-settings:",
    "ajustes": "ms-settings:", "obs": "obs studio", "vscode": "visual studio code",
    "vs code": "visual studio code", "free fire": "free fire max",
    "gta": "grand theft auto v enhanced", "gta v": "grand theft auto v enhanced",
    "blood strike": "bloodstrike", "opera": "navegador opera",
}
# Esto nunca lo abre Jarvis.
PROHIBIDO = re.compile(r"desinstal|uninstall|powershell|command prompt|\bcmd\b|"
                       r"registry|regedit|git bash|git cmd|python|node\.js|"
                       r"administrative|recovery|disk cleanup|dfrgui|commandline|"
                       r"simbolo del sistema|terminal|driver|@?bios|services|"
                       r"security|firewall|configuration|management")
TECLAS = {"subir": 0xAF, "bajar": 0xAE, "silencio": 0xAD,
          "siguiente": 0xB0, "anterior": 0xB1, "pausa": 0xB3}
_pendiente = {"que": None, "hasta": 0.0}


def plano(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[¿?¡!,;]|\.(?=\s|$)", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^(oye |hey |ok )?(jarvis )?(por favor |porfa )?"
               r"((me )?(puedes|podrias) )?", "", t)
    return re.sub(r"( por favor| porfa| jarvis)+$", "", t).strip()


def es_de_esta_pc():
    """Falso si la orden viene de otro aparato o de un link publico."""
    from flask import has_request_context, request
    if not has_request_context():
        return False
    h = request.headers
    if any(k in h for k in ("X-Forwarded-For", "X-Real-Ip", "Forwarded",
                            "Cf-Connecting-Ip")):
        return False
    casa = (request.host or "").rsplit(":", 1)[0].lower()
    return request.remote_addr == "127.0.0.1" and casa in ("localhost", "127.0.0.1")


def tecla(cual, veces=1):
    for _ in range(veces):
        for soltar in (0, 2):
            ctypes.windll.user32.keybd_event(TECLAS[cual], 0, soltar, 0)
        time.sleep(0.02)


def captura():
    u = ctypes.windll.user32                      # Windows + ImprPant
    for t, f in ((0x5B, 0), (0x2C, 0), (0x2C, 2), (0x5B, 2)):
        u.keybd_event(t, 0, f, 0)


def accesos():
    """Programas y juegos del menu Inicio y del escritorio."""
    casa = os.path.expanduser("~")
    raices = [os.path.join(os.environ.get(v, ""), "Microsoft", "Windows",
                           "Start Menu", "Programs")
              for v in ("ProgramData", "APPDATA")]
    raices += [os.path.join(casa, "Desktop"),
               os.path.join(os.environ.get("PUBLIC", ""), "Desktop")]
    hay = {}
    for raiz in raices:
        for carpeta, _, archivos in os.walk(raiz):
            for a in archivos:
                nombre, ext = os.path.splitext(a)
                limpio = plano(nombre)
                if ext.lower() in (".lnk", ".url") and not PROHIBIDO.search(limpio):
                    hay.setdefault(limpio, os.path.join(carpeta, a))
    return hay


def abrir(que):
    que = re.sub(r"^(el|la|los|las|mi|un|una) ", "", que)
    que = re.sub(r"^(programa|juego|aplicacion|app|pagina)( de)? ", "", que)
    if PROHIBIDO.search(que):
        return "Eso no lo abro, señor. Por seguridad."
    if que in SITIOS:
        webbrowser.open(SITIOS[que])
        return f"Abriendo {que}, señor."
    if re.fullmatch(r"([a-z0-9-]+\.)+(com|mx|org|net|app|io|ai|dev|gob\.mx|com\.mx)", que):
        webbrowser.open("https://" + que)
        return f"Abriendo {que}, señor."
    destino = PROGRAMAS.get(que, que)
    hay = accesos()
    ruta = hay.get(destino)
    if not ruta and que in PROGRAMAS and destino not in hay and " " not in destino:
        ruta = destino                            # calc, chrome, notepad...
    if not ruta and len(destino) >= 3:
        contiene = [n for n in hay if re.search(rf"\b{re.escape(destino)}\b", n)]
        parecidos = contiene or difflib.get_close_matches(destino, hay, 1, 0.8)
        if parecidos:
            ruta = hay[min(parecidos, key=len)]
    if not ruta:
        return f"No encuentro «{que}» en esta PC, señor."
    try:
        os.startfile(ruta)
    except OSError:
        return f"No pude abrir {que}, señor."
    return f"Abriendo {que}, señor."


def buscar(que, donde):
    base = {"youtube": "https://www.youtube.com/results?search_query=",
            "google": "https://www.google.com/search?q="}[donde]
    webbrowser.open(base + urllib.parse.quote_plus(que))
    return f"Buscando «{que}» en {donde.capitalize()}, señor."


def hacer(t):
    """Hace la orden y regresa que decir; None si no era una orden."""
    if _pendiente["que"]:
        que, a_tiempo = _pendiente["que"], time.time() < _pendiente["hasta"]
        _pendiente["que"] = None
        if a_tiempo and re.fullmatch(r"(si|confirmo|dale|va)( apagala?| reiniciala?)?", t):
            subprocess.run(["shutdown", "/s" if que == "apagar" else "/r", "/t", "60"],
                           check=False)
            return f"Procedo a {que} en un minuto, señor. Si cambia de opinión, diga «cancela»."
        if a_tiempo and re.match(r"no\b|cancela", t):
            return "Como usted diga, señor. No hago nada."
    if re.fullmatch(r"cancela(r|lo)?( el)?( apagado| reinicio)?", t):
        subprocess.run(["shutdown", "/a"], check=False)
        return "Cancelado, señor."
    m = re.fullmatch(r"(apaga|apagar|reinicia|reiniciar)( la| mi)? (pc|compu|computadora)", t)
    if m:
        que = "apagar" if m.group(1).startswith("apag") else "reiniciar"
        _pendiente.update(que=que, hasta=time.time() + 30)
        return f"¿Desea {que} la PC, señor? Confirme con «sí» o «no»."
    if re.fullmatch(r"bloquea(r)?( la| mi)? (pc|compu|computadora|pantalla)", t):
        ctypes.windll.user32.LockWorkStation()
        return "PC bloqueada, señor."
    m = re.fullmatch(r"(sube|subele|baja|bajale)( mucho| poquito| un poco)?"
                     r"( al| el| a el)?( volumen)?( mucho| un poco| poquito)?", t)
    if m and ("volumen" in t or t.startswith(("subele", "bajale"))):
        veces = 15 if "mucho" in t else 3 if "poco" in t or "poquito" in t else 5
        tecla("subir" if t.startswith("sub") else "bajar", veces)
        return "Volumen arriba, señor." if t.startswith("sub") else "Volumen abajo, señor."
    if re.fullmatch(r"(silencia|mutea|quita el silencio|quita el sonido|pon el sonido)"
                    r"( la pc| la compu| el volumen| el sonido)?", t):
        tecla("silencio")
        return "Hecho, señor."
    if re.fullmatch(r"(pausa|pausale|reanuda|play|dale play|quita la pausa)"
                    r"( la musica| el video| la cancion)?", t):
        tecla("pausa")
        return "Hecho, señor."
    if re.fullmatch(r"(pon la )?(siguiente|anterior)( cancion| video)?|"
                    r"(cambia|cambiale)( la| de)? (cancion|musica)", t):
        tecla("anterior" if "anterior" in t else "siguiente")
        return "Siguiente, señor."
    if re.fullmatch(r"(toma|tomale|haz|saca)( una)? (captura|foto a la pantalla)"
                    r"( de( la)? pantalla)?", t):
        captura()
        return "Captura tomada, señor. Está en Imágenes, Capturas de pantalla."
    m = re.fullmatch(r"(?:busca|buscame|pon|ponme) (.+) en (youtube|google)", t)
    if m:
        return buscar(m.group(1), m.group(2))
    m = re.fullmatch(r"(?:abre|abreme|abrir|abras|inicia|ejecuta) (.{2,60})", t)
    if m:
        return abrir(m.group(1))
    if re.fullmatch(r"que (puedes|sabes) (hacer|controlar) (en|con|de) (la|mi|esta) "
                    r"(pc|compu|computadora)", t):
        return ("Puedo abrir programas, juegos y páginas, buscar en YouTube o Google, "
                "mover el volumen, pausar o cambiar la música, tomar captura, "
                "bloquear, apagar o reiniciar la PC, señor.")
    return None


def ordenar(texto):
    if os.name != "nt" or not texto or not es_de_esta_pc():
        return None
    try:
        return hacer(plano(texto))
    except Exception as e:                        # que nunca tumbe la pagina
        print(f"control_pc: {e!r}", flush=True)
        return "No pude hacer eso, señor."
