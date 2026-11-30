"""'Estoy vivo' del bot de trading, como en los otros bots de la Pi.

1. Externo (healthchecks.io): cada 2 minutos avisa en silencio que Freqtrade sigue dando vueltas.
   Si la Pi se apaga, se queda sin internet, el contenedor se cae, el bot se cuelga o queda detenido
   (/detener) más de 10 minutos, healthchecks.io te avisa a vos. Por Telegram no manda nada.
   Se activa poniendo la dirección del chequeo en  ~/trading/user_data/healthcheck_url.txt
   (se lee en cada aviso: no hace falta reiniciar). Sin ese archivo, queda desactivado.

2. Opcional, APAGADO por defecto: "🩺 Sigo vivo" diario por Telegram a las 21:15 (Argentina), con qué monedas
   cumplen la regla de compra, operaciones abiertas y ganancia cerrada.
   Se prende creando el archivo  ~/trading/user_data/latido_diario  (vacío); se apaga borrándolo.

Solo lee: no compra, no vende y no cambia nada del bot.
"""
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

USER_DATA = "/freqtrade/user_data"
ARCHIVO_URL = os.path.join(USER_DATA, "healthcheck_url.txt")
ARCHIVO_CON_LATIDO = os.path.join(USER_DATA, "latido_diario")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # .../freqtrade-es
ARCHIVO_ULTIMO = os.path.join(BASE, ".ultimo_latido")
ARGENTINA = timezone(timedelta(hours=-3))                                 # sin horario de verano
HORA_LATIDO = (21, 15)
SIN_VUELTAS_MAX = 10 * 60                                                 # 10 min sin procesar = falla

_estado = {"ultima_vuelta": 0.0, "bot": None, "hilo": False}


# ---------------------------------------------------------------- utilidades
def _post(url, datos, timeout=10):
    try:
        req = urllib.request.Request(url, data=datos, method="POST")
        urllib.request.urlopen(req, timeout=timeout).close()
        return True
    except Exception as e:                                          # noqa: BLE001
        print(f"[salud] aviso falló: {e}", flush=True)
        return False


def _en_segundo_plano(func, *args):
    threading.Thread(target=func, args=args, daemon=True).start()


def _num(x, dec=2):
    t = f"{abs(x):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if x < 0 and t.strip("0,.") else "") + t


def _es_uno(valor):
    try:
        return float(valor) == 1.0                                  # NaN (vela sin señal) -> False
    except (TypeError, ValueError):
        return False


def _version():
    try:
        with open(os.path.join(BASE, ".version_instalada"), encoding="utf-8") as f:
            return f.read().strip()[:7] or "?"
    except OSError:
        return "?"


# ---------------------------------------------------------------- 1. healthchecks.io
def _url_healthcheck():
    try:
        with open(ARCHIVO_URL, encoding="utf-8") as f:
            url = f.read().strip().rstrip("/")
        return url if url.startswith("https://") else ""
    except OSError:
        return ""


def _hilo_healthcheck():
    while True:
        try:
            url = _url_healthcheck()
            if url:
                quieto = time.time() - _estado["ultima_vuelta"]
                if _estado["ultima_vuelta"] and quieto > SIN_VUELTAS_MAX:
                    _post(url + "/fail", f"Freqtrade no procesa hace {quieto / 60:.0f} min "
                                         "(detenido con /detener o colgado)".encode())
                elif _estado["ultima_vuelta"]:
                    _post(url, b"ok")
        except Exception as e:                                      # noqa: BLE001
            print(f"[salud] error en el hilo: {e}", flush=True)
        time.sleep(120)


# ---------------------------------------------------------------- 2. latido diario
def _ya_mando_hoy(hoy):
    try:
        with open(ARCHIVO_ULTIMO, encoding="utf-8") as f:
            return f.read().strip() == hoy
    except OSError:
        return False


def _marcar_hoy(hoy):
    try:
        with open(ARCHIVO_ULTIMO, "w", encoding="utf-8") as f:
            f.write(hoy)
    except OSError:
        pass


def mensaje_latido(bot, ahora):
    """Arma el 'Sigo vivo'. Corre en el hilo principal de Freqtrade (acceso seguro a la base)."""
    from freqtrade.persistence import Trade
    lineas = [f"🩺 Sigo vivo ({ahora:%d/%m %H:%M}) · versión {_version()}"]
    try:
        pares = list(bot.active_pair_whitelist)
        tf = bot.strategy.timeframe
        cumplen = []
        for par in pares:
            df, _ = bot.dataprovider.get_analyzed_dataframe(par, tf)
            if df is not None and len(df) and _es_uno(df.iloc[-1].get("enter_long")):
                cumplen.append(par.split("/")[0])
        nombres = ", ".join(p.split("/")[0] for p in pares)
        if cumplen:
            lineas.append(f"Revisé el cierre del día ({nombres}): cumplen la regla de compra {', '.join(cumplen)}.")
        else:
            lineas.append(f"Revisé el cierre del día ({nombres}): ninguna cumple la regla de compra.")
    except Exception as e:                                          # noqa: BLE001
        lineas.append(f"No pude revisar las señales ({type(e).__name__}).")
    try:
        abiertas = Trade.get_open_trades()
        txt = f"Operaciones abiertas: {len(abiertas)}"
        if abiertas:
            txt += " (" + ", ".join(t.pair.split("/")[0] for t in abiertas) + ")"
        lineas.append(txt)
    except Exception:                                               # noqa: BLE001
        pass
    try:
        lineas.append(f"Ganancia cerrada total: {_num(Trade.get_total_closed_profit())} "
                      f"{bot.config.get('stake_currency', 'USDT')}")
    except Exception:                                               # noqa: BLE001
        pass
    if bot.config.get("dry_run", True):
        lineas.append("Modo: simulación (plata ficticia)")
    else:
        lineas.append("⚠️ Modo: PLATA REAL")
    return "\n".join(lineas)


def _enviar_telegram(config, texto):
    tg = config.get("telegram", {})
    if not tg.get("enabled") or not tg.get("token") or not tg.get("chat_id"):
        return
    datos = urllib.parse.urlencode({"chat_id": str(tg["chat_id"]).strip(), "text": texto}).encode()
    _post(f"https://api.telegram.org/bot{str(tg['token']).strip()}/sendMessage", datos, timeout=30)


def _quizas_latido(bot):
    ahora = datetime.now(ARGENTINA)
    hoy = ahora.date().isoformat()
    if (ahora.hour, ahora.minute) < HORA_LATIDO or _estado.get("hoy") == hoy:
        return
    _estado["hoy"] = hoy                                            # no volver a mirar los archivos hasta mañana
    if not os.path.exists(ARCHIVO_CON_LATIDO) or _ya_mando_hoy(hoy):
        return
    _marcar_hoy(hoy)
    texto = mensaje_latido(bot, ahora)
    _en_segundo_plano(_enviar_telegram, bot.config, texto)


# ---------------------------------------------------------------- enganche
def aplicar():
    """Envuelve FreqtradeBot.process: después de cada vuelta, marca 'vivo' (y, si está prendido, el latido diario)."""
    from freqtrade.freqtradebot import FreqtradeBot
    original = FreqtradeBot.process
    if getattr(original, "_salud_es", False):
        return

    def process(self, *args, **kwargs):
        resultado = original(self, *args, **kwargs)
        _estado["ultima_vuelta"] = time.time()
        _estado["bot"] = self
        try:
            _quizas_latido(self)
        except Exception as e:                                      # noqa: BLE001
            print(f"[salud] latido falló: {e}", flush=True)
        return resultado

    process._salud_es = True
    FreqtradeBot.process = process
    if not _estado["hilo"]:
        _estado["hilo"] = True
        _en_segundo_plano(_hilo_healthcheck)
