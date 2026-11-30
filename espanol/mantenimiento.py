"""/actualizar, /revertir y /reiniciar desde Telegram (como en los otros bots).

/actualizar            muestra si hay una versión nueva en GitHub (dady1984/freqtrade-es) y qué cambió
/actualizar confirmar  la baja, la PRUEBA con probar.py, guarda la actual en .anterior/ y reinicia
/revertir confirmar    vuelve a la versión guardada en .anterior/ y reinicia
/reiniciar confirmar   reinicia Freqtrade

Reiniciar = Freqtrade se apaga ordenadamente (como con Ctrl+C) y Docker lo vuelve a levantar solo
(restart: unless-stopped en docker-compose.yml). Solo se actualiza lo nuestro (espanol/ y estrategias/);
config.json, la base de datos y la imagen de Freqtrade no se tocan.
"""
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request

REPO = os.environ.get("FREQTRADE_ES_REPO", "dady1984/freqtrade-es")
RAMA = os.environ.get("FREQTRADE_ES_RAMA", "main")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # .../user_data/freqtrade-es
CARPETAS = ("espanol", "estrategias")                                      # lo que se reemplaza al actualizar
ANTERIOR = os.path.join(BASE, ".anterior")
ARCHIVO_VERSION = os.path.join(BASE, ".version_instalada")


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "freqtrade-es", "Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN", "").strip()                    # solo si algún día el repo es privado
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def version_instalada():
    try:
        with open(ARCHIVO_VERSION, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def ultima_version():
    """(sha, mensaje, fecha) del último cambio en GitHub."""
    d = json.loads(_get(f"https://api.github.com/repos/{REPO}/commits/{RAMA}"))
    return d["sha"], d["commit"]["message"].split("\n")[0], d["commit"]["committer"]["date"][:10]


def _probar(carpeta):
    """Corre probar.py de la versión nueva. Devuelve (ok, detalle)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(carpeta, "espanol", "probar.py")],
                           capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return False, "la prueba tardó demasiado"
    ok = r.returncode == 0 and "OK:" in r.stdout
    detalle = (r.stderr.strip() or r.stdout.strip()).splitlines()[-1:] or ["sin salida"]
    return ok, detalle[0][:300]


def actualizar(sha):
    """Baja la versión `sha`, la prueba y la instala. Devuelve (ok, mensaje). No reinicia."""
    datos = _get(f"https://api.github.com/repos/{REPO}/tarball/{sha}", timeout=60)
    with tempfile.TemporaryDirectory(prefix="ftes-") as tmp:
        with tarfile.open(fileobj=io.BytesIO(datos), mode="r:gz") as tar:
            try:
                tar.extractall(tmp, filter="data")
            except TypeError:                                        # Python sin el parámetro filter
                tar.extractall(tmp)
        raiz = os.path.join(tmp, os.listdir(tmp)[0])
        if not os.path.isfile(os.path.join(raiz, "espanol", "iniciar.py")):
            return False, "la versión nueva no tiene espanol/iniciar.py"
        ok, detalle = _probar(raiz)
        if not ok:
            return False, f"la versión nueva no pasó la prueba: {detalle}"
        if os.path.isdir(ANTERIOR):
            shutil.rmtree(ANTERIOR)
        os.makedirs(ANTERIOR)
        for c in CARPETAS:
            if os.path.isdir(os.path.join(BASE, c)):
                shutil.copytree(os.path.join(BASE, c), os.path.join(ANTERIOR, c))
        with open(os.path.join(ANTERIOR, ".version"), "w", encoding="utf-8") as f:
            f.write(version_instalada())
        for c in CARPETAS:
            if os.path.isdir(os.path.join(raiz, c)):
                if os.path.isdir(os.path.join(BASE, c)):
                    shutil.rmtree(os.path.join(BASE, c))
                shutil.copytree(os.path.join(raiz, c), os.path.join(BASE, c))
        if os.path.isfile(os.path.join(raiz, "README.md")):
            shutil.copy2(os.path.join(raiz, "README.md"), os.path.join(BASE, "README.md"))
    with open(ARCHIVO_VERSION, "w", encoding="utf-8") as f:
        f.write(sha)
    return True, "instalada"


def revertir():
    """Vuelve a la versión guardada en .anterior/. Devuelve (ok, mensaje). No reinicia."""
    if not os.path.isdir(os.path.join(ANTERIOR, "espanol")):
        return False, "no hay una versión anterior guardada"
    for c in CARPETAS:
        if os.path.isdir(os.path.join(ANTERIOR, c)):
            if os.path.isdir(os.path.join(BASE, c)):
                shutil.rmtree(os.path.join(BASE, c))
            shutil.copytree(os.path.join(ANTERIOR, c), os.path.join(BASE, c))
    try:
        with open(os.path.join(ANTERIOR, ".version"), encoding="utf-8") as f:
            previa = f.read().strip()
        with open(ARCHIVO_VERSION, "w", encoding="utf-8") as f:
            f.write(previa)
    except OSError:
        pass
    shutil.rmtree(ANTERIOR)
    return True, "revertida"


def reiniciar(demora=3):
    """Apaga Freqtrade ordenadamente (SIGTERM, como Ctrl+C); Docker lo vuelve a levantar."""
    def _apagar():
        time.sleep(demora)
        os.kill(os.getpid(), signal.SIGTERM)
    threading.Thread(target=_apagar, daemon=True).start()
