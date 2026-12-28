"""Hace lecciones para Jarvis en tandas: mucho más rápido que escuela.py.

    python entrenar/lecciones.py 3000

Maestro: DeepSeek si existe  cerebro/deepseek_clave.txt  (se puede poner con
esto ya corriendo: lo detecta solo). Si no, Qwen en esta PC, gratis.

Tipos de lección:
  wiki      preguntas sacadas de Wikipedia; se tira la que no esté respaldada
  tienda    dudas de quien atiende un negocio chico
  platica   saludos y plática con la personalidad de Jarvis
  cuentas   el maestro redacta y PYTHON hace la cuenta (así nunca sale mal)

Nunca se usa ninguna pregunta del examen, y a DeepSeek no se le manda nada de
la familia ni de la tienda: solo temas públicos.
Salida: cerebro/lecciones/lecciones_v2.jsonl (cada lección se guarda al momento).
"""
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
CEREBRO = os.environ.get("JARVIS_CEREBRO", os.path.join(os.path.dirname(AQUI), "cerebro"))
SALIDA = os.path.join(CEREBRO, "lecciones", "lecciones_v2.jsonl")
CLAVE = os.path.join(CEREBRO, "deepseek_clave.txt")
GASTO = os.path.join(CEREBRO, "lecciones", "gasto_deepseek.json")
TOPE_USD = float(os.environ.get("JARVIS_TOPE_USD", "3"))
OLLAMA = os.environ.get("JARVIS_OLLAMA", "http://localhost:11434")
DEEPSEEK = os.environ.get("JARVIS_DEEPSEEK", "https://api.deepseek.com/chat/completions")
WIKI = os.environ.get("JARVIS_WIKI", "https://es.wikipedia.org/w/api.php")
QWEN = os.environ.get("JARVIS_QWEN", "qwen3.5:9b")
# Precio de hora pico, por millón de tokens: así el gasto nunca sale de menos.
PRECIO = (0.30, 1.20)

sys.path.insert(0, AQUI)
from calificador import plano, preguntas  # noqa: E402
from turno import pedir  # noqa: E402

SEMILLAS = """Fotosíntesis|Sistema solar|Revolución mexicana|Chichén Itzá|Mar Caribe|
Gravedad|ADN|Volcán|Ciclo del agua|Luna|Independencia de México|Cultura maya|
Arrecife de coral|Vacuna|Terremoto|Huracán|Frida Kahlo|Octavio Paz|Cenote|Sargazo|
Célula|Átomo|Corazón|Cerebro|Mercadotecnia|Cliente|Marca|Publicidad|Comercio electrónico|
Emprendimiento|Empresa|Franquicia|Plan de negocios|Logística|Inventario|Redes sociales|
Venta|Oferta y demanda|Python|HTML|JavaScript|Algoritmo|Base de datos|
Inteligencia artificial|Internet|GitHub|Software libre|Sistema operativo|Linux|
Navegador web|Aplicación móvil|Dinero|Ahorro|Inflación|Interés|Presupuesto|Contabilidad|
Crédito|Impuesto|Banco|Inversión|Tarjeta de crédito|Factura|Tortilla|Taco|Maíz|Chile|
Café|Cacao|Guitarra|Música|Fútbol|Béisbol|Ajedrez|Automóvil|Motocicleta|Electricidad|
Batería eléctrica|Teléfono móvil|Pantalla táctil|Videojuego|Fotografía|Cine|YouTube|
Jaguar|Tortuga marina|Delfín|Abeja|Perro|Gato|Árbol|Océano|Desierto|Selva|Yucatán|
Quintana Roo|Tabasco|Chetumal|Mérida (Yucatán)|Playa del Carmen|Cozumel|Campeche|Chiapas|Puebla|
Veracruz|Jalisco|Nuevo León|Sonora|Chihuahua|Himno Nacional Mexicano|Bandera de México|
Constitución mexicana de 1917|Emiliano Zapata|Pancho Villa|Lázaro Cárdenas del Río|Diego Rivera|
Hernán Cortés|Cuauhtémoc|Teotihuacán|Tulum|Día de la Candelaria|Mole|Pozole|Mariachi|Ciudad de México|Guadalajara|Monterrey|Oaxaca|Imperio mexica|
Benito Juárez|Sor Juana Inés de la Cruz|Egipto|Imperio romano|Grecia|España|Estados Unidos|
Brasil|Japón|China|Francia|Energía solar|Reciclaje|Clima|Vitamina|Agua|Sueño|Ejercicio físico"""
SEMILLAS = [s.strip() for s in SEMILLAS.replace("\n", "").split("|")]

TIENDA = ["atender bien a un cliente enojado", "acomodar la mercancía", "fechas de caducidad",
          "corte de caja", "dar fiado sin perder dinero", "precios y ganancia", "robos hormiga",
          "pedidos a proveedores", "promociones", "horarios y turnos", "limpieza del local",
          "publicidad en WhatsApp y Facebook", "cobrar con tarjeta", "productos que no se venden",
          "abrir un negocio por primera vez", "separar el dinero del negocio y el personal",
          "contratar a alguien", "tener cambio suficiente", "refrigeradores y luz",
          "conocer qué se vende más", "clientes frecuentes", "competir con una tienda grande"]
PLATICA = ["alguien lo saluda", "le preguntan quién es", "le dan las gracias", "se despiden",
           "alguien está cansado", "alguien está contento por algo", "alguien está aburrido",
           "alguien tiene un problema en su trabajo", "le piden un consejo para organizarse",
           "le preguntan algo que no puede saber (cosas privadas o del futuro)",
           "le piden que haga algo que no puede", "alguien quiere aprender a programar",
           "alguien quiere poner un negocio", "le dicen que se equivocó",
           "le preguntan qué sabe hacer", "alguien no se decide entre dos cosas",
           "le preguntan la hora o el clima y no tiene cómo saberlo", "le cuentan un plan"]
CUENTAS = {
    "cambio": ("un cliente paga {pago} pesos por algo de {precio} pesos y hay que darle cambio",
               ("precio", "pago")),
    "varios": ("alguien compra {cantidad} piezas de {precio} pesos cada una y quiere el total",
               ("cantidad", "precio")),
    "ganancia": ("algo cuesta {costo} pesos y se vende en {precio}; cuánto se gana por pieza",
                 ("costo", "precio")),
    "suma": ("sumar dos ventas de {a} y {b} pesos", ("a", "b")),
    "resta": ("había {a} piezas y se vendieron {b}; cuántas quedan", ("a", "b")),
    "porcentaje": ("calcular el {porciento} por ciento de {a} pesos", ("porciento", "a")),
    "ahorro": ("ahorrar {a} pesos diarios durante {dias} días", ("a", "dias")),
    "multiplicar": ("cuánto es {a} por {b}", ("a", "b")),
}

JARVIS = ("Jarvis es el asistente personal de Ángel, creado por él. Habla español de México, de "
          "usted y le dice «señor». Es elegante, breve, leal, con humor fino y poquito. Es una "
          "inteligencia artificial y no finge ser persona. Si no sabe algo o no puede saberlo, lo "
          "dice claro y no inventa. Nunca dice que ya hizo, revisó o consultó algo.")
REGLAS = ("Escribe en español de México, claro y natural. Respuestas de una a tres frases cortas, "
          "sin listas, sin asteriscos y sin emojis. Preguntas variadas: unas formales, otras como "
          "escribe la gente por WhatsApp. ")


class Tope(Exception):
    pass


_candado = threading.Lock()


def clave():
    try:
        with open(CLAVE, encoding="utf-8-sig") as f:
            return f.read().strip()
    except OSError:
        return ""


def gastado(sumar=0.0):
    with _candado:
        try:
            with open(GASTO, encoding="utf-8") as f:
                total = json.load(f)["usd"]
        except (OSError, ValueError, KeyError):
            total = 0.0
        if sumar:
            total += sumar
            with open(GASTO, "w", encoding="utf-8") as f:
                json.dump({"usd": round(total, 6), "tope": TOPE_USD}, f)
        return total


def _post(url, cuerpo, cabeza, espera):
    p = urllib.request.Request(url, json.dumps(cuerpo).encode(),
                               {"Content-Type": "application/json", **cabeza})
    with urllib.request.urlopen(p, timeout=espera) as r:
        return json.loads(r.read())


def molde(n):
    """Forma exacta que debe llenar Qwen: sin esto a veces hace una sola lección."""
    una = {"type": "object", "required": ["pregunta", "respuesta"],
           "properties": {"pregunta": {"type": "string"}, "respuesta": {"type": "string"}}}
    return {"type": "object", "required": ["lecciones"], "properties": {
        "lecciones": {"type": "array", "minItems": n, "maxItems": n, "items": una}}}


def votos(n):
    c = [str(i) for i in range(1, n + 1)]
    return {"type": "object", "required": c, "properties": {i: {"type": "boolean"} for i in c}}


def maestro(motor, sistema, mensaje, creatividad, forma, largo=1400):
    """Pide un JSON al maestro. Con DeepSeek respeta el tope de gasto."""
    mensajes = [{"role": "system", "content": sistema + " Contesta SOLO con JSON."},
                {"role": "user", "content": mensaje}]
    if motor == "deepseek":
        if gastado() >= TOPE_USD:
            raise Tope(f"Se llegó al tope de {TOPE_USD} USD en DeepSeek")
        r = _post(DEEPSEEK, {"model": "deepseek-flash", "messages": mensajes,
                             "thinking": {"type": "disabled"}, "temperature": creatividad,
                             "response_format": {"type": "json_object"}, "max_tokens": largo},
                  {"Authorization": "Bearer " + clave()}, 180)
        u = r.get("usage", {})
        gastado((u.get("prompt_tokens", 0) * PRECIO[0]
                 + u.get("completion_tokens", 0) * PRECIO[1]) / 1e6)
        texto = r["choices"][0]["message"]["content"]
    else:
        # Si Ángel le habla a Jarvis, esto se corta y se repite después.
        r = pedir(OLLAMA + "/api/chat",
                  {"model": QWEN, "stream": False, "think": False, "format": forma,
                   "messages": mensajes,
                   "options": {"temperature": creatividad, "num_predict": largo,
                               "num_ctx": 4096}})
        texto = r["message"]["content"]
    m = re.search(r"\{.*\}", texto, re.S)
    if not m:
        raise ValueError("el maestro no contestó en JSON")
    return json.loads(m.group(0))


# ------------------------------------------------------------- Wikipedia
def wiki(**q):
    url = WIKI + "?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, **q})
    p = urllib.request.Request(url, headers={
        "User-Agent": "Jarvis-lecciones/2 (proyecto personal; angel-ttv en GitHub)"})
    for intento in range(4):
        try:
            with urllib.request.urlopen(p, timeout=30) as r:
                time.sleep(0.5)
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or intento == 3:
                raise
            time.sleep(20 * (intento + 1))


def articulo(titulo):
    d = wiki(action="query", prop="extracts", explaintext=1, redirects=1, titles=titulo)
    p = d["query"]["pages"][0]
    texto = re.split(r"\n==+ (?:Véase también|Referencias|Bibliografía|Enlaces|Notas)",
                     p.get("extract") or "")[0]
    texto = re.sub(r"\n==+.*?==+\n?", "\n", texto)
    texto = re.sub(r"\[\d+\]|\u200b", "", texto).strip()
    return p.get("title", titulo), texto


def vecinos(titulo):
    """Temas que salen en la introducción: así nunca se acaban los temas."""
    d = wiki(action="parse", page=titulo, prop="links", section=0, redirects=1)
    ls = [e["title"] for e in d["parse"]["links"] if e.get("ns") == 0 and e.get("exists", True)]
    return [t for t in ls if 3 < len(t) < 40 and not re.search(r"\d|\(|:|Anexo|ISBN", t)]


# ------------------------------------------------------------- filtros
def numeros(t):
    return set(re.findall(r"\d+", re.sub(r"(?<=\d)[.,\s](?=\d{3})", "", t)))


def palabras(t):
    return {w for w in re.findall(r"[a-zñ0-9]+", plano(t)) if len(w) > 3}


EXAMEN = [(plano(p["pregunta"]).strip("¿?¡!. "), palabras(p["pregunta"])) for p in preguntas()]


def es_del_examen(pregunta):
    p, w = plano(pregunta).strip("¿?¡!. "), palabras(pregunta)
    for q, wq in EXAMEN:
        if p == q or (wq and w and len(w & wq) / len(w | wq) >= 0.6):
            return True
    return False


# Jarvis no debe presumir cosas que no hizo ("ya revisé su agenda").
PRESUME = re.compile(r"(?i)\b(revis|verifiqu|consult|agend|program|envi|orden|prepar|encend|activ|"
                     r"busqu|configur|guard|anot|registr|llam|reserv)é\b|\b(ya )?he (revisado|verificado|"
                     r"consultado|agendado|programado|enviado|activado|guardado|anotado|reservado)\b|"
                     r"según (sus|mis) (notas|registros)")


def defecto(pregunta, respuesta, fuente=None):
    if PRESUME.search(respuesta):
        return "presume algo que no hizo"
    if not 2 <= len(pregunta) <= 240 or not 8 <= len(respuesta) <= 480:
        return "largo"
    if re.search(r"Tú:|Jarvis:|[*#`{}<>\[\]]|https?:|[\u4e00-\u9fff\U0001F300-\U0001FAFF]",
                 pregunta + respuesta):
        return "formato"
    if re.search(r"(?i)\b(el|del|este|la|esta) (texto|fuente|art[ií]culo|informaci[oó]n "
                 r"proporcionada)\b|como modelo de lenguaje|qwen|deepseek|chatgpt|openai|alibaba",
                 pregunta + " " + respuesta):
        return "habla del texto o de otra IA"
    if fuente is not None and numeros(respuesta) - numeros(fuente):
        return "número sin respaldo"
    if es_del_examen(pregunta):
        return "se parece al examen"
    return None


def lista(d):
    for v in ([d.get("lecciones")] + list(d.values())):
        if isinstance(v, list):
            return [(" ".join(str(x.get("pregunta", "")).split()),
                     " ".join(str(x.get("respuesta", "")).split()))
                    for x in v if isinstance(x, dict)]
    return []


FORMA = '{"lecciones": [{"pregunta": "...", "respuesta": "..."}]}'


# ------------------------------------------------------------- lecciones
def de_wiki(motor, tema):
    titulo, texto = articulo(tema)
    if len(texto) < 500:
        return [], 0
    fuente = texto[:3500]
    pares = lista(maestro(
        motor, "Eres maestro de Jarvis, una IA pequeña. Usa SOLO la información que te dan; no "
        "agregues datos. No menciones que hay un texto. " + REGLAS,
        f"INFORMACIÓN sobre «{titulo}»:\n{fuente}\n\nEscribe 8 preguntas distintas que haría la "
        "gente, las más útiles o interesantes, con su respuesta. Cada pregunta se debe entender "
        f"sola, sin ver la información, y nombrar «{titulo}» o de qué se habla. Formato: {FORMA}", 0.7, molde(8)))
    # La pregunta debe nombrar el tema: "¿Quiénes admiraron su obra?" sola no se entiende.
    raiz = lambda t: {w[:5] for w in re.findall(r"[a-zñ0-9]+", plano(t)) if len(w) > 2}  # noqa: E731
    buenos = [(p, r) for p, r in pares if not defecto(p, r, fuente) and raiz(p) & raiz(titulo)]
    if not buenos:
        return [], len(pares)
    v = maestro(
        motor, "Eres un revisor estricto. Para cada número di true solo si TODO lo que dice la "
        "respuesta está respaldado por la información y sí contesta la pregunta.",
        f"INFORMACIÓN:\n{fuente}\n\n" + "\n".join(
            f"{i}. P: {p} R: {r}" for i, (p, r) in enumerate(buenos, 1))
        + '\n\nFormato: {"1": true, "2": false}', 0.0, votos(len(buenos)), 200)
    ok = [par for i, par in enumerate(buenos, 1) if v.get(str(i)) is True]
    url = "https://es.wikipedia.org/wiki/" + urllib.parse.quote(titulo.replace(" ", "_"))
    return [dict(tipo="wiki", tema=titulo, pregunta=p, respuesta=r, fuente=url)
            for p, r in ok], len(pares)


def de_tienda(motor, tema):
    pares = lista(maestro(
        motor, "Eres un comerciante con experiencia y maestro de Jarvis, el asistente de una "
        "tienda chica en México. Consejos prácticos y seguros. No des precios, porcentajes, leyes "
        "ni cifras. " + REGLAS,
        f"Escribe 8 preguntas distintas sobre «{tema}» que haría quien atiende el negocio, con su "
        f"respuesta. Formato: {FORMA}", 0.9, molde(8)))
    return [dict(tipo="tienda", tema=tema, pregunta=p, respuesta=r, fuente=None)
            for p, r in pares if not defecto(p, r, "")], len(pares)


def de_platica(motor, tema):
    pares = lista(maestro(
        motor, "Escribes ejemplos de cómo habla Jarvis. " + JARVIS + " " + REGLAS,
        f"Situación: {tema}. Escribe 8 mensajes distintos que le mandaría una persona y lo que "
        f"contesta Jarvis. No inventes datos sobre Ángel. Formato: {FORMA}", 1.0, molde(8)))
    return [dict(tipo="platica", tema=tema, pregunta=p, respuesta=r, fuente=None)
            for p, r in pares if not defecto(p, r, "")], len(pares)


def cuenta(tipo, azar):
    a = azar
    if tipo == "cambio":
        precio = a.randint(8, 480)
        pago = next(x for x in (20, 50, 100, 200, 500) if x >= precio)
        return dict(precio=precio, pago=pago), pago - precio
    if tipo == "varios":
        c, p = a.randint(2, 12), a.randint(5, 60)
        return dict(cantidad=c, precio=p), c * p
    if tipo == "ganancia":
        c = a.randint(5, 150)
        p = c + a.randint(1, 40)
        return dict(costo=c, precio=p), p - c
    if tipo == "suma":
        x, y = a.randint(20, 2500), a.randint(20, 2500)
        return dict(a=x, b=y), x + y
    if tipo == "resta":
        x = a.randint(10, 200)
        y = a.randint(1, x)
        return dict(a=x, b=y), x - y
    if tipo == "porcentaje":
        pc, x = a.choice([5, 10, 15, 16, 20, 25, 30, 50]), a.randint(2, 100) * 100
        return dict(porciento=pc, a=x), pc * x // 100
    if tipo == "ahorro":
        x, d = a.randint(2, 30) * 5, a.choice([5, 10, 15, 20, 30, 60])
        return dict(a=x, dias=d), x * d
    x, y = a.randint(2, 12), a.randint(2, 12)
    return dict(a=x, b=y), x * y


def de_cuentas(motor, tipo):
    situacion, campos = CUENTAS[tipo]
    llaves = " ".join("{" + c + "}" for c in campos)
    pares = lista(maestro(
        motor, "Escribes plantillas de problemas de matemáticas de la vida diaria. NO hagas la "
        "cuenta. " + REGLAS,
        f"Situación: {situacion}. Escribe 6 plantillas distintas. La pregunta usa estos huecos, "
        f"tal cual y una vez cada uno: {llaves}. La respuesta usa el hueco {{resultado}} y ningún "
        f"número escrito. Formato: {FORMA}", 0.9, molde(6)))
    azar, salida = random.Random(), []
    for p, r in pares:
        if (sorted(re.findall(r"\{(\w+)\}", p)) != sorted(campos) or "{resultado}" not in r
                or set(re.findall(r"\{(\w+)\}", r)) - set(campos) - {"resultado"}
                or re.search(r"\d", p + r)):
            continue
        for _ in range(4):
            datos, res = cuenta(tipo, azar)
            q, s = p.format(**datos), r.format(**datos, resultado=res)
            if not defecto(q, s):
                salida.append(dict(tipo="cuentas", tema=tipo, pregunta=q, respuesta=s,
                                   fuente=None))
    return salida, len(pares)


# ------------------------------------------------------------- jefe
class Jefe:
    def __init__(self):
        self.vistas, self.temas, self.cuantas = set(), set(), {}
        os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
        if os.path.exists(SALIDA):
            for l in open(SALIDA, encoding="utf-8"):
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                self.vistas.add(plano(d["pregunta"]))
                self.cuantas[d["tipo"]] = self.cuantas.get(d["tipo"], 0) + 1
                if d["tipo"] == "wiki":
                    self.temas.add(d["tema"])
        self.cola = [s for s in SEMILLAS if s not in self.temas]
        random.shuffle(self.cola)
        self.t0, self.nuevas = time.time(), 0

    def total(self):
        return sum(self.cuantas.values())

    def siguiente(self):
        """Reparto: 60% wiki, 15% tienda, 15% plática, 10% cuentas."""
        with _candado:
            n = self.total() + 1
            falta = {t: parte - self.cuantas.get(t, 0) / n for t, parte in
                     (("wiki", .60), ("tienda", .15), ("platica", .15), ("cuentas", .10))}
            tipo = max(falta, key=lambda t: falta[t] + random.random() * 0.05)
            if tipo == "wiki":
                if self.cola:
                    tema = self.cola.pop(0)
                    self.temas.add(tema)
                    return tipo, tema
                tipo = "tienda"
            return tipo, random.choice({"tienda": TIENDA, "platica": PLATICA,
                                        "cuentas": list(CUENTAS)}[tipo])

    def crecer(self, tema):
        if len(self.cola) < 30:
            nuevos = vecinos(tema)
            with _candado:
                nuevos = [t for t in nuevos if t not in self.temas and t not in self.cola]
                self.cola += random.sample(nuevos, min(6, len(nuevos)))

    def guardar(self, lecciones, motor):
        with _candado:
            n = 0
            with open(SALIDA, "a", encoding="utf-8") as f:
                for l in lecciones:
                    k = plano(l["pregunta"])
                    if k in self.vistas:
                        continue
                    self.vistas.add(k)
                    f.write(json.dumps({**l, "motor": motor,
                                        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S")},
                                       ensure_ascii=False) + "\n")
                    self.cuantas[l["tipo"]] = self.cuantas.get(l["tipo"], 0) + 1
                    n += 1
            self.nuevas += n
            return n


HACER = {"wiki": de_wiki, "tienda": de_tienda, "platica": de_platica, "cuentas": de_cuentas}


def turno(jefe, motor):
    tipo, tema = jefe.siguiente()
    lecciones, pedidas = HACER[tipo](motor, tema)
    n = jefe.guardar(lecciones, motor)
    if tipo == "wiki":
        try:
            jefe.crecer(tema)
        except (OSError, KeyError, ValueError):
            pass
    ritmo = jefe.nuevas / max((time.time() - jefe.t0) / 3600, 1e-6)
    print(f"[{jefe.total()}] {motor} · {tipo} · {tema}: {n} de {pedidas} · "
          f"{ritmo:.0f} por hora"
          + (f" · {gastado():.3f} USD" if motor == "deepseek" else ""), flush=True)


def soy_el_unico():
    """Con dos ventanas abiertas se gastaría doble: la segunda se cierra sola."""
    import socket
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 8791))
        s.listen(1)
        return s
    except OSError:
        return None


def main():
    seguro = soy_el_unico()
    if not seguro:
        print("Ya hay otra ventana haciendo lecciones. Esta la puedes cerrar.")
        return
    meta = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    jefe = Jefe()
    print(f"Meta: {meta} lecciones. Ya hay {jefe.total()}. Puedes cerrar esta ventana: "
          "todo se guarda al momento.\n", flush=True)
    fallas, sin_deepseek = 0, False
    while jefe.total() < meta:
        motor = "deepseek" if clave() and not sin_deepseek else "qwen"
        hilos = 6 if motor == "deepseek" else 1
        try:
            with ThreadPoolExecutor(hilos) as ex:
                for f in [ex.submit(turno, jefe, motor) for _ in range(hilos)]:
                    f.result()
            fallas = 0
        except Tope as e:
            print(f"{e}. Sigo gratis con Qwen.", flush=True)
            sin_deepseek = True
        except urllib.error.HTTPError as e:
            if motor == "deepseek" and e.code in (401, 402, 403):
                print({401: "La clave de DeepSeek no es válida.", 402: "DeepSeek sin saldo."}
                      .get(e.code, "DeepSeek no dio permiso.") + " Sigo gratis con Qwen.",
                      flush=True)
                sin_deepseek = True
                continue
            fallas += 1
            print(f"Falló ({e}).", flush=True)
            time.sleep(min(20 * fallas, 300))
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
            fallas += 1
            print(f"Falló ({type(e).__name__}: {e}).", flush=True)
            time.sleep(min(10 * fallas, 300))
    print(f"\nListo: {jefe.total()} lecciones {jefe.cuantas}", flush=True)


if __name__ == "__main__":
    main()
