"""KING, linea de negocio: Punto de venta para tiendas ($149 al mes, 1er mes gratis).

KING NO busca tiendas ni manda mensajes solo. Angel le dicta a Jarvis las
tiendas que conoce, y KING lleva el orden: en que paso va cada una, que toca
hoy, el mensaje para que Angel lo mande, la hoja de precios y los pagos.

Ordenes (escritas o habladas):
  anota la tienda Don Pepe, abarrotes, calle 30, 9841234567
  ya le escribi a Don Pepe        · Don Pepe esta interesada
  Don Pepe empezo la prueba       · Don Pepe pago 149
  Don Pepe no quiso               · nota para Don Pepe: que vuelva el lunes
  mis tiendas · que toca hoy · mensaje para Don Pepe · hoja de precios · que digo en persona
"""
import difflib
import html
import os
import re
import sqlite3
import unicodedata
import webbrowser
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KING = Path(os.environ.get("JARVIS_KING", Path.home() / "KING-AI"))
BASE = KING / "business" / "pos_tiendas.sqlite3"
CARPETA = AQUI / "informes"
PRECIO = 149
META_PRUEBA = 5
TELEFONO = os.environ.get("NIVARA_TELEFONO", "")

ETAPAS = {"por_contactar": "por contactar", "contactada": "contactada",
          "interesada": "interesada", "prueba": "en prueba", "pagando": "pagando",
          "no": "no quiso"}
NUM = r"(\d+(?:\.\d+)?)"


def _plano_sin_recorte(t):
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _plano(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[¿?¡!;]|\.(?=\s|$)", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^(oye |hey |ok )?(jarvis,? )?(por favor |porfa )?", "", t)
    return re.sub(r"( por favor| porfa|,? jarvis)+$", "", t).strip(" ,")


def _db():
    BASE.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(BASE)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS tiendas(id INTEGER PRIMARY KEY, nombre TEXT, giro TEXT,
      donde TEXT, telefono TEXT, etapa TEXT DEFAULT 'por_contactar', notas TEXT DEFAULT '',
      creada TEXT, cambio TEXT, proximo TEXT, inicio_prueba TEXT);
    CREATE TABLE IF NOT EXISTS pagos(id INTEGER PRIMARY KEY, tienda INTEGER, monto REAL,
      fecha TEXT);""")
    return c


def _hoy(mas=0):
    return (date.today() + timedelta(days=mas)).isoformat()


def _nombre_bonito(t):
    return " ".join(p if p in ("de", "del", "la", "las", "el", "los", "y") else p.capitalize()
                    for p in t.split())


def _buscar(c, nombre):
    filas = c.execute("SELECT * FROM tiendas").fetchall()
    llaves = {_plano(f["nombre"]): f for f in filas}
    n = _plano(nombre)
    n = re.sub(r"^(la |el |a la |al |a )?(tienda |abarrotes |fruteria |miscelanea )?", "", n)
    if n in llaves:
        return llaves[n]
    cerca = [k for k in llaves if n and (n in k or k in n)]
    if len(cerca) == 1:
        return llaves[cerca[0]]
    cerca = difflib.get_close_matches(n, list(llaves), n=1, cutoff=0.75)
    return llaves[cerca[0]] if cerca else None


def _mover(c, f, etapa, proximo=None, extra=""):
    c.execute(f"UPDATE tiendas SET etapa=?, cambio=?, proximo=? {extra} WHERE id=?",
              (etapa, _hoy(), proximo, f["id"]))
    c.commit()


# ---------- que toca ----------
def pendientes(c):
    hoy = _hoy()
    out = []
    for f in c.execute("SELECT * FROM tiendas WHERE etapa!='no' ORDER BY id"):
        e, n, p = f["etapa"], f["nombre"], f["proximo"]
        if e == "por_contactar":
            out.append(f"Escribirle a {n} (dígame «mensaje para {n}»)")
        elif e == "contactada" and p and p <= hoy:
            out.append(f"{n} no ha contestado: toca un segundo mensaje o ir en persona")
        elif e == "interesada" and p and p <= hoy:
            out.append(f"{n} está interesada: quede un día para instalarle el sistema")
        elif e == "prueba" and p and p <= hoy:
            out.append(f"A {n} se le acaba el mes gratis: toca cobrar ${PRECIO}")
        elif e == "pagando" and p and p <= hoy:
            out.append(f"Cobrar la mensualidad de {n} (${PRECIO})")
    return out


def cuentas(c):
    etapas = dict(c.execute("SELECT etapa, COUNT(*) FROM tiendas GROUP BY etapa").fetchall())
    cobrado = c.execute("SELECT COALESCE(SUM(monto),0) FROM pagos").fetchone()[0]
    mes = c.execute("SELECT COALESCE(SUM(monto),0) FROM pagos WHERE fecha>=?",
                    (date.today().replace(day=1).isoformat(),)).fetchone()[0]
    return etapas, cobrado, mes


def resumen_corto():
    """Una linea para el saludo y el informe. None si no hay tiendas."""
    if not BASE.exists():
        return None
    with _db() as c:
        etapas, cobrado, mes = cuentas(c)
        if not etapas:
            return None
        en_prueba = etapas.get("prueba", 0) + etapas.get("pagando", 0)
        tareas = len(pendientes(c))
    n = sum(etapas.values())
    return (f"🏪 Punto de venta: {n} {'tienda anotada' if n == 1 else 'tiendas anotadas'} · "
            f"{en_prueba} de {META_PRUEBA} en prueba o pagando · ${cobrado:g} cobrados "
            f"(${mes:g} este mes) · {tareas} pendientes hoy")


def total_cobrado():
    if not BASE.exists():
        return 0
    with _db() as c:
        return c.execute("SELECT COALESCE(SUM(monto),0) FROM pagos").fetchone()[0]


# ---------- textos para Angel ----------
def mensaje(f):
    return ("Para que usted lo mande, señor (cámbielo a su gusto):\n\n"
            "Hola buen dia, soy Angel. Hice un sistema de punto de venta para negocios como "
            "el suyo: cobra rapido, lleva el inventario y le dice cuanto vendio en el dia. "
            "Una tienda ya lo usa. Estoy buscando 5 negocios para probarlo gratis "
            f"el primer mes, despues son ${PRECIO} al mes y lo puede dejar cuando quiera. "
            "Le gustaria que se lo enseñe? son 10 min")


GUION = ("Para decirlo en persona, señor (unos 30 segundos):\n\n"
         "«Buenas, soy Angel. Hice un programa para cobrar en la tienda: usted cobra, y solito "
         "le lleva el inventario y le dice cuánto vendió en el día, sin cuaderno. Una tienda ya lo "
         "usa. Lo estoy dando gratis el primer mes a 5 negocios; si le sirve, "
         f"después son {PRECIO} pesos al mes, y si no, no paga nada. ¿Le enseño cómo se ve? Son "
         "10 minutos.»\n\nSi le dicen que no: «Va, gracias. Si cambia de opinión aquí le dejo "
         "mi número.» Y anota quién fue para no insistir de más.")


def hoja():
    e = html.escape
    cuerpo = f"""<!doctype html><html lang=es><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Punto de venta Nivara</title>
<style>@page{{size:letter;margin:14mm}}*{{box-sizing:border-box}}body{{margin:0;background:#eef1f5;
font:17px/1.45 system-ui,"Segoe UI",sans-serif;color:#111827}}main{{max-width:760px;margin:24px auto;
background:#fff;border-radius:18px;padding:40px 36px}}h1{{font-size:34px;line-height:1.15;margin:0 0 6px}}
.s{{color:#4b5563;margin:0 0 26px;font-size:19px}}ul{{padding:0;list-style:none;margin:0 0 26px}}
li{{padding:12px 0 12px 38px;border-bottom:1px solid #e5e7eb;position:relative}}
li:before{{content:"✓";position:absolute;left:4px;top:10px;font-weight:700;color:#16a34a;font-size:20px}}
.p{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:26px}}.p div{{flex:1;min-width:200px;
border:2px solid #111827;border-radius:14px;padding:16px}}.p b{{display:block;font-size:30px}}
.c{{background:#111827;color:#fff;border-radius:14px;padding:18px;font-size:19px}}
@media print{{body{{background:#fff}}main{{margin:0;padding:0}}}}</style><main>
<h1>Punto de venta para tu negocio</h1>
<p class=s>Cobra rápido y deja el cuaderno. Hecho aquí en Quintana Roo.</p>
<ul><li>Cobras y el sistema descuenta tu inventario solo</li>
<li>Sabes cuánto vendiste hoy, en la semana y en el mes</li>
<li>Ves qué productos se están acabando</li>
<li>Funciona en la computadora que ya tienes</li></ul>
<div class=p><div>Primer mes<b>GRATIS</b>solo 5 negocios</div>
<div>Después<b>${PRECIO}/mes</b>sin contrato, lo dejas cuando quieras</div></div>
<div class=c>Pídelo con Ángel · WhatsApp {e(TELEFONO)}</div></main></html>"""
    CARPETA.mkdir(exist_ok=True)
    ruta = CARPETA / "hoja_punto_de_venta.html"
    ruta.write_text(cuerpo, encoding="utf-8")
    return ruta


def lista(c):
    filas = c.execute("SELECT * FROM tiendas ORDER BY CASE etapa WHEN 'pagando' THEN 0 "
                      "WHEN 'prueba' THEN 1 WHEN 'interesada' THEN 2 WHEN 'contactada' THEN 3 "
                      "WHEN 'por_contactar' THEN 4 ELSE 5 END, id").fetchall()
    if not filas:
        return ("Aún no tiene tiendas anotadas, señor. Dígame por ejemplo: «anota la tienda "
                "Don Pepe, abarrotes, calle 30».")
    _, cobrado, _ = cuentas(c)
    l = [f"Sus tiendas, señor ({len(filas)}) · ${cobrado:g} cobrados:"]
    for f in filas:
        extra = " · ".join(x for x in (f["giro"], f["donde"]) if x)
        l.append(f"• {f['nombre']} — {ETAPAS.get(f['etapa'], f['etapa'])}"
                 + (f" ({extra})" if extra else "")
                 + (f" · nota: {f['notas'].splitlines()[-1]}" if f["notas"] else ""))
    p = pendientes(c)
    if p:
        l.append("Hoy toca:")
        l += [f"{i}. {x}" for i, x in enumerate(p, 1)]
    return "\n".join(l)


# ---------- ordenes ----------
def atender(texto):
    t = _plano(texto)
    if not t:
        return None

    m = re.fullmatch(r"(?:anota|apunta|agrega|registra|guarda)(?: la| el| una| un)? "
                     r"(?:tienda|negocio|cliente|prospecto|fruteria|abarrotes|miscelanea)"
                     r"(?: de)? (.+)", t)
    if m:
        resto = m.group(1)
        # Tomar los mismos datos del texto original, para respetar acentos y mayusculas.
        orig, base = texto.split(), _plano_sin_recorte(texto).split()
        n_resto = len(resto.split())
        if len(orig) == len(base):
            i = len(base) - n_resto
            while i >= 0 and _plano(" ".join(base[i:i + n_resto])).strip(" ,") != resto:
                i -= 1
            if i >= 0:
                resto = re.sub(r"[¿?¡!]", "", " ".join(orig[i:i + n_resto])).strip(" ,.")
        partes = [p.strip() for p in resto.split(",") if p.strip()]
        tel = next((p for p in partes if re.fullmatch(r"[\d \-+]{8,}", p)), "")
        partes = [p for p in partes if p != tel]
        nombre = partes[0] if partes else ""
        if nombre == nombre.lower():
            nombre = _nombre_bonito(nombre)
        if not nombre:
            return "¿Cómo se llama la tienda, señor?"
        giro = partes[1] if len(partes) > 1 else ""
        donde = ", ".join(partes[2:])
        with _db() as c:
            if _buscar(c, nombre):
                return f"{nombre} ya estaba anotada, señor."
            c.execute("INSERT INTO tiendas(nombre,giro,donde,telefono,creada,cambio,proximo) "
                      "VALUES(?,?,?,?,?,?,?)", (nombre, giro, donde, re.sub(r"\D", "", tel),
                                               _hoy(), _hoy(), _hoy()))
            c.commit()
            n = c.execute("SELECT COUNT(*) FROM tiendas").fetchone()[0]
        return (f"Anotada: {nombre}" + (f" ({giro})" if giro else "") +
                f". Lleva {n} {'tienda' if n == 1 else 'tiendas'}, señor. Cuando quiera, pídame «mensaje para {nombre}».")

    if re.fullmatch(r"(mis |las |como van (las |mis )?)(tiendas|clientes|prospectos)"
                    r"( del punto de venta)?|como va el punto de venta|lista de tiendas", t):
        with _db() as c:
            return lista(c)

    if re.fullmatch(r"(que|a quien) (toca|tengo que hacer|le escribo|sigue)( hoy)?"
                    r"|pendientes( de hoy)?|que pendientes (hay|tengo)", t):
        with _db() as c:
            p = pendientes(c)
        return ("Hoy toca, señor:\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(p, 1))
                if p else "Nada pendiente hoy, señor. Anote más tiendas cuando pueda.")

    if re.fullmatch(r"(abre |dame |muestrame |hazme )?(la )?hoja de precios|(el )?volante"
                    r"( del punto de venta)?", t):
        webbrowser.open(hoja().as_uri())
        return ("Le abrí la hoja de precios, señor. Puede imprimirla con Ctrl+P o tomarle "
                "captura para mandarla por WhatsApp.")

    if re.fullmatch(r"que (le )?digo en persona|como (le )?(ofrezco|vendo)( el punto de venta)?"
                    r"|guion( de venta)?", t):
        return GUION

    m = re.fullmatch(r"(?:dame |hazme |escribeme )?(?:el |un )?mensaje (?:para|de) (.+)", t)
    if m:
        with _db() as c:
            f = _buscar(c, m.group(1))
        return mensaje(f) if f else _no_esta(m.group(1))

    m = re.fullmatch(r"nota (?:para|de|a) (.+?)[:,] (.+)", t)
    if m:
        with _db() as c:
            f = _buscar(c, m.group(1))
            if not f:
                return _no_esta(m.group(1))
            c.execute("UPDATE tiendas SET notas=? WHERE id=?",
                      ((f["notas"] + "\n" if f["notas"] else "") + f"{_hoy()}: {m.group(2)}",
                       f["id"]))
            c.commit()
        return f"Anotado en {f['nombre']}, señor."

    reglas = [
        (r"(?:ya )?(?:le )?(?:escribi|mande mensaje|hable|contacte|fui)(?: a| con)? (.+)",
         "contactada", 2, "Bien. Si no contesta en 2 días, se lo recuerdo."),
        (r"(.+?) (?:esta|estan|quedo|se mostro) interesad[ao]s?|(?:a )?(.+?) (?:le|les) interesa",
         "interesada", 1, "Excelente. Quede un día para instalárselo."),
        (r"(.+?) (?:empezo|entro a|inicio|arranco|esta en) (?:la )?prueba",
         "prueba", 30, "Empieza su mes gratis. Le aviso en 30 días para cobrar."),
        (r"(.+?) no (?:quiso|quiere|le interesa|les interesa)|(.+?) dijo que no",
         "no", None, "Ni modo. Queda anotado para no insistir."),
    ]
    for patron, etapa, dias, frase in reglas:
        m = re.fullmatch(patron, t)
        if m:
            nombre = next(g for g in m.groups() if g)
            with _db() as c:
                f = _buscar(c, nombre)
                if not f:
                    return None           # no es una tienda: que Jarvis platique normal
                _mover(c, f, etapa, _hoy(dias) if dias else None,
                       ", inicio_prueba='" + _hoy() + "'" if etapa == "prueba" else "")
            return f"{f['nombre']}: {ETAPAS[etapa]}. {frase}"

    m = re.fullmatch(r"(.+?) (?:me )?(?:pago|pagaron|dio) \$? ?" + NUM + r"(?: pesos)?", t)
    if m:
        with _db() as c:
            f = _buscar(c, m.group(1))
            if not f:
                return None
            monto = float(m.group(2))
            c.execute("INSERT INTO pagos(tienda,monto,fecha) VALUES(?,?,?)",
                      (f["id"], monto, _hoy()))
            c.commit()
            _mover(c, f, "pagando", _hoy(30))
            _, cobrado, _ = cuentas(c)
        return (f"Registrado: {f['nombre']} pagó ${monto:g}. Llevamos ${cobrado:g} cobrados, "
                "señor. Las ventas por fin dejaron de estar en cero.")
    return None


def _no_esta(nombre):
    return (f"No tengo anotada a «{nombre.strip()}», señor. Dígame «anota la tienda "
            f"{_nombre_bonito(nombre.strip())}» primero.")
