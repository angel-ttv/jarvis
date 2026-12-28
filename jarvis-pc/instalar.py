"""Instala a Jarvis (335 M) en esta carpeta. Se puede correr otra vez sin
romper nada: lo que ya esta listo, se lo salta."""
import os
import shutil
import subprocess
import sys
import time
import webbrowser
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
CODIGO = os.path.join(AQUI, "mileen")
VENV = os.path.join(AQUI, "venv")
PY = os.path.join(VENV, *(("Scripts", "python.exe") if os.name == "nt"
                          else ("bin", "python")))
CEREBRO = os.path.join(AQUI, "cerebro", "jarvis_v0.npz")
PESO = int(os.environ.get("JARVIS_PESO", 1342573112))
DESCARGAS = os.environ.get("JARVIS_DESCARGAS",
                           os.path.join(os.path.expanduser("~"), "Downloads"))
LINK = os.environ.get("JARVIS_LINK", "")  # enlace privado, no se publica


def correr(*orden):
    subprocess.run(orden, check=True)


def buscar_descarga():
    for carpeta in (DESCARGAS, AQUI):      # Descargas o esta misma carpeta
        try:
            nombres = os.listdir(carpeta)
        except OSError:
            continue
        for n in nombres:
            ruta = os.path.join(carpeta, n)
            if (n.startswith("jarvis_v0") and n.endswith(".npz")
                    and os.path.getsize(ruta) == PESO):
                return ruta
    return None


def cerebro_listo():
    return os.path.exists(CEREBRO) and os.path.getsize(CEREBRO) == PESO


def main():
    print("[1/4] Codigo de Jarvis (GitHub)...", flush=True)
    if not os.path.isdir(os.path.join(CODIGO, ".git")):
        git = shutil.which("git") or r"C:\Program Files\Git\cmd\git.exe"
        correr(git, "clone", "https://github.com/angel-ttv/mileen.git", CODIGO)

    print("[2/4] Python de Jarvis...", flush=True)
    if not os.path.exists(PY):
        correr(sys.executable, "-m", "venv", VENV)
    correr(PY, "-m", "pip", "install", "-q", "--disable-pip-version-check",
           "numpy", "flask", "ddgs")

    print("[3/4] Cerebro de Jarvis (1.3 GB)...", flush=True)
    if not cerebro_listo():
        ruta = buscar_descarga()
        if not ruta:
            print("\n  Se va a abrir tu Google Drive en el navegador.")
            print("  Entra con tu cuenta de Drive y dale a DESCARGAR.")
            print("  Si dice que no pudo buscar virus: 'Descargar de todos modos'.")
            print("  No cierres esta ventana: cuando termine de bajar, sigo solo.\n",
                  flush=True)
            webbrowser.open(LINK)
            while not ruta:
                time.sleep(3)
                ruta = buscar_descarga()
        time.sleep(2)
        print("  Ya bajo. Lo reviso y lo acomodo...", flush=True)
        with zipfile.ZipFile(ruta) as z:
            if z.testzip():
                raise SystemExit("  El archivo bajo danado. Borralo de Descargas "
                                 "y corre esto otra vez.")
        shutil.move(ruta, CEREBRO)

    print("[4/4] Listo.\n\nJARVIS QUEDO INSTALADO.")


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, OSError) as e:
        raise SystemExit(f"\nALGO FALLO: {e}\nMandale captura a Claude.")
