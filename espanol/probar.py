"""Prueba la traducción con el código real de Freqtrade, sin Telegram ni exchange (no manda nada).
En la Pi: docker compose run --rm --entrypoint python3 freqtrade /freqtrade/user_data/freqtrade-es/espanol/probar.py"""
import asyncio, sys, types
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parche; parche.aplicar()
from freqtrade.persistence import init_db; init_db("sqlite://")
from freqtrade.rpc import telegram as tg
from freqtrade.rpc.telegram import Telegram
from freqtrade.enums import RPCMessageType
from unittest.mock import MagicMock
from datetime import datetime, timedelta, timezone

enviados = []
class Bot:
    async def send_message(self, chat_id, text, **k): enviados.append(text)
    async def set_my_commands(self, cmds): enviados.append("[MENU] " + ", ".join(c.command for c in cmds))
class App:
    def __init__(s): s.bot = Bot(); s.handlers = []
    def add_handler(s, h): s.handlers.append(h)

cfg = {"telegram": {"enabled": True, "token": "x", "chat_id": "1"}, "dry_run": True, "stake_currency": "USDT",
       "trading_mode": "spot", "fiat_display_currency": "USD", "exchange": {"name": "binance"}}
# construir sin hilos: saltear __init__ real
t = Telegram.__new__(Telegram)
t._config = cfg; t._rpc = MagicMock(); t._rpc._fiat_converter = None
t._init_keyboard()
print("teclado:", t._keyboard)
import freqtrade.rpc.telegram as m
# app con handlers: usar el _init_telegram_app parcheado sobre una App falsa
from unittest.mock import patch
with patch.object(m.Application, "builder") as b:
    b.return_value.token.return_value.build.return_value = App()
    app = Telegram._init_telegram_app(t)
print("comandos ES registrados:", sum(hasattr(h, "commands") for h in app.handlers),
      sorted(list(h.commands)[0] for h in app.handlers if hasattr(h, "commands"))[:6], "...")
assert any(type(h).__name__ == "MessageHandler" for h in app.handlers), "falta el manejo de botones"
t._app = app

async def main():
    # mensajes de arranque y avisos
    for msg in [
        {"type": RPCMessageType.WARNING, "status": "Dry run is enabled. All trades are simulated."},
        {"type": RPCMessageType.STARTUP, "status": "*Exchange:* `binance`\n*Stake per trade:* `100 USDT`\n*Minimum ROI:* `{'60': 0.01}`\n*Stoploss:* `-0.1`\n*Position adjustment:* `Off`\n*Timeframe:* `5m`\n*Strategy:* `SampleStrategy`"},
        {"type": RPCMessageType.STARTUP, "status": "Searching for USDT pairs to buy and sell based on ['VolumePairList - top 20 volume pairs.']"},
        {"type": RPCMessageType.STATUS, "status": "running"},
    ]:
        await t._send_msg(t.compose_message(msg))
    now = datetime.now(timezone.utc)
    entrada = {"type": RPCMessageType.ENTRY_FILL, "trade_id": 3, "exchange": "Binance", "pair": "ETH/USDT", "enter_tag": None,
               "amount": 0.0312, "direction": "Long", "leverage": 1.0, "open_rate": 3201.5, "current_rate": 3201.5,
               "stake_amount": 100.0, "quote_currency": "USDT", "stake_currency": "USDT", "sub_trade": False, "fiat_currency": None}
    await t._send_msg(t.compose_message(entrada))
    salida = dict(entrada, type=RPCMessageType.EXIT_FILL, gain="profit", profit_amount=2.1, profit_ratio=0.021,
                  cumulative_profit=2.1, exit_reason="roi", close_rate=3268.0, order_rate=3268.0, open_date=now - timedelta(minutes=95), close_date=now)
    await t._send_msg(t.compose_message(salida))
    await t._send_msg("Warning: Simulated balances in Dry Mode.\nStarting capital: `990 USDT`\n*USDT:*\n\t`Available: 1000`\n\t`Balance: 1000`\n\t`Pending: 0`\n\t`Bot Owned: 990`\n\n*Estimated Value (Bot managed assets only)*:\n\t`USDT: 990`")
    await t._send_msg("no active trade")
    await t._send_msg("<b>Daily Profit over the last 7 days</b>:\n<pre>Day (count)     USDT          USD    Profit %\n--------------  ------------  -----  ----------\n2026-11-29 (0)  0.000 USDT    0.00   0.00%</pre>", parse_mode="HTML")
    await t._send_msg("*Status:* `starting trader ...`")
    await t._send_msg("*Trade ID:* `3`\n*Open Date:* `2 hours ago`\n*Unrealized Profit:* `1.2%`")
    # /ayuda con argumentos y autorización
    upd = MagicMock(); upd.effective_chat.id = 1; upd.effective_user.id = 1; upd.message.chat_id=1
    await t._help(upd, MagicMock())
    # argumentos: /estado tabla -> table
    llamado = {}
    async def fake(update, context): llamado["args"] = context.args
    w = parche._con_argumentos(fake); ctx = types.SimpleNamespace(args=["tabla"]); await w(upd, ctx); print("args traducidos:", llamado)
asyncio.run(main())
for e in enviados: print("────\n" + e)

# botones y palabras sueltas: solo consultas
for txt, esperado in [("📊 Estado", "estado"), ("💰 Ganancia", "ganancia"), ("🔎 Mercado", "mercado"),
                      ("  Estadísticas ", "estadisticas"), ("ganancias", "ganancia"), ("❓ Ayuda", "ayuda"),
                      ("detener", None), ("/detener", None), ("cerrar todas", None), ("hola", None)]:
    assert parche.comando_de_texto(txt) == esperado, (txt, parche.comando_de_texto(txt))
for fila in parche.TECLADO:
    for boton in fila:
        assert parche.comando_de_texto(boton), f"botón sin comando: {boton}"
llamados = []
async def _boton():
    t._status = lambda u, c: llamados.append(("estado", c.args)) or asyncio.sleep(0)
    u2 = MagicMock(); u2.effective_chat.id = 1; u2.effective_user.id = 1; u2.message.text = "📊 Estado"
    await Telegram._texto_es(t, u2, types.SimpleNamespace(args=None))
    u2.message.text = "detener"
    await Telegram._texto_es(t, u2, types.SimpleNamespace(args=None))
enviados.clear(); asyncio.run(_boton())
assert llamados == [("estado", [])], llamados
assert enviados and "No entendí" in enviados[-1], enviados
print("botones OK:", llamados, "| 'detener' sin / ->", enviados[-1].splitlines()[0])

# /mercado con datos de ejemplo
import pandas as pd
bot_m = MagicMock()
bot_m.strategy.timeframe = "1d"; bot_m.strategy.media_rapida = 20; bot_m.strategy.media_filtro = 50
bot_m.active_pair_whitelist = ["BTC/USDT", "XRP/USDT"]
fecha_m = datetime(2026, 11, 29, tzinfo=timezone.utc)
bot_m.dataprovider.get_analyzed_dataframe.side_effect = lambda par, tf: (pd.DataFrame([
    {"date": fecha_m, "close": 60013.02, "media_rapida": 63692.87, "media_filtro": 73420.03,
     "enter_long": float("nan")}                                    # sin señal = NaN, como en el bot real
    if par == "BTC/USDT" else
    {"date": fecha_m, "close": 1.05, "media_rapida": 1.0, "media_filtro": 0.95, "enter_long": 1}]), fecha_m)
mercado = parche.texto_mercado(bot_m)
print("────\n" + mercado)
assert "-5,8%" in mercado and "-13,2%" in mercado and "✅ *XRP*" in mercado and "vela del 29/11" in mercado, mercado

# estoy vivo: el enganche y el mensaje diario (sin mandar nada)
import salud, pandas as pd
from freqtrade.freqtradebot import FreqtradeBot
salud.aplicar()
assert getattr(FreqtradeBot.process, "_salud_es", False), "no se pudo enganchar el estoy vivo"
falso = MagicMock()
falso.active_pair_whitelist = ["BTC/USDT", "SOL/USDT"]
falso.strategy.timeframe = "1d"
falso.dataprovider.get_analyzed_dataframe.side_effect = lambda par, tf: (
    pd.DataFrame({"enter_long": [float("nan"), 1 if par == "SOL/USDT" else float("nan")]}), now_)
falso.config = {"dry_run": True, "stake_currency": "USDT"}
now_ = datetime.now(timezone.utc)
latido = salud.mensaje_latido(falso, datetime.now(salud.ARGENTINA))
print("────\n" + latido)
assert "Sigo vivo" in latido and "cumplen la regla de compra SOL" in latido and "Operaciones abiertas: 0" in latido, latido

print("\nOK: la traducción funciona con esta versión de Freqtrade")
