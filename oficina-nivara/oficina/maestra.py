"""La casilla para la clave de DeepSeek (la maestra de Jarvis).

Ángel la pega desde su celular, ya con la contraseña de la oficina. Se guarda solo
en esta PC, en  jarvis-335M/cerebro/deepseek_clave.txt . Nunca se vuelve a enseñar,
no se anota en ningún registro y los agentes no la ven.
"""

import json
import re
import urllib.error
import urllib.request

from oficina.celular import ESTILO

SALDO = "https://api.deepseek.com/user/balance"


def limpia(texto):
    c = "".join(str(texto or "").split())
    return c if re.fullmatch(r"sk-[A-Za-z0-9_-]{16,200}", c) else ""


def saldo(clave):
    """(¿sirve?, qué decirle). Sin internet no se rechaza: solo se avisa."""
    p = urllib.request.Request(SALDO, headers={"Authorization": "Bearer " + clave, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(p, timeout=15) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False, "DeepSeek dice que esa clave no es válida. Cópiala otra vez completa."
        return True, "Guardada. DeepSeek no me dejó ver el saldo ahorita."
    except (OSError, ValueError):
        return True, "Guardada, pero no pude comprobarla: la PC no alcanzó a DeepSeek."
    dinero = ", ".join(f"{b.get('total_balance')} {b.get('currency')}" for b in d.get("balance_infos") or [])
    if not d.get("is_available"):
        return True, "La clave sirve, pero no tiene saldo. Ponle saldo en DeepSeek y empieza sola."
    return True, f"¡Listo! La clave sirve y tiene {dinero}. Las lecciones cambian solas a DeepSeek."


def guardar(cerebro, texto):
    """(bien, mensaje)"""
    c = limpia(texto)
    if not c:
        return False, "Eso no parece una clave de DeepSeek. Empieza con sk- y es larga."
    if not cerebro.is_dir():
        return False, "No encontré la carpeta de Jarvis en la PC."
    bien, mensaje = saldo(c)
    if bien:
        (cerebro / "deepseek_clave.txt").write_text(c, encoding="utf-8")
    return bien, mensaje


def avance(cerebro):
    lecciones = gasto = 0
    try:
        with open(cerebro / "lecciones" / "lecciones_v2.jsonl", encoding="utf-8") as f:
            lecciones = sum(1 for _ in f)
    except OSError:
        pass
    try:
        gasto = json.loads((cerebro / "lecciones" / "gasto_deepseek.json").read_text(encoding="utf-8"))["usd"]
    except (OSError, ValueError, KeyError):
        pass
    try:
        puesta = bool((cerebro / "deepseek_clave.txt").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        puesta = False
    return lecciones, gasto, puesta


def pagina(cerebro, clave):
    lecciones, gasto, puesta = avance(cerebro)
    return f"""<!DOCTYPE html><html lang="es"><head><title>Maestra de Jarvis</title>{ESTILO}</head><body><main>
<h1>Maestra de Jarvis</h1>
<p>Lecciones hechas: <b>{lecciones:,}</b> de 3,000. Gastado en DeepSeek: <b>{gasto:.2f} USD</b> (se para solo en 3).</p>
<p>{'Ya hay una clave guardada. Si pones otra, la cambia.' if puesta else 'Todavía no hay clave: las hace Qwen, gratis y más lento.'}</p>
<form id="f"><input id="c" type="password" autocomplete="off" autocapitalize="none" spellcheck="false"
aria-label="Clave de DeepSeek" placeholder="Pega aquí tu clave (sk-...)" required><button>Guardar en la PC</button></form>
<p id="r" role="status"></p><p>Se guarda solo en tu PC. <a href="/">Ir a la oficina</a></p>
<script>const f=document.getElementById("f"),c=document.getElementById("c"),r=document.getElementById("r"),b=f.querySelector("button");
f.onsubmit=async e=>{{e.preventDefault();b.disabled=true;r.className="";r.textContent="Comprobando...";
try{{const x=await fetch("/deepseek",{{method:"POST",headers:{{"X-Oficina":{json.dumps(clave)}}},body:JSON.stringify({{texto:c.value}})}});
const d=await x.json();r.textContent=d.mensaje||d.error;r.className=d.ok?"":"mal";if(d.ok)c.value="";}}
catch(_){{r.textContent="No se pudo guardar. Revisa que la PC siga prendida.";r.className="mal";}}b.disabled=false;}}</script>
</main></body></html>"""
