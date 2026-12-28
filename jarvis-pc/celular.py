"""Deja entrar a Jarvis desde el celular, por Tailscale y con contraseña.

Jarvis sigue escuchando solo en esta PC (127.0.0.1). El celular llega por
«tailscale serve», que solo funciona para TUS aparatos de Tailscale y además
pone su nombre de usuario en la petición. Sin ese dato no se entra (eso bloquea
links públicos), y aunque lo tenga, pide la contraseña una vez.
"""
import hashlib
import hmac
import os
import secrets
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
CEREBRO = os.environ.get("JARVIS_CARPETA", os.path.join(AQUI, "cerebro"))
ARCHIVO = os.path.join(CEREBRO, "clave_celular.txt")
GALLETA = "jarvis_llave"
LIBRES = ("/entrar", "/manifest.json", "/sw.js", "/estatico/")
_fallos = {}                                   # usuario -> [horas de intentos malos]


def clave():
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            c = f.read().strip()
        if c:
            return c
    except OSError:
        pass
    letras = "abcdefghjkmnpqrstuvwxyz23456789"
    c = "".join(secrets.choice(letras) for _ in range(10))
    os.makedirs(CEREBRO, exist_ok=True)
    with open(ARCHIVO, "w", encoding="utf-8") as f:
        f.write(c)
    return c


def _llave():
    return hmac.new(clave().encode(), b"jarvis-celular", hashlib.sha256).hexdigest()


def es_local():
    from flask import request
    h = request.headers
    if any(k in h for k in ("X-Forwarded-For", "X-Real-Ip", "Forwarded", "Cf-Connecting-Ip",
                            "Tailscale-User-Login")):
        return False
    casa = (request.host or "").rsplit(":", 1)[0].lower()
    return request.remote_addr == "127.0.0.1" and casa in ("localhost", "127.0.0.1")


def usuario_tailscale():
    from flask import request
    return request.headers.get("Tailscale-User-Login", "").strip()


def autorizado():
    """Verdadero si es esta PC, o tu celular por Tailscale con la contraseña."""
    from flask import has_request_context, request
    if not has_request_context():
        return False
    if es_local():
        return True
    return bool(usuario_tailscale()) and hmac.compare_digest(
        request.cookies.get(GALLETA, ""), _llave())


PAGINA = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Jarvis</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0f17;
color:#e6edf7;font:16px system-ui,sans-serif}form{width:min(320px,90vw);display:grid;gap:12px}
input,button{font:inherit;padding:14px;border-radius:12px;border:1px solid #2a3550;
background:#131a28;color:inherit}button{background:#2f7cf6;border:0;font-weight:600}
p{margin:0;color:#9fb0cc}b{color:#ff8a8a}</style></head><body>
<form method="post"><h2 style="margin:0">Jarvis</h2>
<p>Identifíquese, señor.</p>{msg}
<input name="clave" type="password" autocomplete="current-password" placeholder="Contraseña" autofocus>
<button>Entrar</button></form></body></html>"""


def conectar(app):
    from flask import redirect, request

    def revisar():
        if es_local():
            return None
        if not usuario_tailscale():
            return "Jarvis es privado.", 403          # no viene de tus aparatos
        if request.path.startswith(LIBRES) or autorizado():
            return None
        return redirect("/entrar")

    # Va antes que las revisiones de mileen.
    app.before_request_funcs.setdefault(None, []).insert(0, revisar)

    @app.route("/entrar", methods=["GET", "POST"])
    def entrar():
        if es_local():
            return redirect("/")
        quien = usuario_tailscale()
        if request.method == "GET":
            return PAGINA.replace("{msg}", "")
        ahora = time.time()
        malos = [t for t in _fallos.get(quien, []) if ahora - t < 600]
        if len(malos) >= 5:
            return PAGINA.replace("{msg}", "<b>Demasiados intentos. Espere 10 minutos.</b>"), 429
        if hmac.compare_digest(request.form.get("clave", "").strip(), clave()):
            _fallos.pop(quien, None)
            r = redirect("/")
            r.set_cookie(GALLETA, _llave(), max_age=60 * 60 * 24 * 30, secure=True,
                         httponly=True, samesite="Lax")
            print(f"📱 Entró desde el celular: {quien}", flush=True)
            return r
        malos.append(ahora)
        _fallos[quien] = malos
        return PAGINA.replace("{msg}", "<b>Contraseña incorrecta.</b>"), 401

    print(f"📱 Contraseña para el celular: {clave()}  (está en cerebro\\clave_celular.txt)",
          flush=True)
