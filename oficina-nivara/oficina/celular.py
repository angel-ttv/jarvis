"""La oficina en el celular, desde cualquier lugar.

    OFICINA EN MI CELULAR.bat   (o  -m oficina.celular)

La oficina sigue escuchando solo en esta PC. El celular entra por Tailscale
(«tailscale serve»), que solo deja pasar a TUS aparatos y pone tu usuario en
cada petición; sin ese dato no se entra. Además pide contraseña una vez.
Nada queda abierto a internet.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from config.settings import settings

GALLETA = "oficina_llave"
PUERTO_TS = 8443  # el 443 es de Jarvis
NO_DESDE_CEL = {"cerrar", "carpeta", "sobre"}  # solo tienen sentido en la PC
_malos = {}


def ruta_clave():
    return settings.DATA_DIR / "oficina_clave.txt"


def clave():
    try:
        c = ruta_clave().read_text(encoding="utf-8").strip()
        if c:
            return c
    except OSError:
        pass
    c = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10))
    ruta_clave().parent.mkdir(parents=True, exist_ok=True)
    ruta_clave().write_text(c, encoding="utf-8")
    return c


def llave():
    return hmac.new(clave().encode(), b"oficina-celular", hashlib.sha256).hexdigest()


def usuario(h):
    """El usuario de Tailscale, si la petición viene de uno de sus aparatos."""
    casa = h.get("Host", "").rsplit(":", 1)[0].lower()
    return h.get("Tailscale-User-Login", "").strip() if casa.endswith(".ts.net") else ""


def con_llave(h):
    m = re.search(rf"(?:^|;\s*){GALLETA}=([0-9a-f]+)", h.get("Cookie", ""))
    return bool(m) and hmac.compare_digest(m[1], llave())


def entrar(quien, intento):
    """(bien, mensaje). Cinco fallas y espera 10 minutos."""
    ahora = time.time()
    malos = _malos[quien] = [t for t in _malos.get(quien, []) if ahora - t < 600]
    if len(malos) >= 5:
        return False, "Demasiados intentos. Espera 10 minutos."
    if hmac.compare_digest(intento.strip().lower().encode(), clave().encode()):
        _malos.pop(quien, None)
        return True, ""
    malos.append(ahora)
    return False, "Esa no es la contraseña."


ESTILO = """<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#141a38"><link rel="manifest" href="/manifest.json" crossorigin="use-credentials">
<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#141a38;
color:#eef1ff;font:17px/1.45 "Segoe UI",system-ui,sans-serif;padding:24px}main{width:min(460px,100%)}h1{margin:0 0 6px;
font:600 28px/1.15 Bahnschrift,"Segoe UI",sans-serif}p,ol{margin:0 0 14px;color:#c3cbee}ol{padding-left:22px}
input,button{width:100%;font:inherit;padding:14px;border-radius:9px;border:1px solid #3a4682;background:#0e1330;color:inherit;margin-bottom:10px}
button{background:#ffce73;border-color:#ffce73;color:#2b1d02;font-weight:600;cursor:pointer}.mal{color:#ff8585;font-weight:600}
#qr{background:#fff;padding:14px;border-radius:12px;width:min(300px,100%);margin:6px 0 16px}#qr svg{display:block;width:100%;height:auto}
code{font:600 19px Consolas,monospace;color:#ffce73;overflow-wrap:anywhere;user-select:all}a{color:#5ccbff}</style>"""


def pagina_entrar(mensaje=""):
    return f"""<!DOCTYPE html><html lang="es"><head><title>Oficina Nivara</title>{ESTILO}</head><body><main>
<h1>Oficina Nivara</h1><p>Pon la contraseña que sale en tu PC. Solo se pide una vez en este celular.</p>
{f'<p class="mal" role="alert">{mensaje}</p>' if mensaje else ''}
<form method="post" action="/entrar"><input name="clave" type="password" autocomplete="current-password"
autocapitalize="none" aria-label="Contraseña" placeholder="Contraseña" autofocus><button>Entrar</button></form></main></body></html>"""


MANIFIESTO = {"name": "Oficina Nivara", "short_name": "Oficina", "start_url": "/", "display": "standalone",
              "background_color": "#141a38", "theme_color": "#141a38"}


# --------------------------------------------------------------- Tailscale
def programa():
    for p in (shutil.which("tailscale"),
              os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe")):
        if p and os.path.exists(p):
            return p
    return None


def _correr(*args, espera=25):
    """(código, salida). Si se queda esperando, regresa lo que alcanzó a decir."""
    try:
        r = subprocess.run([programa(), *args], capture_output=True, timeout=espera,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        return -1, ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")


def estado():
    """{"link", "falta", "abrir"}: el link si ya sirve, o qué hace falta."""
    if not programa():
        return {"falta": "Falta instalar Tailscale en esta PC.", "abrir": "https://tailscale.com/download/windows"}
    try:
        d = json.loads(_correr("status", "--json")[1])
    except ValueError:
        return {"falta": "Tailscale no contesta. Ábrelo desde el menú Inicio y vuelve a intentar.", "abrir": None}
    if d.get("BackendState") == "NeedsLogin":
        return {"falta": "Falta entrar a tu cuenta de Tailscale en esta PC.", "abrir": d.get("AuthURL") or None}
    if d.get("BackendState") != "Running":
        return {"falta": "Tailscale está apagado. Ábrelo desde el menú Inicio y dale Connect.", "abrir": None}
    nombre = ((d.get("Self") or {}).get("DNSName") or "").rstrip(".")
    if not nombre:
        return {"falta": "Tailscale no le ha puesto nombre a esta PC (hay que prender MagicDNS).",
                "abrir": "https://login.tailscale.com/admin/dns"}
    if f":{PUERTO_TS}" not in _correr("serve", "status")[1]:
        return {"falta": "Falta prender el link. Abre OFICINA EN MI CELULAR.", "abrir": None}
    return {"link": f"https://{nombre}:{PUERTO_TS}/", "falta": None, "abrir": None,
            "celulares": sum(p.get("OS") in ("android", "iOS") for p in (d.get("Peer") or {}).values())}


def prender(puerto):
    e = estado()
    if e.get("link") or "prender el link" not in (e["falta"] or ""):
        return e
    _, salida = _correr("serve", "--bg", f"--https={PUERTO_TS}", f"http://127.0.0.1:{puerto}")
    e = estado()
    if not e.get("link"):
        m = re.search(r"https://login\.tailscale\.com/\S+", salida)
        e = {"falta": "Hay que darle permiso una vez: abre este link, dale Enable y vuelve a intentar." if m else
             f"Tailscale no pudo prender el link: {salida.strip()[-300:]}", "abrir": m[0] if m else None}
    return e


def pagina_celular():
    from html import escape

    e = estado()
    if e.get("link"):
        cuerpo = f"""<h1>Tu oficina en el celular</h1><div id="qr"></div>
<ol><li>En el celular abre la app <b>Tailscale</b> con la misma cuenta de esta PC y préndela.</li>
<li>Escanea el código con la cámara, o escribe este link:<br><code>{escape(e['link'])}</code></li>
<li>Pon esta contraseña: <code>{escape(clave())}</code></li></ol>
{'' if e['celulares'] else '<p class="mal">Todavía no veo ningún celular en tu cuenta de Tailscale. Instala la app en el celular y entra con la misma cuenta.</p>'}
<p>La PC tiene que estar prendida y con la oficina abierta.</p><p><a href="/">Ir a la oficina</a></p>
<script src="/qrcode.js"></script><script>const q=qrcode(0,"M");q.addData({json.dumps(e['link'])});q.make();
document.getElementById("qr").innerHTML=q.createSvgTag({{cellSize:4,margin:0,scalable:true}})</script>"""
    else:
        cuerpo = f"""<h1>Falta un paso</h1><p class="mal">{escape(e['falta'])}</p>
{f'<p><a href="{escape(e["abrir"])}" target="_blank" rel="noopener">{escape(e["abrir"])}</a></p>' if e['abrir'] else ''}
<p>Cuando quede, abre otra vez <b>OFICINA EN MI CELULAR</b>.</p>"""
    return f'<!DOCTYPE html><html lang="es"><head><title>Oficina en el celular</title>{ESTILO}</head><body><main>{cuerpo}</main></body></html>'


def main():
    from oficina.encargado import KING, PUERTO, puerto_abierto

    if not puerto_abierto(PUERTO):
        print("Abriendo la oficina...")
        if os.name == "nt":
            subprocess.Popen(["cmd", "/c", "start", "Oficina Nivara", "/min", str(KING / "OFICINA.bat"),
                              "--sin-navegador"], cwd=str(KING))
        for _ in range(60):
            if puerto_abierto(PUERTO):
                break
            time.sleep(1)
        else:
            print("La oficina no abrió. Abre OFICINA.bat y mira qué dice.")
            sys.exit(1)
    print("Prendiendo el link en Tailscale...")
    e = prender(PUERTO)
    print(f"\nLink: {e['link']}\nLa contraseña y el código QR salen en el navegador." if e.get("link")
          else f"\n{e['falta']}\n{e['abrir'] or ''}")
    if e.get("abrir"):
        print("Cuando quede, vuelve a abrir este archivo.")
        webbrowser.open(e["abrir"])
        sys.exit(1)
    webbrowser.open(f"http://localhost:{PUERTO}/celular")


if __name__ == "__main__":
    main()
