"""Prende la pagina de Jarvis con todo lo de esta carpeta:
control de la PC, informes, maestro (Qwen), personalidad y voz de hombre.
No cambia nada dentro de la carpeta mileen: los cambios se hacen al cargarla."""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
MILEEN = os.path.join(AQUI, "mileen")
sys.path[:0] = [MILEEN, AQUI]

import celular  # noqa: E402
import control_pc  # noqa: E402
import criar_jarvis  # noqa: E402
import herramientas  # noqa: E402
import informes  # noqa: E402
import maestro  # noqa: E402
import rapido  # noqa: E402
import ventas_pos  # noqa: E402

_usar = herramientas.usar


def usar(texto, ctx=None):
    # Informes (agentes -> KING -> Jarvis): solo para quien esta en esta PC.
    if texto and control_pc.es_de_esta_pc():
        try:                                      # KING: tiendas del punto de venta
            tienda = ventas_pos.atender(texto)
        except Exception as e:
            print(f"ventas_pos: {e!r}", flush=True)
            tienda = "No pude abrir la libreta de tiendas de KING, señor."
        if tienda:
            return {"respuesta": tienda, "herramienta": "king", "fuente": None}
        try:
            informe = informes.atender(control_pc.plano(texto))
        except Exception as e:                    # que nunca tumbe la pagina
            print(f"informes: {e!r}", flush=True)
            informe = "No pude leer los datos de KING, señor."
        if informe:
            return {"respuesta": informe, "herramienta": "informe", "fuente": None}
    respuesta = control_pc.ordenar(texto)
    if respuesta:
        return {"respuesta": respuesta, "herramienta": "pc", "fuente": None}
    return _usar(texto, ctx)


herramientas.usar = usar
# Esta PC, o tu celular por Tailscale ya con contraseña.
control_pc.es_de_esta_pc = celular.autorizado
maestro.conectar(criar_jarvis)
rapido.conectar(criar_jarvis)      # contesta al momento; el maestro revisa después

ruta = os.path.join(MILEEN, "voz_jarvis.py")
with open(ruta, encoding="utf-8") as f:
    codigo = f.read()
CAMBIOS = [
    # Voz de hombre: la primera voz masculina en español que tenga el navegador.
    ("const v=speechSynthesis.getVoices().find(v=>v.lang.startsWith('es'));",
     "const vs=speechSynthesis.getVoices().filter(v=>v.lang.startsWith('es'));"
     "const v=vs.find(v=>/jorge|ra[uú]l|pablo|[aá]lvaro|dar[ií]o|gonzalo|tom[aá]s|"
     "gerardo|liberto|emilio|male/i.test(v.name))||vs[0];"),
    # Saludo al abrir.
    ("/* ---------- Menú ---------- */",
     "(async()=>{try{if(sessionStorage.getItem('saludo'))return;"
     "sessionStorage.setItem('saludo','1');}catch(e){}"
     "try{const r=await fetch('/saludo');const j=await r.json();"
     "if(j.respuesta){burbuja(j.respuesta,'jarvis');"
     # El navegador no deja hablar hasta que tocas la pagina: espera el primer clic o tecla.
     "const ua=navigator.userActivation;"
     "if(ua&&!ua.hasBeenActive){const h=()=>{removeEventListener('pointerdown',h,true);"
     "removeEventListener('keydown',h,true);setTimeout(()=>decir(j.respuesta),50);};"
     "addEventListener('pointerdown',h,true);addEventListener('keydown',h,true);}"
     "else decir(j.respuesta);}}catch(e){}})();\n"
     "/* ---------- Menú ---------- */"),
    # Oido: decir «Jarvis» para hablarle (lo que dice esta en oido.js).
    ("/* ---------- Menú ---------- */",
     open(os.path.join(AQUI, "oido.js"), encoding="utf-8").read() + "\n/* ---------- Menú ---------- */"),
    ('if __name__ == "__main__":',
     '__import__("personalidad").conectar(app)\n__import__("celular").conectar(app)\nif __name__ == "__main__":'),
]
for viejo, nuevo in CAMBIOS:
    if codigo.count(viejo) == 1:
        codigo = codigo.replace(viejo, nuevo)
    else:
        print(f"⚠️ No pude aplicar un ajuste ({viejo[:40]}…); sigo sin él.", flush=True)
print("🖥️ Control de la PC, 📋 informes y 🎓 maestro: listos", flush=True)
exec(compile(codigo, ruta, "exec"), {"__name__": "__main__", "__file__": ruta})
