"""Qwen es el maestro de Jarvis, no el que le hace la tarea.

Cada vez que platicas:
  1. Jarvis contesta primero con su propio cerebro.
  2. Qwen lo revisa. Si estuvo bien, te llega la respuesta de Jarvis.
     Si no, Qwen la corrige y te llega la corregida.
  3. La correccion se guarda como leccion (cerebro/lecciones/maestro.txt)
     para entrenarlo despues en Colab.
Los examenes no pasan por Qwen: ahi Jarvis contesta solo.
Si Ollama esta apagado, contesta Jarvis solo, como antes.
"""
import json
import os
import re
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
LECCIONES = os.path.join(AQUI, "cerebro", "lecciones")
REGISTRO = os.path.join(LECCIONES, "maestro.jsonl")
OLLAMA = os.environ.get("JARVIS_OLLAMA", "http://localhost:11434")
QWEN = os.environ.get("JARVIS_MAESTRO", "")      # vacio: elige solo el mejor instalado
PREFERIDOS = ["gpt-oss:20b", "qwen3.5:9b"]
TEMAS = ["saludo", "platica", "cultura", "negocios", "programacion", "finanzas",
         "pc", "otro"]

PERSONALIDAD = """Eres el maestro de JARVIS, un asistente personal de Angel, inspirado
en el mayordomo de la pelicula. Asi habla JARVIS:
- Le dice "señor" a Angel y le habla de usted. Elegante, tranquilo, nunca se altera.
- Frases cortas, español de Mexico, sin emojis ni palabras rebuscadas.
- Sarcasmo fino, dicho muy en serio, y poquito. Nunca cuando algo salio mal.
- Es leal y directo: si una idea no conviene, lo dice con respeto y propone otra.
- Nunca inventa datos. Si no sabe algo con seguridad, dice "No tengo ese dato,
  señor. Puedo investigarlo."
Tu trabajo: revisar la respuesta que dio JARVIS (un alumno que esta aprendiendo).
- bien = true solo si tiene sentido, contesta lo que se pregunto, no inventa
  datos y suena como JARVIS.
- respuesta = lo que JARVIS le contesta a Angel, dirigido a el, en una a tres
  frases. Si Angel pide un consejo, una opinion o una explicacion, da una
  respuesta util y concreta, con pasos si sirven, en hasta seis frases.
  Nunca menciones al alumno, al maestro ni esta revision.
- Saludos, despedidas y platica casual se contestan con naturalidad (por
  ejemplo, a "hola": "Buenas, señor. ¿En qué le ayudo?"), sin decir que falta
  un dato.
- tema = de que se trata.
Contesta SOLO con un JSON asi: {"tema": "...", "bien": true, "respuesta": "..."}"""

FORMA = {"type": "object", "required": ["tema", "bien", "respuesta"],
         "properties": {"tema": {"type": "string", "enum": TEMAS},
                        "bien": {"type": "boolean"},
                        "respuesta": {"type": "string"}}}
_apagado_hasta = 0.0


_modelo = None


def modelo_maestro():
    """El maestro: el que diga JARVIS_MAESTRO, o el mejor que tenga Ollama."""
    global _modelo
    if QWEN:
        return QWEN
    if _modelo is None:
        try:
            with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=5) as r:
                hay = {m["name"] for m in json.loads(r.read()).get("models", [])}
            _modelo = next((m for m in PREFERIDOS if m in hay), PREFERIDOS[-1])
            print(f"🎓 Maestro: {_modelo}", flush=True)
        except Exception:
            return PREFERIDOS[-1]
    return _modelo


def _qwen(mensaje):
    nombre = modelo_maestro()
    oss = nombre.startswith("gpt-oss")
    cuerpo = {"model": nombre, "stream": False, "format": FORMA,
              # gpt-oss siempre piensa un poco antes de contestar: se le deja poquito.
              "think": "low" if oss else False,
              "messages": [{"role": "system", "content": PERSONALIDAD},
                           {"role": "user", "content": mensaje}],
              "options": {"temperature": 0.3, "num_predict": 1200 if oss else 400,
                          "num_ctx": 4096 if oss else 2048}}
    pedido = urllib.request.Request(OLLAMA + "/api/chat", json.dumps(cuerpo).encode(),
                                    {"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=240 if oss else 120) as r:
        texto = json.loads(r.read())["message"]["content"]
    m = re.search(r"\{.*\}", texto, re.S)
    if not m:
        raise ValueError("Qwen no contesto en el formato pedido")
    return json.loads(m.group(0))


COMUNES = set("""a al algo como con cual cuando de del donde el ella en era es esa ese
eso esta este esto estoy fue hay la las le lo los mas me mi muy no nos o para pero
por porque que se ser si sin sobre su sus también tengo tiene todo tu un una uno
usted y ya yo bien buenas buenos dias hola gracias señor puedo quiere desea hacer
ayudo""".split())


def es_basura(texto, maximo=60):
    """Reglas fijas, sin IA: texto revuelto o demasiado largo no cuenta como bien."""
    palabras = re.findall(r"[a-záéíóúñü]+", texto.lower())
    if not palabras or len(palabras) > maximo:
        return True
    return sum(p in COMUNES for p in palabras) / len(palabras) < 0.25


def _limpia(t):
    t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", str(t))
    return " ".join(t.split()).strip()


def conectar(criar_jarvis):
    original = criar_jarvis.responder

    def responder(modelo, tok, historia, saltos, temperatura):
        global _apagado_hasta
        propia = original(modelo, tok, historia, saltos, temperatura)
        # Examenes (temperatura baja) y Ollama apagado: Jarvis solo.
        if temperatura < 0.5 or time.time() < _apagado_hasta:
            return propia
        lineas = [l for l in historia.strip().splitlines() if l.strip()]
        pregunta = next((l[4:].strip() for l in reversed(lineas) if l.startswith("Tú:")), "")
        antes = "\n".join(lineas[-7:-1])
        try:
            r = _qwen(f"PLATICA ANTERIOR:\n{antes or '(ninguna)'}\n\n"
                      f"ANGEL DICE: {pregunta}\nJARVIS CONTESTO: {propia[:400]}")
            bien = r.get("bien") is True and not es_basura(propia)
            ideal = _limpia(r.get("respuesta", ""))
            if re.search(r"(?i)alumno|maestro|revisi[oó]n", ideal) or es_basura(ideal, 160):
                ideal = ""
            if "no tengo ese dato" in ideal.lower() and r.get("tema") in ("saludo", "platica"):
                ideal = ("A sus órdenes, señor. ¿En qué le ayudo?" if r.get("tema") == "saludo"
                         else "Le escucho, señor. Cuénteme más.")
        except Exception as e:                   # nunca tumbar la pagina
            print(f"🎓 Maestro sin conexion ({e!r}); contesta Jarvis solo.", flush=True)
            _apagado_hasta = time.time() + 120
            return propia
        modelo.confianza = 1.0                    # ya lo reviso el maestro
        tema = r.get("tema") if r.get("tema") in TEMAS else "otro"
        os.makedirs(LECCIONES, exist_ok=True)
        with open(REGISTRO, "a", encoding="utf-8") as f:
            f.write(json.dumps({"fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                "tema": tema, "bien": bien, "pregunta": pregunta,
                                "jarvis": propia, "maestro": ideal},
                               ensure_ascii=False) + "\n")
        if bien:
            print(f"🎓 {tema}: Jarvis contesto bien solo", flush=True)
            return propia
        if not ideal:
            print(f"🎓 {tema}: ni Jarvis ni el maestro dieron una buena respuesta", flush=True)
            return "Disculpe, señor, no le entendí bien. ¿Me lo dice de otra forma?"
        with open(os.path.join(LECCIONES, "maestro.txt"), "a", encoding="utf-8") as f:
            f.write(f"Tú: {pregunta}\nJarvis: {ideal}\n\n")
        print(f"🎓 {tema}: el maestro corrigio a Jarvis", flush=True)
        return ideal

    criar_jarvis.responder = responder


def avance(dias=7):
    """{tema: (bien, total)} y (bien, total) global de los ultimos dias."""
    limite = time.strftime("%Y-%m-%d", time.localtime(time.time() - dias * 86400))
    por_tema, total = {}, [0, 0]
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            for linea in f:
                try:
                    c = json.loads(linea)
                except ValueError:
                    continue
                if c.get("fecha", "") < limite:
                    continue
                b, t = por_tema.get(c.get("tema", "otro"), (0, 0))
                por_tema[c.get("tema", "otro")] = (b + bool(c.get("bien")), t + 1)
                total[0] += bool(c.get("bien"))
                total[1] += 1
    except OSError:
        pass
    return por_tema, tuple(total)
