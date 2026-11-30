#!/usr/bin/env python3
"""Informe semanal del bot de trading, redactado por Claude y enviado a Telegram.

Corre en la Pi (NO en el contenedor), con cron, por ejemplo los domingos 21:30 (después del cierre de la vela diaria).
1. Pide los datos al contenedor (informe_datos.py: solo lee base de datos, config sin secretos y precios públicos).
2. Claude los explica en castellano simple. Claude corre SIN herramientas ni conectores, en una carpeta vacía,
   y solo recibe esos datos (nunca el token ni claves). No puede comprar, vender ni tocar nada.
3. Se controla que Claude no haya inventado números. Si inventó o falló, se manda un resumen armado por código.
4. Se manda a Telegram (mismo bot y chat de Freqtrade) y se guarda en user_data/informes/semanal/.

Uso:
    python3 ~/trading/user_data/freqtrade-es/espanol/informe_semanal.py            manda el informe
    python3 ~/trading/user_data/freqtrade-es/espanol/informe_semanal.py --probar   solo lo muestra en pantalla
    python3 ~/trading/user_data/freqtrade-es/espanol/informe_semanal.py --sin-claude
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

TRADING = os.path.expanduser(os.environ.get("TRADING_DIR", "~/trading"))
CONFIG = os.path.join(TRADING, "user_data", "config.json")
CARPETA_INFORMES = os.path.join(TRADING, "user_data", "informes", "semanal")
DATOS_EN_CONTENEDOR = "/freqtrade/user_data/freqtrade-es/espanol/informe_datos.py"

SISTEMA = """Sos el asistente de un bot de trading de criptomonedas que corre en SIMULACIÓN (plata ficticia).
Le escribís el informe semanal a David, que NO sabe de trading. Castellano rioplatense, claro y amable.
Recibís datos en JSON. Escribí un informe de 150 a 300 palabras, en texto plano para Telegram
(sin Markdown, sin asteriscos, sin tablas; podés usar guiones para listas y algún emoji para los títulos):
1. Qué hizo el bot esta semana: operaciones abiertas y cerradas, y el resultado acumulado de la simulación.
   Si no operó, decilo y explicá por qué con la regla de compra.
   Mencioná en una frase la comisión de Binance y, si hubo operaciones, cuánto se pagó en comisiones.
2. Cómo está cada moneda frente a la regla de compra: cuánto le falta (con los porcentajes de los datos).
3. Una o dos frases sobre qué tendría que pasar para que vuelva a comprar o vender.
Reglas:
- Usá SOLO los datos. No inventes noticias, causas, predicciones ni precios futuros.
- No des recomendaciones de inversión ni sugieras pasar a plata real.
- Explicá los términos técnicos con palabras simples la primera vez (por ejemplo, qué es la media de 20 días).
- Si "simulacion" es false, avisalo en la primera línea en mayúsculas.
- No pongas firma: la firma la agrega el sistema."""
FORMATO = ("\n- Cada número que uses, copialo exactamente como aparece en los datos, con el mismo formato "
           "(mismos puntos, comas y signos). No lo conviertas, no lo redondees y no hagas cuentas nuevas.")


# ---------------------------------------------------------------- datos
def pedir_datos():
    cmd = ["docker", "compose", "-f", os.path.join(TRADING, "docker-compose.yml"), "exec", "-T", "freqtrade",
           "python3", DATOS_EN_CONTENEDOR]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        raise RuntimeError((r.stderr.strip() or r.stdout.strip() or "sin salida").splitlines()[-1][:200])
    if "error" in d:
        raise RuntimeError(d["error"])
    return d


# ---------------------------------------------------------------- claude
def _claude_bin():
    b = os.environ.get("CLAUDE_BIN", "").strip() or os.path.expanduser("~/.local/bin/claude")
    return b if os.path.isfile(b) else (shutil.which("claude") or "")


def claude_redactar(datos, timeout=240):
    """(texto | None, detalle). Claude sin herramientas, sin conectores, carpeta vacía y sin variables del sistema."""
    binario = _claude_bin()
    if not binario:
        return None, "no encontré el programa claude"
    modelo = os.environ.get("CLAUDE_MODELO", "sonnet").strip()
    entorno = {"HOME": os.path.expanduser("~"), "USER": os.environ.get("USER", ""),
               "LANG": os.environ.get("LANG", "C.UTF-8"),
               "PATH": os.path.dirname(binario) + ":/usr/local/bin:/usr/bin:/bin",
               "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}
    cmd = [binario, "-p", "--output-format", "json", "--system-prompt", SISTEMA + FORMATO,
           "--tools", "", "--strict-mcp-config", "--model", modelo]
    t0 = time.time()
    try:
        with tempfile.TemporaryDirectory(prefix="informe-claude-") as vacia:
            r = subprocess.run(cmd, input=json.dumps(datos, ensure_ascii=False, indent=1), capture_output=True,
                               text=True, timeout=timeout, cwd=vacia, env=entorno)
    except subprocess.TimeoutExpired:
        return None, f"Claude tardó más de {timeout} s"
    except Exception as e:                                          # noqa: BLE001
        return None, f"no pude ejecutar claude ({e})"
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return None, "Claude falló (" + (r.stderr.strip() or r.stdout.strip() or "sin salida").splitlines()[-1][:200] + ")"
    salida = str(d.get("result") or "").strip()
    if d.get("is_error") or r.returncode != 0 or not salida:
        return None, f"Claude falló ({salida[:200] or r.returncode})"
    return salida, f"Claude {modelo}, {time.time() - t0:.0f} s"


# ---------------------------------------------------------------- control de números
_NUMERO = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?")


def _permitidos(datos):
    texto = json.dumps(datos, ensure_ascii=False)
    ok = set()
    for n in _NUMERO.findall(texto):
        ok.add(n)
        ok.add(n.split(",")[0])                                     # la parte entera también vale
    ok.update(str(i) for i in range(0, 32))                         # días, cantidades, números de lista
    ok.update(str(a) for a in range(2020, 2031))                    # años
    return ok


def numeros_inventados(texto, datos):
    permitidos = _permitidos(datos)
    return sorted({n for n in _NUMERO.findall(texto) if n not in permitidos})


# ---------------------------------------------------------------- respaldo sin IA
def resumen_por_codigo(d):
    lineas = [f"📊 Informe semanal del bot de trading ({d['fecha']})",
              "Modo: " + ("simulación (plata ficticia)" if d.get("simulacion") else "⚠️ PLATA REAL"),
              f"Estrategia: {d.get('estrategia')} ({d.get('temporalidad')})"]
    lineas.append(f"Comisión de Binance: {d.get('comision_binance')}")
    if d.get("regla_de_compra"):
        lineas.append(f"Compra si: {d['regla_de_compra']}. Vende si: {d.get('regla_de_venta')}.")
    b = d.get("bot", {})
    if b.get("base_de_datos_encontrada"):
        lineas += ["", "🤖 El bot",
                   f"- Operaciones abiertas ahora: {b['abiertas_ahora']} (abiertas esta semana: {b['abiertas_esta_semana']})",
                   f"- Cerradas esta semana: {len(b['cerradas_esta_semana'])}"]
        for o in b["cerradas_esta_semana"]:
            lineas.append(f"  · {o['moneda']}: {o['resultado']} ({o['resultado_usdt']} USDT, {o['motivo']})")
        for o in b["detalle_abiertas"]:
            lineas.append(f"  · Abierta {o['moneda']} desde {o['desde']}: {o['ganancia_aprox']} aprox.")
        lineas.append(f"- Comisiones pagadas: {b['comisiones_pagadas_usdt']} USDT")
        lineas.append(f"- Saldo simulado: {b['saldo_aprox_hoy']} USDT (empezó con {b['saldo_inicial_simulado']}, "
                      f"{b['resultado_total_aprox']})")
    lineas += ["", "🪙 Las monedas"]
    for m in d.get("mercado", []):
        if "error" in m:
            lineas.append(f"- {m['moneda']}: sin datos ({m['error']})")
            continue
        extra = ""
        claves = [k for k in m if k.startswith("precio_vs_media_") or (k.startswith("media_") and "_vs_" in k)]
        if claves:
            extra = " | " + ", ".join(f"{k.replace('_', ' ')}: {m[k]}" for k in claves)
            extra += " → " + ("COMPRARÍA" if m.get("compraria_hoy") else "no compra")
        lineas.append(f"- {m['moneda']}: {m['precio']} (7 días: {m['cambio_7_dias']}){extra}")
    return "\n".join(lineas)


# ---------------------------------------------------------------- telegram
def enviar_telegram(texto):
    with open(CONFIG, encoding="utf-8") as f:
        tg = json.load(f).get("telegram", {})
    token, chat = str(tg.get("token", "")).strip(), str(tg.get("chat_id", "")).strip()
    if not token or not chat:
        raise RuntimeError("no encontré token o chat_id de Telegram en config.json")
    partes = [texto[i:i + 3900] for i in range(0, len(texto), 3900)]
    for p in partes:
        cuerpo = urllib.parse.urlencode({"chat_id": chat, "text": p, "disable_web_page_preview": "true"}).encode()
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", cuerpo, timeout=30) as r:
            if not json.loads(r.read()).get("ok"):
                raise RuntimeError("Telegram rechazó el mensaje")


def guardar(texto, datos):
    os.makedirs(CARPETA_INFORMES, exist_ok=True)
    nombre = time.strftime("%Y-%m-%d")
    with open(os.path.join(CARPETA_INFORMES, nombre + ".txt"), "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    with open(os.path.join(CARPETA_INFORMES, nombre + "_datos.json"), "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    return os.path.join(CARPETA_INFORMES, nombre + ".txt")


# ---------------------------------------------------------------- principal
def main():
    probar = "--probar" in sys.argv
    try:
        datos = pedir_datos()
    except Exception as e:                                          # noqa: BLE001
        aviso = f"⚠️ No pude armar el informe semanal: {e}"
        print(aviso)
        if not probar:
            enviar_telegram(aviso)
        return 1

    texto, detalle = (None, "pedido sin Claude") if "--sin-claude" in sys.argv else claude_redactar(datos)
    if texto:
        malos = numeros_inventados(texto, datos)
        if malos:
            detalle = f"descarté el texto de Claude: números que no están en los datos ({', '.join(malos[:5])})"
            texto = None
    if texto:
        texto += "\n\n— Redactado por Claude (Anthropic) con los datos del bot. No es asesoramiento financiero."
    else:
        texto = resumen_por_codigo(datos) + f"\n\n(Resumen automático sin IA: {detalle})"
    print(f"[informe] {detalle}")

    ruta = guardar(texto, datos)
    print(texto)
    print(f"\n[informe] guardado en {ruta}")
    if not probar:
        enviar_telegram(texto)
        print("[informe] enviado a Telegram")
    return 0


if __name__ == "__main__":
    sys.exit(main())
