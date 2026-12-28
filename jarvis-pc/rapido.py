"""Jarvis contesta al momento con su cerebro rápido.

Antes: contestaba su cerebro de 335M y luego se ESPERABA a que Qwen (el maestro,
muchísimo más grande) revisara cada respuesta.
Ahora: contesta el cerebro rápido, y el maestro revisa después, cuando ya no
estás platicando. Mientras platicas, los agentes y las lecciones se hacen a un lado.

Qué cerebro usa: el que diga  cerebro/cerebro_rapido.txt , o el primero que haya
de esta lista. Si no hay ninguno o Ollama está apagado, todo sigue como antes.
Los exámenes de tu Jarvis de 335M no pasan por aquí: ahí contesta él solo.
"""
import json
import os
import queue
import re
import sys
import threading
import time
import urllib.request

import maestro

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(AQUI, "entrenar"))
import turno  # noqa: E402

ELEGIDO = os.path.join(AQUI, "cerebro", "cerebro_rapido.txt")
LISTA = ["jarvis-fuerte", "jarvis-rapido"]
SISTEMA = ("Eres Jarvis, el asistente personal que creó Ángel. Hablas español de México, de usted, "
           "y le dices «señor». Eres elegante, tranquilo y leal, con humor fino y poquito. Contestas "
           "en una a tres frases cortas, sin listas. Si no sabes algo o no puedes saberlo, lo dices "
           "y no inventas. Nunca digas que ya hiciste algo.")
por_revisar = queue.Queue(maxsize=200)
_modelo, _buscado = None, 0.0


def _post(ruta, cuerpo, espera):
    p = urllib.request.Request(maestro.OLLAMA + ruta, json.dumps(cuerpo).encode(),
                               {"Content-Type": "application/json"})
    with urllib.request.urlopen(p, timeout=espera) as r:
        return json.loads(r.read())


def cerebro():
    global _modelo, _buscado
    if _modelo or time.time() - _buscado < 30:
        return _modelo
    _buscado = time.time()
    try:
        with urllib.request.urlopen(maestro.OLLAMA + "/api/tags", timeout=3) as r:
            hay = {m["name"].removesuffix(":latest") for m in json.loads(r.read())["models"]}
    except Exception:
        return None
    try:
        with open(ELEGIDO, encoding="utf-8-sig") as f:
            lista = [f.read().strip()] + LISTA
    except OSError:
        lista = LISTA
    _modelo = next((m for m in lista if m in hay), None)
    if _modelo:
        print(f"⚡ Cerebro rápido: {_modelo}", flush=True)
    return _modelo


def limpiar(t):
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S)
    t = re.sub(r"[*#`_]{1,3}", "", t)
    return maestro._limpia(t)


def mensajes(historia):
    lineas = [l for l in historia.strip().splitlines() if l.startswith(("Tú:", "Jarvis:"))][-9:]
    while lineas and not lineas[0].startswith("Tú:"):
        lineas.pop(0)
    return [{"role": "user", "content": l[3:].strip()} if l.startswith("Tú:")
            else {"role": "assistant", "content": l[7:].strip()} for l in lineas]


def contestar(historia):
    m = cerebro()
    platica = mensajes(historia)
    if not m or not platica:
        return None
    t0 = time.time()
    r = _post("/api/chat", {"model": m, "stream": False, "think": False, "keep_alive": -1,
                            "messages": [{"role": "system", "content": SISTEMA}] + platica,
                            "options": {"temperature": 0.4, "num_predict": 160,
                                        "num_ctx": 2048}}, 60)
    texto = limpiar(r["message"]["content"])
    print(f"⚡ {time.time() - t0:.1f} s · {platica[-1]['content'][:50]!r} -> {texto[:70]!r}",
          flush=True)
    return texto or None


def calentar():
    """Carga el cerebro al prender, para que la primera respuesta no tarde."""
    for _ in range(20):
        if cerebro():
            try:
                _post("/api/chat", {"model": _modelo, "messages": [], "keep_alive": -1}, 120)
            except Exception as e:
                print(f"⚡ No pude cargar el cerebro rápido ({e!r})", flush=True)
            return
        time.sleep(30)


def revisar():
    """El maestro revisa después, cuando nadie platica, y de ahí salen lecciones."""
    while True:
        pregunta, antes, dicho = por_revisar.get()
        try:
            r = turno.pedir(maestro.OLLAMA + "/api/chat", {
                "model": maestro.modelo_maestro(), "stream": False, "format": maestro.FORMA,
                "think": "low" if maestro.modelo_maestro().startswith("gpt-oss") else False,
                "messages": [{"role": "system", "content": maestro.PERSONALIDAD},
                             {"role": "user", "content":
                              f"PLATICA ANTERIOR:\n{antes or '(ninguna)'}\n\n"
                              f"ANGEL DICE: {pregunta}\nJARVIS CONTESTO: {dicho[:400]}"}],
                "options": {"temperature": 0.3, "num_predict": 1200, "num_ctx": 4096}})
            r = json.loads(re.search(r"\{.*\}", r["message"]["content"], re.S).group(0))
            ideal = maestro._limpia(r.get("respuesta", ""))
            tema = r.get("tema") if r.get("tema") in maestro.TEMAS else "otro"
            bien = r.get("bien") is True
            os.makedirs(maestro.LECCIONES, exist_ok=True)
            with open(maestro.REGISTRO, "a", encoding="utf-8") as f:
                f.write(json.dumps({"fecha": time.strftime("%Y-%m-%dT%H:%M:%S"), "tema": tema,
                                    "bien": bien, "pregunta": pregunta, "jarvis": dicho,
                                    "maestro": ideal}, ensure_ascii=False) + "\n")
            print(f"🎓 {tema}: " + ("estuvo bien" if bien else "el maestro lo corrigió"),
                  flush=True)
        except Exception as e:                        # nunca tumbar la página
            print(f"🎓 No se pudo revisar ({e!r})", flush=True)


def conectar(criar_jarvis):
    como_antes = criar_jarvis.responder

    def responder(modelo, tok, historia, saltos, temperatura):
        if temperatura < 0.5:                         # examen: contesta él solo
            return como_antes(modelo, tok, historia, saltos, temperatura)
        turno.avisar()
        try:
            texto = contestar(historia)
        except Exception as e:
            print(f"⚡ El cerebro rápido falló ({e!r}); contesto como antes.", flush=True)
            texto = None
        if not texto:
            return como_antes(modelo, tok, historia, saltos, temperatura)
        turno.avisar()
        modelo.confianza = 1.0
        lineas = [l for l in historia.strip().splitlines() if l.strip()]
        try:
            por_revisar.put_nowait((lineas[-1][3:].strip(), "\n".join(lineas[-7:-1]), texto))
        except queue.Full:
            pass
        return texto

    criar_jarvis.responder = responder
    threading.Thread(target=calentar, daemon=True).start()
    threading.Thread(target=revisar, daemon=True).start()
