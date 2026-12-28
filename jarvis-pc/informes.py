"""La cadena de mando:  agentes -> KING -> Jarvis -> Angel.

Lee lo que KING y sus agentes dejaron anotado (solo lectura: no cambia nada
de KING), saca las cuentas y arma el informe. Los numeros salen de los datos,
no del cerebro de Jarvis: asi no inventa.
"""
import html
import json
import os
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KING = Path(os.environ.get("JARVIS_KING", Path.home() / "KING-AI"))
CLASES = AQUI / "cerebro" / "lecciones" / "clases.jsonl"
CARPETA = AQUI / "informes"
ENTRADAS = ("fondeo", "ingreso", "transferencia_entrada")      # igual que KING (economy/vida.py)
AGENTES = ("investigador", "estratega", "desarrollador", "finanzas")


def _filas(archivo, sql):
    ruta = KING / "data" / archivo
    if not ruta.exists():
        return []
    db = sqlite3.connect(ruta.as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        return db.execute(sql).fetchall()
    except sqlite3.Error:
        return []
    finally:
        db.close()


def _dia(texto):
    try:
        return datetime.fromisoformat(texto).astimezone().date()
    except (TypeError, ValueError):
        return None


def leer_clases():
    clases = []
    if CLASES.exists():
        for linea in CLASES.read_text(encoding="utf-8").splitlines():
            try:
                clases.append(json.loads(linea))
            except ValueError:
                pass
    return clases


def juntar():
    """Todos los numeros, en un solo diccionario."""
    d = {"hay_king": (KING / "data").exists()}
    unidades = _filas("economy/vida.sqlite3",
                      "select id, nombre, estado, actualizada from unidades")
    d["unidades"] = [{"nombre": n, "estado": e, "desde": str(_dia(a) or "")}
                     for _, n, e, a in unidades]
    d["activo"] = any(e == "activa" for _, _, e, _ in unidades)
    dinero = {t: m for t, m in _filas(
        "economy/vida.sqlite3",
        "select tipo, sum(cast(monto as real)) from movimientos group by tipo")}
    d["ingresos"] = round(dinero.get("ingreso", 0) or 0, 2)
    d["costos"] = round(dinero.get("costo", 0) or 0, 2)
    d["saldo"] = round(sum((m if t in ENTRADAS else -m)
                           for t, m in dinero.items() if m), 2)
    d["prospectos"] = {e: n for e, n in _filas(
        "business/prospectos.sqlite3",
        "select estado, count(*) from prospectos group by estado")}
    d["lineas"] = [n for n, in _filas(
        "business/explorador.sqlite3",
        "select nombre from oportunidades where estado='activo' order by puntaje desc")]
    d["ideas"] = [n for n, in _filas(
        "business/explorador.sqlite3",
        "select nombre from oportunidades where estado='idea' "
        "order by puntaje desc limit 3")]
    posts = _filas("marketing/publicaciones.sqlite3",
                   "select estado, count(*), sum(likes), sum(comentarios) "
                   "from publicaciones group by estado")
    d["posts"] = {e: n for e, n, _, _ in posts}
    d["likes"] = sum(l or 0 for _, _, l, _ in posts)
    d["comentarios"] = sum(c or 0 for _, _, _, c in posts)
    reportes = sorted((KING / "data" / "reportes").glob("????-??-??.md"))
    d["ultimo_reporte"] = reportes[-1].stem if reportes else ""
    clases = leer_clases()
    d["clases"] = len(clases)
    d["lecciones"] = sum(bool(c.get("aprobada")) for c in clases)
    notas = {}
    for c in clases:
        if isinstance(c.get("nota"), (int, float)):
            notas.setdefault(c.get("agente", "?"), []).append(c["nota"])
    d["notas"] = {a: round(sum(n) / len(n), 1) for a, n in notas.items()}
    return d


def mejoras(d):
    """Que conviene arreglar, segun los datos."""
    m = []
    p = d["prospectos"]
    contactados = p.get("contactado", 0)
    if d["hay_king"] and not d["activo"]:
        m.append("KING está apagado: sin él los agentes no trabajan ni hay datos nuevos.")
    if contactados and not d["ingresos"]:
        m.append(f"{contactados} negocios contactados y $0 vendidos: antes de buscar más, "
                 "cambia el mensaje o la oferta.")
    sin = p.get("sin_contacto", 0)
    if sin > sum(p.values()) / 2:
        m.append(f"{sin} de {sum(p.values())} prospectos no tienen teléfono ni correo: "
                 "conviene buscarlos con Google Maps.")
    if d["posts"].get("publicado", 0) >= 5 and not d["likes"] + d["comentarios"]:
        m.append(f"{d['posts']['publicado']} publicaciones sin un solo like: "
                 "publicar más de lo mismo no va a vender.")
    if len(d["lineas"]) >= 3 and not d["ingresos"]:
        m.append(f"{len(d['lineas'])} líneas de negocio a la vez y ninguna vende: "
                 "enfócate en una.")
    if d["clases"] < 10:
        m.append("Jarvis casi no ha tomado clases: corre «3 CLASES PARA JARVIS».")
    elif d["notas"]:
        peor = min(d["notas"], key=d["notas"].get)
        m.append(f"La materia más floja de Jarvis es la de {peor.capitalize()} "
                 f"({d['notas'][peor]} de 10).")
    return m


def _dias(fecha):
    try:
        return (date.today() - date.fromisoformat(fecha)).days
    except ValueError:
        return None


def comparar(d):
    """Que cambio desde el ultimo informe guardado de otro dia."""
    hoy = date.today().isoformat()
    antes = sorted(r for r in CARPETA.glob("????-??-??.json") if r.stem < hoy)
    CARPETA.mkdir(exist_ok=True)
    (CARPETA / f"{hoy}.json").write_text(
        json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    if not antes:
        return ""
    v = json.loads(antes[-1].read_text(encoding="utf-8"))
    cambios = []
    for nombre, a, b in (
            ("prospectos", sum(v["prospectos"].values()), sum(d["prospectos"].values())),
            ("contactados", v["prospectos"].get("contactado", 0),
             d["prospectos"].get("contactado", 0)),
            ("pesos de ingreso", v["ingresos"], d["ingresos"]),
            ("lecciones de Jarvis", v["lecciones"], d["lecciones"])):
        if b != a:
            cambios.append(f"{b - a:+g} {nombre}")
    return (f"Desde el {antes[-1].stem}: " +
            (", ".join(cambios) if cambios else "sin cambios"))


def texto_informe(d):
    if not d["hay_king"]:
        lineas = [f"No encontré a KING AI en {KING}."]
    else:
        l = ["Informe de hoy, señor."]
        for u in d["unidades"]:
            icono = "🟢" if u["estado"] == "activa" else "🔴"
            l.append(f"{icono} {u['nombre']}: {u['estado']}"
                     + ("" if u["estado"] == "activa" else f" desde el {u['desde']}"))
        p = d["prospectos"]
        l += [f"💰 Ingresos ${d['ingresos']:g} · gastado ${d['costos']:g} · "
              f"saldo ${d['saldo']:g} MXN",
              f"🎯 {sum(p.values())} prospectos · {p.get('contactado', 0)} contactados",
              f"📣 {d['posts'].get('publicado', 0)} publicaciones · {d['likes']} likes · "
              f"{d['comentarios']} comentarios"]
        try:
            import ventas_pos
            pos = ventas_pos.resumen_corto()
            if pos:
                l.append(pos)
        except Exception as e:
            print(f"informe pos: {e!r}", flush=True)
        if d["lineas"]:
            l.append(f"🧭 Trabajando en: {', '.join(d['lineas'])}")
        dias = _dias(d["ultimo_reporte"])
        if dias:
            l.append(f"⚠️ El último reporte de KING es de hace {dias} días")
        lineas = l
    lineas.append(f"🎓 Clases de Jarvis: {d['clases']} · lecciones aprobadas: {d['lecciones']}"
                  + "".join(f" · {a.capitalize()} {n}/10" for a, n in d["notas"].items()))
    try:
        import maestro
        temas, (bien, total) = maestro.avance(7)
        if total:
            lineas.append(f"🎓 Esta semana contestó bien solo: {round(100 * bien / total)} % "
                          f"({bien} de {total})" + "".join(
                              f" · {t} {round(100 * b / n)} %" for t, (b, n) in
                              sorted(temas.items(), key=lambda x: -x[1][1])[:4]))
    except Exception:
        pass
    cambio = comparar(d)
    if cambio:
        lineas.append(f"📈 {cambio}")
    m = mejoras(d)
    if m:
        lineas.append("🔧 MEJORAS")
        lineas += [f"{i}. {x}" for i, x in enumerate(m, 1)]
    return "\n".join(lineas)


def que_hizo(agente):
    """Lo ultimo que reporto un agente."""
    for ruta in sorted((KING / "data" / "reportes").glob("????-??-??.md"), reverse=True):
        partes = re.split(r"^### +([A-ZÁÉÍÓÚ]+) *$", ruta.read_text(encoding="utf-8"),
                          flags=re.M)
        for nombre, cuerpo in zip(partes[1::2], partes[2::2]):
            if nombre.lower() == agente:
                cuerpo = re.sub(r"[*#`|]+|^-{3,}$", "", cuerpo, flags=re.M)
                cuerpo = "\n".join(x.strip() for x in cuerpo.splitlines() if x.strip())
                return (f"{nombre}, reporte del {ruta.stem} (es propuesta suya, "
                        f"sin verificar):\n{cuerpo[:900]}…")
    return f"No encontré reportes de {agente}."


def pagina(d):
    """El mismo informe en una pagina con graficas; regresa la ruta."""
    e = html.escape

    def barras(titulo, datos, tope=None):
        if not datos:
            return ""
        tope = tope or max(datos.values()) or 1
        return (f"<section><h2>{e(titulo)}</h2>" + "".join(
            f"<div class=f><span>{e(str(k).replace('_', ' '))}</span><i><b style='width:"
            f"{100 * v / tope:.0f}%'></b></i><em>{v:g}</em></div>"
            for k, v in sorted(datos.items(), key=lambda x: -x[1])) + "</section>")

    p = d["prospectos"]
    tarjetas = [("Ingresos", f"${d['ingresos']:g}"), ("Saldo de KING", f"${d['saldo']:g}"),
                ("Prospectos", sum(p.values())), ("Contactados", p.get("contactado", 0)),
                ("Publicaciones", d["posts"].get("publicado", 0)),
                ("Lecciones de Jarvis", d["lecciones"])]
    estado = "KING está trabajando" if d["activo"] else "KING está apagado"
    cuerpo = f"""<!doctype html><html lang=es><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Informe de Jarvis</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#070a10;color:#e8eef6;
font:16px/1.5 system-ui,"Segoe UI",sans-serif}}main{{max-width:920px;margin:auto;padding:28px 16px}}
h1{{margin:0;font-size:26px}}h2{{font-size:17px;margin:0 0 12px}}.s{{color:#8592a6;margin:4px 0 20px}}
.t{{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:10px}}
.t div,section{{background:#0f141d;border:1px solid #1e2633;border-radius:14px;padding:16px}}
.t small{{color:#8592a6;display:block}}.t strong{{font-size:25px}}section{{margin-top:14px}}
.f{{display:grid;grid-template-columns:130px 1fr 44px;gap:10px;align-items:center;margin:7px 0}}
.f i{{background:#141b26;border-radius:6px;height:14px}}.f b{{display:block;height:14px;
border-radius:6px;background:#38bdf8}}.f em{{font-style:normal;text-align:right}}
li{{margin:6px 0}}</style><main><h1>Informe de Jarvis</h1>
<p class=s>{date.today():%d/%m/%Y} · {estado} · último reporte de KING: {e(d['ultimo_reporte'] or 'ninguno')}</p>
<div class=t>{''.join(f'<div><small>{e(a)}</small><strong>{e(str(b))}</strong></div>' for a, b in tarjetas)}</div>
<section><h2>Mejoras</h2><ol>{''.join(f'<li>{e(x)}</li>' for x in mejoras(d))}</ol></section>
{barras('Prospectos por estado', p)}{barras('Calificación de Jarvis por maestro (de 10)', d['notas'], 10)}
<section><h2>Líneas de negocio activas</h2><ul>{''.join(f'<li>{e(x)}</li>' for x in d['lineas']) or '<li>Ninguna</li>'}</ul></section>
</main></html>"""
    CARPETA.mkdir(exist_ok=True)
    ruta = CARPETA / "informe.html"
    ruta.write_text(cuerpo, encoding="utf-8")
    return ruta


def atender(t):
    """t: mensaje ya en minusculas y sin acentos. None si no pide un informe."""
    if re.fullmatch(r"(abre|abreme|ensename|muestrame|quiero ver)( el| las| los| mi)? "
                    r"(informe|reporte|estadisticas|graficas)", t):
        import webbrowser
        webbrowser.open(pagina(juntar()).as_uri())
        return "Le abrí el informe con gráficas, señor."
    if re.fullmatch(r"((dame|pasame|hazme|quiero|cual es) )?(el |un |mi |las )?"
                    r"(informe|reporte|estadisticas)( (de hoy|del dia|diario|de king|general))?", t) \
            or re.fullmatch(r"como (va|van|esta|estan) (king|king ai|los agentes|el negocio|"
                            r"los negocios|todo)", t):
        return texto_informe(juntar())
    if re.fullmatch(r"(que|cuales) (mejoras|debemos mejorar|hay que mejorar|podemos mejorar|"
                    r"mejorarias)( hay| propones)?|dame( las)? mejoras", t):
        m = mejoras(juntar())
        return "🔧 MEJORAS\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(m, 1)) \
            if m else "Todo en orden por ahora, señor."
    m = re.fullmatch(r"que (hizo|dice|dijo|reporto|propone) (el |la )?(" +
                     "|".join(AGENTES) + ")", t)
    return que_hizo(m.group(3)) if m else None
