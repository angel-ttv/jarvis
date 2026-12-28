"""El diario de la oficina: lo que hace falta, quién lo agarra y qué entregó.

Todo vive en data/oficina.sqlite3 porque lo escriben dos programas a la vez
(el encargado y el agente que está trabajando).
"""

import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from config.settings import settings
from oficina import proyectos
from oficina.proyectos import AREAS, PROYECTOS

# clave: (nombre, qué hace, palabras que lo delatan)
SECCIONES = {
    "king": ("KING", "Investiga y decide qué vender", ("king", "investiga", "competencia", "mercado")),
    "jarvis": ("Jarvis", "Las IAs de Ángel", ("jarvis", "edith", "krion", "as-bot", "asbot", "live", "vtuber")),
    "nivara": ("Nivara", "Organiza la empresa", ("nivara", "organiza", "plan", "lista", "calendario")),
    "marketing": ("Marketing", "Publicaciones, videos y textos", (
        "publicacion", "post", "redes", "instagram", "facebook", "tiktok", "video", "guion", "anuncio",
        "marketing", "logo", "caption")),
    "abogados": ("Abogados", "Borradores de contratos y avisos", (
        "contrato", "aviso", "privacidad", "legal", "terminos", "abogado", "ley", "sat", "factura")),
    "servicio": ("Servicio al cliente", "Respuestas, guías y soporte", (
        "cliente", "soporte", "manual", "guia", "preguntas", "queja", "responder", "tutorial")),
    "programadores": ("Programadores", "Código y mejoras", (
        "codigo", "programa", "app", "pagina", "web", "sistema", "boton", "funcion", "bug", "pos")),
    "ti": ("TI", "Que las máquinas funcionen", (
        "pc", "computadora", "se cayo", "error", "internet", "respaldo", "instalar", "lenta", "servidor")),
    "ventas": ("Vendedores", "Mensajes y seguimiento de ventas", (
        "vender", "venta", "mensaje", "cotizacion", "tienda", "fruteria", "propuesta", "oferta")),
    "finanzas": ("Finanzas", "Cuentas y precios", (
        "precio", "costo", "dinero", "gasto", "ganancia", "cuentas", "presupuesto", "pagar", "trading")),
}
# Con quién empieza cada sección. Los demás se crean solos cuando hacen falta.
BASE = (
    ("nivara", "Nora", "Administración: planes, listas y orden"),
    ("marketing", "Mateo", "Publicaciones, guiones y textos para redes"),
    ("abogados", "Vera", "Borradores de contratos y avisos"),
    ("servicio", "Sofi", "Respuestas a clientes y guías de uso"),
    ("programadores", "Beto", "Código chico y encargos para Claude Code"),
    ("ti", "Tito", "Fallas de la PC y respaldos"),
    ("ventas", "Vico", "Mensajes de venta y seguimiento"),
    ("finanzas", "Fina", "Cuentas, costos y precios"),
    ("king", "Iris", "Investigar en internet con fuentes"),
    ("jarvis", "Leo", "Ideas y mejoras para Jarvis, Edith y KRION"),
)
MAX_POR_SECCION = 5  # agentes del diario; no caben más escritorios
MAX_INTENTOS = 2
EQUIPO = ("marketing", "ventas", "programadores", "servicio")  # en cada proyecto
REPASO = 3  # días antes de volver a investigar lo mismo
SIN_REVISAR = 2  # propuestas por proyecto que esperan a Ángel antes de hacer más


class DiarioError(ValueError):
    """Algo que no se puede; el mensaje es para Ángel."""


def plano(texto):
    texto = unicodedata.normalize("NFD", str(texto).lower())
    return " ".join("".join(c for c in texto if unicodedata.category(c) != "Mn").split())


def adivinar(texto):
    """Sección por palabras. Es solo el respaldo si Qwen no contesta bien."""
    t = f" {plano(texto)} "
    puntos = {k: sum(p in t for p in v[2]) for k, v in SECCIONES.items()}
    mejor = max(puntos, key=puntos.get)
    return mejor if puntos[mejor] else "nivara"


def ahora():
    return datetime.now().isoformat(timespec="seconds")


class Diario:
    def __init__(self, ruta=None):
        self.ruta = Path(ruta or settings.DATA_DIR / "oficina.sqlite3")
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.trabajos = self.ruta.parent / "trabajos"
        with self._con() as c:
            c.execute("CREATE TABLE IF NOT EXISTS agentes(id INTEGER PRIMARY KEY, seccion TEXT NOT NULL, "
                      "nombre TEXT NOT NULL UNIQUE, especialidad TEXT NOT NULL, creado TEXT NOT NULL, "
                      "solo INTEGER NOT NULL DEFAULT 0)")
            c.execute("CREATE TABLE IF NOT EXISTS tareas(id INTEGER PRIMARY KEY, texto TEXT NOT NULL, "
                      "seccion TEXT, agente INTEGER, estado TEXT NOT NULL DEFAULT 'pendiente', "
                      "paso TEXT DEFAULT '', creada TEXT NOT NULL, termino TEXT, intentos INTEGER DEFAULT 0, "
                      "nota TEXT DEFAULT '', datos TEXT DEFAULT '', origen TEXT DEFAULT 'angel')")
            if not c.execute("SELECT 1 FROM agentes").fetchone():
                c.executemany("INSERT INTO agentes(seccion, nombre, especialidad, creado) VALUES(?,?,?,?)",
                              [(*b, ahora()) for b in BASE])
            for tabla in ("agentes", "tareas"):
                if "proyecto" not in {f["name"] for f in c.execute(f"PRAGMA table_info({tabla})")}:
                    c.execute(f"ALTER TABLE {tabla} ADD COLUMN proyecto TEXT")
            if c.execute("PRAGMA user_version").fetchone()[0] < 1:
                # una sola vez: lo automático de antes salió con reglas que dejaban pasar inventos
                c.execute("UPDATE tareas SET estado='descartada' WHERE origen LIKE 'mejora:%' AND estado != 'hecho'")
                c.execute("PRAGMA user_version = 1")
            tiene = {(f["proyecto"], f["seccion"]) for f in c.execute(
                "SELECT proyecto, seccion FROM agentes WHERE proyecto IS NOT NULL")}
            usados = {plano(f["nombre"]) for f in c.execute("SELECT nombre FROM agentes")}
            libres = (n for n in dict.fromkeys(DE_PROYECTO + NOMBRES) if plano(n) not in usados)
            for p in PROYECTOS.values():
                for s in EQUIPO:
                    if (p.clave, s) not in tiene:
                        c.execute("INSERT INTO agentes(seccion, nombre, especialidad, creado, proyecto) "
                                  "VALUES(?,?,?,?,?)", (s, next(libres), f"{SECCIONES[s][0]} de {p.nombre}",
                                                        ahora(), p.clave))

    @contextmanager
    def _con(self):
        c = sqlite3.connect(self.ruta, timeout=30)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    # ---------------------------------------------------------- agentes
    def agentes(self, seccion=None, proyecto=None):
        """Los de las áreas o, con proyecto, el equipo de ese proyecto ("*": todos)."""
        with self._con() as c:
            return [dict(f) for f in c.execute(
                "SELECT a.*, (SELECT COUNT(*) FROM tareas t WHERE t.agente = a.id AND t.estado IN "
                "('revisar', 'hecho')) AS hechas FROM agentes a WHERE (? IS NULL OR seccion = ?) AND "
                "(? = '*' OR proyecto IS ?) ORDER BY id", (seccion, seccion, proyecto, proyecto))]

    def crear_agente(self, seccion, nombre, especialidad):
        """Un agente nuevo. None si ya no caben (lo agarra alguien que ya está)."""
        if seccion not in SECCIONES or len(self.agentes(seccion)) >= MAX_POR_SECCION:
            return None
        nombre = "".join(x for x in str(nombre) if x.isalpha() or x == " ").strip().split(" ")[0][:14].title()
        usados = {plano(a["nombre"]) for a in self.agentes(proyecto="*")} | {"king", "jarvis", "edith", "krion", "angel"}
        if len(nombre) < 3 or plano(nombre) in usados:
            nombre = next((n for n in NOMBRES if plano(n) not in usados), None)
            if nombre is None:
                return None
        with self._con() as c:
            return c.execute("INSERT INTO agentes(seccion, nombre, especialidad, creado, solo) "
                             "VALUES(?,?,?,?,1)", (seccion, nombre, " ".join(str(especialidad).split())[:90],
                                                   ahora())).lastrowid

    # ----------------------------------------------------------- tareas
    def agregar(self, texto, seccion=None, origen="angel", datos="", proyecto=None):
        texto = " ".join(str(texto).split())
        if len(texto) < 4:
            raise DiarioError("Escribe qué hace falta.")
        if len(texto) > 600:
            raise DiarioError("Está muy largo. Divídelo en partes de menos de 600 letras.")
        if seccion and seccion not in SECCIONES:
            raise DiarioError("Esa sección no existe.")
        if proyecto and proyecto not in PROYECTOS:
            raise DiarioError("Ese proyecto no existe.")
        with self._con() as c:
            if origen != "angel" and c.execute("SELECT 1 FROM tareas WHERE origen=? AND estado NOT IN ('hecho', 'descartada')",
                                               (origen,)).fetchone():
                return None  # ya está anotado
            return c.execute("INSERT INTO tareas(texto, seccion, creada, origen, datos, proyecto) "
                             "VALUES(?,?,?,?,?,?)",
                             (texto, seccion or None, ahora(), origen, datos[:3000], proyecto or None)).lastrowid

    def tarea(self, n):
        with self._con() as c:
            f = c.execute("SELECT * FROM tareas WHERE id=?", (n,)).fetchone()
        if f is None:
            raise DiarioError("Ese pendiente no existe.")
        return dict(f)

    def cambiar(self, n, **campos):
        with self._con() as c:
            c.execute("UPDATE tareas SET " + ", ".join(f"{k}=?" for k in campos) + " WHERE id=?",
                      [*campos.values(), n])

    def siguiente(self):
        """Primero lo que anotó Ángel, por orden."""
        with self._con() as c:
            f = c.execute("SELECT id FROM tareas WHERE estado='pendiente' ORDER BY origen != 'angel', id "
                          "LIMIT 1").fetchone()
        return f and f["id"]

    def proponer(self):
        """Cuando nadie tiene pendientes: se turnan una investigación y una mejora."""
        with self._con() as c:
            f = c.execute("SELECT origen FROM tareas WHERE origen != 'angel' ORDER BY id DESC LIMIT 1").fetchone()
        orden = (self.mejorar, self.investigar) if f and f["origen"].startswith("investiga:") else \
            (self.investigar, self.mejorar)
        return orden[0]() or orden[1]()

    def investigar(self):
        """El proyecto que lleva más sin investigar, con la siguiente pregunta de la lista."""
        with self._con() as c:
            filas = c.execute("SELECT origen, creada, estado, proyecto FROM tareas WHERE origen LIKE 'investiga:%' "
                              "ORDER BY id").fetchall()
        hoy = datetime.fromisoformat(ahora())
        if len(filas) > 1 and all(f["estado"] == "descartada" for f in filas[-2:]) and \
                datetime.fromisoformat(filas[-1]["creada"]) > hoy - timedelta(minutes=30):
            return None  # el buscador no está contestando: se le da un respiro
        ultima = {}
        for f in filas:
            dias = 1 if f["estado"] == "descartada" else REPASO
            ultima[f["origen"]] = datetime.fromisoformat(f["creada"]) + timedelta(days=dias)
        por_proyecto = {f["proyecto"]: n for n, f in enumerate(filas)}
        for p in sorted(PROYECTOS.values(), key=lambda p: por_proyecto.get(p.clave, -1)):
            for i in range(len(proyectos.PREGUNTAS)):
                origen = f"investiga:{p.clave}:{i}"
                if ultima.get(origen, hoy) <= hoy:
                    tema, area, _, que = proyectos.pregunta(p.clave, i)
                    return self.agregar(f"{p.nombre}. Investigar {tema.lower()}: {que}", area, origen, proyecto=p.clave)
        return None

    def mejorar(self):
        """El proyecto que más tiempo lleva sin una mejora. Una al día y las áreas se turnan."""
        with self._con() as c:
            filas = c.execute("SELECT proyecto, seccion, creada, estado FROM tareas WHERE origen LIKE 'mejora:%' "
                              "ORDER BY id").fetchall()
        dia, mejor = ahora()[:10], None
        for orden, p in enumerate(PROYECTOS.values()):
            suyas = [f for f in filas if f["proyecto"] == p.clave]
            de_hoy = [f for f in suyas if f["creada"][:10] == dia]
            if len(de_hoy) >= 3 or any(f["estado"] != "descartada" for f in de_hoy) or \
                    sum(f["estado"] not in ("hecho", "descartada") for f in suyas) >= SIN_REVISAR:
                continue
            clave = (suyas[-1]["creada"] if suyas else "", orden)
            if mejor is None or clave < mejor[0]:
                turnos = [a for a in AREAS if a != "abogados" or p.tipo]
                ultima = suyas[-1]["seccion"] if suyas else None
                # arrancan en áreas distintas para que no trabaje siempre Marketing
                i = turnos.index(ultima) + 1 if ultima in turnos else orden
                mejor = (clave, p, turnos[i % len(turnos)])
        if mejor is None:
            return None
        _, p, area = mejor
        return self.agregar(f"Mejorar {p.nombre}: {AREAS[area]}"[:600], area, f"mejora:{p.clave}:{ahora()}",
                            proyecto=p.clave)

    def lista(self, limite=60):
        with self._con() as c:
            return [dict(f) for f in c.execute(
                "SELECT t.id, t.texto, t.seccion, t.agente, t.estado, t.paso, t.creada, t.termino, t.nota, "
                "t.proyecto, t.origen, a.nombre AS quien FROM tareas t LEFT JOIN agentes a ON a.id = t.agente "
                "WHERE t.estado != 'descartada' "
                "ORDER BY CASE t.estado WHEN 'haciendo' THEN 0 WHEN 'revisar' THEN 1 WHEN 'atorada' THEN 2 "
                "WHEN 'pendiente' THEN 3 ELSE 4 END, t.id DESC LIMIT ?", (limite,))]

    def aprobar(self, n):
        t = self.tarea(n)
        self.cambiar(n, estado="hecho")
        self._a_la_libreta(t, "Ángel aprobó")

    def repetir(self, n, nota=""):
        t = self.tarea(n)
        if t["estado"] == "haciendo":
            raise DiarioError("Todavía lo están haciendo.")
        nota = " ".join(str(nota).split())[:300]
        self.cambiar(n, estado="pendiente", intentos=0, nota=nota, paso="")
        if nota:
            self._a_la_libreta(t, f"Ángel pidió cambiar ({nota[:120]})")

    def borrar(self, n):
        t = self.tarea(n)
        if t["estado"] == "haciendo":
            raise DiarioError("Lo están haciendo. Bórralo cuando terminen.")
        if t["estado"] == "revisar":
            self._a_la_libreta(t, "Ángel descartó, no repetir")
        with self._con() as c:
            c.execute("DELETE FROM tareas WHERE id=?", (n,))

    def hoy(self):
        """Lo que han hecho solos hoy, para enseñarlo."""
        with self._con() as c:
            f = c.execute("SELECT SUM(origen LIKE 'investiga:%' AND estado='hecho') i, SUM(origen LIKE 'mejora:%' AND "
                          "estado IN ('revisar', 'hecho')) m, SUM(estado='descartada') d FROM tareas WHERE "
                          "origen != 'angel' AND creada >= ?", (ahora()[:10],)).fetchone()
        return {"investigaron": f["i"] or 0, "propusieron": f["m"] or 0, "descartadas": f["d"] or 0}

    @staticmethod
    def _a_la_libreta(t, que):
        if t.get("proyecto") in PROYECTOS:
            proyectos.anotar(t["proyecto"], f"{que}: {t['texto'][:200]}")

    def se_corto(self):
        """El programa se cayó a media tarea: se reintenta y, si no, se avisa."""
        with self._con() as c:
            for f in c.execute("SELECT id, intentos FROM tareas WHERE estado='haciendo'").fetchall():
                c.execute("UPDATE tareas SET estado=?, paso=? WHERE id=?",
                          (("atorada", "No pudo terminarlo. Mira su registro.")
                           if f["intentos"] >= MAX_INTENTOS else ("pendiente", "")) + (f["id"],))

    # --------------------------------------------------------- entregas
    def guardar_entrega(self, n, texto):
        self.trabajos.mkdir(exist_ok=True)
        (self.trabajos / f"{int(n):04d}.md").write_text(texto, encoding="utf-8")

    def entrega(self, n):
        try:
            return (self.trabajos / f"{int(n):04d}.md").read_text(encoding="utf-8")
        except OSError:
            return ""


NOMBRES = ("Alma", "Bruno", "Celia", "Dante", "Elsa", "Fede", "Gala", "Hugo", "Inés", "Julio", "Karla",
           "Luis", "Maya", "Nico", "Olga", "Pablo", "Rita", "Saúl", "Tere", "Uriel", "Violeta", "Ximena",
           "Yair", "Zoe", "Abril", "Beni", "Carmen", "Diego", "Emma", "Fer", "Gael", "Helena", "Iván",
           "Jimena", "Kike", "Lola", "Memo", "Nadia", "Óscar", "Paty")
DE_PROYECTO = tuple("""Ada Alan Alexa Alma Amelia Andy Anel Arlet Arturo Axel Bianca Boris Caro Cesar Ciro Clara Cora
Damian Dalia David Delia Edgar Elias Elena Eloy Enzo Erika Esme Fabi Felix Flor Frida Gina Greta Hector Hilda Irma
Isaac Ivonne Jade Joel Josue Julia Kevin Kiara Lalo Lara Leti Lidia Lucas Luna Malena Marco Mara Mario Mia Mila Milo
Mireya Nahum Nidia Noe Oliver Omar Pilar Quique Ramon Raul Renata Rocio Romina Samuel Selena Simon Sonia Teo Ulises
Valeria Vera Wendy Yadira Zaira""".split())
