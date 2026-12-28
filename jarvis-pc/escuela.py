"""Los agentes de KING le dan clases a Jarvis.

Por cada leccion:
  1. El agente saca informacion real de Wikipedia.
  2. Con eso escribe una pregunta y su respuesta correcta (usa Qwen, local).
  3. El Revisor checa que la leccion sea verdad; si no, se tira.
  4. Jarvis contesta con su propio cerebro y se le pone calificacion.
Lo aprobado se guarda en  cerebro/lecciones/agentes.txt  y Jarvis lo aprende
la proxima vez que lo entrenes en Colab.

Solo usa Qwen (licencia Apache 2.0): Claude, ChatGPT y Gemini no permiten
usar sus respuestas para entrenar una IA que compita con ellos.
"""
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
CEREBRO = os.path.join(AQUI, "cerebro")
SALIDA = os.path.join(CEREBRO, "lecciones")
OLLAMA = os.environ.get("JARVIS_OLLAMA", "http://localhost:11434")
QWEN = os.environ.get("JARVIS_MAESTRO", "qwen3.5:9b")

MATERIAS = {
    "investigador": ("cultura general y ciencia", """Fotosíntesis|Sistema solar|
Revolución mexicana|Chichén Itzá|Mar Caribe|Gravedad|ADN|Volcán|Ciclo del agua|Luna|
Independencia de México|Cultura maya|Arrecife de coral|Vacuna|Terremoto|Huracán|
Miguel Hidalgo|Frida Kahlo|Octavio Paz|Cenote|Sargazo|Célula|Átomo|Corazón|Cerebro"""),
    "estratega": ("negocios y ventas", """Mercadotecnia|Cliente|Marca|Publicidad|
Comercio electrónico|Emprendimiento|Empresa|Competencia económica|Franquicia|Proveedor|
Plan de negocios|Logística|Inventario|Investigación de mercado|Redes sociales|
Atención al cliente|Segmentación de mercado|Venta|Startup|Oferta y demanda"""),
    "desarrollador": ("programación y tecnología", """Python|HTML|JavaScript|Algoritmo|
Base de datos|Inteligencia artificial|Red neuronal artificial|Internet|Servidor|GitHub|
Software libre|Sistema operativo|Linux|Navegador web|Aplicación móvil|Ciberseguridad|
Lenguaje de programación|Computación en la nube|Unidad de procesamiento gráfico|CSS"""),
    "finanzas": ("dinero y finanzas", """Dinero|Ahorro|Inflación|Interés|Presupuesto|
Contabilidad|Crédito|Impuesto|Banco|Inversión|Bolsa de valores|Tarjeta de crédito|
Costo|Utilidad|Flujo de caja|Punto muerto|Peso mexicano|Factura|Banco de México|Deuda"""),
}
MATERIAS = {a: (m, [t.strip() for t in ts.replace("\n", "").split("|")])
            for a, (m, ts) in MATERIAS.items()}

LECCION = {"type": "object", "required": ["pregunta", "respuesta"],
           "properties": {"pregunta": {"type": "string"},
                          "respuesta": {"type": "string"}}}
REVISION = {"type": "object", "required": ["es_verdad", "se_entiende"],
            "properties": {"es_verdad": {"type": "boolean"},
                           "se_entiende": {"type": "boolean"}}}
NOTA = {"type": "object", "required": ["nota"],
        "properties": {"nota": {"type": "integer"}}}


def qwen(sistema, mensaje, forma, creatividad):
    cuerpo = {"model": QWEN, "stream": False, "think": False, "format": forma,
              "messages": [{"role": "system", "content": sistema},
                           {"role": "user", "content": mensaje}],
              "options": {"temperature": creatividad, "num_predict": 400,
                          "num_ctx": 4096}}
    # Si Ángel le habla a Jarvis, esta clase se corta y se repite después.
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "entrenar"))
    from turno import pedir
    texto = pedir(OLLAMA + "/api/chat", cuerpo, 600)["message"]["content"]
    m = re.search(r"\{.*\}", texto, re.S)
    if not m:
        raise ValueError("Qwen no contestó en el formato pedido")
    return json.loads(m.group(0))


def numeros(texto):
    return set(re.findall(r"\d+", re.sub(r"(?<=\d)[.,\s](?=\d{3})", "", texto)))


def problema(pregunta, respuesta, fuente):
    """Revisiones fijas, sin IA. Regresa que esta mal, o None."""
    if not 8 <= len(pregunta) <= 200 or not 25 <= len(respuesta) <= 450:
        return "largo inadecuado"
    if re.search(r"Tú:|Jarvis:|[*#`{}]", pregunta + respuesta):
        return "formato raro"
    if re.search(r"(?i)\b(seg[uú]n (el|la) (texto|fuente)|el texto|la fuente)\b",
                 pregunta + respuesta):
        return "habla de «el texto»"
    if numeros(respuesta) - numeros(fuente):
        return "trae números que no están en la fuente"
    return None


def clase(agente, tema, buscar, jarvis):
    materia = MATERIAS[agente][0]
    hallado = buscar(tema)
    if not hallado:
        return {"agente": agente, "tema": tema, "aprobada": False,
                "motivo": "sin fuente"}
    fuente = hallado["texto"][:2500]
    tipo = random.choice(["qué es", "para qué sirve o por qué importa",
                          "un dato concreto", "una duda que tendría un principiante"])
    leccion = qwen(
        f"Eres el agente {agente.upper()} de KING AI y le das clase de {materia} a "
        "Jarvis, una IA pequeña que está aprendiendo español. Usa SOLO lo que dice la "
        "información que te dan; no agregues datos. Escribe en español de México, "
        "claro y natural, como en una plática. No menciones que hay un texto.",
        f"INFORMACIÓN:\n{fuente}\n\nEscribe una pregunta que haría una persona sobre "
        f"«{tema}» ({tipo}) y su respuesta correcta en una o dos frases cortas.",
        LECCION, 0.8)
    pregunta = " ".join(str(leccion.get("pregunta", "")).split())
    respuesta = " ".join(str(leccion.get("respuesta", "")).split())
    c = {"agente": agente, "tema": tema, "pregunta": pregunta, "respuesta": respuesta,
         "fuente": hallado.get("fuente"), "aprobada": False}
    mal = problema(pregunta, respuesta, fuente)
    if mal:
        return {**c, "motivo": mal}
    # Dos revisiones separadas: si van juntas, una mala respuesta de Jarvis
    # hace que se rechace una leccion buena.
    r = qwen(
        "Eres el REVISOR de KING AI, estricto y justo. Compara la RESPUESTA contra la "
        "INFORMACIÓN. es_verdad: true si todo lo que dice está respaldado por la "
        "información, aunque use otras palabras; false si agrega o cambia algún dato. "
        "se_entiende: true si contesta la pregunta y está bien escrita.",
        f"INFORMACIÓN:\n{fuente}\n\nPREGUNTA: {pregunta}\nRESPUESTA: {respuesta}",
        REVISION, 0.0)
    c["aprobada"] = r["es_verdad"] is True and r["se_entiende"] is True
    if not c["aprobada"]:
        return {**c, "motivo": "el Revisor la rechazó"}
    c["jarvis"] = jarvis(pregunta)
    n = qwen(
        "Eres maestro y calificas a un alumno de 0 a 10 comparando con la respuesta "
        "correcta. 10: dice lo mismo aunque con otras palabras. 5: acierta solo una "
        "parte. 0: no tiene sentido, está incompleta o es falsa.",
        f"PREGUNTA: {pregunta}\nRESPUESTA CORRECTA: {respuesta}\nRESPUESTA DEL ALUMNO: "
        f"{c['jarvis'][:500]}", NOTA, 0.0)
    c["nota"] = max(0, min(10, int(n["nota"])))
    c["motivo"] = "ok"
    return c


def despertar_jarvis():
    sys.path.insert(0, os.path.join(AQUI, "mileen"))
    os.environ["JARVIS_CARPETA"] = CEREBRO
    from criar_jarvis import responder
    from gpt import GPT
    from tokenizador import Tokenizador
    tok = Tokenizador.cargar(os.path.join(CEREBRO, "tokenizador.json"))
    for n in ("jarvis_platica.npz", "jarvis_v0.npz"):
        ruta = os.path.join(CEREBRO, n)
        if os.path.exists(ruta):
            modelo = GPT.cargar(ruta)
            break
    else:
        raise SystemExit("Falta el cerebro de Jarvis. Corre «1 INSTALAR JARVIS».")
    saltos = {i for i, p in enumerate(tok.vocabulario) if "\n" in p}
    print(f"Jarvis está en su lugar ({n}).")
    return lambda p: responder(modelo, tok, f"Tú: {p}\n", saltos, 0.3)


def main():
    cuantas = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=10) as r:
            hay = [m["name"] for m in json.loads(r.read())["models"]]
    except (urllib.error.URLError, OSError):
        raise SystemExit("Ollama está apagado. Ábrelo (menú Inicio > Ollama) y vuelve "
                         "a correr esto.")
    if QWEN not in hay:
        raise SystemExit(f"Falta el maestro. En PowerShell corre: ollama pull {QWEN}")
    jarvis = despertar_jarvis()
    from investigar import wikipedia

    os.makedirs(SALIDA, exist_ok=True)
    registro = os.path.join(SALIDA, "clases.jsonl")
    vistos = {}
    if os.path.exists(registro):
        for linea in open(registro, encoding="utf-8"):
            try:
                v = json.loads(linea)
                vistos[v["agente"], v["tema"]] = vistos.get((v["agente"], v["tema"]), 0) + 1
            except (ValueError, KeyError):
                pass
    # Se turnan los agentes, y cada uno da primero los temas menos vistos.
    planes = {a: sorted(ts, key=lambda t: (vistos.get((a, t), 0), random.random()))
              for a, (_, ts) in MATERIAS.items()}
    aprobadas, fallas, t0 = 0, 0, time.time()
    print(f"{cuantas} clases. Puedes cerrar la ventana cuando quieras: cada "
          "lección se guarda al momento.\n")
    for i in range(cuantas):
        agente = list(planes)[i % len(planes)]
        tema = planes[agente][(i // len(planes)) % len(planes[agente])]
        try:
            c = clase(agente, tema, wikipedia, jarvis)
            fallas = 0
        except (OSError, ValueError, KeyError, TypeError) as e:
            fallas += 1
            print(f"[{i + 1}/{cuantas}] {agente}: {tema}: falló ({e})", flush=True)
            if fallas >= 5:
                raise SystemExit("Cinco fallas seguidas. Mándale captura a Claude.")
            time.sleep(5)
            continue
        c["fecha"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        if c["aprobada"]:
            aprobadas += 1
            with open(os.path.join(SALIDA, "agentes.txt"), "a", encoding="utf-8") as f:
                f.write(f"Tú: {c['pregunta']}\nJarvis: {c['respuesta']}\n\n")
        with open(registro, "a", encoding="utf-8") as f:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
        print(f"[{i + 1}/{cuantas}] {agente.upper()} · {tema} · "
              + (f"Jarvis sacó {c['nota']}/10 · " if "nota" in c else "")
              + ("✅ lección guardada" if c["aprobada"] else f"❌ {c['motivo']}"),
              flush=True)
        if "jarvis" in c:
            print(f"    Pregunta: {c['pregunta']}\n    Correcta: {c['respuesta']}\n"
                  f"    Jarvis:   {c['jarvis'][:160]}", flush=True)
    print(f"\nFin de clases: {aprobadas} lecciones nuevas en "
          f"{(time.time() - t0) / 60:.0f} minutos.")


if __name__ == "__main__":
    main()
