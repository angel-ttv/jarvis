"""Los proyectos de Nivara: su ficha, su libreta y sus papeles.

Todo son archivos de texto en data/proyectos/<clave>/ para poder abrirlos y
cambiarlos. Lo que ya existe nunca se pisa.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from config.settings import settings

AREAS = {  # área: (qué busca cada vez, en qué proyecto no aplica)
    "marketing": "algo para que más gente lo conozca: un post, un guion o un anuncio listo para usar",
    "ventas": "algo para conseguir o cerrar clientes: un mensaje, una respuesta a una duda o una oferta",
    "programadores": "una mejora chica y concreta al producto, escrita como encargo para Claude Code",
    "servicio": "algo que le ayude al cliente: una pregunta frecuente, una guía corta o una respuesta de soporte",
    "abogados": "un hueco en sus papeles (términos, privacidad, contrato): qué falta o no cuadra con la ficha, "
                "y el texto que lo arregla",
}

# Lo que investigan sin parar. {t}: cómo se busca este proyecto en internet.
PREGUNTAS = (  # clave, área, búsqueda, qué se quiere saber
    ("Precios de la competencia", "ventas", "{t} precio México", "cuánto cobran otros y qué incluyen"),
    ("Qué ofrecen los demás", "programadores", "mejores {t} funciones comparativa", "qué funciones traen que nosotros no"),
    ("Quejas de los clientes", "servicio", "{t} opiniones quejas problemas", "de qué se queja la gente"),
    ("Dudas antes de comprar", "servicio", "cómo elegir {t} preguntas", "qué preguntan antes de comprar"),
    ("Cómo se anuncian", "marketing", "ideas de marketing para {t}", "qué anuncios y mensajes usan"),
    ("Cómo consiguen clientes", "ventas", "cómo conseguir clientes {t} México", "dónde y cómo consiguen clientes"),
    ("Tendencias", "programadores", "tendencias {t} {año}", "qué viene nuevo"),
    ("Temporada", "marketing", "{t} ideas {mes}", "qué conviene hacer este mes"),
    ("Errores comunes", "programadores", "errores comunes {t}", "qué falla y cómo evitarlo"),
    ("Reglas y permisos", "servicio", "{t} requisitos legales México", "qué reglas hay que cumplir"),
)
MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre").split()


@dataclass
class Proyecto:
    clave: str
    nombre: str
    que: str        # una línea, para la pantalla
    piso: int       # 2: lo que se vende o ya se usa. 3: en construcción
    estado: str
    ficha: str      # lo que los agentes pueden decir
    no: str = ""    # lo que NO se debe prometer
    repos: tuple = ()
    tipo: str = ""  # suscripcion, servicio, app, tienda. Vacío: no lleva papeles de cliente
    datos: str = "nombre, teléfono y correo"
    otros: str = ""  # empresas que también tocan los datos
    faq: tuple = field(default_factory=tuple)
    buscar: str = ""   # cómo se busca en internet
    interno: str = ""  # solo para Ángel: los agentes no lo ven


P = Proyecto
LISTA = [
    # Versión pública: solo dos de los 18 proyectos y sin notas internas.
    P("nivara", "Nivara", "La empresa y su marca", 2, "En preparación.",
      "Empresa de software a la medida, páginas web y publicaciones para negocios.",
      "No inventar clientes ni resultados.", tipo="servicio", buscar="agencia de software para negocios",
      faq=(("¿Qué hace Nivara?", "Software a la medida, páginas web y publicaciones para negocios."),)),
    P("jarvis", "Jarvis", "Asistente personal", 3, "En uso personal.",
      "Asistente personal con la librería propia Mileen y ayuda de Qwen.",
      "No decir que es 100% propio.", buscar="asistente personal de IA local"),
]
PROYECTOS = {p.clave: p for p in LISTA}
EMPRESA = {"nombre": "", "domicilio": "", "rfc": "", "correo": "", "telefono": ""}


def raiz():
    return settings.DATA_DIR / "proyectos"


def hoy():
    return datetime.now().strftime("%d/%m/%Y")


def _si_falta(ruta, texto):
    if not ruta.exists():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")


def preparar():
    """Crea carpetas, fichas, libretas y papeles que falten."""
    from oficina.papeles import de_la_empresa, del_proyecto

    _si_falta(settings.DATA_DIR / "empresa.json", json.dumps(EMPRESA, ensure_ascii=False, indent=2))
    for p in LISTA:
        c = raiz() / p.clave
        _si_falta(c / "FICHA.md", f"# {p.nombre}\n\n{p.que}. Estado: {p.estado}\n\n{p.ficha}\n\n"
                                  f"NO PROMETER: {p.no or 'Nada especial.'}\n\n"
                                  + (f"Código: {', '.join(p.repos)}\n\n" if p.repos else "")
                                  + (f"SOLO PARA ÁNGEL: {p.interno}\n" if p.interno else ""))
        _si_falta(c / "LIBRETA.md", f"# Libreta de {p.nombre}\n\n- {hoy()} Se abrió la libreta. {p.estado}\n")
        for nombre, texto in del_proyecto(p):
            _si_falta(c / "papeles" / f"{nombre}.md", texto)
    for nombre, texto in de_la_empresa():
        _si_falta(raiz() / "nivara" / "papeles" / f"{nombre}.md", texto)


def _leer(ruta):
    try:
        return ruta.read_text(encoding="utf-8")
    except OSError:
        return ""


def ficha(clave):
    return _leer(raiz() / clave / "FICHA.md")


def libreta(clave):
    return _leer(raiz() / clave / "LIBRETA.md")


def anotar(clave, texto):
    if clave not in PROYECTOS:
        raise ValueError("Ese proyecto no existe.")
    texto = " ".join(str(texto).split())[:400]
    if len(texto) < 3:
        raise ValueError("Escribe la nota.")
    ruta = raiz() / clave / "LIBRETA.md"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(f"- {hoy()} {texto}\n")


def papeles(clave):
    """[nombre] de los papeles que tiene el proyecto."""
    return sorted(r.stem for r in (raiz() / clave / "papeles").glob("*.md")) if clave in PROYECTOS else []


def papel(clave, nombre):
    if nombre not in papeles(clave):  # solo lo que de verdad está en su carpeta
        return ""
    try:
        e = json.loads(_leer(settings.DATA_DIR / "empresa.json"))
    except ValueError:
        e = {}
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(e.get(m[1]) or EMPRESA.get(m[1]) or f"[FALTA: {m[1]}]"),
                  _leer(raiz() / clave / "papeles" / f"{nombre}.md"))


def contexto(clave):
    """Lo que un agente lee antes de trabajar en el proyecto."""
    notas = [n for n in libreta(clave).splitlines() if n.startswith("- ")]
    # de Nivara solo pasa a los demás lo que dijo Ángel: una idea mala de un agente no debe regarse
    general = [n for n in libreta("nivara").splitlines() if " Ángel" in n][-4:] if clave != "nivara" else []
    return (f"FICHA:\n{ficha(clave).split('SOLO PARA ÁNGEL')[0].split('Código:')[0].strip()[:1700]}\n\n"
            "LIBRETA (lo último abajo; «propuso» es una idea sin aprobar, no un hecho):\n"
            + "\n".join(notas[-12:])[-1700:]
            + ("\n\nLO QUE ÁNGEL DIJO PARA TODO NIVARA:\n" + "\n".join(general)[-500:] if general else ""))


def pregunta(clave, i):
    """(tema, área, búsqueda, qué se quiere saber)"""
    tema, area, q, que = PREGUNTAS[i]
    h = datetime.now()
    return tema, area, q.format(t=PROYECTOS[clave].buscar, año=h.year, mes=MESES[h.month - 1]), que


def guardar_investigacion(clave, tema, texto):
    ruta = raiz() / clave / "papeles" / f"Investigación - {tema}.md"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
